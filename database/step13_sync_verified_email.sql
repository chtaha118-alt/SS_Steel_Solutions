-- Run after step12_product_category_update.sql.
-- Keep profile emails in sync whenever Supabase Auth confirms an email change.

alter table public.profiles add column if not exists email text;

update public.profiles as profile
set email = auth_user.email
from auth.users as auth_user
where profile.id = auth_user.id
  and profile.email is distinct from auth_user.email;

create or replace function public.sync_auth_user_email_to_profiles()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  update public.profiles
  set email = new.email
  where id = new.id
    and email is distinct from new.email;

  update public.admin_applications
  set email = new.email
  where user_id = new.id
    and email is distinct from new.email;

  return new;
end;
$$;

revoke all on function public.sync_auth_user_email_to_profiles() from public, anon, authenticated;

drop trigger if exists sync_auth_user_email_to_profiles on auth.users;
create trigger sync_auth_user_email_to_profiles
after update of email on auth.users
for each row
when (old.email is distinct from new.email)
execute function public.sync_auth_user_email_to_profiles();

create or replace function public.sync_verified_contact()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_email text;
  v_phone text;
  v_profiles_updated integer;
begin
  if v_user_id is null then
    raise exception 'Sign in before syncing verified contact details.';
  end if;

  select auth_user.email, auth_user.phone
  into v_email, v_phone
  from auth.users as auth_user
  where auth_user.id = v_user_id;

  if v_email is null then
    raise exception 'The verified account email could not be found.';
  end if;

  update public.profiles
  set email = v_email,
      phone = coalesce(v_phone, phone)
  where id = v_user_id;

  get diagnostics v_profiles_updated = row_count;
  if v_profiles_updated = 0 then
    raise exception 'The account profile could not be found.';
  end if;

  update public.customers
  set phone = coalesce(v_phone, phone)
  where user_id = v_user_id;

  update public.admin_applications
  set email = v_email
  where user_id = v_user_id;
end;
$$;

revoke all on function public.sync_verified_contact() from public, anon;
grant execute on function public.sync_verified_contact() to authenticated;
