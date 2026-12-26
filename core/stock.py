"""Database functions for products / stock."""
import math
from core.inward import validate_receipt_metadata
from core.supabase_client import supabase

CATEGORIES = [
    "Sheet",
    "round_bar shaft",
    "rebar",
    "square_bar",
    "flat_bar",
    "angle",
    "I beam",
    "H beam",
]

def list_products():
    return supabase.table("products").select("*").order("id", desc=True).execute().data


def add_product(name, category, size_label, grade, price_per_kg, stock_pieces,
                stock_kg, supplier, heat, purchase_rate):
    values = _product_values(name, category, size_label, grade, price_per_kg,
                             stock_pieces, stock_kg)
    if stock_pieces or stock_kg:
        if stock_pieces <= 0 or stock_kg <= 0:
            raise ValueError("Opening pieces and weight must both be greater than 0.")
        receipt = validate_receipt_metadata(supplier, heat, purchase_rate)
    else:
        receipt = {
            "supplier": "",
            "heat_number": "",
            "purchase_rate": 0,
        }
    return supabase.rpc("create_product_with_inward", {
        "p_name": values["name"],
        "p_category": values["category"],
        "p_size_label": values["size_label"],
        "p_grade": values["grade"],
        "p_price_per_kg": values["price_per_kg"],
        "p_stock_pieces": values["stock_pieces"],
        "p_stock_kg": values["stock_kg"],
        "p_supplier": receipt["supplier"],
        "p_heat_number": receipt["heat_number"],
        "p_purchase_rate": receipt["purchase_rate"],
    }).execute().data


def update_product(product_id, name, category, size_label, grade, price_per_kg,
                   stock_pieces, stock_kg, low_stock_kg=None):
    values = _product_values(name, category, size_label, grade, price_per_kg,
                             stock_pieces, stock_kg)
    if low_stock_kg is not None:
        values["low_stock_kg"] = low_stock_kg
    return supabase.table("products").update(values).eq("id", product_id).execute().data


def _product_values(name, category, size_label, grade, price_per_kg, stock_pieces, stock_kg):
    name = (name or "").strip()
    if not name:
        raise ValueError("Product name is required.")
    if category not in CATEGORIES:
        raise ValueError("Invalid category.")
    if not all(math.isfinite(value) for value in (price_per_kg, stock_pieces, stock_kg)):
        raise ValueError("Price and stock values must be finite numbers.")
    if price_per_kg < 0 or stock_pieces < 0 or stock_kg < 0:
        raise ValueError("Price and stock values cannot be negative.")
    return {
        "name": name,
        "category": category,
        "size_label": (size_label or "").strip(),
        "grade": (grade or "").strip(),
        "price_per_kg": price_per_kg,
        "stock_pieces": stock_pieces,
        "stock_kg": stock_kg,
    }
