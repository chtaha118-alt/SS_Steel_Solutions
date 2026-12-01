-- Run after step6_prepared_delivery_workflow.sql.
-- Admins may delete orders only when no linked payment has been confirmed.

drop policy if exists "admins delete payment receipts" on storage.objects;
create policy "admins delete payment receipts" on storage.objects
  for delete to authenticated using (
    bucket_id = 'payment-receipts'
    and exists (
      select 1 from public.profiles p
      where p.id = auth.uid() and p.role = 'admin'
    )
  );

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

revoke all on function public.delete_order(bigint) from public, anon;
grant execute on function public.delete_order(bigint) to authenticated;
