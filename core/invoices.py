"""Invoice lookup and payment summary helpers."""
from core.supabase_client import supabase


def list_invoices(limit=200):
    invoices = (supabase.table("invoices")
            .select("id,total,advance_due,created_at,customer_id,customers(name)")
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
        advance_due = float(invoice.get("advance_due") or 0)
        paid = summary["advance_paid"] + summary["balance_paid"]

        if paid >= total and total > 0:
            status = "Fully paid"
        elif paid <= 0.01:
            status = "Unpaid"
        elif (advance_due > 0
              and summary["advance_paid"] >= advance_due - 0.01
              and summary["balance_paid"] <= 0.01):
            status = "Advance-paid"
        else:
            status = "Half/partially paid"

        result.append({
            **invoice,
            **summary,
            "paid": paid,
            "remaining": max(total - paid, 0),
            "status": status,
        })
    return result


def get_invoice(invoice_id):
    rows = (supabase.table("invoices")
            .select("*, customers(name,phone,address), "
                    "invoice_items(*, products(name,size_label))")
            .eq("id", invoice_id).limit(1).execute().data)
    if not rows:
        raise ValueError("Invoice not found.")
    return rows[0]
