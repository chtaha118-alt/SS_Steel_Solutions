-- Run after step17_stock_invoice_cutting_fixes.sql in Supabase SQL Editor.
-- Existing inward records retain a zero purchase rate until updated manually.

alter table public.inward_stock
  add column if not exists purchase_rate numeric(12,3) not null default 0;
