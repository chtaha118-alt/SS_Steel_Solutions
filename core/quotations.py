"""Customer material queries and admin quotations."""
import math

from core.supabase_client import supabase


def submit_query(request_text):
    text = (request_text or "").strip()
    if not text:
        raise ValueError("Describe what you are planning to make.")
    if len(text) > 5000:
        raise ValueError("The project description must be 5000 characters or fewer.")
    return supabase.rpc("submit_material_query", {
        "p_request_text": text,
    }).execute().data


def list_customer_queries():
    rows = (
        supabase.table("material_queries")
        .select("id,request_text,status,created_at")
        .order("created_at", desc=True).execute().data or []
    )
    return _attach_quotations(rows)


def list_admin_queries():
    rows = (
        supabase.table("material_queries")
        .select("id,user_id,request_text,status,created_at")
        .order("created_at", desc=True).execute().data or []
    )
    if not rows:
        return []

    user_ids = list({row["user_id"] for row in rows})
    profiles = (
        supabase.table("profiles").select("id,full_name,email")
        .in_("id", user_ids).execute().data or []
    )
    profile_by_id = {profile["id"]: profile for profile in profiles}
    for row in rows:
        profile = profile_by_id.get(row["user_id"], {})
        row["customer_name"] = profile.get("full_name") or profile.get("email") or "Customer"
        row["customer_email"] = profile.get("email") or ""
    return _attach_quotations(rows)


def _attach_quotations(rows):
    if not rows:
        return rows

    query_ids = [row["id"] for row in rows]
    quotation_rows = (
        supabase.table("material_quotations")
        .select("id,query_id,total,notes,created_at")
        .in_("query_id", query_ids).execute().data or []
    )
    quotation_ids = [row["id"] for row in quotation_rows]
    item_rows = (
        supabase.table("material_quotation_items")
        .select("id,quotation_id,material_name,quantity,unit,rate,amount")
        .in_("quotation_id", quotation_ids).order("id")
        .execute().data or []
        if quotation_ids else []
    )
    items_by_quotation = {}
    for item in item_rows:
        items_by_quotation.setdefault(item["quotation_id"], []).append(item)

    quotations_by_query = {}
    for quotation in quotation_rows:
        quotation["items"] = items_by_quotation.get(quotation["id"], [])
        quotations_by_query[quotation["query_id"]] = quotation
    for row in rows:
        row["quotation"] = quotations_by_query.get(row["id"])
    return rows


def save_quotation(query_id, notes, items):
    if not items:
        raise ValueError("Add at least one material to the quotation.")
    if len(items) > 100:
        raise ValueError("A quotation can contain at most 100 materials.")

    normalized_items = []
    for item in items:
        material_name = (item.get("material_name") or "").strip()
        unit = (item.get("unit") or "").strip()
        quantity = float(item.get("quantity") or 0)
        rate = float(item.get("rate") or 0)
        if not material_name or len(material_name) > 200:
            raise ValueError("Each quotation line needs a material name (up to 200 characters).")
        if not unit or len(unit) > 30:
            raise ValueError("Each quotation line needs a unit (up to 30 characters).")
        if not math.isfinite(quantity) or not 0 < quantity <= 999_999_999.999:
            raise ValueError("Material quantity must be greater than zero.")
        if not math.isfinite(rate) or not 0 <= rate <= 1_000_000_000:
            raise ValueError("Rate must be between 0 and 1,000,000,000 PKR.")
        normalized_items.append({
            "material_name": material_name,
            "quantity": quantity,
            "unit": unit,
            "rate": rate,
        })

    notes = (notes or "").strip()
    if len(notes) > 5000:
        raise ValueError("Quotation notes must be 5000 characters or fewer.")
    return supabase.rpc("save_material_quotation", {
        "p_query_id": int(query_id),
        "p_notes": notes,
        "p_item_lines": normalized_items,
    }).execute().data
