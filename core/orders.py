"""Customer orders and staff order review operations."""
import math
from core.supabase_client import supabase


def place_order(product_id, quantity_kg):
    quantity_kg = float(quantity_kg)
    if not math.isfinite(quantity_kg) or not 0 < quantity_kg <= 999_999_999.999:
        raise ValueError("Order quantity must be between 0 and 999,999,999.999 kg.")
    return supabase.rpc("place_order", {
        "p_product_id": int(product_id),
        "p_quantity_kg": quantity_kg,
    }).execute().data


def _product_names():
    return {
        product["id"]: product["name"]
        for product in supabase.table("products").select("id,name").execute().data
    }


def list_customer_orders(user_id):
    customers = (
        supabase.table("customers").select("id,name")
        .eq("user_id", user_id).execute().data
    )
    if not customers:
        return []
    customer_names = {customer["id"]: customer["name"] for customer in customers}
    rows = (
        supabase.table("orders").select("*")
        .in_("customer_id", list(customer_names))
        .order("created_at", desc=True).execute().data
    )
    names = _product_names()
    return _with_payment_summary(
        [_with_product_name(
            {**row, "customer_name": customer_names.get(row["customer_id"], "")}, names
        )
         for row in rows]
    )


def list_admin_orders():
    rows = supabase.table("orders").select("*").order("created_at", desc=True).execute().data
    names = _product_names()
    customers = {
        customer["id"]: customer
        for customer in supabase.table("customers").select("id,name,phone").execute().data
    }
    return _with_payment_summary([
        _with_product_name(
            {**row, "customer_name": customers.get(row["customer_id"], {}).get("name", "")},
            names,
        )
        for row in rows
    ])


def get_customer_profile_for_user(user_id):
    profile_rows = (
        supabase.table("profiles").select("email,full_name,phone")
        .eq("id", user_id).limit(1).execute().data
    )
    customer_rows = (
        supabase.table("customers").select("id,user_id,name,phone,address")
        .eq("user_id", user_id).order("id").limit(1).execute().data
    )
    return _customer_profile(
        profile_rows[0] if profile_rows else {},
        customer_rows[0] if customer_rows else {},
    )


def get_customer_profile_for_order(customer_id):
    customer_rows = (
        supabase.table("customers").select("id,user_id,name,phone,address")
        .eq("id", int(customer_id)).limit(1).execute().data
    )
    if not customer_rows:
        return None
    customer = customer_rows[0]
    profile_rows = (
        supabase.table("profiles").select("email,full_name,phone")
        .eq("id", customer["user_id"]).limit(1).execute().data
        if customer.get("user_id") else []
    )
    return _customer_profile(profile_rows[0] if profile_rows else {}, customer)


def _customer_profile(profile, customer):
    return {
        "email": profile.get("email") or "",
        "full_name": profile.get("full_name") or customer.get("name") or "",
        "phone": profile.get("phone") or customer.get("phone") or "",
        "address": customer.get("address") or "",
    }


def save_customer_profile(full_name, address, phone):
    return supabase.rpc("save_customer_profile", {
        "p_full_name": (full_name or "").strip(),
        "p_address": (address or "").strip(),
        "p_phone": (phone or "").strip(),
    }).execute()


def _with_product_name(row, names):
    return {**row, "product_name": names.get(row["product_id"], "Unknown product")}


def cancel_order(order_id):
    return supabase.rpc("cancel_order", {"p_order_id": int(order_id)}).execute()


def approve_order(order_id):
    return supabase.rpc("approve_order", {"p_order_id": int(order_id)}).execute()


def reject_order(order_id):
    return supabase.rpc(
        "review_order", {"p_order_id": int(order_id), "p_status": "rejected"}
    ).execute()


def mark_order_delivered(order_id):
    return supabase.rpc("mark_order_delivered", {"p_order_id": int(order_id)}).execute()


def mark_order_prepared(order_id):
    return supabase.rpc("mark_order_prepared", {"p_order_id": int(order_id)}).execute()


class OrderReceiptCleanupError(Exception):
    """The order was deleted, but one or more uploaded receipts remain in storage."""


def delete_order(order_id):
    response = supabase.rpc("delete_order", {"p_order_id": int(order_id)}).execute()
    receipt_paths = response.data or []
    if receipt_paths:
        from core import payments
        try:
            payments.remove_receipts(receipt_paths)
        except Exception as error:
            raise OrderReceiptCleanupError(
                f"Order {int(order_id)} was deleted, but its payment receipt files "
                f"could not be removed: {error}"
            ) from error
    return response


def _with_payment_summary(rows):
    if not rows:
        return rows
    order_ids = [row["id"] for row in rows]
    invoices = (
        supabase.table("invoices").select("id,order_id,total,advance_due")
        .in_("order_id", order_ids).execute().data
    )
    invoice_by_order = {row["order_id"]: row for row in invoices}
    invoice_ids = [row["id"] for row in invoices]
    payments = (
        supabase.table("payments").select("invoice_id,payment_stage,amount,status")
        .in_("invoice_id", invoice_ids).execute().data
        if invoice_ids else []
    )
    payment_summaries = {}
    for payment in payments:
        summary = payment_summaries.setdefault(payment["invoice_id"], {
            "advance_paid": 0.0,
            "balance_paid": 0.0,
            "advance_pending": False,
            "balance_pending": False,
        })
        if payment["status"] == "confirmed":
            summary[f"{payment['payment_stage']}_paid"] += float(payment["amount"])
        elif payment["status"] == "pending":
            summary[f"{payment['payment_stage']}_pending"] = True
    result = []
    for row in rows:
        invoice = invoice_by_order.get(row["id"])
        result.append({
            **row,
            "invoice": ({
                **invoice,
                **payment_summaries.get(invoice["id"], {
                    "advance_paid": 0.0,
                    "balance_paid": 0.0,
                    "advance_pending": False,
                    "balance_pending": False,
                }),
            } if invoice else None),
        })
    return result


def submit_admin_application(cnic_number, cnic_dob, cnic_expiry):
    return supabase.rpc("submit_admin_application", {
        "p_cnic_number": cnic_number.strip(),
        "p_cnic_dob": cnic_dob.isoformat(),
        "p_cnic_expiry": cnic_expiry.isoformat(),
    }).execute()


def list_admin_applications():
    return (
        supabase.table("admin_applications").select("*")
        .eq("status", "pending").order("created_at", desc=False).execute().data
    )


def get_admin_application(user_id):
    rows = (
        supabase.table("admin_applications").select("*")
        .eq("user_id", user_id).limit(1).execute().data
    )
    return rows[0] if rows else None


def review_admin_application(user_id, approve):
    return supabase.rpc("review_admin_application", {
        "p_user_id": user_id,
        "p_approve": bool(approve),
    }).execute()


def get_admin_identity(user_id):
    return get_admin_application(user_id)


def update_admin_identity(cnic_number, cnic_dob, cnic_expiry):
    return supabase.rpc("update_admin_identity", {
        "p_cnic_number": cnic_number.strip(),
        "p_cnic_dob": cnic_dob.isoformat(),
        "p_cnic_expiry": cnic_expiry.isoformat(),
    }).execute()
