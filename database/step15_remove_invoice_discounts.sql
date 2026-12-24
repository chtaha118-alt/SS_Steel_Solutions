-- Run after step14_scrap_and_invoices.sql in Supabase SQL Editor.
-- Expose a no-discount RPC to authenticated staff while keeping the legacy
-- three-argument implementation private.

create or replace function public.create_manual_invoice(
  p_customer_id bigint,
  p_items jsonb
)
returns bigint
language sql
security definer
set search_path = ''
as $$
  select public.create_manual_invoice(p_customer_id, 0::numeric, p_items);
$$;

revoke all on function public.create_manual_invoice(bigint, numeric, jsonb)
  from public, anon, authenticated;
revoke all on function public.create_manual_invoice(bigint, jsonb)
  from public, anon;
grant execute on function public.create_manual_invoice(bigint, jsonb)
  to authenticated;

notify pgrst, 'reload schema';
