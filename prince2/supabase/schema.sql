-- Run in the Supabase SQL editor as the project owner. Provision exactly one
-- authorized user separately; never grant clients access to this table.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;
create table if not exists private.academy_owner (user_id uuid primary key references auth.users(id));
revoke all on private.academy_owner from public, anon, authenticated;
create or replace function public.is_academy_owner() returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from private.academy_owner where user_id = (select auth.uid()))
$$;
revoke all on function public.is_academy_owner() from public, anon;
grant execute on function public.is_academy_owner() to authenticated;
create table if not exists public.academy_materials (
  id uuid primary key, owner_id uuid not null references auth.users(id),
  name text not null, storage_path text not null unique, created_at timestamptz not null default now()
);
alter table public.academy_materials enable row level security;
revoke all on public.academy_materials from anon;
grant select,insert,delete on public.academy_materials to authenticated;
create policy "owner materials select" on public.academy_materials for select to authenticated using (owner_id = (select auth.uid()) and public.is_academy_owner());
create policy "owner materials insert" on public.academy_materials for insert to authenticated with check (owner_id = (select auth.uid()) and public.is_academy_owner() and storage_path like owner_id::text || '/%');
create policy "owner materials delete" on public.academy_materials for delete to authenticated using (owner_id = (select auth.uid()) and public.is_academy_owner());
create table if not exists public.academy_progress (
 owner_id uuid primary key references auth.users(id), state jsonb not null default '{}'::jsonb, updated_at timestamptz not null default now()
);
alter table public.academy_progress enable row level security;
revoke all on public.academy_progress from anon;
grant select,insert,update on public.academy_progress to authenticated;
create policy "owner progress read" on public.academy_progress for select to authenticated using (owner_id = (select auth.uid()) and public.is_academy_owner());
create policy "owner progress create" on public.academy_progress for insert to authenticated with check (owner_id = (select auth.uid()) and public.is_academy_owner());
create policy "owner progress update" on public.academy_progress for update to authenticated using (owner_id = (select auth.uid()) and public.is_academy_owner()) with check (owner_id = (select auth.uid()) and public.is_academy_owner());
insert into storage.buckets (id,name,public,file_size_limit) values ('academy-private','academy-private',false,104857600) on conflict (id) do update set public=false,file_size_limit=104857600;
create policy "academy owner reads objects" on storage.objects for select to authenticated using (bucket_id='academy-private' and (storage.foldername(name))[1]=(select auth.uid())::text and public.is_academy_owner());
create policy "academy owner writes objects" on storage.objects for insert to authenticated with check (bucket_id='academy-private' and (storage.foldername(name))[1]=(select auth.uid())::text and public.is_academy_owner());
create policy "academy owner deletes objects" on storage.objects for delete to authenticated using (bucket_id='academy-private' and (storage.foldername(name))[1]=(select auth.uid())::text and public.is_academy_owner());
-- In the SQL editor, after creating the account, replace the UUID and execute:
-- insert into private.academy_owner(user_id) values ('USER-UUID-HERE');
