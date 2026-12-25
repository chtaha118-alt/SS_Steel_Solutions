-- Run after step17_stock_invoice_cutting_fixes.sql in Supabase SQL Editor.
-- Existing inward records use zero to indicate an unknown purchase rate.

alter table public.inward_stock
  add column if not exists purchase_rate numeric(12,3) not null default 0;
