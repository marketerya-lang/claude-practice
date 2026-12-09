-- 호롱이 수학 모험 저장소 (Supabase)
-- saves: 로그인한 부모 계정별 게임 저장 (본인만 읽기/쓰기)
create table if not exists public.saves (
  user_id uuid primary key references auth.users on delete cascade default auth.uid(),
  data jsonb not null,
  updated_at timestamptz not null default now()
);
alter table public.saves enable row level security;
create policy "saves own select" on public.saves for select to authenticated using (user_id = auth.uid());
create policy "saves own insert" on public.saves for insert to authenticated with check (user_id = auth.uid());
create policy "saves own update" on public.saves for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- scores: 전국 랭킹 기록 (누구나 읽기, 본인 기록만 쓰기). 이름은 게임 별명만 저장.
create table if not exists public.scores (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users on delete cascade default auth.uid(),
  nick text not null check (char_length(nick) between 1 and 12),
  lv smallint not null check (lv between 1 and 6),
  mode smallint not null check (mode between 0 and 2),
  score int not null check (score between 0 and 5000),
  avg real not null check (avg >= 0 and avg < 100),
  created_at timestamptz not null default now()
);
alter table public.scores enable row level security;
create policy "scores read all" on public.scores for select to anon, authenticated using (true);
create policy "scores own insert" on public.scores for insert to authenticated with check (user_id = auth.uid());
create index if not exists scores_lv_mode on public.scores (lv, mode, score desc);

-- 단계·모드별 사람마다 최고 기록 1개씩, 상위 n명
create or replace function public.top_scores(p_lv int, p_mode int, p_n int default 20)
returns table (user_id uuid, nick text, score int, avg real, created_at timestamptz)
language sql stable security invoker set search_path = public as $$
  select * from (
    select distinct on (s.user_id) s.user_id, s.nick, s.score, s.avg, s.created_at
    from public.scores s where s.lv = p_lv and s.mode = p_mode
    order by s.user_id, s.score desc, s.created_at
  ) b order by b.score desc, b.created_at limit least(greatest(p_n,1),100);
$$;
grant execute on function public.top_scores(int,int,int) to anon, authenticated;

-- feedback: 부모님 의견 (쓰기만 가능, 읽기는 관리자 화면에서)
create table if not exists public.feedback (
  id bigint generated always as identity primary key,
  user_id uuid references auth.users on delete set null default auth.uid(),
  body text not null check (char_length(body) between 1 and 2000),
  meta jsonb,
  created_at timestamptz not null default now()
);
alter table public.feedback enable row level security;
create policy "feedback insert" on public.feedback for insert to anon, authenticated with check (user_id is null or user_id = auth.uid());

-- 새 테이블 자동 API 권한을 꺼 두었으므로 필요한 권한만 직접 줌
grant select, insert, update on public.saves to authenticated;
grant select on public.scores to anon, authenticated;
grant insert on public.scores to authenticated;
grant insert on public.feedback to anon, authenticated;
-- 랭킹: 한 번에 맞힌 수(f)/문제 수(q) 저장, 점수 상한 넉넉하게
alter table public.scores add column if not exists f smallint check (f between 0 and 999);
alter table public.scores add column if not exists q smallint check (q between 0 and 999);
alter table public.scores drop constraint if exists scores_score_check;
alter table public.scores add constraint scores_score_check check (score between 0 and 50000);
drop function if exists public.top_scores(int,int,int);
create function public.top_scores(p_lv int, p_mode int, p_n int default 20)
returns table (user_id uuid, nick text, score int, avg real, f smallint, q smallint, created_at timestamptz)
language sql stable security invoker set search_path = public as $$
  select * from (
    select distinct on (s.user_id) s.user_id, s.nick, s.score, s.avg, s.f, s.q, s.created_at
    from public.scores s where s.lv = p_lv and s.mode = p_mode
    order by s.user_id, s.score desc, s.created_at
  ) b order by b.score desc, b.created_at limit least(greatest(p_n,1),100);
$$;
grant execute on function public.top_scores(int,int,int) to anon, authenticated;
