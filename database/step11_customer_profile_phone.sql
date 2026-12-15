drop function if exists public.save_customer_profile(text, text);

create or replace function public.save_customer_profile(
  p_full_name text,
  p_address text,
  p_phone text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_full_name text := nullif(btrim(p_full_name), '');
  v_phone text := nullif(btrim(coalesce(p_phone, '')), '');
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

  update public.profiles
  set full_name = v_full_name,
      phone = v_phone
  where id = v_user_id;

  update public.customers
  set name = v_full_name,
      phone = v_phone,
      address = v_address
  where user_id = v_user_id;

  if not found then
    insert into public.customers (user_id, name, phone, address)
    values (v_user_id, v_full_name, v_phone, v_address);
  end if;
end;
$$;

revoke all on function public.save_customer_profile(text, text, text)
  from public, anon;
grant execute on function public.save_customer_profile(text, text, text)
  to authenticated;
