#!/usr/bin/env python3
"""볼린저밴드 하단 이탈 종목 검색기 (한국투자증권 KIS Open API).

코스피·코스닥 보통주 전 종목의 일봉을 받아, 당일 캔들 몸통(시가와 현재가)이
볼린저밴드(15일, 2배) 하단선 아래로 모두 나간 종목을 찾아 본인 텔레그램으로만 보낸다.
표준 라이브러리만 사용한다.

※ 한국투자증권 시세는 본인 투자 목적으로만 쓸 수 있고 제3자 제공·공개 배포가 금지되어 있다.
   그래서 결과를 저장소·웹페이지·실행 로그 어디에도 남기지 않는다. (로그에는 종목 수만 찍는다)

환경변수(깃허브 저장소 Secrets):
  KIS_APP_KEY, KIS_APP_SECRET   한국투자증권 실전투자 앱키·시크릿 (조회만 사용, 주문 기능 없음)
  TELEGRAM_BOT_TOKEN            내 텔레그램 봇 토큰
  TELEGRAM_CHAT_ID              결과를 받을 내 텔레그램 대화 ID (숫자)
선택 환경변수:
  WAIT_UNTIL=15:00   판정 시각(한국시간). 과거 종가를 미리 받아 두고, 이 시각에 현재가를 받아 판정
  FORCE=1            휴장일·장 시작 전이어도 마지막 거래일 기준으로 결과를 보냄 (시험용)

동작 순서:
  1) 준비: 종목별 일봉을 받아 과거 14일 종가를 모은다 (느림 — 종목당 1회 조회)
  2) WAIT_UNTIL 까지 대기
  3) 판정: 30종목씩 묶어 현재가·시가를 받아(빠름) 볼린저밴드 하단 이탈 여부를 계산
  4) 텔레그램 전송

사용법:
  python3 scan.py                     # 검색 후 텔레그램 전송
  python3 scan.py --selftest          # 네트워크 없이 계산 로직 점검
"""
import argparse
import http.client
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
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

PERIOD, MULT = 15, 2.0
CALLS_PER_SEC = 3         # 시작 속도. 실제 속도는 아래에서 자동 조절
WORKERS = 8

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
    last = None
    for attempt in range(3):
        req = urllib.request.Request(BASE + "/oauth2/tokenP", data=body,
                                     headers={"content-type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read())["access_token"]
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")[:200]
            if "EGW00133" in txt and attempt < 2:      # 토큰 발급은 1분에 1회 제한 → 기다렸다 재시도
                print("[토큰] 1분당 1회 제한에 걸려 65초 뒤 다시 시도합니다.", file=sys.stderr)
                time.sleep(65)
                continue
            raise RuntimeError(f"한국투자증권 토큰 발급 실패: HTTP {e.code} {txt}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            print(f"[토큰] 한국투자증권 서버 연결 실패({attempt + 1}/3): {e}", file=sys.stderr)
            time.sleep(5)
    raise RuntimeError(f"한국투자증권 서버(openapi.koreainvestment.com:9443)에 연결하지 못했습니다: {last}")


# 호출 속도는 스스로 조절한다: '초당 거래건수 초과'가 나오면 늦추고, 한동안 문제없으면 조금씩 올린다.
# (한도는 계좌마다 다르고, API를 막 신청한 계좌는 며칠간 더 낮게 걸린다.)
_lock, _next, _rate, _ok, _cut = threading.Lock(), [0.0], [float(CALLS_PER_SEC)], [0], [0.0]
RATE_MIN, RATE_MAX = 2.5, 16.0


def _throttle():
    with _lock:
        now = time.monotonic()
        wait = _next[0] - now
        _next[0] = max(now, _next[0]) + 1.0 / _rate[0]
    if wait > 0:
        time.sleep(wait)


def _rate_limited():
    with _lock:
        now = time.monotonic()
        if now - _cut[0] > 2.0:           # 동시에 터진 오류 여러 건은 한 번만 반영
            _cut[0] = now
            _rate[0] = max(RATE_MIN, _rate[0] * 0.8)
            _next[0] = max(_next[0], now + 1.0)   # 모두 1초 쉬고 다시 시작
        _ok[0] = 0


def _succeeded():
    with _lock:
        _ok[0] += 1
        if _ok[0] >= 40:
            _ok[0] = 0
            _rate[0] = min(RATE_MAX, _rate[0] + 0.3)


def _kis_get(token, path, tr_id, params):
    """KIS GET 호출 공통부: 속도 조절·재시도 후 JSON 반환."""
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    headers = {"content-type": "application/json; charset=utf-8", "authorization": "Bearer " + token,
               "appkey": APP_KEY, "appsecret": APP_SECRET, "tr_id": tr_id, "custtype": "P"}
    last = None
    for attempt in range(10):
        _throttle()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                j = json.loads(r.read())
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            last = f"HTTP {e.code} {txt[:120]}"
            if "EGW00201" in txt or e.code == 429:
                _rate_limited()                   # 호출량 초과 → 전체 속도를 늦추고 재시도
                continue
            if e.code in (500, 502, 503):
                time.sleep(0.5 * (attempt + 1))   # 일시 오류 → 잠시 쉬고 재시도
                continue
            raise RuntimeError(last) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
            last = f"연결 오류: {e}"                # 서버가 응답 없이 끊은 경우 포함
            time.sleep(0.5 * (attempt + 1))
            continue
        if j.get("rt_cd") != "0":
            last = f"{j.get('msg_cd')} {j.get('msg1')}"
            if j.get("msg_cd") == "EGW00201":
                _rate_limited()
                continue
            raise RuntimeError(last)
        _succeeded()
        return j
    raise RuntimeError(last or "재시도 초과")


def fetch_daily(token, code, start, end):
    """일봉(수정주가) 목록을 오래된 날짜 순으로 반환: [(날짜, 시가, 종가, 거래량, 거래대금)]."""
    j = _kis_get(token, "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice", "FHKST03010100", dict(
        FID_COND_MRKT_DIV_CODE="J", FID_INPUT_ISCD=code, FID_INPUT_DATE_1=start, FID_INPUT_DATE_2=end,
        FID_PERIOD_DIV_CODE="D", FID_ORG_ADJ_PRC="0"))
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


MULTI = 30   # 관심종목(멀티종목) 시세조회는 한 번에 30종목까지


def fetch_quotes(token, codes):
    """여러 종목의 현재 시세를 한 번에: {코드: (시가, 현재가, 거래량, 거래대금)}. 거래 없는 종목은 빠진다."""
    params = {}
    for n, c in enumerate(codes, 1):
        params[f"FID_COND_MRKT_DIV_CODE_{n}"] = "J"
        params[f"FID_INPUT_ISCD_{n}"] = c
    j = _kis_get(token, "/uapi/domestic-stock/v1/quotations/intstock-multprice", "FHKST11300006", params)
    out = {}
    for o in j.get("output") or []:
        try:
            op, pr, vol = float(o["inter2_oprc"]), float(o["inter2_prpr"]), int(o.get("acml_vol") or 0)
            if op > 0 and pr > 0 and vol > 0:
                out[o["inter_shrn_iscd"]] = (op, pr, vol, int(o.get("acml_tr_pbmn") or 0))
        except (KeyError, ValueError, TypeError):
            continue
    return out


def fetch_strength(token, code):
    """당일 체결강도(매수체결량 ÷ 매도체결량 × 100). 못 받으면 None."""
    j = _kis_get(token, "/uapi/domestic-stock/v1/quotations/inquire-ccnl", "FHKST01010300",
                 dict(FID_COND_MRKT_DIV_CODE="J", FID_INPUT_ISCD=code))
    for o in j.get("output") or []:
        try:
            return float(o["tday_rltv"])
        except (KeyError, ValueError, TypeError):
            continue
    return None


# ---------- 판정 ----------
def evaluate(hist, day):
    """hist: 판정일 이전 일봉들, day: 판정일의 (날짜, 시가, 현재가, 거래량, 거래대금). 봉이 모자라면 None."""
    if len(hist) < PERIOD - 1:
        return None
    date, op, cl, vol, amt = day
    closes = [b[2] for b in hist[-(PERIOD - 1):]] + [cl]
    mid = sum(closes) / PERIOD
    sd = math.sqrt(sum((c - mid) ** 2 for c in closes) / PERIOD)   # HTS와 같은 모표준편차
    lower, upper = mid - MULT * sd, mid + MULT * sd
    prev = hist[-1][2]
    body_top = max(op, cl)
    return dict(date=date, open=op, price=cl, lower=round(lower, 2), mid=round(mid, 2), upper=round(upper, 2),
                hit=body_top < lower, gapPct=round((body_top / lower - 1) * 100, 2) if lower > 0 else 0,
                chgPct=round((cl / prev - 1) * 100, 2) if prev else 0, volume=vol, amount=amt)


def rank_key(r):
    """정렬 기준: 이탈폭 큰 순(더 음수일수록 앞), 이탈폭이 같으면 체결강도 높은 순."""
    st = r.get("strength")
    return (r["gapPct"], st is None, -(st or 0))


def selftest():
    flat = [(f"202612{d:02d}", 1000, 1000 + (d % 3) * 5, 1, 1) for d in range(1, 15)]
    crash = ("20261215", 900, 880, 1, 1)          # 시가·종가 모두 급락 → 이탈
    wick = ("20261215", 1005, 880, 1, 1)          # 시가는 밴드 안 → 몸통 일부만 이탈
    calm = ("20261215", 1000, 1005, 1, 1)
    r1, r2, r3 = evaluate(flat, crash), evaluate(flat, wick), evaluate(flat, calm)
    assert r1["hit"] and not r2["hit"] and not r3["hit"], (r1, r2, r3)
    closes = [b[2] for b in flat] + [880]
    mid = sum(closes) / 15
    sd = (sum((c - mid) ** 2 for c in closes) / 15) ** 0.5
    assert abs(r1["lower"] - (mid - 2 * sd)) < 0.01
    assert evaluate(flat[:10], crash) is None
    assert evaluate(flat + [("20261214x", 1, 1, 1, 1)] * 0 + flat, crash)["lower"] == r1["lower"]   # 최근 14개만 사용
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
    now = datetime.now(KST)
    hit = dict(code="123456", name="가상<전자>", market="코스피", open=9800, price=9500, lower=10250.5,
               gapPct=-4.39, chgPct=-6.1, amount=5.2e9)
    one = build_messages("20261229", now, now, True, 2431, 0, [hit])
    assert len(one) == 1 and "가상&lt;전자&gt;" in one[0] and "1종목" in one[0] and "조회 실패" in one[0]
    two = build_messages("20261229", now, now, True, 2431, 0, [dict(hit, strength=132.5), dict(hit, strength=None)])
    assert "같으면 체결강도 순" in two[0] and "체결강도 132.5" in two[0] and "체결강도 -" in two[0]
    order = sorted([dict(n=1, gapPct=-1.0, strength=80), dict(n=2, gapPct=-3.0, strength=50),
                    dict(n=3, gapPct=-1.0, strength=120), dict(n=4, gapPct=-1.0, strength=None)], key=rank_key)
    assert [r["n"] for r in order] == [2, 3, 1, 4], order
    many = build_messages("20261229", now, now, False, 2431, 3, [hit] * 60)
    assert len(many) > 1 and all(len(m) <= 4096 for m in many)
    assert "없습니다" in build_messages("20261229", now, now, True, 2431, 0, [])[0]
    print("selftest 통과")


# ---------- 텔레그램 ----------
def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _eok(v):
    return f"{v / 1e8:,.0f}억" if v >= 1e9 else f"{v / 1e8:,.1f}억"


def build_messages(date, started, finished, live, scanned, errors, hits, stale=0):
    """텔레그램 한 통(4096자) 제한에 맞춰 나눈 메시지 목록."""
    head = (f"📉 <b>볼린저밴드({PERIOD}, {MULT:g}) 하단 이탈</b>\n"
            f"{date[:4]}-{date[4:6]}-{date[6:]} · {started:%H:%M}~{finished:%H:%M} 검색 · 대상 {scanned:,}종목\n")
    if not live:
        head += "⚠️ 장중 검색이 아닌 종가 기준 결과입니다.\n"
    if stale:
        head += f"⚠️ {stale:,}종목은 현재가 일괄조회가 안 돼 준비 단계(판정 시각 이전) 가격으로 판정했습니다.\n"
    if errors:
        head += f"⚠️ 조회 실패 {errors}종목\n"
    if not hits:
        return [head + "\n조건에 맞는 종목이 없습니다."]
    ranked = any(r.get("strength") is not None for r in hits)
    head += f"<b>{len(hits)}종목</b> ({'이탈폭 큰 순, 같으면 체결강도 순' if ranked else '이탈폭 큰 순 · 체결강도 조회 실패'})\n"
    blocks = []
    for n, r in enumerate(hits, 1):
        url = f"https://m.stock.naver.com/domestic/stock/{r['code']}/total"
        blocks.append(
            f"\n{n}. <a href=\"{url}\">{_esc(r['name'])}</a> <code>{r['code']}</code> {r['market']}\n"
            f"   이탈폭 {r['gapPct']:.2f}% · "
            f"체결강도 {('%.1f' % r['strength']) if r.get('strength') is not None else '-'}\n"
            f"   현재가 {r['price']:,.0f}원 ({r['chgPct']:+.2f}%) · "
            f"시가 {r['open']:,.0f} · 하단선 {r['lower']:,.0f} · 거래대금 {_eok(r['amount'])}\n")
    msgs, cur = [], head
    for b in blocks:
        if len(cur) + len(b) > 3800:
            msgs.append(cur)
            cur = ""
        cur += b
    msgs.append(cur + "\n조건 검색 결과일 뿐이며 매수 추천이 아닙니다.")
    return msgs


def send_telegram(text):
    body = json.dumps(dict(chat_id=TG_CHAT, text=text, parse_mode="HTML",
                           disable_web_page_preview=True)).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data=body,
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            json.loads(r.read())
    except urllib.error.HTTPError as e:   # 주소에 토큰이 들어 있으므로 주소는 로그에 남기지 않는다
        raise RuntimeError(f"텔레그램 전송 실패: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:160]}") from None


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
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    missing = [n for n, v in (("KIS_APP_KEY", APP_KEY), ("KIS_APP_SECRET", APP_SECRET),
                              ("TELEGRAM_BOT_TOKEN", TG_TOKEN), ("TELEGRAM_CHAT_ID", TG_CHAT)) if not v]
    if missing:
        print("아직 설정되지 않은 값이 있어 건너뜁니다: " + ", ".join(missing))
        return
    try:
        run()
    except Exception as e:  # noqa: BLE001
        print(f"실패: {e}", file=sys.stderr)
        try:
            send_telegram("⚠️ 볼린저 검색기 실행 실패\n" + _esc(str(e))[:500])
        except Exception as e2:  # noqa: BLE001
            print(e2, file=sys.stderr)
        sys.exit(1)


def run():
    stocks, excluded = load_universe()
    token = get_token()
    force = os.environ.get("FORCE") == "1"
    begun = datetime.now(KST)
    today = begun.strftime("%Y%m%d")
    start = (begun - timedelta(days=45)).strftime("%Y%m%d")

    # 1) 준비: 종목별 일봉 (과거 종가)
    bars_by, errors = {}, []

    def work(s):
        try:
            return s, fetch_daily(token, s["code"], start, today), None
        except Exception as e:  # noqa: BLE001
            return s, None, str(e)

    with ThreadPoolExecutor(WORKERS) as ex:
        for s, bars, err in ex.map(work, stocks):
            if err:
                errors.append(f"{s['code']} {err}")
            elif bars:
                bars_by[s["code"]] = bars
    took = (datetime.now(KST) - begun).total_seconds()
    print(f"[준비] 일봉 {len(bars_by)}종목, 오류 {len(errors)}건, {took:.0f}초, 속도 초당 {_rate[0]:.1f}건")
    for e in errors[:5]:
        print("  오류 예:", e[:160], file=sys.stderr)
    if not bars_by:
        raise RuntimeError("시세를 한 종목도 받지 못했습니다. " + (errors[0][:200] if errors else ""))

    dates = {}
    for bars in bars_by.values():
        dates[bars[-1][0]] = dates.get(bars[-1][0], 0) + 1
    last_date = max(dates, key=dates.get)            # 대부분 종목의 마지막 봉 날짜
    live = last_date == today
    if not live and not force:
        print(f"오늘({today}) 봉이 없습니다(휴장일 또는 장 시작 전). 마지막 거래일 {last_date} — 보내지 않습니다.")
        return
    day = today if live else last_date

    # 2) 판정 시각까지 대기
    if live and os.environ.get("WAIT_UNTIL"):
        wait_until(os.environ["WAIT_UNTIL"])

    # 3) 판정: 현재가 일괄조회
    started = datetime.now(KST)
    codes = list(bars_by)
    chunks = [codes[i:i + MULTI] for i in range(0, len(codes), MULTI)]
    quotes, qfail = {}, 0

    def qwork(chunk):
        try:
            return fetch_quotes(token, chunk), None
        except Exception as e:  # noqa: BLE001
            return {}, str(e)

    with ThreadPoolExecutor(4) as ex:
        for got, err in ex.map(qwork, chunks):
            quotes.update(got)
            if err:
                qfail += 1
                if qfail <= 3:
                    print("  일괄조회 오류 예:", err[:160], file=sys.stderr)
    finished = datetime.now(KST)
    print(f"[판정] 현재가 일괄조회 {len(quotes)}종목 (묶음 {len(chunks)}개 중 실패 {qfail}개), "
          f"{(finished - started).total_seconds():.0f}초")

    fallback = qfail > 0 or len(quotes) < len(codes) * 0.5   # 일괄조회가 통째로 안 된 경우 포함
    name_of = {s["code"]: s for s in stocks}
    results, stale, no_trade = [], 0, 0
    for code, bars in bars_by.items():
        hist = [b for b in bars if b[0] < day]
        daybar = next((b for b in bars if b[0] == day), None)
        q = quotes.get(code)
        if q:
            cur = (day, q[0], q[1], q[2], q[3])
        elif daybar and daybar[3] > 0 and fallback:   # 일괄조회 실패분만 준비 단계 가격으로 대신한다
            cur, stale = daybar, stale + 1
        else:
            no_trade += 1                              # 당일 거래 없음
            continue
        r = evaluate(hist, cur)
        if r:
            results.append(dict(name_of[code], **r))
    hits = sorted((r for r in results if r["hit"]), key=lambda r: r["gapPct"])

    # 이탈 종목만 체결강도를 받는다. 정렬은 이탈폭 큰 순, 이탈폭이 같으면 체결강도 높은 순.
    def swork(r):
        try:
            return fetch_strength(token, r["code"])
        except Exception:  # noqa: BLE001
            return None

    with ThreadPoolExecutor(4) as ex:
        for r, st in zip(hits, ex.map(swork, hits)):
            r["strength"] = st
    got = sum(1 for r in hits if r["strength"] is not None)
    hits.sort(key=rank_key)
    finished = datetime.now(KST)
    print(f"[체결강도] 이탈 {len(hits)}종목 중 {got}종목 조회")
    msgs = build_messages(day, started, finished, live, len(results), len(errors), hits, stale)
    for m in msgs:
        send_telegram(m)
        time.sleep(1)
    print(f"전송 완료: {day} · 판정 {len(results)}종목 · 이탈 {len(hits)}종목 · 거래없음 {no_trade} · "
          f"준비가격 대체 {stale} · 메시지 {len(msgs)}통")


if __name__ == "__main__":
    main()
