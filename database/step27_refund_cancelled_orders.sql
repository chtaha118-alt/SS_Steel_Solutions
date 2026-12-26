-- Run after step26_cancel_active_orders.sql.
-- Records confirmed payments as refunded when an active order is cancelled or rejected.

alter table public.payments drop constraint if exists payments_status_check;
alter table public.payments add constraint payments_status_check
  check (status in ('pending', 'confirmed', 'rejected', 'refunded'));

update public.payments p
set status = 'refunded'
from public.invoices i
join public.orders o on o.id = i.order_id
where p.invoice_id = i.id
  and p.status = 'confirmed'
  and o.status in ('cancelled', 'rejected');

create or replace function public.cancel_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_item public.order_items%rowtype;
  v_is_owner boolean;
begin
  select o.* into v_order
  from public.orders o
  where o.id = p_order_id
  for update;

  if not found then
    raise exception 'Order not found.';
  end if;

  select exists (
    select 1
    from public.customers c
    where c.id = v_order.customer_id and c.user_id = auth.uid()
  ) into v_is_owner;

  if not v_is_owner and not public.is_staff() then
    raise exception 'Only the customer or staff can cancel this order.';
  end if;

  if v_order.status not in ('pending', 'approved', 'prepared') then
    raise exception 'Only pending, approved, or prepared orders can be cancelled.';
  end if;

  if v_order.status in ('approved', 'prepared') then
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

    if not exists (
      select 1 from public.order_items oi where oi.order_id = p_order_id
    ) and v_order.product_id is not null then
      perform public.return_stock(
        v_order.product_id, v_order.quantity_kg, v_order.pieces_tracked
      );
    end if;
  end if;

  update public.payments p
  set status = case
    when p.status = 'confirmed' then 'refunded'
    else 'rejected'
  end
  from public.invoices i
  where i.order_id = p_order_id
    and p.invoice_id = i.id
    and p.status in ('pending', 'confirmed');

  update public.orders
  set status = 'cancelled'
  where id = p_order_id;
end;
$$;

create or replace function public.review_order(p_order_id bigint, p_status text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_item public.order_items%rowtype;
begin
  if not public.is_staff() then
    raise exception 'Only staff can update orders.';
  end if;

  if p_status <> 'rejected' then
    raise exception 'Unsupported order status.';
  end if;

  select o.* into v_order
  from public.orders o
  where o.id = p_order_id
  for update;

  if not found or v_order.status not in ('pending', 'approved', 'prepared') then
    raise exception 'Only pending, approved, or prepared orders can be rejected.';
  end if;

  if v_order.status in ('approved', 'prepared') then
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

    if not exists (
      select 1 from public.order_items oi where oi.order_id = p_order_id
    ) and v_order.product_id is not null then
      perform public.return_stock(
        v_order.product_id, v_order.quantity_kg, v_order.pieces_tracked
      );
    end if;
  end if;

  update public.payments p
  set status = case
    when p.status = 'confirmed' then 'refunded'
    else 'rejected'
  end
  from public.invoices i
  where i.order_id = p_order_id
    and p.invoice_id = i.id
    and p.status in ('pending', 'confirmed');

  update public.orders
  set status = 'rejected'
  where id = p_order_id;
end;
$$;

revoke all on function public.cancel_order(bigint) from public, anon;
grant execute on function public.cancel_order(bigint) to authenticated;
revoke all on function public.review_order(bigint, text) from public, anon;
grant execute on function public.review_order(bigint, text) to authenticated;
