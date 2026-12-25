-- SS STEEL SOLUTIONS: run this whole file once in Supabase > SQL Editor

create table if not exists profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  phone text,
  role text not null default 'customer' check (role in ('admin','staff','customer'))
);

create table if not exists products (
  id bigint generated always as identity primary key,
  name text not null,
  category text not null check (category in ('Sheet','round_bar shaft','rebar','square_bar','flat_bar','angle','I beam','H beam')),
  size_label text,                       -- e.g. '12 mm', '48.3x3.2'
  grade text,
  price_per_kg numeric(10,2) not null default 0,
  stock_pieces int not null default 0,
  stock_kg numeric(12,3) not null default 0
);

do $$
declare
  constraint_name text;
begin
  select c.conname into constraint_name
  from pg_constraint c
  join pg_class t on t.oid = c.conrelid
  join pg_namespace n on n.oid = t.relnamespace
  where n.nspname = 'public'
    and t.relname = 'products'
    and c.contype = 'c'
    and pg_get_constraintdef(c.oid) ilike '%category%'
  limit 1;

  if constraint_name is not null then
    execute format('alter table public.products drop constraint %I', constraint_name);
  end if;
end $$;

-- Migrate existing product categories after dropping the old constraint.
update products set category = 'Sheet' where category = 'plate';
update products set category = 'round_bar shaft' where category = 'round_bar';
update products set category = 'H beam' where category = 'beam';
update products set category = 'Sheet' where category = 'pipe';

alter table products
  add constraint products_category_check
  check (category in ('Sheet','round_bar shaft','rebar','square_bar','flat_bar','angle','I beam','H beam'));

create table if not exists inward_stock (
  id bigint generated always as identity primary key,
  product_id bigint references products(id),
  supplier text,
  heat_number text,
  pieces int not null,
  weight_kg numeric(12,3) not null,
  purchase_rate numeric(12,3) not null default 0,
  received_at timestamptz default now()
);

create or replace function public.create_product_with_inward(
  p_name text,
  p_category text,
  p_size_label text,
  p_grade text,
  p_price_per_kg numeric,
  p_stock_pieces integer,
  p_stock_kg numeric,
  p_supplier text,
  p_heat_number text,
  p_purchase_rate numeric
)
returns bigint
language plpgsql
set search_path = ''
as $$
declare
  v_product_id bigint;
begin
  if p_stock_pieces < 0 or p_stock_kg < 0 then
    raise exception 'Opening stock cannot be negative.';
  end if;
  if (p_stock_pieces > 0 or p_stock_kg > 0)
     and (p_stock_pieces <= 0 or p_stock_kg <= 0) then
    raise exception 'Opening pieces and weight must both be greater than 0.';
  end if;
  if p_stock_pieces > 0 or p_stock_kg > 0 then
    if nullif(btrim(p_supplier), '') is null
       or nullif(btrim(p_heat_number), '') is null
       or p_purchase_rate is null or p_purchase_rate <= 0 then
      raise exception 'Supplier, heat number, and a positive purchase rate are required for inward stock.';
    end if;
  end if;

  insert into public.products (
    name, category, size_label, grade, price_per_kg, stock_pieces, stock_kg
  ) values (
    p_name, p_category, p_size_label, p_grade, p_price_per_kg,
    p_stock_pieces, p_stock_kg
  ) returning id into v_product_id;

  if p_stock_pieces > 0 then
    insert into public.inward_stock (
      product_id, supplier, heat_number, pieces, weight_kg, purchase_rate
    ) values (
      v_product_id, btrim(p_supplier), btrim(p_heat_number),
      p_stock_pieces, p_stock_kg, p_purchase_rate
    );
  end if;
  return v_product_id;
end;
$$;

revoke all on function public.create_product_with_inward(
  text, text, text, text, numeric, integer, numeric, text, text, numeric
) from public;
grant execute on function public.create_product_with_inward(
  text, text, text, text, numeric, integer, numeric, text, text, numeric
) to authenticated;

create table if not exists cutting_jobs (
  id bigint generated always as identity primary key,
  product_id bigint references products(id),
  input_pieces int not null,
  input_kg numeric(12,3) not null,
  output_kg numeric(12,3) not null,
  reusable_kg numeric(12,3) not null default 0,
  scrap_kg numeric(12,3) not null default 0,
  created_at timestamptz default now()
);

create table if not exists leftovers (
  id bigint generated always as identity primary key,
  product_id bigint references products(id),
  length_m numeric(10,3) not null,
  weight_kg numeric(12,3) not null,
  available boolean not null default true
);

create table if not exists scrap (
  id bigint generated always as identity primary key,
  cutting_job_id bigint references cutting_jobs(id),
  weight_kg numeric(12,3) not null,
  value numeric(12,2) not null default 0
);

create table if not exists customers (
  id bigint generated always as identity primary key,
  user_id uuid references auth.users(id),
  name text not null,
  phone text,
  address text
);

create table if not exists orders (
  id bigint generated always as identity primary key,
  customer_id bigint references customers(id),
  product_id bigint references products(id),
  quantity_kg numeric(12,3) not null check (quantity_kg > 0),
  unit_price numeric(10,2) not null,
  status text not null default 'pending' check (status in ('pending','approved','rejected','completed','cancelled')),
  created_at timestamptz default now()
);

create table if not exists order_items (
  id bigint generated always as identity primary key,
  order_id bigint not null references orders(id) on delete cascade,
  product_id bigint not null references products(id),
  quantity_kg numeric(12,3) not null check (quantity_kg > 0),
  unit_price numeric(10,2) not null check (unit_price >= 0),
  created_at timestamptz not null default now()
);
create index if not exists order_items_order_id_idx on order_items(order_id);

create table if not exists admin_applications (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  cnic_number text not null,
  cnic_dob date not null,
  cnic_expiry date not null,
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

create table if not exists invoices (
  id bigint generated always as identity primary key,
  customer_id bigint references customers(id),
  total numeric(12,2) not null default 0,
  discount numeric(12,2) not null default 0,
  created_at timestamptz default now()
);

create table if not exists invoice_items (
  id bigint generated always as identity primary key,
  invoice_id bigint references invoices(id) on delete cascade,
  product_id bigint references products(id),
  pieces int,
  weight_kg numeric(12,3) not null,
  rate numeric(10,2) not null,
  amount numeric(12,2) not null
);

-- Ledger: balance = sum(invoices.total) - sum(payments.amount)
create table if not exists payments (
  id bigint generated always as identity primary key,
  customer_id bigint references customers(id),
  invoice_id bigint references invoices(id),
  amount numeric(12,2) not null,
  paid_at timestamptz default now()
);

-- Sample products
insert into products (name, category, size_label, grade, price_per_kg, stock_pieces, stock_kg) values
  ('Rebar 12mm', 'rebar', '12 mm x 12 m', 'Grade 60', 260, 100, 1065.6),
  ('MS Sheet 10mm', 'Sheet', '2440x1220x10', 'A36', 280, 10, 2336.8),
  ('H Beam 200mm', 'H beam', '200 mm', 'A36', 310, 50, 795);

-- Security: turn on Row Level Security
alter table profiles enable row level security;
alter table products enable row level security;
alter table inward_stock enable row level security;
alter table cutting_jobs enable row level security;
alter table leftovers enable row level security;
alter table scrap enable row level security;
alter table customers enable row level security;
alter table orders enable row level security;
alter table order_items enable row level security;
alter table invoices enable row level security;
alter table invoice_items enable row level security;
alter table payments enable row level security;
alter table admin_applications enable row level security;

create or replace function is_staff() returns boolean
language sql security definer set search_path = public as $$
  select exists (select 1 from profiles where id = auth.uid() and role in ('admin','staff'));
$$;

-- Everyone logged in can see the catalog; only staff can change it
create policy "catalog read" on products for select to authenticated using (true);
create policy "staff manage products" on products for all to authenticated using (is_staff()) with check (is_staff());

-- Staff-only tables
create policy "staff inward" on inward_stock for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff cutting" on cutting_jobs for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff leftovers" on leftovers for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff scrap" on scrap for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff invoices" on invoices for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff invoice items" on invoice_items for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff payments" on payments for all to authenticated using (is_staff()) with check (is_staff());
create policy "staff customers" on customers for all to authenticated using (is_staff()) with check (is_staff());
create policy "admin applications read" on admin_applications for select to authenticated
  using (user_id = auth.uid() or exists (
    select 1 from profiles p where p.id = auth.uid() and p.role = 'admin'
  ));

-- Customers: own profile, own customer row, own orders
create policy "own profile" on profiles for select to authenticated using (id = auth.uid() or is_staff());
create policy "own profile insert" on profiles for insert to authenticated with check (id = auth.uid() and role = 'customer');
create policy "customer sees self" on customers for select to authenticated using (user_id = auth.uid());
create policy "customer own orders read" on orders for select to authenticated
  using (customer_id in (select id from customers where user_id = auth.uid()) or is_staff());
create policy "customer place order" on orders for insert to authenticated
  with check (customer_id in (select id from customers where user_id = auth.uid()));
create policy "staff update orders" on orders for update to authenticated using (is_staff());
create policy "order items read" on order_items for select to authenticated using (
  is_staff() or exists (
    select 1
    from orders o join customers c on c.id = o.customer_id
    where o.id = order_items.order_id and c.user_id = auth.uid()
  )
);
revoke insert, update, delete on order_items from anon, authenticated;
grant select on order_items to authenticated;
