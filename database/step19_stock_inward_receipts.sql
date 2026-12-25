-- Run after step18_inward_purchase_rate.sql in Supabase SQL Editor.
-- New products with opening stock create their inward receipt atomically.

create or replace function public.create_product_with_inward(
  p_name text,
  p_category text,
  p_size_label text,
  p_grade text,
  p_price_per_kg numeric,
  p_stock_pieces integer,
  p_stock_kg numeric,
  p_supplier text,
  p_heat_number text,
  p_purchase_rate numeric
)
returns bigint
language plpgsql
set search_path = ''
as $$
declare
  v_product_id bigint;
begin
  if p_stock_pieces < 0 or p_stock_kg < 0 then
    raise exception 'Opening stock cannot be negative.';
  end if;
  if (p_stock_pieces > 0 or p_stock_kg > 0)
     and (p_stock_pieces <= 0 or p_stock_kg <= 0) then
    raise exception 'Opening pieces and weight must both be greater than 0.';
  end if;
  if p_stock_pieces > 0 or p_stock_kg > 0 then
    if nullif(btrim(p_supplier), '') is null
       or nullif(btrim(p_heat_number), '') is null
       or p_purchase_rate is null or p_purchase_rate <= 0 then
      raise exception 'Supplier, heat number, and a positive purchase rate are required for inward stock.';
    end if;
  end if;

  insert into public.products (
    name, category, size_label, grade, price_per_kg, stock_pieces, stock_kg
  ) values (
    p_name, p_category, p_size_label, p_grade, p_price_per_kg,
    p_stock_pieces, p_stock_kg
  ) returning id into v_product_id;

  if p_stock_pieces > 0 then
    insert into public.inward_stock (
      product_id, supplier, heat_number, pieces, weight_kg, purchase_rate
    ) values (
      v_product_id, btrim(p_supplier), btrim(p_heat_number),
      p_stock_pieces, p_stock_kg, p_purchase_rate
    );
  end if;
  return v_product_id;
end;
$$;

revoke all on function public.create_product_with_inward(
  text, text, text, text, numeric, integer, numeric, text, text, numeric
) from public;
grant execute on function public.create_product_with_inward(
  text, text, text, text, numeric, integer, numeric, text, text, numeric
) to authenticated;
