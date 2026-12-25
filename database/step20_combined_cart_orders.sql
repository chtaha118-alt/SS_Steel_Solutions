-- Run after step19_stock_inward_receipts.sql in Supabase SQL Editor.

create table if not exists public.order_items (
  id bigint generated always as identity primary key,
  order_id bigint not null references public.orders(id) on delete cascade,
  product_id bigint not null references public.products(id),
  quantity_kg numeric(12,3) not null check (quantity_kg > 0),
  unit_price numeric(10,2) not null check (unit_price >= 0),
  created_at timestamptz not null default now()
);
create index if not exists order_items_order_id_idx on public.order_items(order_id);

insert into public.order_items (order_id, product_id, quantity_kg, unit_price)
select o.id, o.product_id, o.quantity_kg, o.unit_price
from public.orders o
where o.product_id is not null
  and not exists (
    select 1 from public.order_items oi where oi.order_id = o.id
  );

alter table public.order_items enable row level security;
drop policy if exists "order items read" on public.order_items;
create policy "order items read" on public.order_items
  for select to authenticated using (
    public.is_staff()
    or exists (
      select 1
      from public.orders o
      join public.customers c on c.id = o.customer_id
      where o.id = order_items.order_id and c.user_id = auth.uid()
    )
  );
revoke insert, update, delete on public.order_items from anon, authenticated;
grant select on public.order_items to authenticated;

create or replace function public.place_cart_order(p_items jsonb)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_customer_id bigint;
  v_name text;
  v_phone text;
  v_item jsonb;
  v_line jsonb;
  v_product record;
  v_product_id bigint;
  v_quantity numeric;
  v_line_total numeric(12,2);
  v_total_quantity numeric(12,3) := 0;
  v_total_amount numeric(12,2) := 0;
  v_unit_price numeric(10,2);
  v_order_id bigint;
  v_product_ids bigint[] := '{}'::bigint[];
  v_lines jsonb := '[]'::jsonb;
begin
  if auth.uid() is null then
    raise exception 'Sign in before placing an order.';
  end if;
  if not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'customer'
  ) then
    raise exception 'Only customer accounts can place orders.';
  end if;
  if p_items is null or pg_catalog.jsonb_typeof(p_items) <> 'array'
     or pg_catalog.jsonb_array_length(p_items) = 0 then
    raise exception 'Add at least one item to the cart.';
  end if;

  for v_item in
    select value from pg_catalog.jsonb_array_elements(p_items) as entries(value)
  loop
    if pg_catalog.jsonb_typeof(v_item) <> 'object'
       or nullif(v_item ->> 'product_id', '') is null
       or nullif(v_item ->> 'quantity_kg', '') is null then
      raise exception 'Every cart item needs a product and quantity.';
    end if;
    v_product_id := (v_item ->> 'product_id')::bigint;
    v_quantity := (v_item ->> 'quantity_kg')::numeric;
    if v_product_id <= 0 or v_quantity <= 0 or v_quantity > 999999999.999 then
      raise exception 'Every item needs a valid product and positive quantity.';
    end if;

    select p.id, p.price_per_kg into v_product
    from public.products p
    where p.id = v_product_id
    for share;
    if not found then
      raise exception 'Product % was not found.', v_product_id;
    end if;
    if v_product.price_per_kg <= 0 then
      raise exception 'Set a positive product price before ordering.';
    end if;

    v_line_total := round(v_quantity * v_product.price_per_kg, 2);
    v_total_quantity := v_total_quantity + v_quantity;
    v_total_amount := v_total_amount + v_line_total;
    if v_total_quantity > 999999999.999 then
      raise exception 'Combined order quantity is too large.';
    end if;
    v_lines := v_lines || pg_catalog.jsonb_build_array(
      pg_catalog.jsonb_build_object(
        'product_id', v_product_id,
        'quantity_kg', v_quantity,
        'unit_price', v_product.price_per_kg
      )
    );
    if pg_catalog.array_position(v_product_ids, v_product_id) is null then
      v_product_ids := pg_catalog.array_append(v_product_ids, v_product_id);
    end if;
  end loop;

  select c.id into v_customer_id
  from public.customers c
  where c.user_id = auth.uid()
  order by c.id
  limit 1;
  if v_customer_id is null then
    select p.full_name, p.phone into v_name, v_phone
    from public.profiles p where p.id = auth.uid();
    insert into public.customers (user_id, name, phone)
    values (auth.uid(), coalesce(v_name, ''), v_phone)
    returning id into v_customer_id;
  end if;

  v_unit_price := round(v_total_amount / v_total_quantity, 2);
  insert into public.orders (customer_id, product_id, quantity_kg, unit_price)
  values (
    v_customer_id,
    case when pg_catalog.cardinality(v_product_ids) = 1 then v_product_ids[1] else null end,
    v_total_quantity,
    v_unit_price
  )
  returning id into v_order_id;

  for v_line in
    select value from pg_catalog.jsonb_array_elements(v_lines) as entries(value)
  loop
    insert into public.order_items (order_id, product_id, quantity_kg, unit_price)
    values (
      v_order_id,
      (v_line ->> 'product_id')::bigint,
      (v_line ->> 'quantity_kg')::numeric,
      (v_line ->> 'unit_price')::numeric
    );
  end loop;
  return v_order_id;
end;
$$;

create or replace function public.place_order(p_product_id bigint, p_quantity_kg numeric)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
begin
  return public.place_cart_order(
    pg_catalog.jsonb_build_array(
      pg_catalog.jsonb_build_object(
        'product_id', p_product_id,
        'quantity_kg', p_quantity_kg
      )
    )
  );
end;
$$;

revoke all on function public.place_cart_order(jsonb) from public, anon;
grant execute on function public.place_cart_order(jsonb) to authenticated;
revoke all on function public.place_order(bigint, numeric) from public, anon;
grant execute on function public.place_order(bigint, numeric) to authenticated;

create or replace function public.approve_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_item public.order_items%rowtype;
  v_invoice_id bigint;
  v_line_total numeric(12,2);
  v_total numeric(12,2) := 0;
begin
  if not public.is_staff() then
    raise exception 'Only staff can approve orders.';
  end if;

  select o.* into v_order from public.orders o
  where o.id = p_order_id for update;
  if not found or v_order.status <> 'pending' then
    raise exception 'Only pending orders can be approved.';
  end if;

  for v_item in
    select oi.* from public.order_items oi
    where oi.order_id = p_order_id
    order by oi.id
    for update
  loop
    v_line_total := round(v_item.quantity_kg * v_item.unit_price, 2);
    if v_line_total <= 0 then
      raise exception 'Set a positive product price before approving this order.';
    end if;
    if not public.take_stock(v_item.product_id, v_item.quantity_kg, null) then
      raise exception 'Insufficient stock for product %.', v_item.product_id;
    end if;
    v_total := v_total + v_line_total;
  end loop;
  if v_total <= 0 then
    raise exception 'This order has no valid items to approve.';
  end if;

  update public.orders set status = 'approved', pieces_tracked = true
  where id = p_order_id;
  insert into public.invoices (customer_id, order_id, total, discount, advance_due)
  values (v_order.customer_id, p_order_id, v_total, 0, round(v_total / 2, 2))
  returning id into v_invoice_id;
  insert into public.invoice_items (invoice_id, product_id, weight_kg, rate, amount)
  select v_invoice_id, oi.product_id, oi.quantity_kg, oi.unit_price,
         round(oi.quantity_kg * oi.unit_price, 2)
  from public.order_items oi
  where oi.order_id = p_order_id
  order by oi.id;
end;
$$;

create or replace function public.delete_order(p_order_id bigint)
returns text[]
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_item public.order_items%rowtype;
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
    select 1 from public.invoices i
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

  if v_order.status in ('approved','prepared') then
    for v_item in
      select oi.* from public.order_items oi
      where oi.order_id = p_order_id
      order by oi.id
      for update
    loop
      perform public.return_stock(
        v_item.product_id, v_item.quantity_kg, v_order.pieces_tracked
      );
    end loop;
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
