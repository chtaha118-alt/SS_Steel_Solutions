-- Run after step24_remove_cutting_tools.sql in Supabase SQL Editor.
begin;

-- 1. Nobody can apply for or approve admin access any more.
drop function if exists public.submit_admin_application(text, date, date);
drop function if exists public.review_admin_application(uuid, boolean);
drop function if exists public.update_admin_identity(text, date, date);
revoke insert, update, delete on public.admin_applications from anon, authenticated;

-- 2. Low stock limit per product.
alter table public.products
  add column if not exists low_stock_kg numeric not null default 2000
  check (low_stock_kg >= 0);
alter table public.products
  add column if not exists is_low_stock boolean
  generated always as (stock_kg < low_stock_kg) stored;

-- 3. Admins can also use "Forgot password".
create or replace function public.is_customer_password_reset_allowed(p_email text)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from auth.users as auth_user
    join public.profiles as profile on profile.id = auth_user.id
    where lower(auth_user.email) = lower(btrim(p_email))
      and profile.role in ('customer', 'admin')
  );
$$;

commit;

notify pgrst, 'reload schema';
