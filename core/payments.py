"""Order payment submission, receipt storage, and admin payment review."""
from pathlib import Path
import uuid

from core.supabase_client import supabase


_RECEIPT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}
_MAX_RECEIPT_BYTES = 5 * 1024 * 1024


def get_bank_details():
    rows = (
        supabase.table("payment_bank_details").select("*").eq("id", 1).limit(1).execute().data
    )
    return rows[0] if rows else None


def save_bank_details(bank_name, account_name, account_number, iban):
    return supabase.rpc("set_payment_bank_details", {
        "p_bank_name": bank_name.strip(),
        "p_account_name": account_name.strip(),
        "p_account_number": account_number.strip(),
        "p_iban": iban.strip(),
    }).execute()


def list_pending_payments():
    rows = (
        supabase.table("payments").select("*")
        .eq("status", "pending").order("paid_at", desc=False).execute().data
    )
    if not rows:
        return []

    invoice_ids = sorted({row["invoice_id"] for row in rows})
    invoices = (
        supabase.table("invoices").select("id,order_id,total,advance_due,customer_id")
        .in_("id", invoice_ids).execute().data
    )
    invoice_by_id = {row["id"]: row for row in invoices}
    invoice_items = (
        supabase.table("invoice_items").select("invoice_id,product_id")
        .in_("invoice_id", invoice_ids).execute().data
    )
    product_ids = sorted({
        row["product_id"] for row in invoice_items if row.get("product_id") is not None
    })
    product_rows = (
        supabase.table("products").select("id,name")
        .in_("id", product_ids).execute().data
        if product_ids else []
    )
    product_by_id = {row["id"]: row["name"] for row in product_rows}
    products_by_invoice = {}
    for item in invoice_items:
        product_name = product_by_id.get(item["product_id"])
        if product_name and product_name not in products_by_invoice.setdefault(
            item["invoice_id"], []
        ):
            products_by_invoice[item["invoice_id"]].append(product_name)
    customer_ids = sorted({row["customer_id"] for row in invoices})
    customer_rows = (
        supabase.table("customers").select("id,name")
        .in_("id", customer_ids).execute().data
        if customer_ids else []
    )
    customer_by_id = {row["id"]: row["name"] for row in customer_rows}

    result = []
    for payment in rows:
        invoice = invoice_by_id.get(payment["invoice_id"], {})
        result.append({
            **payment,
            "order_id": invoice.get("order_id"),
            "invoice_total": invoice.get("total"),
            "product_name": ", ".join(products_by_invoice.get(invoice.get("id"), [])),
            "customer_name": customer_by_id.get(invoice.get("customer_id"), ""),
        })
    return result


def upload_receipt(user_id, invoice_id, stage, file_path):
    path = Path(file_path)
    content_type = _RECEIPT_TYPES.get(path.suffix.lower())
    if not content_type:
        raise ValueError("Choose a JPG, PNG, or PDF bank receipt.")
    if path.stat().st_size > _MAX_RECEIPT_BYTES:
        raise ValueError("Receipt must be smaller than 5 MB.")
    content = path.read_bytes()
    if not content:
        raise ValueError("Receipt file is empty.")

    object_path = f"{user_id}/{invoice_id}/{stage}/{uuid.uuid4().hex}{path.suffix.lower()}"
    supabase.storage.from_("payment-receipts").upload(
        object_path,
        content,
        file_options={"content-type": content_type, "upsert": "false"},
    )
    return object_path


def remove_receipt(object_path):
    supabase.storage.from_("payment-receipts").remove([object_path])


def remove_receipts(object_paths):
    if object_paths:
        supabase.storage.from_("payment-receipts").remove(object_paths)


def create_receipt_url(object_path):
    response = supabase.storage.from_("payment-receipts").create_signed_url(object_path, 300)
    if isinstance(response, dict):
        return response.get("signedURL") or response.get("signedUrl")
    return getattr(response, "signed_url", None) or getattr(response, "signedURL", None)


def submit_payment(invoice_id, stage, method, user_id, receipt_path=None, reference=""):
    if method not in ("bank_transfer", "cash"):
        raise ValueError("Choose bank transfer or cash.")
    uploaded_path = None
    if method == "bank_transfer":
        if not receipt_path:
            raise ValueError("Select the bank transfer receipt.")
        uploaded_path = upload_receipt(user_id, invoice_id, stage, receipt_path)
    try:
        return supabase.rpc("submit_order_payment", {
            "p_invoice_id": int(invoice_id),
            "p_payment_stage": stage,
            "p_payment_method": method,
            "p_proof_path": uploaded_path,
            "p_transaction_reference": reference.strip(),
        }).execute().data
    except Exception as error:
        if uploaded_path:
            try:
                remove_receipt(uploaded_path)
            except Exception as cleanup_error:
                raise RuntimeError(
                    f"Payment submission failed: {error}. Receipt cleanup failed: {cleanup_error}"
                ) from error
        raise


def review_payment(payment_id, confirm):
    return supabase.rpc("review_order_payment", {
        "p_payment_id": int(payment_id),
        "p_confirm": bool(confirm),
    }).execute()
