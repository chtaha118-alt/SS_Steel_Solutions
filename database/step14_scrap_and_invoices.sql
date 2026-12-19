-- Run after step13_sync_verified_email.sql (Supabase > SQL Editor).
-- Adds: scrap stock + scrap sales, and manual (walk-in) invoices.

-- ---------- SCRAP ----------
alter table public.scrap add column if not exists note text;
alter table public.scrap add column if not exists created_at timestamptz default now();

create table if not exists public.scrap_sales (
  id bigint generated always as identity primary key,
  party_name text not null,
  weight_kg numeric(12,3) not null check (weight_kg > 0),
  rate_per_kg numeric(10,2) not null check (rate_per_kg >= 0),
  total numeric(12,2) not null,
  note text,
  created_at timestamptz not null default now()
);
alter table public.scrap_sales enable row level security;
drop policy if exists "staff scrap sales" on public.scrap_sales;
create policy "staff scrap sales" on public.scrap_sales
  for all to authenticated using (public.is_staff()) with check (public.is_staff());

create or replace function public.scrap_stock()
returns table (collected_kg numeric, sold_kg numeric, available_kg numeric)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_in numeric;
  v_out numeric;
begin
  if not public.is_staff() then
    raise exception 'Only staff can view scrap stock.';
  end if;
  select coalesce(sum(s.weight_kg), 0) into v_in from public.scrap s;
  select coalesce(sum(x.weight_kg), 0) into v_out from public.scrap_sales x;
  return query select v_in, v_out, v_in - v_out;
end;
$$;

create or replace function public.sell_scrap(
  p_party text, p_weight_kg numeric, p_rate numeric, p_note text default null
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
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
  select coalesce(sum(s.weight_kg), 0) into v_in from public.scrap s;
  select coalesce(sum(x.weight_kg), 0) into v_out from public.scrap_sales x;
  if p_weight_kg > v_in - v_out then
    raise exception 'Only % kg of scrap is available.', v_in - v_out;
  end if;

  insert into public.scrap_sales (party_name, weight_kg, rate_per_kg, total, note)
  values (btrim(p_party), p_weight_kg, p_rate, round(p_weight_kg * p_rate, 2),
          nullif(btrim(coalesce(p_note, '')), ''))
  returning id into v_id;
  return v_id;
end;
$$;

-- ---------- MANUAL INVOICES ----------
alter table public.invoices add column if not exists order_id bigint;
alter table public.invoices add column if not exists advance_due numeric(12,2) not null default 0;
alter table public.invoices add column if not exists notes text;
alter table public.invoices alter column order_id drop not null;

-- p_items = [{"product_id":1,"pieces":2,"weight_kg":120.5,"rate":280}, ...]
create or replace function public.create_manual_invoice(
  p_customer_id bigint, p_discount numeric, p_items jsonb
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_invoice_id bigint;
  v_item record;
  v_amount numeric(12,2);
  v_sum numeric(12,2) := 0;
  v_changed integer;
  v_discount numeric(12,2) := coalesce(p_discount, 0);
begin
  if not public.is_staff() then
    raise exception 'Only staff can create invoices.';
  end if;
  if not exists (select 1 from public.customers c where c.id = p_customer_id) then
    raise exception 'Customer not found.';
  end if;
  if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
    raise exception 'Add at least one item.';
  end if;
  if v_discount < 0 then
    raise exception 'Discount cannot be negative.';
  end if;

  insert into public.invoices (customer_id, total, discount, advance_due)
  values (p_customer_id, 0, v_discount, 0)
  returning id into v_invoice_id;

  for v_item in
    select * from jsonb_to_recordset(p_items)
      as x(product_id bigint, pieces int, weight_kg numeric, rate numeric)
  loop
    if v_item.product_id is null or v_item.weight_kg is null or v_item.weight_kg <= 0
       or v_item.rate is null or v_item.rate < 0 or coalesce(v_item.pieces, 0) < 0 then
      raise exception 'Every item needs a product, weight and rate.';
    end if;
    v_amount := round(v_item.weight_kg * v_item.rate, 2);

    update public.products p
    set stock_kg = p.stock_kg - v_item.weight_kg,
        stock_pieces = p.stock_pieces - coalesce(v_item.pieces, 0)
    where p.id = v_item.product_id
      and p.stock_kg >= v_item.weight_kg
      and p.stock_pieces >= coalesce(v_item.pieces, 0);
    get diagnostics v_changed = row_count;
    if v_changed = 0 then
      raise exception 'Not enough stock for product %.', v_item.product_id;
    end if;

    insert into public.invoice_items (invoice_id, product_id, pieces, weight_kg, rate, amount)
    values (v_invoice_id, v_item.product_id, v_item.pieces, v_item.weight_kg, v_item.rate, v_amount);
    v_sum := v_sum + v_amount;
  end loop;

  if v_discount > v_sum then
    raise exception 'Discount cannot be more than the invoice total.';
  end if;
  update public.invoices set total = v_sum - v_discount where id = v_invoice_id;
  return v_invoice_id;
end;
$$;

revoke all on function public.scrap_stock() from public, anon;
revoke all on function public.sell_scrap(text, numeric, numeric, text) from public, anon;
revoke all on function public.create_manual_invoice(bigint, numeric, jsonb) from public, anon;
grant execute on function public.scrap_stock() to authenticated;
grant execute on function public.sell_scrap(text, numeric, numeric, text) to authenticated;
grant execute on function public.create_manual_invoice(bigint, numeric, jsonb) to authenticated;
