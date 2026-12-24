create table if not exists public.feedback (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid(),
  message text not null,
  reply text,
  created_at timestamptz default now()
);
alter table public.feedback enable row level security;
create policy feedback_read on public.feedback for select using (
  user_id = auth.uid() or is_staff());
create policy feedback_add on public.feedback for insert with check (user_id = auth.uid() and reply is null);
create policy feedback_reply on public.feedback for update using (
  is_staff());
