-- 호롱이 이용 통계 보기 (Supabase → SQL Editor에 붙여 넣고 원하는 쿼리만 실행)

-- 1) 날짜별 방문 기기 수 (최근 30일)
select day, count(*) as 방문, count(*) filter (where age = 0) as 새로_온,
       count(*) filter (where plat = 'app') as 앱, count(*) filter (where lang = 'en') as 영어
from public.visits where day > current_date - 30 group by day order by day desc;

-- 2) 다시 오는 비율: 처음 온 날부터 1일·7일·30일째 방문 수 ÷ 그날 새로 온 수 (대략)
select count(*) filter (where age = 0) as 첫날,
       count(*) filter (where age = 1) as "1일째",
       count(*) filter (where age = 7) as "7일째",
       count(*) filter (where age = 30) as "30일째"
from public.visits where day > current_date - 60;

-- 3) 월별 합계 (운영 기록에 옮겨 적기용)
select to_char(day, 'YYYY-MM') as 월, count(*) as 방문, count(*) filter (where age = 0) as 새로_온
from public.visits group by 1 order by 1 desc;

-- 4) 단계별 정답률 (한 번에 맞힌 비율) — 너무 어렵거나 쉬운 단계 찾기
select lv.key as 단계, sum((lv.value->>0)::int) as 한번에, sum((lv.value->>1)::int) as 문제수,
       round(100.0 * sum((lv.value->>0)::int) / nullif(sum((lv.value->>1)::int), 0), 1) as 정답률
from public.stats s, jsonb_each(s.data->'lv') lv group by lv.key order by lv.key;

-- 5) 구구단 단별 틀린 횟수 (많이 틀리는 단)
select m.key as 단, sum((m.value->>0)::int) as 맞음, sum((m.value->>1)::int) as 틀림
from public.stats s, jsonb_each(s.data->'mul') m group by m.key order by 틀림 desc;

-- 6) 호롱이 성장 단계별 기기 수 (어디서 그만두는지)
select (data->>'st')::int as 성장단계, count(*) from public.stats group by 1 order by 1;
