-- Run after step21_product_scrap_entries.sql in Supabase SQL Editor.
-- Lists and sells combined scrap balances by product.

begin;

alter table public.scrap_sales
  add column if not exists product_id bigint references public.products(id);

update public.scrap_sales x
set product_id = s.product_id
from public.scrap s
where x.scrap_id = s.id and x.product_id is null and s.product_id is not null;

create or replace function public.set_scrap_sale_product()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.product_id is null and new.scrap_id is not null then
    select s.product_id into new.product_id
    from public.scrap s
    where s.id = new.scrap_id;
  end if;
  return new;
end;
$$;

drop trigger if exists set_scrap_sale_product on public.scrap_sales;
create trigger set_scrap_sale_product
before insert or update on public.scrap_sales
for each row execute function public.set_scrap_sale_product();

create index if not exists scrap_sales_product_id_idx
  on public.scrap_sales(product_id);

create or replace function public.scrap_product_stock()
returns table (
  product_id bigint,
  product_name text,
  collected_kg numeric,
  sold_kg numeric,
  available_kg numeric,
  value numeric,
  last_added_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not public.is_staff() then
    raise exception 'Only staff can view scrap stock.';
  end if;

  return query
  with collected as (
    select s.product_id,
           sum(s.weight_kg) as collected_kg,
           sum(s.value) as value,
           max(s.created_at) as last_added_at
    from public.scrap s
    where s.product_id is not null
    group by s.product_id
  ),
  sold as (
    select x.product_id, sum(x.weight_kg) as sold_kg
    from public.scrap_sales x
    where x.product_id is not null
    group by x.product_id
  )
  select c.product_id,
         p.name,
         c.collected_kg,
         coalesce(s.sold_kg, 0),
         greatest(c.collected_kg - coalesce(s.sold_kg, 0), 0),
         c.value,
         c.last_added_at
  from collected c
  join public.products p on p.id = c.product_id
  left join sold s on s.product_id = c.product_id
  order by c.last_added_at desc;
end;
$$;

create or replace function public.sell_scrap_product(
  p_product_id bigint,
  p_party text,
  p_weight_kg numeric,
  p_rate numeric,
  p_note text default null
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_collected numeric;
  v_product_sold numeric;
  v_total_collected numeric;
  v_total_sold numeric;
  v_id bigint;
begin
  if not public.is_staff() then
    raise exception 'Only staff can sell scrap.';
  end if;
  if p_product_id is null then
    raise exception 'Select a product scrap entry.';
  end if;
  if nullif(btrim(p_party), '') is null then
    raise exception 'Enter the party name.';
  end if;
  if p_weight_kg is null or p_weight_kg <= 0 then
    raise exception 'Weight must be greater than zero.';
  end if;
  if p_rate is null or p_rate < 0 then
    raise exception 'Enter a valid rate.';
  end if;

  perform pg_advisory_xact_lock(hashtext('scrap_stock'));

  select coalesce(sum(s.weight_kg), 0) into v_collected
  from public.scrap s where s.product_id = p_product_id;
  select coalesce(sum(x.weight_kg), 0) into v_product_sold
  from public.scrap_sales x where x.product_id = p_product_id;
  if p_weight_kg > v_collected - v_product_sold then
    raise exception 'Only % kg of this product scrap is available.',
      greatest(v_collected - v_product_sold, 0);
  end if;

  select coalesce(sum(s.weight_kg), 0) into v_total_collected
  from public.scrap s;
  select coalesce(sum(x.weight_kg), 0) into v_total_sold
  from public.scrap_sales x;
  if p_weight_kg > v_total_collected - v_total_sold then
    raise exception 'Only % kg of scrap is available.',
      greatest(v_total_collected - v_total_sold, 0);
  end if;

  insert into public.scrap_sales
    (product_id, party_name, weight_kg, rate_per_kg, total, note)
  values
    (p_product_id, btrim(p_party), p_weight_kg, p_rate,
     round(p_weight_kg * p_rate, 2),
     nullif(btrim(coalesce(p_note, '')), ''))
  returning id into v_id;
  return v_id;
end;
$$;

revoke all on function public.scrap_product_stock() from public, anon;
revoke all on function public.sell_scrap_product(bigint, text, numeric, numeric, text)
  from public, anon;
grant execute on function public.scrap_product_stock() to authenticated;
grant execute on function public.sell_scrap_product(bigint, text, numeric, numeric, text)
  to authenticated;

commit;

notify pgrst, 'reload schema';
