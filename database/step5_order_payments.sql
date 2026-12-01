-- Run after step3_order_and_admin_accounts.sql and step4_remove_admin_application_phone.sql.
-- Bank transfers are confirmed manually by staff; this does not connect to a payment gateway.

alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','approved','prepared','delivered','rejected','completed','cancelled'));

alter table public.invoices
  add column if not exists order_id bigint references public.orders(id) on delete set null,
  add column if not exists advance_due numeric(12,2) not null default 0;
create unique index if not exists invoices_order_id_key
  on public.invoices(order_id) where order_id is not null;

alter table public.payments
  add column if not exists payment_stage text not null default 'advance',
  add column if not exists payment_method text not null default 'cash',
  add column if not exists status text not null default 'confirmed',
  add column if not exists transaction_reference text,
  add column if not exists proof_path text,
  add column if not exists reviewed_by uuid references auth.users(id),
  add column if not exists reviewed_at timestamptz;
alter table public.payments drop constraint if exists payments_payment_stage_check;
alter table public.payments add constraint payments_payment_stage_check
  check (payment_stage in ('advance','balance'));
alter table public.payments drop constraint if exists payments_payment_method_check;
alter table public.payments add constraint payments_payment_method_check
  check (payment_method in ('bank_transfer','cash'));
alter table public.payments drop constraint if exists payments_status_check;
alter table public.payments add constraint payments_status_check
  check (status in ('pending','confirmed','rejected'));
alter table public.payments drop constraint if exists payments_amount_check;
alter table public.payments add constraint payments_amount_check check (amount > 0);

create table if not exists public.payment_bank_details (
  id smallint primary key default 1 check (id = 1),
  bank_name text not null default '',
  account_name text not null default '',
  account_number text not null default '',
  iban text not null default '',
  updated_at timestamptz not null default now()
);
alter table public.payment_bank_details enable row level security;
drop policy if exists "staff invoices" on public.invoices;
drop policy if exists "staff invoice items" on public.invoice_items;
drop policy if exists "staff payments" on public.payments;
drop policy if exists "staff read invoices" on public.invoices;
create policy "staff read invoices" on public.invoices
  for select to authenticated using (public.is_staff());
drop policy if exists "staff read invoice items" on public.invoice_items;
create policy "staff read invoice items" on public.invoice_items
  for select to authenticated using (public.is_staff());
drop policy if exists "staff read payments" on public.payments;
create policy "staff read payments" on public.payments
  for select to authenticated using (public.is_staff());
drop policy if exists "authenticated read payment bank details" on public.payment_bank_details;
create policy "authenticated read payment bank details" on public.payment_bank_details
  for select to authenticated using (true);
revoke insert, update, delete on public.invoices, public.invoice_items, public.payments
  from anon, authenticated;
grant select on public.invoices, public.invoice_items, public.payments,
  public.payment_bank_details to authenticated;

drop policy if exists "customer read own invoices" on public.invoices;
create policy "customer read own invoices" on public.invoices
  for select to authenticated using (
    public.is_staff() or customer_id in (
      select c.id from public.customers c where c.user_id = auth.uid()
    )
  );
drop policy if exists "customer read own invoice items" on public.invoice_items;
create policy "customer read own invoice items" on public.invoice_items
  for select to authenticated using (
    public.is_staff() or invoice_id in (
      select i.id from public.invoices i where i.customer_id in (
        select c.id from public.customers c where c.user_id = auth.uid()
      )
    )
  );
drop policy if exists "customer read own payments" on public.payments;
create policy "customer read own payments" on public.payments
  for select to authenticated using (
    public.is_staff() or invoice_id in (
      select i.id from public.invoices i where i.customer_id in (
        select c.id from public.customers c where c.user_id = auth.uid()
      )
    )
  );

insert into public.invoices (customer_id, order_id, total, discount, advance_due)
select o.customer_id, o.id, round(o.quantity_kg * o.unit_price, 2), 0,
       round(round(o.quantity_kg * o.unit_price, 2) / 2, 2)
from public.orders o
where o.status = 'approved'
on conflict (order_id) where order_id is not null do nothing;

insert into public.invoice_items (invoice_id, product_id, weight_kg, rate, amount)
select i.id, o.product_id, o.quantity_kg, o.unit_price, i.total
from public.invoices i
join public.orders o on o.id = i.order_id
where not exists (
  select 1 from public.invoice_items ii where ii.invoice_id = i.id
);

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('payment-receipts', 'payment-receipts', false, 5242880,
        array['image/jpeg','image/png','application/pdf'])
on conflict (id) do update
set public = false,
    file_size_limit = 5242880,
    allowed_mime_types = array['image/jpeg','image/png','application/pdf'];

drop policy if exists "customers upload own payment receipts" on storage.objects;
create policy "customers upload own payment receipts" on storage.objects
  for insert to authenticated with check (
    bucket_id = 'payment-receipts'
    and (storage.foldername(name))[1] = auth.uid()::text
  );
drop policy if exists "owners and staff read payment receipts" on storage.objects;
create policy "owners and staff read payment receipts" on storage.objects
  for select to authenticated using (
    bucket_id = 'payment-receipts'
    and (
      public.is_staff()
      or (storage.foldername(name))[1] = auth.uid()::text
    )
  );
drop policy if exists "customers remove unsubmitted payment receipts" on storage.objects;
create policy "customers remove unsubmitted payment receipts" on storage.objects
  for delete to authenticated using (
    bucket_id = 'payment-receipts'
    and (storage.foldername(name))[1] = auth.uid()::text
    and not exists (
      select 1 from public.payments p where p.proof_path = name
    )
  );

create or replace function public.approve_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_changed integer;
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

  update public.products p
  set stock_kg = p.stock_kg - v_order.quantity_kg
  where p.id = v_order.product_id and p.stock_kg >= v_order.quantity_kg;
  get diagnostics v_changed = row_count;
  if v_changed = 0 then
    raise exception 'Insufficient stock to approve this order.';
  end if;

  update public.orders set status = 'approved' where id = p_order_id;
  insert into public.invoices (customer_id, order_id, total, discount, advance_due)
  values (v_order.customer_id, p_order_id, v_total, 0, round(v_total / 2, 2))
  returning id into v_invoice_id;
  insert into public.invoice_items (invoice_id, product_id, weight_kg, rate, amount)
  values (v_invoice_id, v_order.product_id, v_order.quantity_kg, v_order.unit_price, v_total);
end;
$$;

create or replace function public.review_order(p_order_id bigint, p_status text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_changed integer;
begin
  if not public.is_staff() then
    raise exception 'Only staff can update orders.';
  end if;
  if p_status <> 'rejected' then
    raise exception 'Unsupported order status.';
  end if;
  update public.orders set status = 'rejected'
  where id = p_order_id and status = 'pending';
  get diagnostics v_changed = row_count;
  if v_changed = 0 then
    raise exception 'Only pending orders can be rejected.';
  end if;
end;
$$;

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

create or replace function public.set_payment_bank_details(
  p_bank_name text,
  p_account_name text,
  p_account_number text,
  p_iban text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'admin'
  ) then
    raise exception 'Only admins can change bank details.';
  end if;
  if nullif(trim(p_bank_name), '') is null
     or nullif(trim(p_account_name), '') is null
     or (nullif(trim(p_account_number), '') is null and nullif(trim(p_iban), '') is null) then
    raise exception 'Enter the bank, account name, and account number or IBAN.';
  end if;
  insert into public.payment_bank_details
    (id, bank_name, account_name, account_number, iban, updated_at)
  values (1, trim(p_bank_name), trim(p_account_name), trim(p_account_number),
          trim(p_iban), now())
  on conflict (id) do update
  set bank_name = excluded.bank_name,
      account_name = excluded.account_name,
      account_number = excluded.account_number,
      iban = excluded.iban,
      updated_at = now();
end;
$$;

revoke all on function public.submit_order_payment(bigint, text, text, text, text) from public, anon;
revoke all on function public.review_order_payment(bigint, boolean) from public, anon;
revoke all on function public.mark_order_prepared(bigint) from public, anon;
revoke all on function public.mark_order_delivered(bigint) from public, anon;
revoke all on function public.set_payment_bank_details(text, text, text, text) from public, anon;
grant execute on function public.submit_order_payment(bigint, text, text, text, text) to authenticated;
grant execute on function public.review_order_payment(bigint, boolean) to authenticated;
grant execute on function public.mark_order_prepared(bigint) to authenticated;
grant execute on function public.mark_order_delivered(bigint) to authenticated;
grant execute on function public.set_payment_bank_details(text, text, text, text) to authenticated;
revoke all on function public.review_order(bigint, text) from public, anon;
grant execute on function public.review_order(bigint, text) to authenticated;
