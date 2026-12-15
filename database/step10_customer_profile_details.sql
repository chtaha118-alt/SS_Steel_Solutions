alter table public.profiles add column if not exists email text;

update public.profiles as profile
set email = auth_user.email
from auth.users as auth_user
where profile.id = auth_user.id
  and profile.email is distinct from auth_user.email;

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
  select auth_user.email, auth_user.phone
  into v_email, v_phone
  from auth.users as auth_user
  where auth_user.id = auth.uid();

  update public.profiles
  set email = v_email,
      phone = coalesce(v_phone, phone)
  where id = auth.uid();

  update public.customers
  set phone = coalesce(v_phone, phone)
  where user_id = auth.uid();

  update public.admin_applications
  set email = v_email
  where user_id = auth.uid();
end;
$$;

revoke all on function public.sync_verified_contact() from public, anon;
grant execute on function public.sync_verified_contact() to authenticated;

create or replace function public.save_customer_profile(
  p_full_name text,
  p_address text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_phone text;
  v_full_name text := nullif(btrim(p_full_name), '');
  v_address text := nullif(btrim(coalesce(p_address, '')), '');
begin
  if v_user_id is null then
    raise exception 'Sign in to update your profile.';
  end if;
  if v_full_name is null then
    raise exception 'Enter your full name.';
  end if;
  if not exists (
    select 1
    from public.profiles as profile
    where profile.id = v_user_id
      and profile.role = 'customer'
  ) then
    raise exception 'Only customer accounts can update a customer profile.';
  end if;

  select profile.phone
  into v_phone
  from public.profiles as profile
  where profile.id = v_user_id;

  update public.profiles
  set full_name = v_full_name
  where id = v_user_id;

  update public.customers
  set name = v_full_name,
      phone = coalesce(v_phone, phone),
      address = v_address
  where user_id = v_user_id;

  if not found then
    insert into public.customers (user_id, name, phone, address)
    values (v_user_id, v_full_name, v_phone, v_address);
  end if;
end;
$$;

revoke all on function public.save_customer_profile(text, text)
  from public, anon;
grant execute on function public.save_customer_profile(text, text)
  to authenticated;
