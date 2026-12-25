"""Database functions for products / stock."""
import math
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


def add_product(name, category, size_label, grade, price_per_kg, stock_pieces, stock_kg):
    values = _product_values(name, category, size_label, grade, price_per_kg,
                             stock_pieces, stock_kg)
    return supabase.table("products").insert(values).execute().data


def update_product(product_id, name, category, size_label, grade, price_per_kg,
                   stock_pieces, stock_kg):
    values = _product_values(name, category, size_label, grade, price_per_kg,
                             stock_pieces, stock_kg)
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
