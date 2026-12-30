#!/usr/bin/env python3
"""새 판정 기준을 과거 데이터에 적용해 보는 검증 스크립트 (FRED_API_KEY 필요).

구리는 일별 과거 값이 무료로 없어 월평균(PCOPPUSDM)을 최근 10개월 평균과 비교한다.
"""
from bisect import bisect_right

import fetch_data as fd

OLD = dict(dxy=[110, 105, 100, 95, 90], copper=[8000, 9000, 10000, 11000, 12000], us10y=[2, 2.5, 3, 3.5, 4],
           vix=[30, 25, 20, 15, 10], wti=[40, 50, 60, 70, 80], nasdaq=[18000, 19000, 20000, 21000, 22000])
RULES = {i["key"]: i for i in fd.INDICATORS if i["mode"] != "ref"}
KEYS = ["nasdaq", "copper", "vix", "dxy", "us10y", "wti"]


def full(sid):
    return fd.fred(sid, limit=100000)[1]()


def dxy():
    parts = [("DEXUSEU", -0.576), ("DEXJPUS", 0.136), ("DEXUSUK", -0.119),
             ("DEXCAUS", 0.091), ("DEXSDUS", 0.042), ("DEXSZUS", 0.036)]
    ser = [(dict(full(s)), w) for s, w in parts]
    out = []
    for d in sorted(set.intersection(*(set(m) for m, _ in ser))):
        v = 50.14348112
        for m, w in ser:
            v *= m[d] ** w
        out.append((d, v))
    return out


raw = dict(nasdaq=full("NASDAQCOM"), copper=full("PCOPPUSDM"), vix=full("VIXCLS"),
           dxy=dxy(), us10y=full("DGS10"), wti=full("DCOILWTICO"))
dates = {k: [d for d, _ in r] for k, r in raw.items()}
vals = {k: [v for _, v in r] for k, r in raw.items()}


def judge(day):
    new, old, xs = {}, {}, {}
    for k in KEYS:
        i = bisect_right(dates[k], day)
        v = vals[k][i - 1]
        x = v
        if RULES[k]["mode"] == "dev":
            n = 10 if k == "copper" else fd.MA_DAYS
            x = (v / fd.mean(vals[k][max(0, i - n):i]) - 1) * 100
        new[k], xs[k] = fd.stage_of(x, RULES[k]["bounds"]), x
        old[k] = min(range(5), key=lambda j: abs(v - OLD[k][j]))
    return new, old, xs


days = [d for d in dates["nasdaq"] if d >= "2000-01-03"]
res = {d: judge(d) for d in days}
avg = {d: fd.mean(list(res[d][0].values())) + 1 for d in days}
oavg = {d: fd.mean(list(res[d][1].values())) + 1 for d in days}

print("=== 시점별 (단계 1~5)")
print("날짜        종합 옛종합 " + " ".join(f"{k:>14s}" for k in KEYS))
for t in ["2000-03-10", "2001-09-21", "2002-10-09", "2005-06-30", "2007-10-31", "2008-10-10", "2008-11-20", "2009-03-09",
          "2009-12-31", "2011-08-08", "2013-12-31", "2016-02-11", "2017-12-29", "2018-12-24", "2019-12-31", "2020-02-19",
          "2020-03-16", "2020-03-23", "2020-08-31", "2021-06-30", "2021-11-19", "2022-03-08", "2022-06-16", "2022-10-14",
          "2023-10-27", "2024-07-10", "2024-08-05", "2024-12-31", "2025-04-08", "2025-12-31", days[-1]]:
    d = days[bisect_right(days, t) - 1]
    n, _, x = res[d]
    print(f"{d}  {avg[d]:.1f}  {oavg[d]:.1f}   " + " ".join(f"{n[k]+1}({x[k]:.1f})".rjust(14) for k in KEYS))

print("=== 종합 단계 분포와 이후 60거래일 나스닥 수익률")
nq = vals["nasdaq"]
base = dates["nasdaq"].index(days[0])
rows = {k: [] for k in range(5)}
fwd = {k: [] for k in range(5)}
for j, d in enumerate(days):
    s = min(4, int(avg[d] - 1 + 0.5))
    rows[s].append(d)
    if base + j + 60 < len(nq):
        fwd[s].append((nq[base + j + 60] / nq[base + j] - 1) * 100)
for s in range(5):
    f = fwd[s]
    print(fd.STAGES[s], f"{len(rows[s])/len(days)*100:.1f}%", f"60일후 평균 {fd.mean(f):+.1f}% 상승확률 {sum(v > 0 for v in f)/len(f)*100:.0f}%" if f else "-")

print("=== 지표별 단계 분포(%) 1~5, 2000년 이후")
for k in KEYS:
    st = [res[d][0][k] for d in days]
    print(f"{k:7s}", [round(st.count(s) / len(st) * 100) for s in range(5)])

print("=== 연도별 종합 평균 / 최저")
for y in range(2000, int(days[-1][:4]) + 1):
    ds = [d for d in days if d[:4] == str(y)]
    lo = min(ds, key=avg.get)
    print(y, f"{fd.mean([avg[d] for d in ds]):.2f}", f"최저 {avg[lo]:.1f} ({lo})")

print("=== 구리 월평균 최근 14개월 ($/톤)")
for d, v in raw["copper"][-14:]:
    print(d[:7], round(v))
