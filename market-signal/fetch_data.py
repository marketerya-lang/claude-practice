#!/usr/bin/env python3
"""시장 신호등 데이터 수집기.

7개 지표의 일별 값을 무료 공식 API(키 필요)에서 받아 5단계(침체위기·회복약세·균형·상승강세·경기호황)로
판정해 data.json 으로 저장한다. 금은 참고용이라 단계 판정과 종합에서 뺀다. 표준 라이브러리만 사용한다.

필요한 환경변수(깃허브 저장소 Secrets 에 넣는다):
  FRED_API_KEY          미 10년물·VIX·WTI·나스닥, 달러인덱스 계산용 환율 (세인트루이스 연준)
  ALPHAVANTAGE_API_KEY  금, 구리(월평균 가격 + CPER ETF) — 하루 25회 제한
  (ECOS_API_KEY 는 코스피를 뺀 뒤로 쓰지 않는다)

사용법:
  python3 fetch_data.py --out out/data.json [--prev prev.json]
  python3 fetch_data.py --selftest --out sample.json   # 네트워크 없이 가짜 데이터로 점검
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

FRED_KEY = os.environ.get("FRED_API_KEY", "").strip()
AV_KEY = os.environ.get("ALPHAVANTAGE_API_KEY", "").strip()
ECOS_KEY = os.environ.get("ECOS_API_KEY", "").strip()


def http_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "market-signal/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:  # URL에 키가 들어 있으므로 주소는 로그에 남기지 않는다
        raise RuntimeError(f"HTTP {e.code}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"연결 실패: {e.reason}") from None


def fred(series, limit=320):  # 200일 평균을 내려면 휴일을 빼고도 200개가 넘어야 한다
    def fn():
        if not FRED_KEY:
            raise RuntimeError("FRED_API_KEY 없음")
        j = http_json("https://api.stlouisfed.org/fred/series/observations?"
                      + urllib.parse.urlencode(dict(series_id=series, api_key=FRED_KEY, file_type="json",
                                                    sort_order="desc", limit=limit)))
        rows = []
        for o in j.get("observations", []):
            try:
                rows.append((o["date"], float(o["value"])))
            except (KeyError, ValueError):
                continue  # 휴일은 "." 로 온다
        return sorted(rows)
    return "FRED", fn


_av_last = [0.0]


def _av(params):
    if not AV_KEY:
        raise RuntimeError("ALPHAVANTAGE_API_KEY 없음")
    wait = 2.0 - (time.time() - _av_last[0])  # 무료 키는 호출 간격 제한이 있다
    if wait > 0:
        time.sleep(wait)
    j = http_json("https://www.alphavantage.co/query?" + urllib.parse.urlencode(dict(params, apikey=AV_KEY)))
    _av_last[0] = time.time()
    for k in ("Note", "Information", "Error Message"):
        if k in j:
            raise RuntimeError(f"Alpha Vantage: {str(j[k])[:120]}")
    return j


def av_gold():
    def fn():
        j = _av(dict(function="GOLD_SILVER_HISTORY", symbol="GOLD", interval="daily"))
        rows = []
        for o in j.get("data", []):
            try:
                rows.append((o["date"], float(o.get("value", o.get("price")))))
            except (KeyError, TypeError, ValueError):
                continue
        return sorted(rows)[-140:]
    return "Alpha Vantage", fn


def av_daily(symbol):
    def fn():
        j = _av(dict(function="TIME_SERIES_DAILY", symbol=symbol, outputsize="compact"))
        ts = j.get("Time Series (Daily)", {})
        return sorted((d, float(v["4. close"])) for d, v in ts.items())
    return "Alpha Vantage", fn


def ecos_kospi():
    def fn():
        if not ECOS_KEY:
            raise RuntimeError("ECOS_API_KEY 없음")
        end = datetime.now(timezone.utc) + timedelta(hours=9)
        start = end - timedelta(days=220)
        j = http_json(f"https://ecos.bok.or.kr/api/StatisticSearch/{ECOS_KEY}/json/kr/1/300/802Y001/D/"
                      f"{start:%Y%m%d}/{end:%Y%m%d}/0001000")
        if "StatisticSearch" not in j:
            raise RuntimeError(f"ECOS: {json.dumps(j, ensure_ascii=False)[:120]}")
        rows = []
        for o in j["StatisticSearch"].get("row", []):
            try:
                t = o["TIME"]
                rows.append((f"{t[:4]}-{t[4:6]}-{t[6:8]}", float(o["DATA_VALUE"])))
            except (KeyError, ValueError):
                continue
        return sorted(rows)
    return "한국은행 ECOS", fn


def fred_dxy():
    """ICE 달러인덱스 공식 산식을 연준(H.10) 일별 환율에 적용해 계산한다."""
    parts = [("DEXUSEU", -0.576), ("DEXJPUS", 0.136), ("DEXUSUK", -0.119),
             ("DEXCAUS", 0.091), ("DEXSDUS", 0.042), ("DEXSZUS", 0.036)]

    def fn():
        series = [(dict(fred(sid)[1]()), w) for sid, w in parts]
        dates = set(series[0][0])
        for d, _ in series[1:]:
            dates &= set(d)
        rows = []
        for day in sorted(dates):
            v = 50.14348112
            for d, w in series:
                v *= d[day] ** w
            rows.append((day, v))
        return rows
    return "FRED 환율로 계산", fn


def backfill_monthly(daily, monthly):
    """무료 키는 ETF 일별 값을 100일만 주므로, 그 이전 평일은 월평균 가격으로 채운다(200일 평균 계산용)."""
    price = dict(monthly)
    day = datetime.strptime(daily[0][0], "%Y-%m-%d")
    older = []
    while len(older) + len(daily) < 220:
        day -= timedelta(days=1)
        if day.weekday() >= 5:
            continue
        if f"{day:%Y-%m}" not in price:
            break
        older.append((f"{day:%Y-%m-%d}", price[f"{day:%Y-%m}"]))
    return older[::-1] + daily


def av_copper_ton():
    """구리 톤당 가격 추정: 월평균 국제 구리가격($/톤)에 구리 ETF(CPER)의 일별 움직임을 입힌다."""
    def fn():
        j = _av(dict(function="COPPER", interval="monthly"))
        monthly = []
        for o in j.get("data", []):
            try:
                monthly.append((o["date"][:7], float(o["value"])))
            except (KeyError, TypeError, ValueError):
                continue
        if not monthly:
            raise RuntimeError("월별 구리가격 없음")
        etf = av_daily("CPER")[1]()
        for month, price in sorted(monthly, reverse=True):
            in_month = [c for d, c in etf if d[:7] == month]
            if in_month:
                scale = price / (sum(in_month) / len(in_month))
                daily = [(d, c * scale) for d, c in etf]
                return backfill_monthly(daily, monthly)
        raise RuntimeError("월별 구리가격과 겹치는 ETF 기간 없음")
    return "Alpha Vantage (월평균×CPER 추정)", fn


STAGES = ["침체위기", "회복약세", "균형", "상승강세", "경기호황"]
COLORS = ["red", "orange", "yellow", "green", "blue"]

# 판정 방식(mode)
#   level: 값 자체로 판정. bounds 는 침체위기 → 경기호황 순서의 경계 4개(낮을수록 좋으면 내림차순).
#   dev  : 200일 평균 대비 몇 % 위/아래인지로 판정. bounds 단위는 %.
#   range: 중간이 가장 좋고 너무 높거나 낮으면 나쁨. bounds 는 낮은 값 → 높은 값 순서의 경계 8개.
#   ref  : 참고용. 단계 판정과 종합에서 뺀다.
# 경계값과 같으면 큰 쪽 구간으로 본다.
UP = [0, 1, 2, 3, 4]
HUMP = [0, 1, 2, 3, 4, 3, 2, 1, 0]
MA_DAYS = 200
TREND_DAYS = 20

INDICATORS = [
    dict(key="dxy", mode="level", bounds=[107.5, 102.5, 97.5, 92.5],
         sources=[dict(name="달러인덱스", unit="", digits=2, src=fred_dxy())]),
    dict(key="copper", mode="dev", bounds=[-12, -4, 4, 12],
         sources=[dict(name="구리 가격 (추정)", unit="$/톤", digits=0, src=av_copper_ton())]),
    dict(key="us10y", mode="range", bounds=[1.5, 2.0, 2.5, 3.0, 4.0, 4.5, 5.0, 5.5],
         sources=[dict(name="미 10년물 국채금리", unit="%", digits=2, src=fred("DGS10"))]),
    dict(key="vix", mode="level", bounds=[27.5, 22.5, 17.5, 12.5],
         sources=[dict(name="VIX 변동성지수", unit="", digits=2, src=fred("VIXCLS"))]),
    dict(key="wti", mode="range", bounds=[40, 50, 55, 60, 75, 85, 95, 110],
         sources=[dict(name="국제유가 (WTI)", unit="$/bbl", digits=2, src=fred("DCOILWTICO"))]),
    dict(key="nasdaq", mode="dev", bounds=[-10, -3, 3, 10],
         sources=[dict(name="나스닥 종합지수", unit="", digits=0, src=fred("NASDAQCOM"))]),
    dict(key="gold", mode="ref", bounds=[],
         sources=[dict(name="국제 금값", unit="$/oz", digits=1, src=av_gold())]),
]


def fetch_series(ind):
    """(rows, meta) 반환. 모두 실패하면 예외."""
    errors = []
    for s in ind["sources"]:
        label, fn = s["src"]
        try:
            rows = fn()
            if len(rows) < 30:
                raise RuntimeError(f"데이터가 너무 적음({len(rows)}개)")
            return rows, dict(name=s["name"], unit=s["unit"], digits=s["digits"], source=label)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}: {e}")
    raise RuntimeError("; ".join(errors))


def mean(xs):
    return sum(xs) / len(xs)


def segment_of(x, bounds):
    """x 가 왼쪽에서 몇 번째 구간인지."""
    if bounds[0] < bounds[-1]:
        return sum(1 for b in bounds if x >= b)
    return sum(1 for b in bounds if x < b)


def stage_of(x, bounds):
    return (HUMP if len(bounds) == 8 else UP)[segment_of(x, bounds)]


def pin_of(x, bounds):
    """같은 너비로 그린 구간 막대 위의 위치(0~1). 양 끝 구간은 이웃 구간 너비로 본다."""
    k, n = segment_of(x, bounds), len(bounds)
    lo = bounds[k - 1] if k > 0 else 2 * bounds[0] - bounds[1]
    hi = bounds[k] if k < n else 2 * bounds[-1] - bounds[-2]
    return (k + min(0.95, max(0.05, (x - lo) / (hi - lo)))) / (n + 1)


def change(new, old, unit):
    """금리(%)는 %p 차이, 나머지는 % 변화율."""
    return new - old if unit == "%" else (new / old - 1.0) * 100.0


def build_item(ind, rows, meta):
    closes = [c for _, c in rows]
    value, unit = closes[-1], meta["unit"]
    item = dict(
        key=ind["key"], mode=ind["mode"], name=meta["name"], unit=unit, digits=meta["digits"],
        value=round(value, 4), chg=round(change(value, closes[-2], unit), 2),
        trend=round(change(value, closes[-1 - TREND_DAYS], unit), 2), chgUnit="%p" if unit == "%" else "%",
        date=rows[-1][0], source=meta["source"], stale=False,
        series=[round(c, 4) for c in closes[-60:]],
    )
    if ind["mode"] == "ref":
        return item
    x = value
    if ind["mode"] == "dev":
        if len(closes) < MA_DAYS:
            raise RuntimeError(f"200일 평균을 낼 데이터가 부족함({len(closes)}개)")
        ma = mean(closes[-MA_DAYS:])
        x = (value / ma - 1.0) * 100.0
        item.update(ma=round(ma, 4), dev=round(x, 2))
    stage = stage_of(x, ind["bounds"])
    item.update(stage=stage, stageName=STAGES[stage], color=COLORS[stage],
                bounds=ind["bounds"], pos=round(pin_of(x, ind["bounds"]), 3))
    return item


def overall(items):
    judged = [i["stage"] for i in items if "stage" in i]
    if not judged:
        raise RuntimeError("판정할 지표가 없음")
    avg = mean(judged)
    stage = min(4, int(avg + 0.5))
    return dict(stage=stage, stageName=STAGES[stage], color=COLORS[stage],
                avg=round(avg + 1, 1), n=len(judged), counts=[judged.count(k) for k in range(5)])


def synthetic_rows(base, drift, n=260):
    rows, v = [], base
    for i in range(n):
        v *= 1 + drift + 0.004 * math.sin(i * 1.7)
        rows.append((f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", v))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--prev", help="직전 data.json (일부 지표 수집 실패 시 재사용)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if not args.selftest and not (FRED_KEY or AV_KEY or ECOS_KEY):
        print("API 키가 하나도 설정되지 않아 건너뜁니다. (저장소 Secrets 에 키를 넣어 주세요)")
        return

    prev_items = {}
    if args.prev:
        try:
            with open(args.prev, encoding="utf-8") as f:
                prev_items = {i["key"]: i for i in json.load(f).get("items", [])}
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 직전 데이터 없음: {e}", file=sys.stderr)

    fake = dict(dxy=(98, 0.0003), us10y=(3.2, 0.001), copper=(10800, -0.001),
                gold=(4150, 0.0005), wti=(52, -0.0002), vix=(17, 0.002), nasdaq=(20500, 0.0006))
    items, failed = [], []
    for ind in INDICATORS:
        try:
            if args.selftest:
                s0 = ind["sources"][0]
                rows = synthetic_rows(*fake[ind["key"]])
                meta = dict(name=s0["name"], unit=s0["unit"], digits=s0["digits"], source="selftest")
            else:
                rows, meta = fetch_series(ind)
            item = build_item(ind, rows, meta)
            print(f"[ok]   {ind['key']:7s} {item['value']:>10} {item.get('stageName', '참고용')} ({meta['source']}, {item['date']})")
        except Exception as e:  # noqa: BLE001
            print(f"[fail] {ind['key']}: {e}", file=sys.stderr)
            failed.append(ind["key"])
            if "mode" in prev_items.get(ind["key"], {}):  # 옛 기준으로 만든 값은 섞지 않는다
                item = dict(prev_items[ind["key"]], stale=True)
            else:
                continue
        items.append(item)

    fresh = [i for i in items if not i.get("stale")]
    if not fresh:
        print("모든 지표 수집 실패 — 기존 데이터를 그대로 둡니다.", file=sys.stderr)
        sys.exit(1)

    data = dict(
        updated=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        overall=overall(items), items=items, failed=failed,
        stages=STAGES, colors=COLORS,
    )
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"저장: {args.out} · 종합 {data['overall']['stageName']} · 실패 {failed or '없음'}")


if __name__ == "__main__":
    main()
