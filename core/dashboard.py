from datetime import datetime

from core.supabase_client import supabase


def _local_date(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    return parsed.date()


def get_admin_dashboard_metrics():
    today = datetime.now().astimezone().date()

    invoices = (
        supabase.table("invoices")
        .select("total,created_at")
        .execute()
        .data
        or []
    )
    today_sales = sum(
        float(invoice.get("total") or 0)
        for invoice in invoices
        if _local_date(invoice.get("created_at")) == today
    )

    pending_orders = (
        supabase.table("orders")
        .select("id")
        .eq("status", "pending")
        .execute()
        .data
        or []
    )
    pending_payments = (
        supabase.table("payments")
        .select("id")
        .eq("status", "pending")
        .execute()
        .data
        or []
    )
    products = (
        supabase.table("products")
        .select("id,stock_kg")
        .execute()
        .data
        or []
    )
    low_stock = sum(
        float(product.get("stock_kg") or 0) < 2000
        for product in products
    )

    return {
        "today_sales": today_sales,
        "pending_orders": len(pending_orders),
        "pending_payments": len(pending_payments),
        "low_stock": low_stock,
    }
