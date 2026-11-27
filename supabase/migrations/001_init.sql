-- =====================================================================
-- TRIDENTE · Esquema de base de datos (Supabase / Postgres)
-- Ejecutar completo en: Supabase → SQL Editor → New query → Run
-- =====================================================================

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------
-- Administradores del panel (solo estos emails pueden usar el panel)
-- ---------------------------------------------------------------------
create table if not exists admins (
  email text primary key,
  created_at timestamptz default now()
);

create or replace function is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from admins where lower(email) = lower(auth.jwt() ->> 'email'));
$$;

-- ---------------------------------------------------------------------
-- Ajustes (una sola fila, id = 1)
-- ---------------------------------------------------------------------
create table if not exists settings (
  id int primary key default 1 check (id = 1),
  paused boolean not null default false,
  generation_hour int not null default 10 check (generation_hour between 0 and 23),
  adaptive_schedule boolean not null default true,     -- adelanta la generación si hay partidos pronto
  lead_hours numeric not null default 3,               -- horas antes del primer partido relevante
  min_picks int not null default 2 check (min_picks between 1 and 3),
  max_picks int not null default 3 check (max_picks between 1 and 3),
  min_probability numeric not null default 0.58,
  min_edge numeric not null default 0.03,              -- EV mínimo cuando hay cuota verificada
  min_sample int not null default 8,                   -- partidos mínimos con minutos
  target_prob_low numeric not null default 0.60,       -- banda objetivo si no hay cuota
  target_prob_high numeric not null default 0.82,
  enabled_markets text[] not null default array['shots','shots_on_target','saves','fouls_committed','fouls_drawn','tackles','cards','goals','assists'],
  extra_league_ids int[] not null default '{}',        -- competiciones adicionales (IDs API-Football)
  voice jsonb not null default '{"model_id":"eleven_multilingual_v2","stability":0.45,"similarity_boost":0.80,"style":0.15,"speed":1.03,"use_speaker_boost":true,"attribution":true}',
  llm_provider text not null default 'anthropic',      -- anthropic | openai | template
  monthly_budget_usd numeric not null default 40,
  keep_videos int not null default 25,                 -- vídeos que se conservan en Storage
  instagram_autopublish boolean not null default false,
  brand jsonb not null default '{"name":"TRIDENTE","handle":"@tridente.datos"}',
  updated_at timestamptz default now()
);
insert into settings (id) values (1) on conflict (id) do nothing;

-- ---------------------------------------------------------------------
-- Ejecuciones diarias
-- ---------------------------------------------------------------------
create table if not exists runs (
  id uuid primary key default gen_random_uuid(),
  run_date date not null,
  status text not null default 'pending',
  -- pending | analyzing | scripting | voicing | rendering | ready | approved | published | skipped | failed
  stage_detail text,
  version int not null default 1,
  analysis jsonb,           -- resumen + todos los candidatos evaluados
  picks jsonb,              -- selecciones finales (snapshot)
  script jsonb,             -- guion por segmentos
  alignment jsonb,          -- tiempos por palabra
  audio_path text,
  video_path text,
  cover_path text,
  duration_s numeric,
  caption text,
  hashtags text[],
  first_kickoff timestamptz,
  needs_lineup_check boolean default false,
  lineup_checked_at timestamptz,
  error text,
  cost jsonb default '{}',
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
create index if not exists runs_date_idx on runs (run_date desc);

-- ---------------------------------------------------------------------
-- Registro histórico de selecciones (transparencia: no se reescribe)
-- ---------------------------------------------------------------------
create table if not exists picks (
  id uuid primary key default gen_random_uuid(),
  run_id uuid references runs(id) on delete set null,
  run_date date not null,
  rank int,
  fixture_id bigint,
  competition text,
  match_label text,
  kickoff timestamptz,
  player_id bigint,
  player_name text,
  team text,
  opponent text,
  market text,
  line numeric,
  side text default 'over',
  ref_odds numeric,
  odds_source text,
  odds_verified boolean default false,
  prob_est numeric,
  fair_odds numeric,
  ev numeric,
  conditional boolean default false,     -- depende de la titularidad
  lineup_status text default 'unknown',  -- unknown | starting | bench | out
  published boolean default false,
  published_at timestamptz,
  result_value numeric,
  result text default 'pending',         -- pending | win | loss | void
  settled_at timestamptz,
  created_at timestamptz default now()
);
create index if not exists picks_date_idx on picks (run_date desc);

-- Bloquea la edición de los datos de una selección ya publicada
create or replace function lock_published_picks() returns trigger language plpgsql as $$
begin
  if old.published then
    if new.player_id is distinct from old.player_id or new.market is distinct from old.market
       or new.line is distinct from old.line or new.ref_odds is distinct from old.ref_odds
       or new.prob_est is distinct from old.prob_est or new.side is distinct from old.side then
      raise exception 'La selección % ya está publicada y no puede modificarse', old.id;
    end if;
  end if;
  return new;
end $$;
drop trigger if exists trg_lock_published on picks;
create trigger trg_lock_published before update on picks
  for each row execute function lock_published_picks();

create or replace function prevent_published_delete() returns trigger language plpgsql as $$
begin
  if old.published then raise exception 'No se pueden borrar selecciones publicadas'; end if;
  return old;
end $$;
drop trigger if exists trg_no_delete_published on picks;
create trigger trg_no_delete_published before delete on picks
  for each row execute function prevent_published_delete();

-- ---------------------------------------------------------------------
-- Métricas de contenido (manual o vía Instagram Insights API)
-- ---------------------------------------------------------------------
create table if not exists content_metrics (
  id uuid primary key default gen_random_uuid(),
  run_id uuid references runs(id) on delete cascade,
  ig_media_id text,
  hook_text text,
  views int, reach int, likes int, comments int, shares int, saves int,
  avg_watch_s numeric,        -- tiempo medio de visualización
  retention_3s numeric,       -- % que pasa de los 3 s (si se dispone)
  collected_at timestamptz default now()
);

-- ---------------------------------------------------------------------
-- Logs, uso de APIs y caché de datos
-- ---------------------------------------------------------------------
create table if not exists run_logs (
  id bigserial primary key,
  run_id uuid references runs(id) on delete cascade,
  step text, level text, message text,
  created_at timestamptz default now()
);
create index if not exists run_logs_run_idx on run_logs (run_id, created_at);

create table if not exists api_usage (
  id bigserial primary key,
  day date not null default current_date,
  provider text not null,
  units numeric not null default 0,
  unit text,
  cost_usd numeric not null default 0,
  run_id uuid references runs(id) on delete set null,
  created_at timestamptz default now()
);
create index if not exists api_usage_day_idx on api_usage (day);

create table if not exists cache (
  key text primary key,
  data jsonb not null,
  fetched_at timestamptz default now(),
  ttl_hours numeric            -- null = permanente (p. ej. estadísticas de partidos terminados)
);

-- Pronunciaciones editables desde el panel
create table if not exists pronunciations (
  word text primary key,
  say_as text not null
);

-- ---------------------------------------------------------------------
-- Vistas de seguimiento
-- ---------------------------------------------------------------------
create or replace view v_pick_performance as
select
  count(*) filter (where result in ('win','loss'))                         as settled,
  count(*) filter (where result = 'win')                                   as wins,
  round(100.0 * count(*) filter (where result='win') /
        nullif(count(*) filter (where result in ('win','loss')),0), 1)     as hit_rate_pct,
  round(sum(case when result='win' then coalesce(ref_odds,fair_odds)-1
                 when result='loss' then -1 else 0 end)::numeric, 2)       as units_profit,
  round(100.0 * sum(case when result='win' then coalesce(ref_odds,fair_odds)-1
                 when result='loss' then -1 else 0 end) /
        nullif(count(*) filter (where result in ('win','loss')),0), 1)     as roi_pct,
  round(avg(prob_est) filter (where result in ('win','loss')) * 100, 1)    as avg_prob_pct
from picks where published;

create or replace view v_market_performance as
select market,
  count(*) filter (where result in ('win','loss')) as settled,
  round(100.0 * count(*) filter (where result='win') /
        nullif(count(*) filter (where result in ('win','loss')),0), 1) as hit_rate_pct,
  round(avg(prob_est)*100,1) as avg_prob_pct
from picks where published group by market;

create or replace view v_hook_performance as
select r.run_date, r.script->>'hook' as hook, m.views, m.avg_watch_s, m.retention_3s,
       m.likes, m.comments, m.shares, m.saves
from runs r left join content_metrics m on m.run_id = r.id
where r.status in ('published','approved','ready')
order by r.run_date desc;

create or replace view v_monthly_costs as
select date_trunc('month', day)::date as month, provider,
       round(sum(cost_usd)::numeric, 2) as cost_usd, sum(units) as units
from api_usage group by 1, 2 order by 1 desc, 2;

-- ---------------------------------------------------------------------
-- Seguridad: RLS. El pipeline usa la service_role key (salta RLS).
-- El panel usa la anon key + login, y solo los admins ven/editar datos.
-- ---------------------------------------------------------------------
alter table admins enable row level security;
alter table settings enable row level security;
alter table runs enable row level security;
alter table picks enable row level security;
alter table content_metrics enable row level security;
alter table run_logs enable row level security;
alter table api_usage enable row level security;
alter table cache enable row level security;
alter table pronunciations enable row level security;

do $$
declare t text;
begin
  foreach t in array array['settings','runs','picks','content_metrics','run_logs','api_usage','pronunciations'] loop
    execute format('drop policy if exists admin_all on %I', t);
    execute format('create policy admin_all on %I for all to authenticated using (is_admin()) with check (is_admin())', t);
  end loop;
end $$;
drop policy if exists admin_read on admins;
create policy admin_read on admins for select to authenticated using (is_admin());

-- Las vistas heredan permisos del creador; restringimos a usuarios autenticados admin
alter view v_pick_performance set (security_invoker = true);
alter view v_market_performance set (security_invoker = true);
alter view v_hook_performance set (security_invoker = true);
alter view v_monthly_costs set (security_invoker = true);

-- ---------------------------------------------------------------------
-- Storage: bucket privado para audios, vídeos y portadas
-- ---------------------------------------------------------------------
insert into storage.buckets (id, name, public)
values ('reels', 'reels', false)
on conflict (id) do nothing;

drop policy if exists "admin read reels" on storage.objects;
create policy "admin read reels" on storage.objects for select to authenticated
  using (bucket_id = 'reels' and is_admin());

-- ---------------------------------------------------------------------
-- ÚLTIMO PASO: añade tu email como administrador (cámbialo)
-- ---------------------------------------------------------------------
-- insert into admins (email) values ('tu-email@ejemplo.com');

-- Tiempo real para que el panel se actualice solo
do $$ begin
  alter publication supabase_realtime add table runs;
exception when others then null; end $$;
