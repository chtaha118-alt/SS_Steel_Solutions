import math

from core.supabase_client import supabase


def record_receipt(product_id, supplier, heat, pieces, kg, purchase_rate):
    if pieces <= 0 or kg <= 0:
        raise ValueError("Pieces and weight must be greater than 0.")
    if not math.isfinite(purchase_rate) or purchase_rate < 0:
        raise ValueError("Purchase rate must be a finite, non-negative amount.")
    supabase.table("inward_stock").insert({
        "product_id": product_id,
        "supplier": supplier.strip(),
        "heat_number": heat.strip(),
        "pieces": pieces,
        "weight_kg": kg,
        "purchase_rate": purchase_rate,
    }).execute()

def list_inward():
    return supabase.table("inward_stock").select("*,products(name)").order("id", desc=True).limit(200).execute().data
