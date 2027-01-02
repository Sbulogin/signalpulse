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
  subscription_id text primary key,
  paddle_environment text not null default 'production' check (paddle_environment in ('production', 'sandbox')),
  user_id uuid not null references auth.users(id) on delete cascade,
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

create index if not exists subscriptions_user_status_idx on public.subscriptions (user_id, paddle_environment, status, updated_at desc);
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
grant usage on schema public to service_role;
grant all on public.briefings to service_role;
grant all on public.subscriptions to service_role;
grant all on public.paddle_webhook_events to service_role;

-- Daily feed replacement is atomic and callable only with the service role.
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

-- Subscription writes are atomic and ignore out-of-order Paddle events.
create or replace function public.apply_paddle_subscription(p_subscription jsonb)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.subscriptions (
    subscription_id, paddle_environment, user_id, customer_id, status, price_id, product_id,
    current_period_end, scheduled_change, last_event_at, updated_at
  ) values (
    p_subscription->>'subscription_id',
    coalesce(p_subscription->>'paddle_environment', 'production'),
    (p_subscription->>'user_id')::uuid,
    p_subscription->>'customer_id',
    p_subscription->>'status',
    p_subscription->>'price_id',
    p_subscription->>'product_id',
    nullif(p_subscription->>'current_period_end', '')::timestamptz,
    p_subscription->'scheduled_change',
    (p_subscription->>'last_event_at')::timestamptz,
    coalesce(nullif(p_subscription->>'updated_at', '')::timestamptz, now())
  )
  on conflict (subscription_id) do update set
    paddle_environment = excluded.paddle_environment,
    user_id = excluded.user_id,
    customer_id = excluded.customer_id,
    status = excluded.status,
    price_id = excluded.price_id,
    product_id = excluded.product_id,
    current_period_end = excluded.current_period_end,
    scheduled_change = excluded.scheduled_change,
    last_event_at = excluded.last_event_at,
    updated_at = excluded.updated_at
  where public.subscriptions.last_event_at <= excluded.last_event_at;
end;
$$;

revoke all on function public.apply_paddle_subscription(jsonb) from public, anon, authenticated;
grant execute on function public.apply_paddle_subscription(jsonb) to service_role;
