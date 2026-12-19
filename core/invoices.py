"""Manual (walk-in) invoices created by staff."""
from core.supabase_client import supabase


def list_customers():
    return (supabase.table("customers").select("id,name,phone,address")
            .order("name").execute().data or [])


def add_customer(name, phone=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("Enter the customer name.")
    res = supabase.table("customers").insert({
        "name": name, "phone": (phone or "").strip() or None,
    }).execute()
    return res.data[0]["id"]


def list_products():
    return (supabase.table("products")
            .select("id,name,size_label,price_per_kg,stock_pieces,stock_kg")
            .order("name").execute().data or [])


def create_invoice(customer_id, discount, items):
    """items: list of dicts with product_id, pieces, weight_kg, rate."""
    return supabase.rpc("create_manual_invoice", {
        "p_customer_id": customer_id,
        "p_discount": discount,
        "p_items": items,
    }).execute().data


def list_invoices(limit=200):
    return (supabase.table("invoices")
            .select("id,total,discount,created_at,customers(name)")
            .order("id", desc=True).limit(limit).execute().data or [])


def get_invoice(invoice_id):
    rows = (supabase.table("invoices")
            .select("*, customers(name,phone,address), "
                    "invoice_items(*, products(name,size_label))")
            .eq("id", invoice_id).limit(1).execute().data)
    if not rows:
        raise ValueError("Invoice not found.")
    return rows[0]
