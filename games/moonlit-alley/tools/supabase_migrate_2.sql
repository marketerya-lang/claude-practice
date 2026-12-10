-- 익명 이용 통계 (2026-12-11)
-- visits: 하루 한 번 방문 기록. 사람·기기를 알아볼 수 있는 값은 없음 (날짜, 처음 온 날부터 며칠째, 언어, 앱/웹, 완주 횟수)
create table if not exists public.visits (
  id bigint generated always as identity primary key,
  day date not null check (day between current_date - 2 and current_date + 2),
  age int not null check (age between 0 and 9999),
  lang text not null check (lang in ('ko','en')),
  plat text not null check (plat in ('web','app')),
  cl int not null default 0 check (cl between 0 and 9999),
  created_at timestamptz not null default now()
);
alter table public.visits enable row level security;
create policy "visits insert" on public.visits for insert to anon, authenticated with check (true);
grant insert on public.visits to anon, authenticated;
create index if not exists visits_day on public.visits (day);

-- stats: 게임을 한 기기(익명 계정)마다 학습 통계 1줄 (정답률·놀이 시간 합계, 이름 없음)
create table if not exists public.stats (
  user_id uuid primary key references auth.users on delete cascade default auth.uid(),
  data jsonb not null check (pg_column_size(data) < 8000),
  lang text check (lang in ('ko','en')),
  plat text check (plat in ('web','app')),
  updated_at timestamptz not null default now()
);
alter table public.stats enable row level security;
create policy "stats own select" on public.stats for select to authenticated using (user_id = auth.uid());
create policy "stats own insert" on public.stats for insert to authenticated with check (user_id = auth.uid());
create policy "stats own update" on public.stats for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
grant select, insert, update on public.stats to authenticated;
