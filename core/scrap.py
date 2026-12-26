"""Scrap stock and scrap sales (admin only)."""
from core.supabase_client import supabase


def stock():
    rows = supabase.rpc("scrap_stock", {}).execute().data or []
    row = rows[0] if rows else {}
    return {
        "collected": float(row.get("collected_kg") or 0),
        "sold": float(row.get("sold_kg") or 0),
        "available": float(row.get("available_kg") or 0),
    }


def add_scrap(product_id, weight_kg, value=0, note=""):
    if product_id is None:
        raise ValueError("Choose a product for this scrap entry.")
    if weight_kg <= 0:
        raise ValueError("Weight must be greater than zero.")
    supabase.table("scrap").insert({
        "product_id": int(product_id),
        "weight_kg": weight_kg,
        "value": value or 0,
        "note": (note or "").strip() or None,
    }).execute()


def list_scrap(limit=200):
    products = supabase.rpc("scrap_product_stock", {}).execute().data or []
    rows = [{
        "id": row["product_id"],
        "product_id": row["product_id"],
        "products": {"name": row["product_name"]},
        "weight_kg": row["collected_kg"],
        "available_kg": row["available_kg"],
        "value": row["value"],
        "note": "",
        "created_at": row["last_added_at"],
    } for row in products]

    unassigned = (supabase.table("scrap")
                  .select("*,scrap_sales(weight_kg)")
                  .is_("product_id", "null")
                  .order("id", desc=True).limit(limit).execute().data or [])
    for row in unassigned:
        sold = sum(float(sale.get("weight_kg") or 0)
                   for sale in row.get("scrap_sales") or [])
        row["available_kg"] = max(float(row.get("weight_kg") or 0) - sold, 0)
        row["product_id"] = None
        row["products"] = {"name": "Unassigned"}
    rows.extend(unassigned)
    rows.sort(key=lambda row: row.get("created_at") or "", reverse=True)
    rows = rows[:limit]
    return rows


def sell_scrap(product_id, party, weight_kg, rate, note="", scrap_id=None):
    if product_id is None:
        if scrap_id is None:
            raise ValueError("Select a scrap entry to sell.")
        return supabase.rpc("sell_scrap_entry", {
            "p_scrap_id": int(scrap_id),
            "p_party": party,
            "p_weight_kg": weight_kg,
            "p_rate": rate,
            "p_note": note or None,
        }).execute().data
    return supabase.rpc("sell_scrap_product", {
        "p_product_id": int(product_id),
        "p_party": party,
        "p_weight_kg": weight_kg,
        "p_rate": rate,
        "p_note": note or None,
    }).execute().data


def list_sales(limit=200):
    return (supabase.table("scrap_sales").select("*")
            .order("id", desc=True).limit(limit).execute().data or [])
