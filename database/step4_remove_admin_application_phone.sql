-- Run after step3_order_and_admin_accounts.sql.
-- Admin application identity no longer stores or verifies a phone number.

alter table public.admin_applications drop column if exists phone;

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

drop function if exists public.verify_admin_recovery(text, text, text, date, date);
