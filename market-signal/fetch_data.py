#!/usr/bin/env python3
"""시장 신호등 데이터 수집기.

7개 지표의 일별 종가를 받아 20일·60일 이동평균과 신호(초록/노랑/빨강)를 계산해
data.json 으로 저장한다. 표준 라이브러리만 사용한다.

사용법:
  python3 fetch_data.py --out out/data.json [--prev prev.json]
  python3 fetch_data.py --selftest --out sample.json   # 네트워크 없이 가짜 데이터로 점검
"""
import argparse
import csv
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")

# polarity: 지표가 오를 때 시장(주식)에 주는 의미
#   "up_bad"  = 오르면 부담(빨강), 내리면 우호(초록)
#   "up_good" = 오르면 우호(초록), 내리면 부담(빨강)
#   "level"   = 추세가 아니라 절대 수준으로 판정 (VIX)
INDICATORS = [
    dict(key="dxy", name="달러인덱스", unit="", digits=2, polarity="up_bad",
         yahoo="DX-Y.NYB", stooq=["dx.f"], fred=None,
         up="달러 강세 · 위험자산·외국인 수급에 부담", down="달러 약세 · 위험자산에 우호적"),
    dict(key="us10y", name="미 10년물 국채금리", unit="%", digits=3, polarity="up_bad",
         yahoo="^TNX", stooq=["10usy.b", "10yusy.b"], fred="DGS10",
         up="금리 상승 · 성장주·밸류에이션에 부담", down="금리 하락 · 밸류에이션에 우호적"),
    dict(key="copper", name="국제 구리", unit="$/lb", digits=3, polarity="up_good",
         yahoo="HG=F", stooq=["hg.f"], fred=None,
         up="구리 상승 · 경기 기대 양호", down="구리 하락 · 경기 둔화 우려"),
    dict(key="gold", name="국제 금", unit="$/oz", digits=1, polarity="up_bad",
         yahoo="GC=F", stooq=["gc.f"], fred=None,
         up="금 상승 · 안전자산 선호 강함", down="금 하락 · 안전자산 선호 약함"),
    dict(key="wti", name="WTI 원유", unit="$/bbl", digits=2, polarity="up_bad",
         yahoo="CL=F", stooq=["cl.f"], fred="DCOILWTICO",
         up="유가 상승 · 물가·금리에 부담", down="유가 하락 · 물가 부담 완화"),
    dict(key="vix", name="VIX 변동성지수", unit="", digits=2, polarity="level",
         yahoo="^VIX", stooq=["^vix", "vi.f"], fred="VIXCLS",
         up="", down=""),
    dict(key="kospi", name="코스피", unit="", digits=2, polarity="up_good",
         yahoo="^KS11", stooq=["^kospi"], fred=None,
         up="코스피 상승 추세", down="코스피 하락 추세"),
]

VIX_YELLOW = 20.0
VIX_RED = 30.0


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def from_yahoo(sym):
    """[(date, close)], 최신가 포함. 실패 시 예외."""
    last_err = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/"
               f"{urllib.parse.quote(sym)}?range=6mo&interval=1d")
        try:
            j = json.loads(http_get(url))
            res = j["chart"]["result"][0]
            ts = res["timestamp"]
            closes = res["indicators"]["quote"][0]["close"]
            rows = []
            for t, c in zip(ts, closes):
                if c is None or not math.isfinite(c):
                    continue
                d = datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
                rows.append((d, float(c)))
            meta = res.get("meta", {})
            live = meta.get("regularMarketPrice")
            live_t = meta.get("regularMarketTime")
            if rows and live and math.isfinite(live):
                d = datetime.fromtimestamp(live_t or time.time(), timezone.utc).strftime("%Y-%m-%d")
                if rows[-1][0] == d:
                    rows[-1] = (d, float(live))
                elif d > rows[-1][0]:
                    rows.append((d, float(live)))
            if len(rows) < 30:
                raise ValueError(f"행이 너무 적음: {len(rows)}")
            as_of = datetime.fromtimestamp(live_t, timezone.utc).isoformat() if live_t else None
            return rows, as_of
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(1)
    raise last_err


def from_stooq(sym):
    url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(sym)}&i=d"
    text = http_get(url)
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            rows.append((r["Date"], float(r["Close"])))
        except (KeyError, ValueError, TypeError):
            continue
    if len(rows) < 30:
        raise ValueError(f"stooq 데이터 없음: {text[:60]!r}")
    return rows[-130:], None


def from_fred(series):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    text = http_get(url)
    rows = []
    for line in text.splitlines()[1:]:
        parts = line.split(",")
        if len(parts) < 2:
            continue
        try:
            rows.append((parts[0], float(parts[1])))
        except ValueError:
            continue
    if len(rows) < 30:
        raise ValueError("fred 데이터 없음")
    return rows[-130:], None


def fetch_series(ind):
    """(rows, as_of, source) 반환. 모두 실패하면 예외."""
    errors = []
    attempts = [("yahoo", lambda: from_yahoo(ind["yahoo"]))]
    for s in ind["stooq"]:
        attempts.append(("stooq", lambda s=s: from_stooq(s)))
    if ind["fred"]:
        attempts.append(("fred", lambda: from_fred(ind["fred"])))
    for name, fn in attempts:
        try:
            rows, as_of = fn()
            if ind["key"] == "copper" and rows[-1][1] > 50:  # 센트/lb 로 온 경우
                rows = [(d, c / 100.0) for d, c in rows]
            return rows, as_of, name
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {type(e).__name__}: {e}")
    raise RuntimeError("; ".join(errors))


def mean(xs):
    return sum(xs) / len(xs)


def build_item(ind, rows, as_of, source):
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
        key=ind["key"], name=ind["name"], unit=ind["unit"], digits=ind["digits"],
        value=round(value, 4), prev=round(prev, 4), chgPct=round(chg_pct, 2),
        ma20=round(ma20, 4), ma60=round(ma60, 4),
        vsMa20=round((value / ma20 - 1) * 100, 2), vsMa60=round((value / ma60 - 1) * 100, 2),
        trend=trend, signal=signal, reason=reason,
        date=rows[-1][0], asOf=as_of, source=source, stale=False,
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

    prev_items = {}
    if args.prev:
        try:
            with open(args.prev, encoding="utf-8") as f:
                prev_items = {i["key"]: i for i in json.load(f).get("items", [])}
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 직전 데이터 없음: {e}", file=sys.stderr)

    fake = dict(dxy=(100, 0.0008), us10y=(4.2, 0.001), copper=(4.6, -0.001),
                gold=(3900, 0.0015), wti=(68, -0.0002), vix=(17, 0.002), kospi=(3900, 0.0012))
    items, failed = [], []
    for ind in INDICATORS:
        try:
            if args.selftest:
                rows, as_of, source = synthetic_rows(*fake[ind["key"]]), None, "selftest"
            else:
                rows, as_of, source = fetch_series(ind)
            item = build_item(ind, rows, as_of, source)
            print(f"[ok]   {ind['key']:7s} {item['value']:>10} {item['signal']:6s} ({source}, {item['date']})")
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
