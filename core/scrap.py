"""Scrap stock and scrap sales (staff only)."""
from core.supabase_client import supabase


def stock():
    rows = supabase.rpc("scrap_stock", {}).execute().data or []
    row = rows[0] if rows else {}
    return {
        "collected": float(row.get("collected_kg") or 0),
        "sold": float(row.get("sold_kg") or 0),
        "available": float(row.get("available_kg") or 0),
    }


def add_scrap(weight_kg, value=0, note=""):
    if weight_kg <= 0:
        raise ValueError("Weight must be greater than zero.")
    supabase.table("scrap").insert({
        "weight_kg": weight_kg,
        "value": value or 0,
        "note": (note or "").strip() or None,
    }).execute()


def list_scrap(limit=200):
    return (supabase.table("scrap").select("*")
            .order("id", desc=True).limit(limit).execute().data or [])


def sell_scrap(party, weight_kg, rate, note=""):
    return supabase.rpc("sell_scrap", {
        "p_party": party,
        "p_weight_kg": weight_kg,
        "p_rate": rate,
        "p_note": note or None,
    }).execute().data


def list_sales(limit=200):
    return (supabase.table("scrap_sales").select("*")
            .order("id", desc=True).limit(limit).execute().data or [])
