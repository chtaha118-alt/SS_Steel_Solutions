-- Run after step15_remove_invoice_discounts.sql in Supabase SQL Editor.

create table if not exists public.material_queries (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles(id) on delete cascade,
  request_text text not null
    check (char_length(btrim(request_text)) between 1 and 5000),
  status text not null default 'pending'
    check (status in ('pending', 'quoted')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists material_queries_user_created_idx
  on public.material_queries(user_id, created_at desc);
create index if not exists material_queries_status_created_idx
  on public.material_queries(status, created_at);

create table if not exists public.material_quotations (
  id bigint generated always as identity primary key,
  query_id bigint not null unique
    references public.material_queries(id) on delete cascade,
  total numeric(24,2) not null default 0 check (total >= 0),
  notes text not null default '' check (char_length(notes) <= 5000),
  created_by uuid references public.profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.material_quotation_items (
  id bigint generated always as identity primary key,
  quotation_id bigint not null
    references public.material_quotations(id) on delete cascade,
  material_name text not null
    check (char_length(btrim(material_name)) between 1 and 200),
  quantity numeric(12,3) not null
    check (quantity > 0 and quantity <= 999999999.999),
  unit text not null
    check (char_length(btrim(unit)) between 1 and 30),
  rate numeric(12,2) not null
    check (rate >= 0 and rate <= 1000000000),
  amount numeric(24,2) not null check (amount >= 0)
);

create index if not exists material_quotation_items_quote_idx
  on public.material_quotation_items(quotation_id, id);

alter table public.material_queries enable row level security;
alter table public.material_quotations enable row level security;
alter table public.material_quotation_items enable row level security;

drop policy if exists "read own material queries or staff" on public.material_queries;
create policy "read own material queries or staff" on public.material_queries
  for select to authenticated
  using (user_id = auth.uid() or public.is_staff());

drop policy if exists "read own material quotations or staff" on public.material_quotations;
create policy "read own material quotations or staff" on public.material_quotations
  for select to authenticated
  using (
    public.is_staff() or exists (
      select 1 from public.material_queries q
      where q.id = query_id and q.user_id = auth.uid()
    )
  );

drop policy if exists "read own quotation items or staff" on public.material_quotation_items;
create policy "read own quotation items or staff" on public.material_quotation_items
  for select to authenticated
  using (
    public.is_staff() or exists (
      select 1
      from public.material_quotations quote
      join public.material_queries q on q.id = quote.query_id
      where quote.id = quotation_id and q.user_id = auth.uid()
    )
  );

revoke all on public.material_queries, public.material_quotations,
  public.material_quotation_items from public, anon, authenticated;
grant select on public.material_queries, public.material_quotations,
  public.material_quotation_items to authenticated;

drop function if exists public.submit_material_query(text);

create function public.submit_material_query(p_request_text text)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_request_text text := btrim(coalesce(p_request_text, ''));
  v_query_id bigint;
begin
  if auth.uid() is null then
    raise exception 'Sign in before submitting a material query.';
  end if;
  if not exists (
    select 1 from public.profiles p
    where p.id = auth.uid() and p.role = 'customer'
  ) then
    raise exception 'Only customer accounts can submit material queries.';
  end if;
  if char_length(v_request_text) = 0 or char_length(v_request_text) > 5000 then
    raise exception 'Project description must contain between 1 and 5000 characters.';
  end if;

  insert into public.material_queries (user_id, request_text)
  values (auth.uid(), v_request_text)
  returning id into v_query_id;
  return v_query_id;
end;
$$;

create or replace function public.save_material_quotation(
  p_query_id bigint,
  p_notes text,
  p_item_lines jsonb
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_quotation_id bigint;
  v_total numeric(24,2);
  v_notes text := btrim(coalesce(p_notes, ''));
begin
  if not public.is_staff() then
    raise exception 'Only staff can create or update quotations.';
  end if;
  if char_length(v_notes) > 5000 then
    raise exception 'Quotation notes must be 5000 characters or fewer.';
  end if;
  if p_item_lines is null or jsonb_typeof(p_item_lines) is distinct from 'array' then
    raise exception 'Quotation materials must be supplied as a list.';
  end if;
  if jsonb_array_length(p_item_lines) = 0 or jsonb_array_length(p_item_lines) > 100 then
    raise exception 'A quotation must contain between 1 and 100 material lines.';
  end if;
  if exists (
    select 1
    from jsonb_to_recordset(p_item_lines) as line(
      material_name text, quantity numeric, unit text, rate numeric
    )
    where nullif(btrim(line.material_name), '') is null
       or char_length(btrim(line.material_name)) > 200
       or line.quantity is null
       or line.quantity <= 0
       or line.quantity > 999999999.999
       or nullif(btrim(line.unit), '') is null
       or char_length(btrim(line.unit)) > 30
       or line.rate is null
       or line.rate < 0
       or line.rate > 1000000000
  ) then
    raise exception 'Each line needs a material, positive quantity, unit, and valid rate.';
  end if;

  perform 1 from public.material_queries q where q.id = p_query_id for update;
  if not found then
    raise exception 'Material query not found.';
  end if;

  select quote.id into v_quotation_id
  from public.material_quotations quote
  where quote.query_id = p_query_id;

  if v_quotation_id is null then
    insert into public.material_quotations (query_id, notes, created_by)
    values (p_query_id, v_notes, auth.uid())
    returning id into v_quotation_id;
  else
    update public.material_quotations
    set notes = v_notes, created_by = auth.uid(), updated_at = now()
    where id = v_quotation_id;
    delete from public.material_quotation_items
    where quotation_id = v_quotation_id;
  end if;

  insert into public.material_quotation_items (
    quotation_id, material_name, quantity, unit, rate, amount
  )
  select v_quotation_id, btrim(line.material_name), line.quantity,
         btrim(line.unit), line.rate, round(line.quantity * line.rate, 2)
  from jsonb_to_recordset(p_item_lines) as line(
    material_name text, quantity numeric, unit text, rate numeric
  );

  select coalesce(sum(item.amount), 0) into v_total
  from public.material_quotation_items item
  where item.quotation_id = v_quotation_id;
  update public.material_quotations
  set total = v_total, updated_at = now()
  where id = v_quotation_id;
  update public.material_queries
  set status = 'quoted', updated_at = now()
  where id = p_query_id;

  return v_quotation_id;
end;
$$;

revoke all on function public.submit_material_query(text) from public, anon, authenticated;
revoke all on function public.save_material_quotation(bigint, text, jsonb)
  from public, anon, authenticated;
grant execute on function public.submit_material_query(text) to authenticated;
grant execute on function public.save_material_quotation(bigint, text, jsonb)
  to authenticated;

notify pgrst, 'reload schema';
