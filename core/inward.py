from core.supabase_client import supabase

def receive_stock(product_id, supplier, heat, pieces, kg):
    if pieces <= 0 or kg <= 0:
        raise ValueError("Pieces and weight must be greater than 0.")
    supabase.table("inward_stock").insert({"product_id": product_id, "supplier": supplier.strip(),
        "heat_number": heat.strip(), "pieces": pieces, "weight_kg": kg}).execute()
    p = supabase.table("products").select("stock_pieces,stock_kg").eq("id", product_id).execute().data[0]
    supabase.table("products").update({"stock_pieces": p["stock_pieces"] + pieces,
        "stock_kg": float(p["stock_kg"]) + kg}).eq("id", product_id).execute()

def list_inward():
    return supabase.table("inward_stock").select("*,products(name)").order("id", desc=True).limit(200).execute().data
