#!/usr/bin/env python3
"""《다시 태어난 아빠》 무빙 포스터(10초 반복 mp4).
python3 make_moving_poster.py → posters/moving_poster.mp4, moving_poster_poster.jpg
장면: 기존 홈페이지 메인 포스터(첫걸음). 카메라 천천히 다가가기 + 눈 + 해 번짐 + 카피·제목 등장."""
import math
import random
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "q4-drama-site/images/poster_main.png"
OUT = HERE / "posters"
OUT.mkdir(exist_ok=True)
SANS = "/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc"
SERIF = "/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc"

W, H, FPS, SEC = 720, 1080, 30, 10
N = FPS * SEC
INK = (52, 36, 26)
WHITE = (255, 250, 242)
GOLD = (217, 163, 91)
RED = (229, 9, 20)


def font(path, size, weight):
    f = ImageFont.truetype(path, size, index=1)
    f.set_variation_by_name(weight)
    return f


def text_layer(lines):
    """[(y, text, font, colour, track)] → RGBA 레이어(그림자 포함)."""
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for y, t, f, col, tr in lines:
        ws = [d.textlength(c, font=f) for c in t]
        x = W / 2 - (sum(ws) + tr * (len(t) - 1)) / 2
        for c, w in zip(t, ws):
            d.text((x, y), c, font=f, fill=col + (255,), anchor="ls")
            x += w + tr
    return lay


def with_shadow(lay, blur, strength):
    a = lay.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * strength))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.putalpha(a)
    return Image.alpha_composite(sh, lay)


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


# ── 바탕 사진: 조금 크게 준비해 두고 매 프레임 잘라 쓴다 ─────────
src = Image.open(SRC).convert("RGB")
K = 1.15                                   # 바탕을 화면보다 15% 크게(높이 기준) 준비
BASE_H = int(H * K)
base = src.resize((int(src.width * BASE_H / src.height), BASE_H), Image.LANCZOS)
BASE_W = base.width

# 위(카피)는 밝게, 아래(제목)는 어둡게 받치는 그라데이션
yy = np.linspace(0, 1, H)[:, None, None]
top_lift = np.clip(1 - yy / 0.26, 0, 1) ** 1.6 * 0.35
bottom_dark = np.clip((yy - 0.58) / 0.30, 0, 1) ** 1.0 * 0.94

# 해 번짐(원본 해 위치 근처)
gx, gy = np.meshgrid(np.arange(W), np.arange(H))
SUNX, SUNY = W * 0.66, H * 0.36
sun = np.exp(-(((gx - SUNX) ** 2 + (gy - SUNY) ** 2) / (2 * 190 ** 2)))[..., None]

# 글자 레이어
copy = text_layer([
    (118, "아이가 첫걸음을 떼던 날,", font(SERIF, 40, "SemiBold"), INK, 2),
    (176, "아빠도 다시 걷기 시작했다", font(SERIF, 40, "SemiBold"), INK, 2),
])
tag = text_layer([(60, "A  NEW  BEGINNING", font(SANS, 16, "Bold"), INK, 6)])
title = with_shadow(text_layer([(968, "다시 태어난 아빠", font(SANS, 92, "Black"), WHITE, -4)]), 14, .7)
sub = text_layer([(870, "휴먼 · 가족 미니시리즈 4부작", font(SANS, 22, "Bold"), GOLD, 5)])
bar = Image.new("RGBA", (W, H))
ImageDraw.Draw(bar).rectangle([W / 2 - 20, 992, W / 2 + 20, 996], fill=RED + (255,))
onair = text_layer([(1046, "2026  토 · 일 밤 9시", font(SANS, 24, "Black"), WHITE, 4)])

# 눈송이: 10초 뒤 같은 자리로 돌아오도록 정수 바퀴만큼 떨어지게 한다
rng = random.Random(7)
flakes = []
for _ in range(140):
    depth = rng.random()
    flakes.append(dict(x=rng.uniform(0, W), y=rng.uniform(0, H), r=0.8 + depth * 2.6,
                       laps=1 + int(depth * 2), sway=rng.uniform(6, 22), ph=rng.uniform(0, 6.28),
                       a=int(110 + depth * 130)))


def frame(i):
    t = i / N                                         # 0..1
    # 천천히 다가가기 (끝에서 처음으로 이어지도록 흰 빛으로 덮어 감춘다)
    z = 1.0 + 0.10 * t
    # 잘라낼 영역: 바탕을 화면 크기의 1/z만큼 잘라 키운다
    scale = K / z
    rw, rh = int(W * scale), int(H * scale)
    cx = BASE_W * 0.52
    cy = base.height * 0.47
    x0 = int(min(max(cx - rw / 2, 0), BASE_W - rw))
    y0 = int(min(max(cy - rh / 2, 0), base.height - rh))
    im = base.crop((x0, y0, x0 + rw, y0 + rh)).resize((W, H), Image.BILINEAR)
    a = np.asarray(im).astype(np.float32)

    pulse = 0.5 + 0.5 * math.sin(t * 2 * math.pi)
    a = a + sun * np.array([255, 196, 120]) * (0.18 + 0.10 * pulse)
    a = a * (1 - top_lift) + np.array([250, 238, 222]) * top_lift
    a = a * (1 - bottom_dark) + np.array([14, 10, 9]) * bottom_dark
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")

    # 눈
    snow = Image.new("RGBA", (W, H))
    sd = ImageDraw.Draw(snow)
    for f in flakes:
        y = (f["y"] + t * f["laps"] * H) % H
        x = f["x"] + math.sin(t * 2 * math.pi * f["laps"] + f["ph"]) * f["sway"]
        sd.ellipse([x - f["r"], y - f["r"], x + f["r"], y + f["r"]], fill=(255, 255, 255, f["a"]))
    img = Image.alpha_composite(img, snow.filter(ImageFilter.GaussianBlur(0.6)))

    # 글자: 시간에 따라 하나씩 나타난다
    sec = i / FPS

    def put(layer, start, dur=1.0, rise=0):
        nonlocal img
        k = ease((sec - start) / dur)
        if k <= 0:
            return
        lay = layer
        if rise:
            lay = Image.new("RGBA", (W, H))
            lay.paste(layer, (0, int((1 - k) * rise)))
        alpha = lay.getchannel("A").point(lambda v: int(v * k))
        lay = lay.copy()
        lay.putalpha(alpha)
        img = Image.alpha_composite(img, lay)

    put(tag, 0.6)
    put(copy, 1.0, 1.4, rise=14)
    put(sub, 2.8, 0.8)
    put(title, 3.2, 1.2, rise=24)
    put(bar, 4.0, 0.6)
    put(onair, 4.4, 0.8)

    # 처음과 끝은 새벽빛(흰색)으로 덮어 반복 이음매를 감춘다
    fade = max(1 - ease(sec / 0.8), ease((sec - (SEC - 0.7)) / 0.7))
    if fade > 0:
        img = Image.blend(img, Image.new("RGBA", (W, H), (252, 244, 232, 255)), fade)
    return img.convert("RGB")


cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
       "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
       "-preset", "slow", "-movflags", "+faststart", str(OUT / "moving_poster.mp4")]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
for i in range(N):
    fr = frame(i)
    p.stdin.write(fr.tobytes())
    if i == int(FPS * 6.5):
        fr.save(OUT / "moving_poster_poster.jpg", quality=88)
p.stdin.close()
p.wait()
print("saved", OUT / "moving_poster.mp4")
