create table if not exists public.email_blacklist (
  email text primary key,
  created_at timestamptz not null default now()
);

alter table public.email_blacklist enable row level security;

drop policy if exists "admins read email blacklist" on public.email_blacklist;
create policy "admins read email blacklist"
  on public.email_blacklist for select to authenticated
  using (public.is_staff());

drop policy if exists "admins manage email blacklist" on public.email_blacklist;
create policy "admins manage email blacklist"
  on public.email_blacklist for all to authenticated
  using (public.is_staff())
  with check (public.is_staff());

create or replace function public.is_email_blacklisted(p_email text)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.email_blacklist
    where email = lower(trim(coalesce(p_email, '')))
  );
$$;

revoke all on function public.is_email_blacklisted(text) from public, anon, authenticated;
grant execute on function public.is_email_blacklisted(text) to anon, authenticated;

