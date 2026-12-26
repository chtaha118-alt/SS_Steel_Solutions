-- Run after step22_scrap_by_product.sql in Supabase SQL Editor.
-- Existing staff profiles are promoted to admin; only admin and customer remain.

begin;

do $$
declare
  role_check record;
begin
  for role_check in
    select c.conname
    from pg_constraint c
    where c.conrelid = 'public.profiles'::regclass
      and c.contype = 'c'
      and pg_get_constraintdef(c.oid) ilike '%role%'
  loop
    execute format(
      'alter table public.profiles drop constraint %I',
      role_check.conname
    );
  end loop;
end;
$$;

update public.profiles set role = 'admin' where role = 'staff';

alter table public.profiles
  add constraint profiles_role_check check (role in ('admin', 'customer'));

create or replace function public.is_staff()
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.profiles
    where id = auth.uid() and role = 'admin'
  );
$$;

commit;

notify pgrst, 'reload schema';
