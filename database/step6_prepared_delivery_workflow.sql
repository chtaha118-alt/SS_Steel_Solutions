-- Run after step5_order_payments.sql to move balance payment before delivery.

alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','approved','prepared','delivered','rejected','completed','cancelled'));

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

  if p_payment_stage = 'advance' then
    if v_order.status <> 'approved' then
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

create or replace function public.review_order_payment(p_payment_id bigint, p_confirm boolean)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_payment public.payments%rowtype;
begin
  if not public.is_staff() then
    raise exception 'Only staff can review payments.';
  end if;
  select p.* into v_payment from public.payments p
  where p.id = p_payment_id for update;
  if not found or v_payment.status <> 'pending' then
    raise exception 'This payment is no longer pending.';
  end if;
  update public.payments
  set status = case when p_confirm then 'confirmed' else 'rejected' end,
      reviewed_by = auth.uid(), reviewed_at = now()
  where id = p_payment_id;
end;
$$;

create or replace function public.mark_order_prepared(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_invoice public.invoices%rowtype;
  v_advance_paid numeric(12,2);
begin
  if not public.is_staff() then
    raise exception 'Only staff can mark an order prepared.';
  end if;
  select i.* into v_invoice from public.invoices i
  where i.order_id = p_order_id for update;
  if not found then
    raise exception 'An invoice must exist before preparation.';
  end if;
  select coalesce(sum(p.amount), 0) into v_advance_paid
  from public.payments p
  where p.invoice_id = v_invoice.id and p.payment_stage = 'advance'
    and p.status = 'confirmed';
  if v_advance_paid < v_invoice.advance_due then
    raise exception 'Confirm the 50%% advance before marking the order prepared.';
  end if;
  update public.orders set status = 'prepared'
  where id = p_order_id and status = 'approved';
  if not found then
    raise exception 'Only approved orders can be marked prepared.';
  end if;
end;
$$;

create or replace function public.mark_order_delivered(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_invoice public.invoices%rowtype;
  v_total_paid numeric(12,2);
begin
  if not public.is_staff() then
    raise exception 'Only staff can record delivery.';
  end if;
  select i.* into v_invoice from public.invoices i
  where i.order_id = p_order_id for update;
  if not found then
    raise exception 'An invoice must exist before delivery.';
  end if;
  select coalesce(sum(p.amount), 0) into v_total_paid
  from public.payments p
  where p.invoice_id = v_invoice.id and p.status = 'confirmed';
  if v_total_paid < v_invoice.total then
    raise exception 'Confirm the remaining balance before marking the order delivered.';
  end if;
  update public.orders set status = 'delivered'
  where id = p_order_id and status = 'prepared';
  if not found then
    raise exception 'Only prepared orders with the full payment confirmed can be delivered.';
  end if;
end;
$$;

revoke all on function public.submit_order_payment(bigint, text, text, text, text) from public, anon;
revoke all on function public.review_order_payment(bigint, boolean) from public, anon;
revoke all on function public.mark_order_prepared(bigint) from public, anon;
revoke all on function public.mark_order_delivered(bigint) from public, anon;
grant execute on function public.submit_order_payment(bigint, text, text, text, text) to authenticated;
grant execute on function public.review_order_payment(bigint, boolean) to authenticated;
grant execute on function public.mark_order_prepared(bigint) to authenticated;
grant execute on function public.mark_order_delivered(bigint) to authenticated;
