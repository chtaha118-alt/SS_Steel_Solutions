"""Invoice lookup and payment summary helpers."""
from core.supabase_client import supabase


def list_invoices(limit=200):
    invoices = (supabase.table("invoices")
            .select("id,order_id,total,created_at,customers(name)")
            .order("id", desc=True).limit(limit).execute().data or [])
    if not invoices:
        return []

    invoice_ids = [invoice["id"] for invoice in invoices]
    payments = (supabase.table("payments")
            .select("invoice_id,payment_stage,amount,status")
            .in_("invoice_id", invoice_ids).execute().data or [])

    summary_by_invoice = {}
    for payment in payments:
        summary = summary_by_invoice.setdefault(payment["invoice_id"], {
            "advance_paid": 0.0,
            "balance_paid": 0.0,
        })
        if payment["status"] == "confirmed":
            stage = payment["payment_stage"]
            if stage in ("advance", "balance"):
                summary[f"{stage}_paid"] += float(payment["amount"])

    result = []
    for invoice in invoices:
        summary = summary_by_invoice.get(invoice["id"], {
            "advance_paid": 0.0,
            "balance_paid": 0.0,
        })
        total = float(invoice["total"])
        paid = summary["advance_paid"] + summary["balance_paid"]

        if paid >= total and total > 0:
            status = "Fully paid"
        elif paid <= 0.01:
            status = "Unpaid"
        else:
            status = "Advance-paid"

        result.append({
            **invoice,
            **summary,
            "paid": paid,
            "remaining": max(total - paid, 0),
            "status": status,
        })
    return result


def list_customers():
    return (supabase.table("customers").select("id,name,phone")
            .order("name").execute().data or [])


def create_counter_invoice(items, customer_id=None, name="", phone="", address="",
                           paid=0, method="cash"):
    """Walk-in invoice. customer_id=None creates a new customer from name/phone/address."""
    if not items:
        raise ValueError("Add at least one item.")
    if customer_id is None and not (name or "").strip():
        raise ValueError("Enter the customer name.")
    return supabase.rpc("create_counter_invoice", {
        "p_customer_id": customer_id,
        "p_name": name,
        "p_phone": phone,
        "p_address": address,
        "p_items": items,
        "p_paid": paid,
        "p_method": method,
    }).execute().data


def record_payment(invoice_id, amount, method="cash"):
    return supabase.rpc("record_invoice_payment", {
        "p_invoice_id": int(invoice_id),
        "p_amount": amount,
        "p_method": method,
    }).execute().data


def get_invoice(invoice_id):
    rows = (supabase.table("invoices")
            .select("*, customers(name,phone,address), "
                    "invoice_items(*, products(name,size_label))")
            .eq("id", invoice_id).limit(1).execute().data)
    if not rows:
        raise ValueError("Invoice not found.")
    return rows[0]
