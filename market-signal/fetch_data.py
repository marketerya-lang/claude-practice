#!/usr/bin/env python3
"""시장 신호등 데이터 수집기.

7개 지표의 일별 종가를 무료 공식 API(키 필요)에서 받아 20일·60일 이동평균과
신호(초록/노랑/빨강)를 계산해 data.json 으로 저장한다. 표준 라이브러리만 사용한다.

필요한 환경변수(깃허브 저장소 Secrets 에 넣는다):
  FRED_API_KEY          미 10년물·VIX·WTI (세인트루이스 연준)
  ALPHAVANTAGE_API_KEY  금, 달러인덱스(UUP ETF), 구리(CPER ETF) — 하루 25회 제한
  ECOS_API_KEY          코스피 (한국은행 경제통계시스템)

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


def fred(series):
    def fn():
        if not FRED_KEY:
            raise RuntimeError("FRED_API_KEY 없음")
        j = http_json("https://api.stlouisfed.org/fred/series/observations?"
                      + urllib.parse.urlencode(dict(series_id=series, api_key=FRED_KEY, file_type="json",
                                                    sort_order="desc", limit=140)))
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


# polarity: 지표가 오를 때 시장(주식)에 주는 의미
#   "up_bad"  = 오르면 부담(빨강), 내리면 우호(초록)
#   "up_good" = 오르면 우호(초록), 내리면 부담(빨강)
#   "level"   = 추세가 아니라 절대 수준으로 판정 (VIX)
# sources: 앞에서부터 시도하고, 성공한 출처의 name/unit 을 쓴다.
INDICATORS = [
    dict(key="dxy", polarity="up_bad",
         up="달러 강세 · 위험자산·외국인 수급에 부담", down="달러 약세 · 위험자산에 우호적",
         sources=[dict(name="달러인덱스 (UUP ETF)", unit="$", digits=2, src=av_daily("UUP")),
                  dict(name="달러지수 (연준 광의)", unit="", digits=2, src=fred("DTWEXBGS"))]),
    dict(key="us10y", polarity="up_bad",
         up="금리 상승 · 성장주·밸류에이션에 부담", down="금리 하락 · 밸류에이션에 우호적",
         sources=[dict(name="미 10년물 국채금리", unit="%", digits=2, src=fred("DGS10"))]),
    dict(key="copper", polarity="up_good",
         up="구리 상승 · 경기 기대 양호", down="구리 하락 · 경기 둔화 우려",
         sources=[dict(name="국제 구리 (CPER ETF)", unit="$", digits=2, src=av_daily("CPER"))]),
    dict(key="gold", polarity="up_bad",
         up="금 상승 · 안전자산 선호 강함", down="금 하락 · 안전자산 선호 약함",
         sources=[dict(name="국제 금", unit="$/oz", digits=1, src=av_gold())]),
    dict(key="wti", polarity="up_bad",
         up="유가 상승 · 물가·금리에 부담", down="유가 하락 · 물가 부담 완화",
         sources=[dict(name="WTI 원유", unit="$/bbl", digits=2, src=fred("DCOILWTICO"))]),
    dict(key="vix", polarity="level", up="", down="",
         sources=[dict(name="VIX 변동성지수", unit="", digits=2, src=fred("VIXCLS"))]),
    dict(key="kospi", polarity="up_good",
         up="코스피 상승 추세", down="코스피 하락 추세",
         sources=[dict(name="코스피", unit="", digits=2, src=ecos_kospi())]),
]

VIX_YELLOW = 20.0
VIX_RED = 30.0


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


def build_item(ind, rows, meta):
    closes = [c for _, c in rows]
    value = closes[-1]
    prev = closes[-2]
    ma20 = mean(closes[-20:])
    ma60 = mean(closes[-60:]) if len(closes) >= 60 else mean(closes)
    chg_pct = (value / prev - 1.0) * 100.0 if prev else 0.0

    if ind["polarity"] == "level":
        if value >= VIX_RED:
            signal, reason = "red", f"{VIX_RED:g} 이상 · 공포 구간"
        elif value >= VIX_YELLOW:
            signal, reason = "yellow", f"{VIX_YELLOW:g}~{VIX_RED:g} · 불안 구간"
        else:
            signal, reason = "green", f"{VIX_YELLOW:g} 미만 · 안정 구간"
        trend = "level"
    else:
        above20, above60 = value > ma20, value > ma60
        if above20 and above60:
            trend = "up"
        elif not above20 and not above60:
            trend = "down"
        else:
            trend = "mixed"
        if trend == "mixed":
            signal, reason = "yellow", "20일선과 60일선 사이 · 방향 탐색 중"
        else:
            good = (trend == "up") == (ind["polarity"] == "up_good")
            signal = "green" if good else "red"
            reason = ind["up"] if trend == "up" else ind["down"]

    return dict(
        key=ind["key"], name=meta["name"], unit=meta["unit"], digits=meta["digits"],
        value=round(value, 4), prev=round(prev, 4), chgPct=round(chg_pct, 2),
        ma20=round(ma20, 4), ma60=round(ma60, 4),
        vsMa20=round((value / ma20 - 1) * 100, 2), vsMa60=round((value / ma60 - 1) * 100, 2),
        trend=trend, signal=signal, reason=reason,
        date=rows[-1][0], source=meta["source"], stale=False,
        series=[round(c, 4) for c in closes[-60:]],
    )


def overall(items):
    counts = {s: sum(1 for i in items if i["signal"] == s) for s in ("green", "yellow", "red")}
    n = len(items)
    majority = n // 2 + 1
    if counts["red"] >= majority:
        sig, label = "red", "경계 · 위험 회피 신호가 우세"
    elif counts["green"] >= majority:
        sig, label = "green", "양호 · 위험 선호 신호가 우세"
    else:
        sig, label = "yellow", "주의 · 신호가 엇갈림"
    return dict(signal=sig, label=label, **counts)


def synthetic_rows(base, drift, n=130):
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

    fake = dict(dxy=(27, 0.0008), us10y=(4.2, 0.001), copper=(30, -0.001),
                gold=(3900, 0.0015), wti=(68, -0.0002), vix=(17, 0.002), kospi=(3900, 0.0012))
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
            print(f"[ok]   {ind['key']:7s} {item['value']:>10} {item['signal']:6s} ({meta['source']}, {item['date']})")
        except Exception as e:  # noqa: BLE001
            print(f"[fail] {ind['key']}: {e}", file=sys.stderr)
            failed.append(ind["key"])
            if ind["key"] in prev_items:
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
        rules=dict(vixYellow=VIX_YELLOW, vixRed=VIX_RED),
    )
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"저장: {args.out} · 종합 {data['overall']['signal']} · 실패 {failed or '없음'}")


if __name__ == "__main__":
    main()
