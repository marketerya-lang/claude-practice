"""[API 백엔드] fal.ai 이미지 편집 API로 만화 이미지를 만든다. common.generate 가 호출한다.
- 사용자가 자기 API 키를 넣어 쓴다: 환경 변수 FAL_API_KEY(또는 FAL_KEY), 없으면 현재 폴더·상위 폴더의 .env.
- 키는 이 스킬이 파일에 저장하지 않는다. 명령 앞에 `FAL_API_KEY=... python3 convert.py ...` 로 넘긴다.
- 참고 이미지(사진, 캐릭터 시트)는 data URI 로 함께 보낸다. 이미지 수에 따라 사용자 계정에 요금이 청구된다.
"""
import base64, io, json, mimetypes, os, sys, time, urllib.error, urllib.request
from pathlib import Path

MODELS = {  # 이름: (편집 엔드포인트, 해상도 표기 대소문자)
    "nb3": ("google/nano-banana-3/edit", "upper"),          # 여러 참고 이미지(시트)를 잘 따른다
    "flux31": ("blackforestlabs/flux-3.1/edit-image", "lower"),
}
ASPECTS = {"21:9": 21/9, "16:9": 16/9, "3:2": 3/2, "4:3": 4/3, "5:4": 5/4, "1:1": 1.0,
           "4:5": 4/5, "3:4": 3/4, "2:3": 2/3, "9:16": 9/16}


def find_key():
    for name in ("FAL_API_KEY", "FAL_KEY"):
        if os.environ.get(name):
            return os.environ[name].strip()
    for d in [Path.cwd(), *Path.cwd().parents]:
        env = d / ".env"
        if env.is_file():
            for line in env.read_text(encoding="utf-8").splitlines():
                k, _, v = line.partition("=")
                if k.strip() in ("FAL_API_KEY", "FAL_KEY") and v.strip():
                    return v.strip().strip("'\"")
    return None


def nearest_aspect(w, h):
    r = w / h
    return min(ASPECTS, key=lambda k: abs(ASPECTS[k] - r))


def data_uri(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def run(refs, prompt, out, seed=1, w=1248, h=832, model="nb3", resolution="1k", retries=3):
    key = find_key()
    if not key:
        sys.exit("fal.ai API 키가 없습니다. FAL_API_KEY=키 를 명령 앞에 붙이거나 .env 에 넣어 주세요.")
    endpoint, case = MODELS[model]
    body = {"prompt": prompt, "image_urls": [data_uri(r) for r in refs], "aspect_ratio": nearest_aspect(w, h),
            "output_format": "png",
            "resolution": resolution.lower() if case == "lower" else resolution.upper()}
    data = json.dumps(body).encode()
    t0 = time.time()
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(f"https://fal.run/{endpoint}", data=data,
                                     headers={"Authorization": f"Key {key}", "Content-Type": "application/json"})
        try:
            res = json.load(urllib.request.urlopen(req, timeout=600))
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:400].decode("utf-8", "replace")
            if e.code in (401, 403):
                sys.exit(f"API 키가 거절됐습니다({e.code}). 키와 잔액을 확인하세요: {msg}")
            if e.code >= 500 and attempt < retries:
                print(f"서버 오류 {e.code}, 20초 뒤 재시도 ({attempt}/{retries})", flush=True); time.sleep(20); continue
            sys.exit(f"실패 {e.code}: {msg}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    raw = urllib.request.urlopen(res["images"][0]["url"], timeout=300).read()
    from PIL import Image
    Image.open(io.BytesIO(raw)).convert("RGB").save(out, "PNG")
    print(f"saved {out} ({time.time()-t0:.0f}s, fal {model})")
