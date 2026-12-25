"""Saving cutting jobs and tracking reusable leftovers (staff only)."""
from core.supabase_client import supabase


def save_job(product_id, rod_length_m, rods):
    """Deducts stock, stores leftovers and sends waste to Scrap in one transaction."""
    return supabase.rpc("save_cutting_job", {
        "p_product_id": int(product_id),
        "p_rod_length_m": rod_length_m,
        "p_rods": rods,
    }).execute().data


def list_leftovers(limit=200):
    return (supabase.table("leftovers").select("*,products(name)")
            .eq("available", True).order("id", desc=True).limit(limit)
            .execute().data or [])


def mark_leftover_used(leftover_id):
    supabase.table("leftovers").update({"available": False}).eq("id", int(leftover_id)).execute()
