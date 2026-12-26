-- Run after step23_admin_customer_roles.sql in Supabase SQL Editor.
-- Removes cutting optimizer storage and RPCs while preserving all scrap entries.

begin;

drop function if exists public.save_cutting_job(bigint, numeric, jsonb);
drop trigger if exists set_scrap_product_from_cutting_job on public.scrap;
drop function if exists public.set_scrap_product_from_cutting_job();

alter table public.scrap drop column if exists cutting_job_id;

drop table if exists public.leftovers;
drop table if exists public.cutting_jobs;

commit;

notify pgrst, 'reload schema';
