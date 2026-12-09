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
