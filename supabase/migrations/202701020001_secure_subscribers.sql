-- SignalPulse secure subscriber data and Paddle subscription mirror.
-- Run once in the Supabase SQL Editor for project xzkjaxlcsmqveuajujri.

create table if not exists public.briefings (
  id text primary key,
  detected date not null,
  source text not null,
  company text not null,
  role text not null,
  track text not null check (track in ('Engineering & AI', 'Design & Creative', 'Operations', 'Product')),
  tags text not null default '',
  url text not null check (url like 'https://%'),
  briefing_note text not null,
  created_at timestamptz not null default now()
);

create index if not exists briefings_detected_idx on public.briefings (detected desc);
create index if not exists briefings_track_idx on public.briefings (track);

create table if not exists public.subscriptions (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  subscription_id text not null unique,
  customer_id text,
  status text not null,
  price_id text,
  product_id text,
  current_period_end timestamptz,
  scheduled_change jsonb,
  last_event_at timestamptz not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists subscriptions_user_status_idx on public.subscriptions (user_id, status, updated_at desc);
create index if not exists subscriptions_customer_idx on public.subscriptions (customer_id);

create table if not exists public.paddle_webhook_events (
  event_id text primary key,
  event_type text not null,
  occurred_at timestamptz not null,
  received_at timestamptz not null default now()
);

alter table public.briefings enable row level security;
alter table public.subscriptions enable row level security;
alter table public.paddle_webhook_events enable row level security;

revoke all on public.briefings from anon, authenticated;
revoke all on public.subscriptions from anon, authenticated;
revoke all on public.paddle_webhook_events from anon, authenticated;
grant all on public.briefings to service_role;
grant all on public.subscriptions to service_role;
grant all on public.paddle_webhook_events to service_role;

create or replace function public.replace_briefings(p_items jsonb)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
    raise exception 'Refusing to replace briefings with an empty or invalid payload';
  end if;

  delete from public.briefings;

  insert into public.briefings
    (id, detected, source, company, role, track, tags, url, briefing_note)
  select
    x.id, x.detected::date, x.source, x.company, x.role, x.track,
    coalesce(x.tags, ''), x.url, x.briefing_note
  from jsonb_to_recordset(p_items) as x(
    id text, detected text, source text, company text, role text,
    track text, tags text, url text, briefing_note text
  );
end;
$$;

revoke all on function public.replace_briefings(jsonb) from public, anon, authenticated;
grant execute on function public.replace_briefings(jsonb) to service_role;
