import math

from core.supabase_client import supabase


def validate_receipt_metadata(supplier, heat, purchase_rate):
    supplier = (supplier or "").strip()
    heat = (heat or "").strip()
    if not supplier:
        raise ValueError("Supplier is required for an inward stock record.")
    if not heat:
        raise ValueError("Heat number is required for an inward stock record.")
    if purchase_rate is None or not math.isfinite(purchase_rate) or purchase_rate <= 0:
        raise ValueError("Purchase rate must be a finite amount greater than 0.")
    return {
        "supplier": supplier,
        "heat_number": heat,
        "purchase_rate": purchase_rate,
    }


def _receipt_values(product_id, supplier, heat, pieces, kg, purchase_rate):
    if product_id is None:
        raise ValueError("Product is required for an inward stock record.")
    if pieces <= 0 or kg <= 0:
        raise ValueError("Pieces and weight must be greater than 0.")
    return {
        "product_id": product_id,
        "pieces": pieces,
        "weight_kg": kg,
        **validate_receipt_metadata(supplier, heat, purchase_rate),
    }


def record_receipt(product_id, supplier, heat, pieces, kg, purchase_rate):
    values = _receipt_values(product_id, supplier, heat, pieces, kg, purchase_rate)
    supabase.table("inward_stock").insert(values).execute()


def update_receipt(receipt_id, product_id, supplier, heat, pieces, kg, purchase_rate):
    values = _receipt_values(product_id, supplier, heat, pieces, kg, purchase_rate)
    return (
        supabase.table("inward_stock")
        .update(values)
        .eq("id", receipt_id)
        .execute()
        .data
    )

def list_inward():
    return supabase.table("inward_stock").select("*,products(name)").order("id", desc=True).limit(200).execute().data
