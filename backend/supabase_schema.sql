-- AEGIS Supabase / Postgres schema (ready to apply).
-- The local MVP uses SQLite and does not require a Supabase project.
-- Apply this in the Supabase SQL editor when you want a hosted store.
-- Demo inserts should keep synthetic = true.

create extension if not exists "pgcrypto";

create table if not exists public.missions (
    mission_id uuid primary key default gen_random_uuid(),
    name text not null,
    scenario_id text,
    vehicle_kind text not null check (vehicle_kind in ('drone', 'rover')),
    status text not null,
    waypoints_json jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    started_at timestamptz,
    ended_at timestamptz,
    synthetic boolean not null default true,
    notes text
);

create table if not exists public.telemetry_frames (
    frame_id uuid primary key default gen_random_uuid(),
    mission_id uuid not null references public.missions(mission_id) on delete cascade,
    tick integer not null,
    timestamp_unix double precision not null,
    payload_json jsonb not null,
    lat double precision,
    lon double precision,
    battery_pct double precision,
    mode text,
    synthetic boolean not null default true
);

create index if not exists idx_telemetry_mission_tick
    on public.telemetry_frames (mission_id, tick);

create table if not exists public.alerts (
    alert_id uuid primary key default gen_random_uuid(),
    mission_id uuid not null references public.missions(mission_id) on delete cascade,
    frame_id uuid references public.telemetry_frames(frame_id) on delete set null,
    kind text not null,
    severity text not null,
    label text not null,
    lat double precision,
    lon double precision,
    acknowledged boolean not null default false,
    created_at timestamptz not null default now(),
    synthetic boolean not null default true,
    payload_json jsonb
);

create index if not exists idx_alerts_mission
    on public.alerts (mission_id, created_at);

create table if not exists public.triage_reports (
    report_id uuid primary key default gen_random_uuid(),
    mission_id uuid references public.missions(mission_id) on delete set null,
    source text not null,
    recommendation text not null,
    summary text not null,
    payload_json jsonb not null,
    created_at timestamptz not null default now()
);

alter table public.missions enable row level security;
alter table public.telemetry_frames enable row level security;
alter table public.alerts enable row level security;
alter table public.triage_reports enable row level security;

-- Starter policies for an authenticated operator role. Tighten before production.
create policy "operators read missions"
    on public.missions for select
    using (auth.role() = 'authenticated');

create policy "operators write missions"
    on public.missions for insert
    with check (auth.role() = 'authenticated');

create policy "operators read telemetry"
    on public.telemetry_frames for select
    using (auth.role() = 'authenticated');

create policy "operators read alerts"
    on public.alerts for select
    using (auth.role() = 'authenticated');

create policy "operators read triage"
    on public.triage_reports for select
    using (auth.role() = 'authenticated');
