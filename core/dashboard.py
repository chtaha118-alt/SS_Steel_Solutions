from datetime import datetime, timedelta

from core.invoices import billable_invoice_rows
from core.supabase_client import supabase


def _local_date(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    return parsed.date()


def _billable_invoice_rows(invoices):
    return billable_invoice_rows(invoices, supabase)


def get_admin_dashboard_metrics():
    today = datetime.now().astimezone().date()
    today_start = datetime.combine(today, datetime.min.time()).astimezone()
    tomorrow_start = datetime.combine(today + timedelta(days=1), datetime.min.time()).astimezone()

    invoices = (
        supabase.table("invoices")
        .select("total,order_id")
        .gte("created_at", today_start.isoformat())
        .lt("created_at", tomorrow_start.isoformat())
        .execute()
        .data
        or []
    )
    invoices = _billable_invoice_rows(invoices)
    today_sales = sum(float(invoice.get("total") or 0) for invoice in invoices)

    pending_orders = (
        supabase.table("orders")
        .select("id", count="exact", head=True)
        .eq("status", "pending")
        .execute()
    ).count or 0
    pending_payments = (
        supabase.table("payments")
        .select("id", count="exact", head=True)
        .eq("status", "pending")
        .execute()
    ).count or 0
    products = (
        supabase.table("products")
        .select("id", count="exact", head=True)
        .eq("is_low_stock", True)
        .execute()
    )
    low_stock = products.count or 0

    return {
        "today_sales": today_sales,
        "pending_orders": pending_orders,
        "pending_payments": pending_payments,
        "low_stock": low_stock,
    }


def get_sales_vs_received(days=7):
    if days not in (7, 30):
        raise ValueError("Chart period must be 7 or 30 days.")

    today = datetime.now().astimezone().date()
    dates = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
    billed = {day: 0.0 for day in dates}
    received = {day: 0.0 for day in dates}

    start = datetime.combine(dates[0], datetime.min.time()).astimezone()
    invoices = (
        supabase.table("invoices")
        .select("id,total,created_at,order_id")
        .gte("created_at", start.isoformat())
        .execute()
        .data
        or []
    )
    invoices = _billable_invoice_rows(invoices)
    for invoice in invoices:
        day = _local_date(invoice.get("created_at"))
        if day in billed:
            billed[day] += float(invoice.get("total") or 0)

    payments = (
        supabase.table("payments")
        .select("amount,reviewed_at,invoice_id")
        .eq("status", "confirmed")
        .gte("reviewed_at", start.isoformat())
        .execute()
        .data
        or []
    )
    billed_invoice_ids = {
        invoice["id"]
        for invoice in invoices
    }
    for payment in payments:
        if payment["invoice_id"] not in billed_invoice_ids:
            continue
        day = _local_date(payment.get("reviewed_at"))
        if day in received:
            received[day] += float(payment.get("amount") or 0)

    billed_total = sum(billed.values())
    received_total = sum(received.values())
    return {
        "dates": dates,
        "billed": billed,
        "received": received,
        "billed_total": billed_total,
        "received_total": received_total,
        "difference": billed_total - received_total,
    }
