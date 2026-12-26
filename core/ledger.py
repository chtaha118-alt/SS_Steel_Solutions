from datetime import date, timedelta
from core.invoices import billable_invoice_rows
from core.supabase_client import supabase

def rows(table, cols):
    return supabase.table(table).select(cols).execute().data or []

def ledger():
    """(customer, billed, paid, balance). Only confirmed payments count."""
    billed, paid, owner = {}, {}, {}
    invoices = billable_invoice_rows(rows("invoices", "id,customer_id,total,order_id"), supabase)
    for i in invoices:
        owner[i["id"]] = i["customer_id"]
        billed[i["customer_id"]] = billed.get(i["customer_id"], 0) + float(i["total"])
    for p in rows("payments", "invoice_id,amount,status"):
        c = owner.get(p["invoice_id"])
        if p["status"] == "confirmed":
            paid[c] = paid.get(c, 0) + float(p["amount"])
    return [(c["name"], billed[c["id"]], paid.get(c["id"], 0), billed[c["id"]] - paid.get(c["id"], 0))
            for c in rows("customers", "id,name") if c["id"] in billed]

def week_sales():
    days = [date.today() - timedelta(d) for d in range(6, -1, -1)]
    total = dict.fromkeys(days, 0.0)
    invoices = billable_invoice_rows(rows("invoices", "total,created_at,order_id"), supabase)
    for i in invoices:
        from datetime import datetime
        d = datetime.fromisoformat(i["created_at"].replace("Z", "+00:00")).astimezone().date()
        if d in total:
            total[d] += float(i["total"])
    return [(d.strftime("%a"), v) for d, v in total.items()]
