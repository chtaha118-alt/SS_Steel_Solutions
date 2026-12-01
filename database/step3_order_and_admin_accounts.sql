-- Run after schema.sql and step2_patch.sql in Supabase > SQL Editor.
-- Bootstrap the first trusted owner once by setting their existing profile role to 'admin'.
-- Subsequent admin accounts are requested in-app and require approval by an existing admin.
-- Example after that owner has logged in once:
-- update public.profiles
-- set role = 'admin'
-- where id = (select id from auth.users where lower(email) = lower('owner@example.com'));

alter table public.orders add column if not exists unit_price numeric(10,2);
update public.orders o
set unit_price = p.price_per_kg
from public.products p
where o.product_id = p.id and o.unit_price is null;
update public.orders set unit_price = 0 where unit_price is null;
alter table public.orders alter column unit_price set not null;
alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','approved','rejected','completed','cancelled'));
alter table public.orders drop constraint if exists orders_quantity_kg_check;
alter table public.orders add constraint orders_quantity_kg_check check (quantity_kg > 0);

create table if not exists public.admin_applications (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  cnic_number text not null,
  cnic_dob date not null,
  cnic_expiry date not null,
  status text not null default 'pending'
    check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);
alter table public.admin_applications enable row level security;

drop policy if exists "admin applications read" on public.admin_applications;
create policy "admin applications read" on public.admin_applications
  for select to authenticated using (user_id = auth.uid() or exists (
    select 1 from public.profiles p where p.id = auth.uid() and p.role = 'admin'
  ));

drop policy if exists "customer place order" on public.orders;
drop policy if exists "staff update orders" on public.orders;
revoke insert, update, delete on public.orders from anon, authenticated;

create or replace function public.place_order(p_product_id bigint, p_quantity_kg numeric)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_customer_id bigint;
  v_product public.products%rowtype;
  v_name text;
  v_phone text;
  v_order_id bigint;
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
  if p_quantity_kg is null or p_quantity_kg <= 0 then
    raise exception 'Order quantity must be greater than zero.';
  end if;

  select c.id into v_customer_id
  from public.customers c
  where c.user_id = auth.uid()
  order by c.id
  limit 1;

  if v_customer_id is null then
    select p.full_name, p.phone into v_name, v_phone
    from public.profiles p
    where p.id = auth.uid();
    insert into public.customers (user_id, name, phone)
    values (auth.uid(), coalesce(v_name, ''), v_phone)
    returning id into v_customer_id;
  end if;

  select p.* into v_product
  from public.products p
  where p.id = p_product_id;
  if not found then
    raise exception 'Product not found.';
  end if;

  insert into public.orders (customer_id, product_id, quantity_kg, unit_price)
  values (v_customer_id, v_product.id, p_quantity_kg, v_product.price_per_kg)
  returning id into v_order_id;
  return v_order_id;
end;
$$;

create or replace function public.cancel_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_changed integer;
begin
  update public.orders o
  set status = 'cancelled'
  where o.id = p_order_id
    and o.status = 'pending'
    and o.customer_id in (
      select c.id from public.customers c where c.user_id = auth.uid()
    );
  get diagnostics v_changed = row_count;
  if v_changed = 0 then
    raise exception 'Only your pending orders can be cancelled.';
  end if;
end;
$$;

create or replace function public.approve_order(p_order_id bigint)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
  v_changed integer;
begin
  if not public.is_staff() then
    raise exception 'Only staff can approve orders.';
  end if;

  select o.* into v_order
  from public.orders o
  where o.id = p_order_id
  for update;
  if not found or v_order.status <> 'pending' then
    raise exception 'Only pending orders can be approved.';
  end if;

  update public.products p
  set stock_kg = p.stock_kg - v_order.quantity_kg
  where p.id = v_order.product_id
    and p.stock_kg >= v_order.quantity_kg;
  get diagnostics v_changed = row_count;
  if v_changed = 0 then
    raise exception 'Insufficient stock to approve this order.';
  end if;

  update public.orders set status = 'approved' where id = p_order_id;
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
begin
  if not public.is_staff() then
    raise exception 'Only staff can update orders.';
  end if;
  if p_status not in ('rejected','completed') then
    raise exception 'Unsupported order status.';
  end if;

  select o.* into v_order
  from public.orders o
  where o.id = p_order_id
  for update;
  if not found
     or (p_status = 'rejected' and v_order.status <> 'pending')
     or (p_status = 'completed' and v_order.status <> 'approved') then
    raise exception 'This order cannot be moved to that status.';
  end if;

  update public.orders set status = p_status where id = p_order_id;
end;
$$;

create or replace function public.submit_admin_application(
  p_cnic_number text,
  p_cnic_dob date,
  p_cnic_expiry date
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user auth.users%rowtype;
  v_role text;
begin
  if auth.uid() is null then
    raise exception 'Sign in before requesting admin access.';
  end if;
  select u.* into v_user from auth.users u where u.id = auth.uid();
  if v_user.email_confirmed_at is null then
    raise exception 'Confirm your email before applying.';
  end if;
  if nullif(trim(p_cnic_number), '') is null or p_cnic_dob is null
     or p_cnic_expiry is null or p_cnic_expiry < current_date then
    raise exception 'Enter valid CNIC details and a future expiry date.';
  end if;
  select p.role into v_role from public.profiles p where p.id = auth.uid();
  if v_role is distinct from 'customer' then
    raise exception 'Only customer accounts can request admin access.';
  end if;

  insert into public.admin_applications as existing
    (user_id, email, cnic_number, cnic_dob, cnic_expiry, status)
  values
    (auth.uid(), v_user.email, trim(p_cnic_number), p_cnic_dob, p_cnic_expiry, 'pending')
  on conflict (user_id) do update
  set email = excluded.email,
      cnic_number = excluded.cnic_number,
      cnic_dob = excluded.cnic_dob,
      cnic_expiry = excluded.cnic_expiry,
      status = 'pending',
      created_at = now()
  where existing.status = 'rejected';

  if not found then
    raise exception 'An application already exists for this account.';
  end if;
end;
$$;

create or replace function public.review_admin_application(p_user_id uuid, p_approve boolean)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_status text;
begin
  if not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'admin'
  ) then
    raise exception 'Only an admin can review admin applications.';
  end if;

  select a.status into v_status
  from public.admin_applications a
  where a.user_id = p_user_id
  for update;
  if not found or v_status <> 'pending' then
    raise exception 'This application is no longer pending.';
  end if;

  if p_approve then
    update public.profiles set role = 'admin' where id = p_user_id;
    if not found then
      raise exception 'Applicant profile was not found.';
    end if;
  end if;
  update public.admin_applications
  set status = case when p_approve then 'approved' else 'rejected' end
  where user_id = p_user_id;
end;
$$;

create or replace function public.update_admin_identity(
  p_cnic_number text,
  p_cnic_dob date,
  p_cnic_expiry date
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_email text;
begin
  if not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'admin'
  ) then
    raise exception 'Only admins can update admin identity details.';
  end if;
  if nullif(trim(p_cnic_number), '') is null or p_cnic_dob is null
     or p_cnic_expiry is null or p_cnic_expiry < current_date then
    raise exception 'Enter valid CNIC details and a future expiry date.';
  end if;
  select u.email into v_email from auth.users u where u.id = auth.uid();

  insert into public.admin_applications
    (user_id, email, cnic_number, cnic_dob, cnic_expiry, status)
  values
    (auth.uid(), v_email, trim(p_cnic_number), p_cnic_dob, p_cnic_expiry, 'approved')
  on conflict (user_id) do update
  set email = excluded.email,
      cnic_number = excluded.cnic_number,
      cnic_dob = excluded.cnic_dob,
      cnic_expiry = excluded.cnic_expiry;
end;
$$;

create or replace function public.sync_verified_contact()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_email text;
  v_phone text;
begin
  select u.email, u.phone into v_email, v_phone
  from auth.users u where u.id = auth.uid();
  update public.profiles set phone = v_phone where id = auth.uid();
  update public.customers set phone = v_phone where user_id = auth.uid();
  update public.admin_applications
  set email = v_email
  where user_id = auth.uid();
end;
$$;

revoke all on function public.place_order(bigint, numeric) from public, anon;
revoke all on function public.cancel_order(bigint) from public, anon;
revoke all on function public.approve_order(bigint) from public, anon;
revoke all on function public.review_order(bigint, text) from public, anon;
revoke all on function public.submit_admin_application(text, date, date) from public, anon;
revoke all on function public.review_admin_application(uuid, boolean) from public, anon;
revoke all on function public.update_admin_identity(text, date, date) from public, anon;
revoke all on function public.sync_verified_contact() from public, anon;
grant execute on function public.place_order(bigint, numeric) to authenticated;
grant execute on function public.cancel_order(bigint) to authenticated;
grant execute on function public.approve_order(bigint) to authenticated;
grant execute on function public.review_order(bigint, text) to authenticated;
grant execute on function public.submit_admin_application(text, date, date) to authenticated;
grant execute on function public.review_admin_application(uuid, boolean) to authenticated;
grant execute on function public.update_admin_identity(text, date, date) to authenticated;
grant execute on function public.sync_verified_contact() to authenticated;
