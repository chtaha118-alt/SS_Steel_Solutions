-- Run after step16_material_queries_and_quotations.sql in Supabase SQL Editor.
-- Safe to run more than once.
--
-- Fixes:
--   * Deleting an approved/prepared order returns its stock.
--   * Approving an order reduces pieces as well as kg.
--   * Manual (walk-in) invoices can be created and paid from the app.
--   * Customers cannot submit payments against manual invoices.
--   * Cutting jobs deduct stock and send waste to Scrap.

begin;

-- ---------- PIECE WEIGHT ----------
-- "Pieces" means whole pieces left in stock. piece_weight_kg is the weight of
-- one piece; it is recalculated whenever stock is added or edited by staff.
alter table public.products add column if not exists piece_weight_kg numeric;
update public.products
set piece_weight_kg = stock_kg / stock_pieces
where piece_weight_kg is null and stock_pieces > 0 and stock_kg > 0;

alter table public.orders
  add column if not exists pieces_tracked boolean not null default false;

create or replace function public.set_piece_weight()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  -- Sales and cutting set this flag so that selling stock keeps the piece weight.
  if coalesce(current_setting('app.stock_move', true), '') = '1' then
    return new;
  end if;
  if tg_op = 'UPDATE' then
    if new.stock_kg is not distinct from old.stock_kg
       and new.stock_pieces is not distinct from old.stock_pieces then
      return new;
    end if;
  end if;
  if new.stock_pieces > 0 and new.stock_kg > 0 then
    new.piece_weight_kg := new.stock_kg / new.stock_pieces;
  end if;
  return new;
end;
$$;

drop trigger if exists set_piece_weight on public.products;
create trigger set_piece_weight
before insert or update on public.products
for each row execute function public.set_piece_weight();

create or replace function public.whole_pieces(p_kg numeric, p_piece_kg numeric)
returns integer
language sql
immutable
set search_path = ''
as $$
  select floor(p_kg / p_piece_kg + 0.000001)::integer;
$$;

-- Internal helper: take stock. p_pieces null = work the pieces out from the weight.
create or replace function public.take_stock(p_product_id bigint, p_kg numeric, p_pieces integer)
returns boolean
language plpgsql
set search_path = ''
as $$
declare
  v_product public.products%rowtype;
  v_pieces integer := 0;
begin
  select * into v_product from public.products where id = p_product_id for update;
  if not found or v_product.stock_kg < p_kg then
    return false;
  end if;
  if p_pieces is not null then
    if v_product.stock_pieces < p_pieces then
      return false;
    end if;
    v_pieces := p_pieces;
  elsif v_product.piece_weight_kg > 0 then
    v_pieces := least(
      v_product.stock_pieces,
      public.whole_pieces(v_product.stock_kg, v_product.piece_weight_kg)
        - public.whole_pieces(v_product.stock_kg - p_kg, v_product.piece_weight_kg)
    );
  end if;
  perform set_config('app.stock_move', '1', true);
  update public.products
  set stock_kg = stock_kg - p_kg, stock_pieces = stock_pieces - v_pieces
  where id = p_product_id;
  perform set_config('app.stock_move', '', true);
  return true;
end;
$$;

-- Internal helper: give stock back.
create or replace function public.return_stock(p_product_id bigint, p_kg numeric, p_with_pieces boolean)
returns void
language plpgsql
set search_path = ''
as $$
declare
  v_product public.products%rowtype;
  v_pieces integer := 0;
begin
  select * into v_product from public.products where id = p_product_id for update;
  if not found then
    return;
  end if;
  if p_with_pieces and v_product.piece_weight_kg > 0 then
    v_pieces := public.whole_pieces(v_product.stock_kg + p_kg, v_product.piece_weight_kg)
      - public.whole_pieces(v_product.stock_kg, v_product.piece_weight_kg);
  end if;
  perform set_config('app.stock_move', '1', true);
  update public.products
  set stock_kg = stock_kg + p_kg, stock_pieces = stock_pieces + v_pieces
  where id = p_product_id;
  perform set_config('app.stock_move', '', true);
end;
$$;

revoke all on function public.take_stock(bigint, numeric, integer) from public, anon, authenticated;
revoke all on function public.return_stock(bigint, numeric, boolean) from public, anon, authenticated;

-- ---------- ORDER APPROVAL: kg AND pieces ----------
create or replace function public.approve_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_invoice_id bigint;
  v_total numeric(12,2);
begin
  if not public.is_staff() then
    raise exception 'Only staff can approve orders.';
  end if;

  select o.* into v_order from public.orders o
  where o.id = p_order_id for update;
  if not found or v_order.status <> 'pending' then
    raise exception 'Only pending orders can be approved.';
  end if;
  v_total := round(v_order.quantity_kg * v_order.unit_price, 2);
  if v_total <= 0 then
    raise exception 'Set a positive product price before approving this order.';
  end if;
  if not public.take_stock(v_order.product_id, v_order.quantity_kg, null) then
    raise exception 'Insufficient stock to approve this order.';
  end if;

  update public.orders set status = 'approved', pieces_tracked = true
  where id = p_order_id;
  insert into public.invoices (customer_id, order_id, total, discount, advance_due)
  values (v_order.customer_id, p_order_id, v_total, 0, round(v_total / 2, 2))
  returning id into v_invoice_id;
  insert into public.invoice_items (invoice_id, product_id, weight_kg, rate, amount)
  values (v_invoice_id, v_order.product_id, v_order.quantity_kg, v_order.unit_price, v_total);
end;
$$;

-- ---------- ORDER DELETE: return stock ----------
create or replace function public.delete_order(p_order_id bigint)
returns text[]
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_receipt_paths text[];
begin
  if auth.uid() is null or not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'admin'
  ) then
    raise exception 'Only admins can delete orders.';
  end if;

  select o.* into v_order from public.orders o
  where o.id = p_order_id for update;
  if not found then
    raise exception 'Order not found.';
  end if;
  if v_order.status in ('delivered','completed') then
    raise exception 'Delivered and completed orders cannot be deleted.';
  end if;

  if exists (
    select 1
    from public.invoices i
    join public.payments p on p.invoice_id = i.id
    where i.order_id = p_order_id and p.status = 'confirmed'
  ) then
    raise exception 'Orders with confirmed payments cannot be deleted.';
  end if;

  select coalesce(
    array_agg(p.proof_path) filter (where p.proof_path is not null),
    array[]::text[]
  ) into v_receipt_paths
  from public.invoices i
  join public.payments p on p.invoice_id = i.id
  where i.order_id = p_order_id;

  -- Only approved/prepared orders are holding stock.
  if v_order.status in ('approved','prepared') then
    perform public.return_stock(v_order.product_id, v_order.quantity_kg, v_order.pieces_tracked);
  end if;

  delete from public.invoice_items ii
  using public.invoices i
  where ii.invoice_id = i.id and i.order_id = p_order_id;
  delete from public.payments p
  using public.invoices i
  where p.invoice_id = i.id and i.order_id = p_order_id;
  delete from public.invoices where order_id = p_order_id;
  delete from public.orders where id = p_order_id;

  return v_receipt_paths;
end;
$$;

-- ---------- PAYMENTS: block manual invoices ----------
create or replace function public.submit_order_payment(
  p_invoice_id bigint,
  p_payment_stage text,
  p_payment_method text,
  p_proof_path text default null,
  p_transaction_reference text default null
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_invoice public.invoices%rowtype;
  v_order public.orders%rowtype;
  v_amount numeric(12,2);
  v_payment_id bigint;
begin
  if auth.uid() is null then
    raise exception 'Sign in before submitting a payment.';
  end if;
  if p_payment_stage is null or p_payment_method is null
     or p_payment_stage not in ('advance','balance')
     or p_payment_method not in ('bank_transfer','cash') then
    raise exception 'Unsupported payment stage or method.';
  end if;

  select i.* into v_invoice from public.invoices i
  where i.id = p_invoice_id
    and i.customer_id in (
      select c.id from public.customers c where c.user_id = auth.uid()
    )
  for update;
  if not found then
    raise exception 'Invoice not found for this customer.';
  end if;
  select o.* into v_order from public.orders o
  where o.id = v_invoice.order_id for update;
  if not found then
    raise exception 'This invoice has no online order. Please pay at the shop.';
  end if;

  if p_payment_stage = 'advance' then
    if v_order.status is distinct from 'approved' then
      raise exception 'Advance payment is only available after order approval.';
    end if;
    v_amount := v_invoice.advance_due;
  else
    if v_order.status not in ('prepared','delivered') then
      raise exception 'Balance payment is available after the order is prepared.';
    end if;
    v_amount := v_invoice.total - v_invoice.advance_due;
  end if;
  if v_amount <= 0 then
    raise exception 'No amount is due for this payment stage.';
  end if;
  if exists (
    select 1 from public.payments p
    where p.invoice_id = p_invoice_id and p.payment_stage = p_payment_stage
      and p.status in ('pending','confirmed')
  ) then
    raise exception 'A payment for this stage is already pending or confirmed.';
  end if;

  if p_payment_method = 'bank_transfer' then
    if nullif(trim(p_proof_path), '') is null
       or split_part(p_proof_path, '/', 1) <> auth.uid()::text
       or not exists (
         select 1 from storage.objects o
         where o.bucket_id = 'payment-receipts' and o.name = p_proof_path
       ) then
      raise exception 'Upload a bank receipt before submitting the transfer.';
    end if;
  elsif p_proof_path is not null then
    raise exception 'Cash payments do not use receipt uploads.';
  end if;

  insert into public.payments
    (customer_id, invoice_id, amount, payment_stage, payment_method, status,
     transaction_reference, proof_path)
  values
    (v_invoice.customer_id, p_invoice_id, v_amount, p_payment_stage,
     p_payment_method, 'pending', nullif(trim(p_transaction_reference), ''),
     nullif(trim(p_proof_path), ''))
  returning id into v_payment_id;
  return v_payment_id;
end;
$$;

-- ---------- MANUAL (WALK-IN) INVOICES ----------
-- pieces 0 or missing = worked out from the weight.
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
  v_pieces integer;
  v_before integer;
  v_after integer;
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

    select p.stock_pieces into v_before from public.products p
    where p.id = v_item.product_id for update;
    v_pieces := nullif(v_item.pieces, 0);
    if not public.take_stock(v_item.product_id, v_item.weight_kg, v_pieces) then
      raise exception 'Not enough stock for product %.', v_item.product_id;
    end if;
    select p.stock_pieces into v_after from public.products p
    where p.id = v_item.product_id;

    insert into public.invoice_items (invoice_id, product_id, pieces, weight_kg, rate, amount)
    values (v_invoice_id, v_item.product_id, coalesce(v_pieces, nullif(v_before - v_after, 0)),
            v_item.weight_kg, v_item.rate, v_amount);
    v_sum := v_sum + v_amount;
  end loop;

  if v_discount > v_sum then
    raise exception 'Discount cannot be more than the invoice total.';
  end if;
  update public.invoices set total = v_sum - v_discount where id = v_invoice_id;
  return v_invoice_id;
end;
$$;

-- Money received by staff against a manual invoice (confirmed immediately).
create or replace function public.record_invoice_payment(
  p_invoice_id bigint, p_amount numeric, p_method text default 'cash'
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_invoice public.invoices%rowtype;
  v_paid numeric(12,2);
  v_amount numeric(12,2) := round(p_amount, 2);
  v_id bigint;
begin
  if not public.is_staff() then
    raise exception 'Only staff can record payments.';
  end if;
  select i.* into v_invoice from public.invoices i where i.id = p_invoice_id for update;
  if not found then
    raise exception 'Invoice not found.';
  end if;
  if v_invoice.order_id is not null then
    raise exception 'Order invoices are paid through the order payment steps.';
  end if;
  if v_amount is null or v_amount <= 0 then
    raise exception 'Payment amount must be greater than zero.';
  end if;
  if p_method is null or p_method not in ('cash','bank_transfer') then
    raise exception 'Choose cash or bank transfer.';
  end if;
  select coalesce(sum(p.amount), 0) into v_paid from public.payments p
  where p.invoice_id = p_invoice_id and p.status = 'confirmed';
  if v_amount > v_invoice.total - v_paid then
    raise exception 'Only PKR % is still due on this invoice.', v_invoice.total - v_paid;
  end if;

  insert into public.payments
    (customer_id, invoice_id, amount, payment_stage, payment_method, status,
     reviewed_by, reviewed_at)
  values
    (v_invoice.customer_id, p_invoice_id, v_amount, 'balance', p_method, 'confirmed',
     auth.uid(), now())
  returning id into v_id;
  return v_id;
end;
$$;

-- One transaction: new walk-in customer (optional), invoice, money received.
create or replace function public.create_counter_invoice(
  p_customer_id bigint,
  p_name text,
  p_phone text,
  p_address text,
  p_items jsonb,
  p_paid numeric default 0,
  p_method text default 'cash'
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_customer_id bigint := p_customer_id;
  v_invoice_id bigint;
begin
  if not public.is_staff() then
    raise exception 'Only staff can create invoices.';
  end if;
  if coalesce(p_paid, 0) < 0 then
    raise exception 'Amount received cannot be negative.';
  end if;
  if v_customer_id is null then
    if nullif(btrim(p_name), '') is null then
      raise exception 'Enter the customer name.';
    end if;
    insert into public.customers (name, phone, address)
    values (btrim(p_name), nullif(btrim(coalesce(p_phone, '')), ''),
            nullif(btrim(coalesce(p_address, '')), ''))
    returning id into v_customer_id;
  end if;
  v_invoice_id := public.create_manual_invoice(v_customer_id, 0::numeric, p_items);
  if coalesce(p_paid, 0) > 0 then
    perform public.record_invoice_payment(v_invoice_id, p_paid, p_method);
  end if;
  return v_invoice_id;
end;
$$;

revoke all on function public.create_manual_invoice(bigint, numeric, jsonb)
  from public, anon, authenticated;
revoke all on function public.record_invoice_payment(bigint, numeric, text) from public, anon;
revoke all on function public.create_counter_invoice(bigint, text, text, text, jsonb, numeric, text)
  from public, anon;
grant execute on function public.record_invoice_payment(bigint, numeric, text) to authenticated;
grant execute on function public.create_counter_invoice(bigint, text, text, text, jsonb, numeric, text)
  to authenticated;

-- ---------- CUTTING JOBS ----------
alter table public.leftovers
  add column if not exists cutting_job_id bigint references public.cutting_jobs(id),
  add column if not exists created_at timestamptz not null default now();
alter table public.scrap add column if not exists note text;
alter table public.scrap add column if not exists created_at timestamptz default now();

-- p_rods = [[3,4,2.5],[5,5]]  (piece lengths in metres, one list per stock rod)
create or replace function public.save_cutting_job(
  p_product_id bigint, p_rod_length_m numeric, p_rods jsonb
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  c_min_leftover constant numeric := 1;  -- shorter offcuts are scrap
  v_product public.products%rowtype;
  v_piece_kg numeric;
  v_rod jsonb;
  v_rods integer;
  v_used numeric;
  v_cut numeric := 0;
  v_leftovers numeric[] := array[]::numeric[];
  v_input numeric(12,3);
  v_output numeric(12,3);
  v_reusable numeric(12,3) := 0;
  v_scrap numeric(12,3);
  v_per_m numeric;
  v_length numeric;
  v_job_id bigint;
begin
  if not public.is_staff() then
    raise exception 'Only staff can save cutting jobs.';
  end if;
  select * into v_product from public.products where id = p_product_id for update;
  if not found then
    raise exception 'Product not found.';
  end if;
  if v_product.category = 'Sheet' then
    raise exception 'Sheets cannot be cut as rods.';
  end if;
  if p_rod_length_m is null or p_rod_length_m <= 0 then
    raise exception 'Enter the stock rod length.';
  end if;
  if p_rods is null or jsonb_typeof(p_rods) <> 'array' or jsonb_array_length(p_rods) = 0 then
    raise exception 'Make a cutting plan first.';
  end if;

  for v_rod in select value from jsonb_array_elements(p_rods) loop
    if jsonb_typeof(v_rod) <> 'array' or jsonb_array_length(v_rod) = 0
       or exists (select 1 from jsonb_array_elements_text(v_rod) x
                  where x.value is null or x.value::numeric <= 0) then
      raise exception 'Every piece length must be greater than zero.';
    end if;
    select sum(x.value::numeric) into v_used from jsonb_array_elements_text(v_rod) x;
    if v_used > p_rod_length_m + 0.000001 then
      raise exception 'The pieces on one rod are longer than the rod.';
    end if;
    v_cut := v_cut + v_used;
    if p_rod_length_m - v_used >= c_min_leftover then
      v_leftovers := v_leftovers || (p_rod_length_m - v_used);
    end if;
  end loop;

  v_rods := jsonb_array_length(p_rods);
  v_piece_kg := v_product.piece_weight_kg;
  if v_piece_kg is null or v_piece_kg <= 0 then
    raise exception 'Set the pieces and stock kg for this product first.';
  end if;
  if v_product.stock_pieces < v_rods then
    raise exception 'Only % rods are in stock; this plan needs %.', v_product.stock_pieces, v_rods;
  end if;
  v_input := round(v_rods * v_piece_kg, 3);
  if v_input - v_product.stock_kg between 0 and 0.01 then
    v_input := v_product.stock_kg;  -- rounding only
  end if;
  if not public.take_stock(p_product_id, v_input, v_rods) then
    raise exception 'Not enough stock for this cutting plan.';
  end if;

  v_per_m := v_input / (v_rods * p_rod_length_m);
  v_output := round(v_cut * v_per_m, 3);
  foreach v_length in array v_leftovers loop
    v_reusable := v_reusable + round(v_length * v_per_m, 3);
  end loop;
  v_scrap := greatest(v_input - v_output - v_reusable, 0);

  insert into public.cutting_jobs
    (product_id, input_pieces, input_kg, output_kg, reusable_kg, scrap_kg)
  values (p_product_id, v_rods, v_input, v_output, v_reusable, v_scrap)
  returning id into v_job_id;

  foreach v_length in array v_leftovers loop
    insert into public.leftovers (product_id, length_m, weight_kg, cutting_job_id)
    values (p_product_id, round(v_length, 3), round(v_length * v_per_m, 3), v_job_id);
  end loop;
  if v_scrap > 0 then
    insert into public.scrap (cutting_job_id, weight_kg, value, note)
    values (v_job_id, v_scrap, 0, 'Cutting job #' || v_job_id || ' - ' || v_product.name);
  end if;
  return v_job_id;
end;
$$;

revoke all on function public.save_cutting_job(bigint, numeric, jsonb) from public, anon;
grant execute on function public.save_cutting_job(bigint, numeric, jsonb) to authenticated;

commit;

notify pgrst, 'reload schema';
