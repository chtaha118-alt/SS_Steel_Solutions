-- Run after step20_combined_cart_orders.sql in Supabase SQL Editor.
-- Links scrap entries and sales to products and enforces entry-specific sales.

begin;

alter table public.scrap
  add column if not exists product_id bigint references public.products(id);
alter table public.scrap_sales
  add column if not exists scrap_id bigint references public.scrap(id);

update public.scrap s
set product_id = j.product_id
from public.cutting_jobs j
where s.cutting_job_id = j.id and s.product_id is null;

create or replace function public.set_scrap_product_from_cutting_job()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.product_id is null and new.cutting_job_id is not null then
    select j.product_id into new.product_id
    from public.cutting_jobs j
    where j.id = new.cutting_job_id;
  end if;
  return new;
end;
$$;

drop trigger if exists set_scrap_product_from_cutting_job on public.scrap;
create trigger set_scrap_product_from_cutting_job
before insert or update on public.scrap
for each row execute function public.set_scrap_product_from_cutting_job();

create index if not exists scrap_sales_scrap_id_idx on public.scrap_sales(scrap_id);

create or replace function public.sell_scrap_entry(
  p_scrap_id bigint,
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
  v_entry_weight numeric;
  v_entry_sold numeric;
  v_in numeric;
  v_out numeric;
  v_id bigint;
begin
  if not public.is_staff() then
    raise exception 'Only staff can sell scrap.';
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
  select s.weight_kg into v_entry_weight
  from public.scrap s where s.id = p_scrap_id for update;
  if not found then
    raise exception 'Scrap entry not found.';
  end if;

  select coalesce(sum(x.weight_kg), 0) into v_entry_sold
  from public.scrap_sales x where x.scrap_id = p_scrap_id;
  if p_weight_kg > v_entry_weight - v_entry_sold then
    raise exception 'Only % kg remains in this scrap entry.',
      greatest(v_entry_weight - v_entry_sold, 0);
  end if;

  select coalesce(sum(s.weight_kg), 0) into v_in from public.scrap s;
  select coalesce(sum(x.weight_kg), 0) into v_out from public.scrap_sales x;
  if p_weight_kg > v_in - v_out then
    raise exception 'Only % kg of scrap is available.', v_in - v_out;
  end if;

  insert into public.scrap_sales
    (scrap_id, party_name, weight_kg, rate_per_kg, total, note)
  values
    (p_scrap_id, btrim(p_party), p_weight_kg, p_rate,
     round(p_weight_kg * p_rate, 2),
     nullif(btrim(coalesce(p_note, '')), ''))
  returning id into v_id;
  return v_id;
end;
$$;

revoke all on function public.sell_scrap_entry(bigint, text, numeric, numeric, text)
  from public, anon;
grant execute on function public.sell_scrap_entry(bigint, text, numeric, numeric, text)
  to authenticated;

commit;

notify pgrst, 'reload schema';
