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
      and profile.role = 'customer'
  );
$$;

revoke all on function public.is_customer_password_reset_allowed(text)
  from public, anon, authenticated;
grant execute on function public.is_customer_password_reset_allowed(text)
  to service_role;
