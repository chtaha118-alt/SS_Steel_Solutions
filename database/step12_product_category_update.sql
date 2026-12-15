-- Update existing product categories without rerunning the full schema or policies.
do $$
declare
  category_constraint record;
begin
  for category_constraint in
    select c.conname
    from pg_constraint c
    join pg_class t on t.oid = c.conrelid
    join pg_namespace n on n.oid = t.relnamespace
    where n.nspname = 'public'
      and t.relname = 'products'
      and c.contype = 'c'
      and pg_get_constraintdef(c.oid) ilike '%category%'
  loop
    execute format(
      'alter table public.products drop constraint %I',
      category_constraint.conname
    );
  end loop;
end $$;

update public.products set category = 'Sheet' where category in ('plate', 'pipe');
update public.products set category = 'round_bar shaft' where category = 'round_bar';
update public.products set category = 'H beam' where category = 'beam';

alter table public.products
  add constraint products_category_check
  check (category in ('Sheet','round_bar shaft','rebar','square_bar','flat_bar','angle','I beam','H beam'));
