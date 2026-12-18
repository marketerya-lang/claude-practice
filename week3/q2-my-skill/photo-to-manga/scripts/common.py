"""실사만화만들기 공용: 사진 읽기(HEIC 포함)·크기 계산·스타일 문구·키/몸무게 프로필·백엔드 선택(fal API 또는 내 PC ComfyUI)."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageOps
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except ImportError:
    pass

# ---- 백엔드 ---------------------------------------------------------------
_BACKEND = {"name": "fal", "model": "nb3"}


def add_backend_args(ap):
    ap.add_argument("--backend", choices=["auto", "fal", "comfyui"], default="auto",
                    help="fal=내 fal.ai API 키로 생성(기본 우선), comfyui=내 PC의 ComfyUI. auto는 키가 있으면 fal, 없으면 ComfyUI")
    ap.add_argument("--model", choices=["nb3", "flux31"], default="nb3", help="fal 모델")


def use_backend(a):
    name = a.backend
    if name == "auto":
        import fal_backend
        if fal_backend.find_key():
            name = "fal"
        else:
            import urllib.request
            host = os.environ.get("COMFY_HOST", "http://127.0.0.1:8188")
            try:
                urllib.request.urlopen(host + "/system_stats", timeout=2); name = "comfyui"
            except Exception:
                sys.exit("이미지를 만들 방법이 없습니다. fal.ai API 키를 FAL_API_KEY 로 넘기거나(권장), ComfyUI를 켜 주세요.")
    _BACKEND.update(name=name, model=a.model)
    print(f"백엔드: {name}" + (f" ({a.model})" if name == "fal" else ""))


def pic(n):
    """프롬프트에서 n번째 참고 이미지를 가리키는 말."""
    return f"Picture {n}" if _BACKEND["name"] == "comfyui" else f"image {n}"


def generate(refs, prompt, out, seed, w, h):
    if _BACKEND["name"] == "fal":
        import fal_backend
        fal_backend.run(refs, prompt, out, seed, w, h, model=_BACKEND["model"])
    else:
        import comfy_backend
        comfy_backend.run(refs, prompt, out, seed=seed, w=w, h=h)

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}

STYLES = {
    # 실사 만화(기본): 사진을 따라 그린 듯한 잉크 선화 만화. 얼굴·비율·질감은 사진 그대로,
    # 굵은 검은 외곽선 + 그림자 빗금(해칭) + 평평한 셀 채색. 사용자가 고른 결(2026-12-18).
    "realistic": ("Style: photo-faithful inked graphic-novel illustration, as if traced from the photograph. "
                  "Keep realistic faces, proportions and textures exactly like the photo. Confident black ink outlines "
                  "with varied line weight, fine hatching and crosshatching in the shadows and on ceilings and walls, "
                  "flat cel coloring with natural colors, detailed realistic background. "
                  "Not anime, not cute, no enlarged eyes, no smooth airbrushed shading."),
    # 부드러운 웹툰/애니풍(예전 기본값). 얼굴이 미화돼 실사와 멀어질 수 있다
    "webtoon": ("Style: semi-realistic comic illustration (realistic proportions and faces, clean ink linework, "
                "soft cel shading, rich natural colors, detailed background), like a high-quality webtoon or graphic novel."),
    # 흑백 일본 만화풍: manga-shorts 채널 결과 같다
    "bw": ("Style: detailed Japanese seinen manga, black and white ink with dense crosshatching and grey screentone, "
           "bold clean linework, dramatic shadows, detailed background."),
}
NO_TEXT = "Absolutely no letters, words, speech bubbles, signatures or logos; leave any signs or screens blank."


def size_for(img_size, long_side=1248):
    """사진 비율을 유지한 16의 배수 크기(긴 변 1248)."""
    w, h = img_size
    k = long_side / max(w, h)
    r = lambda v: max(512, int(round(v * k / 16)) * 16)
    return r(w), r(h)


def load(path, crop=None):
    """사진을 열어 회전 보정하고(선택: 비율 crop x0,y0,x1,y1) RGB로 돌려준다."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if crop:
        x0, y0, x1, y1 = crop
        W, H = im.size
        im = im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
    return im


def stage(im, tmp, max_side=1600):
    """ComfyUI 업로드용으로 줄여 저장(4000px HEIC를 그대로 올리지 않는다)."""
    im = im.copy(); im.thumbnail((max_side, max_side))
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    im.save(tmp, "PNG")
    return tmp


def photos(folder):
    return sorted(f for f in os.listdir(folder)
                  if os.path.splitext(f)[1].lower() in EXTS and os.path.isfile(os.path.join(folder, f)))


# ---- 키·몸무게·특징 프로필 ------------------------------------------------
def profiles_path(out):
    return os.path.join(out, "profiles.json")


def load_profiles(out):
    p = profiles_path(out)
    return json.load(open(p)) if os.path.exists(p) else {}


def save_profile(out, name, height=None, weight=None, notes="", sex=""):
    os.makedirs(out, exist_ok=True)
    d = load_profiles(out)
    d[name] = {k: v for k, v in dict(height=height, weight=weight, notes=notes, sex=sex).items() if v not in (None, "")}
    json.dump(d, open(profiles_path(out), "w"), ensure_ascii=False, indent=1)


def build_text(name, pr):
    """키·몸무게·특징을 모델이 따를 수 있는 영어 체형 문장으로 바꾼다.
    숫자만 주면 모델이 무시하므로 BMI로 체형 단어와 어깨·허리·팔다리 굵기 묘사를 붙인다."""
    h, w = pr.get("height"), pr.get("weight")
    parts = []
    if h:
        tall = ("very tall" if h >= 185 else "tall" if h >= 177 else "average height" if h >= 168
                else "slightly short" if h >= 158 else "short")
        parts.append(f"{tall} ({h} cm)")
    if h and w:
        bmi = w / (h / 100) ** 2
        body = ("very slim, thin limbs, narrow shoulders" if bmi < 18.5 else
                "slim, lean build" if bmi < 21 else
                "average build" if bmi < 24 else
                "sturdy, solid build with broad torso and thicker arms and thighs" if bmi < 27 else
                "stocky, heavyset build with a rounded belly, thick arms and thighs, fuller face" if bmi < 30 else
                "large, heavy build with a big round belly, very thick limbs and a full face")
        parts.append(f"{body} ({w} kg, BMI {bmi:.0f})")
    elif w:
        parts.append(f"{w} kg")
    if pr.get("notes"):
        parts.append(pr["notes"])
    return f"{name}: " + "; ".join(parts) + "." if parts else ""


def body_rules(profiles, names):
    """등장 인물 문장 + 키 순서(두 명 이상이면 키 차이를 같은 화면에서 지키라는 문장)."""
    lines = [build_text(n, profiles[n]) for n in names if n in profiles]
    lines = [l for l in lines if l]
    hs = sorted(((profiles[n]["height"], n) for n in names if n in profiles and profiles[n].get("height")), reverse=True)
    if len(hs) >= 2:
        order = " > ".join(f"{n} ({h} cm)" for h, n in hs)
        lines.append(f"Where several of them are visible, keep their relative body size consistent with these heights: {order}.")
    keep = (" These facts change only the bodies. Do not change the composition, camera angle, pose, "
            "setting or background of the first reference image; the location stays exactly as in the photo.")
    return (" Body type facts: " + " ".join(lines) + keep) if lines else ""
