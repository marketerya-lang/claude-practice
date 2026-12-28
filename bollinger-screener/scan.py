#!/usr/bin/env python3
"""볼린저밴드 하단 이탈 종목 검색기 (한국투자증권 KIS Open API).

코스피·코스닥 보통주 전 종목의 일봉을 받아, 당일 캔들 몸통(시가와 현재가)이
볼린저밴드(15일, 2배) 하단선 아래로 모두 나간 종목을 찾아 data.json 으로 저장한다.
표준 라이브러리만 사용한다.

환경변수(깃허브 저장소 Secrets):
  KIS_APP_KEY, KIS_APP_SECRET   한국투자증권 실전투자 앱키·시크릿 (조회만 사용, 주문 기능 없음)
선택 환경변수:
  WAIT_UNTIL=15:00   이 시각(한국시간)까지 기다렸다가 검색 시작
  FORCE=1            휴장일·장 시작 전이어도 마지막 거래일 기준으로 결과를 저장 (시험용)

사용법:
  python3 scan.py --out out/data.json [--prev prev.json]
  python3 scan.py --selftest          # 네트워크 없이 계산 로직 점검
"""
import argparse
import io
import json
import math
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
BASE = "https://openapi.koreainvestment.com:9443"
MASTER_URL = "https://new.real.download.dws.co.kr/common/master/{}_code.mst.zip"
APP_KEY = os.environ.get("KIS_APP_KEY", "").strip()
APP_SECRET = os.environ.get("KIS_APP_SECRET", "").strip()

PERIOD, MULT = 15, 2.0
CALLS_PER_SEC = 12        # 공식 한도(초당 20건 안팎)보다 여유 있게
WORKERS = 8
HISTORY_DAYS = 20

# 종목 마스터 파일 뒷부분(고정폭)의 필드 폭 — 한국투자증권 공식 샘플(stocks_info) 기준
KOSPI_TAIL = 228
KOSPI_WIDTHS = [2, 1, 4, 4, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
                1, 9, 5, 5, 1, 1, 1, 2, 1, 1, 1, 2, 2, 2, 3, 1, 3, 12, 12, 8, 15, 21, 2, 7, 1, 1, 1, 1, 1, 9,
                9, 9, 5, 9, 8, 9, 3, 1, 1, 1]
KOSPI_IDX = dict(group=0, etp=12, spac=19, base=31, halt=34, clearing=35, admin=36, warn=37, pref=54)
KOSDAQ_TAIL = 222
KOSDAQ_WIDTHS = [2, 1, 4, 4, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 9, 5, 5, 1,
                 1, 1, 2, 1, 1, 1, 2, 2, 2, 3, 1, 3, 12, 12, 8, 15, 21, 2, 7, 1, 1, 1, 1, 9, 9, 9, 5, 9, 8, 9,
                 3, 1, 1, 1]
KOSDAQ_IDX = dict(group=0, etp=8, spac=14, base=26, halt=29, clearing=30, admin=31, warn=32, pref=49)


# ---------- 종목 목록 ----------
def parse_master(text, tail, widths, idx, market):
    """마스터 파일 → (종목 목록, 제외 사유별 개수)."""
    stocks, excluded = [], {}

    def skip(reason):
        excluded[reason] = excluded.get(reason, 0) + 1

    tail -= 1                      # 공식 샘플의 폭은 줄바꿈 1글자를 포함한 값
    for row in text.splitlines():
        if len(row) <= tail:
            continue
        head, rest = row[:-tail], row[-tail:]
        code, name = head[0:9].strip(), head[21:].strip()
        f, pos = [], 0
        for w in widths:
            f.append(rest[pos:pos + w].strip())
            pos += w
        g = lambda k: f[idx[k]]  # noqa: E731
        if g("group") != "ST" or len(code) != 6:
            skip("ETF·ETN·리츠 등 주권 아님")
        elif g("spac") == "Y":
            skip("스팩")
        elif g("pref") not in ("", "0"):
            skip("우선주")
        elif g("halt") == "Y":
            skip("거래정지")
        elif g("clearing") == "Y":
            skip("정리매매")
        elif g("admin") == "Y":
            skip("관리종목")
        elif g("warn") in ("02", "03"):
            skip("투자경고·위험")
        else:
            stocks.append(dict(code=code, name=name, market=market))
    return stocks, excluded


def load_universe():
    stocks, excluded = [], {}
    for key, tail, widths, idx, market in (("kospi", KOSPI_TAIL, KOSPI_WIDTHS, KOSPI_IDX, "코스피"),
                                           ("kosdaq", KOSDAQ_TAIL, KOSDAQ_WIDTHS, KOSDAQ_IDX, "코스닥")):
        with urllib.request.urlopen(MASTER_URL.format(key), timeout=60) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        text = z.read(z.namelist()[0]).decode("cp949", "replace")
        s, e = parse_master(text, tail, widths, idx, market)
        print(f"[목록] {market}: 대상 {len(s)}종목, 제외 {sum(e.values())}종목")
        stocks += s
        for k, v in e.items():
            excluded[k] = excluded.get(k, 0) + v
    return stocks, excluded


# ---------- KIS API ----------
def get_token():
    body = json.dumps(dict(grant_type="client_credentials", appkey=APP_KEY, appsecret=APP_SECRET)).encode()
    req = urllib.request.Request(BASE + "/oauth2/tokenP", data=body,
                                 headers={"content-type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["access_token"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"토큰 발급 실패: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:200]}") from None


_lock, _next = threading.Lock(), [0.0]


def _throttle():
    with _lock:
        now = time.monotonic()
        wait = _next[0] - now
        _next[0] = max(now, _next[0]) + 1.0 / CALLS_PER_SEC
    if wait > 0:
        time.sleep(wait)


def fetch_daily(token, code, start, end):
    """일봉(수정주가) 목록을 오래된 날짜 순으로 반환: [(날짜, 시가, 종가, 거래량, 거래대금)]."""
    url = BASE + "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice?" + urllib.parse.urlencode(dict(
        FID_COND_MRKT_DIV_CODE="J", FID_INPUT_ISCD=code, FID_INPUT_DATE_1=start, FID_INPUT_DATE_2=end,
        FID_PERIOD_DIV_CODE="D", FID_ORG_ADJ_PRC="0"))
    headers = {"content-type": "application/json; charset=utf-8", "authorization": "Bearer " + token,
               "appkey": APP_KEY, "appsecret": APP_SECRET, "tr_id": "FHKST03010100", "custtype": "P"}
    last = None
    for attempt in range(5):
        _throttle()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                j = json.loads(r.read())
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            last = f"HTTP {e.code} {txt[:120]}"
            if "EGW00201" in txt or e.code in (429, 500, 502, 503):
                time.sleep(0.5 * (attempt + 1))   # 호출량 초과·일시 오류 → 잠시 쉬고 재시도
                continue
            raise RuntimeError(last) from None
        except (urllib.error.URLError, TimeoutError) as e:
            last = f"연결 오류: {e}"
            time.sleep(0.5 * (attempt + 1))
            continue
        if j.get("rt_cd") != "0":
            last = f"{j.get('msg_cd')} {j.get('msg1')}"
            if j.get("msg_cd") == "EGW00201":
                time.sleep(0.5 * (attempt + 1))
                continue
            raise RuntimeError(last)
        bars = []
        for o in j.get("output2") or []:
            try:
                op, cl = float(o["stck_oprc"]), float(o["stck_clpr"])
                if op > 0 and cl > 0:
                    bars.append((o["stck_bsop_date"], op, cl, int(o.get("acml_vol") or 0),
                                 int(o.get("acml_tr_pbmn") or 0)))
            except (KeyError, ValueError, TypeError):
                continue
        return sorted(bars)
    raise RuntimeError(last or "재시도 초과")


# ---------- 판정 ----------
def evaluate(bars):
    """마지막 봉 기준 볼린저밴드(PERIOD, MULT)와 하단 이탈 여부. 봉이 모자라면 None."""
    if len(bars) < PERIOD:
        return None
    closes = [b[2] for b in bars[-PERIOD:]]
    mid = sum(closes) / PERIOD
    sd = math.sqrt(sum((c - mid) ** 2 for c in closes) / PERIOD)   # HTS와 같은 모표준편차
    lower, upper = mid - MULT * sd, mid + MULT * sd
    date, op, cl, vol, amt = bars[-1]
    prev = bars[-2][2] if len(bars) > 1 else cl
    body_top = max(op, cl)
    return dict(date=date, open=op, price=cl, lower=round(lower, 2), mid=round(mid, 2), upper=round(upper, 2),
                hit=body_top < lower, gapPct=round((body_top / lower - 1) * 100, 2) if lower > 0 else 0,
                chgPct=round((cl / prev - 1) * 100, 2) if prev else 0, volume=vol, amount=amt)


def selftest():
    flat = [(f"202612{d:02d}", 1000, 1000 + (d % 3) * 5, 1, 1) for d in range(1, 15)]
    crash = flat + [("20261215", 900, 880, 1, 1)]          # 시가·종가 모두 급락 → 이탈
    wick = flat + [("20261215", 1005, 880, 1, 1)]          # 시가는 밴드 안 → 몸통 일부만 이탈
    calm = flat + [("20261215", 1000, 1005, 1, 1)]
    r1, r2, r3 = evaluate(crash), evaluate(wick), evaluate(calm)
    assert r1["hit"] and not r2["hit"] and not r3["hit"], (r1, r2, r3)
    closes = [b[2] for b in crash]
    mid = sum(closes) / 15
    sd = (sum((c - mid) ** 2 for c in closes) / 15) ** 0.5
    assert abs(r1["lower"] - (mid - 2 * sd)) < 0.01
    assert evaluate(flat[:10]) is None
    assert sum(KOSPI_WIDTHS) <= KOSPI_TAIL and sum(KOSDAQ_WIDTHS) <= KOSDAQ_TAIL
    def line(tail, widths, idx, **kw):
        f = [" " * w for w in widths]
        f[idx["group"]] = "ST"; f[idx["pref"]] = "0"; f[idx["warn"]] = "00"
        for k, v in kw.items():
            f[idx[k]] = v.ljust(widths[idx[k]])
        t = "".join(f)
        return "005930".ljust(9) + "KR7005930003" + "삼성전자".ljust(40) + t.ljust(tail - 1) + "\r\n"
    for tail, widths, idx in ((KOSPI_TAIL, KOSPI_WIDTHS, KOSPI_IDX), (KOSDAQ_TAIL, KOSDAQ_WIDTHS, KOSDAQ_IDX)):
        ok, _ = parse_master(line(tail, widths, idx), tail, widths, idx, "x")
        assert len(ok) == 1 and ok[0]["code"] == "005930" and ok[0]["name"] == "삼성전자", ok
        for kw in (dict(group="EF"), dict(spac="Y"), dict(pref="1"), dict(halt="Y"), dict(admin="Y"),
                   dict(warn="02"), dict(clearing="Y")):
            ok, ex = parse_master(line(tail, widths, idx, **kw), tail, widths, idx, "x")
            assert not ok and ex, kw
    print("selftest 통과")


# ---------- 실행 ----------
def wait_until(hhmm):
    h, m = map(int, hhmm.split(":"))
    now = datetime.now(KST)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    secs = (target - now).total_seconds()
    if secs > 0:
        print(f"[대기] {hhmm}까지 {secs / 60:.1f}분 기다립니다.")
        time.sleep(secs)
    else:
        print(f"[대기] 이미 {hhmm}을 지나 바로 시작합니다. ({now:%H:%M})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--prev")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not (APP_KEY and APP_SECRET):
        print("KIS_APP_KEY / KIS_APP_SECRET 이 없어 건너뜁니다. (저장소 Secrets 에 넣어 주세요)")
        return

    stocks, excluded = load_universe()
    token = get_token()
    if os.environ.get("WAIT_UNTIL"):
        wait_until(os.environ["WAIT_UNTIL"])

    started = datetime.now(KST)
    today = started.strftime("%Y%m%d")
    start = (started - timedelta(days=45)).strftime("%Y%m%d")
    results, errors = [], []

    def work(s):
        try:
            return s, evaluate(fetch_daily(token, s["code"], start, today)), None
        except Exception as e:  # noqa: BLE001
            return s, None, str(e)

    with ThreadPoolExecutor(WORKERS) as ex:
        for s, r, err in ex.map(work, stocks):
            if err:
                errors.append(f"{s['code']} {err}")
            elif r:
                results.append(dict(s, **r))
    finished = datetime.now(KST)
    print(f"[검색] {len(results)}종목 완료, 오류 {len(errors)}건, {(finished - started).total_seconds():.0f}초")
    for e in errors[:5]:
        print("  오류 예:", e[:160], file=sys.stderr)
    if not results:
        print("받은 데이터가 없어 저장하지 않습니다.", file=sys.stderr)
        sys.exit(1)

    dates = {}
    for r in results:
        dates[r["date"]] = dates.get(r["date"], 0) + 1
    bar_date = max(dates, key=dates.get)            # 대부분 종목의 마지막 봉 날짜
    live = bar_date == today
    if not live and os.environ.get("FORCE") != "1":
        print(f"오늘({today}) 봉이 없습니다(휴장일 또는 장 시작 전). 마지막 거래일 {bar_date} — 저장하지 않습니다.")
        return
    traded = [r for r in results if r["date"] == bar_date]
    hits = sorted((r for r in traded if r["hit"]), key=lambda r: r["gapPct"])
    keep = ("code", "name", "market", "open", "price", "lower", "mid", "gapPct", "chgPct", "volume", "amount")
    run = dict(
        date=f"{bar_date[:4]}-{bar_date[4:6]}-{bar_date[6:]}",
        scannedAt=started.isoformat(timespec="seconds"), finishedAt=finished.isoformat(timespec="seconds"),
        live=live, scanned=len(traded), noTrade=len(results) - len(traded), errors=len(errors),
        matched=[{k: r[k] for k in keep} for r in hits],
    )
    history = []
    if args.prev:
        try:
            with open(args.prev, encoding="utf-8") as f:
                history = [h for h in json.load(f).get("runs", []) if h.get("date") != run["date"]]
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 이전 결과 없음: {e}", file=sys.stderr)
    data = dict(updated=finished.isoformat(timespec="seconds"), period=PERIOD, mult=MULT,
                excluded=excluded, runs=([run] + history)[:HISTORY_DAYS])
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"저장: {args.out} · {run['date']} · 검색 {run['scanned']}종목 중 {len(hits)}종목 이탈")


if __name__ == "__main__":
    main()
