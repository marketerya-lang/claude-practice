#!/usr/bin/env python3
"""《다시 태어난 아빠》 영화 포스터(정지).  python3 make_movie_poster.py → posters/movie_poster.png, .jpg"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

HERE = Path(__file__).resolve().parent
OUT = HERE / "posters"
OUT.mkdir(exist_ok=True)
SANS = "/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc"
SERIF = "/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc"

W, H = 2000, 3000
INK = (44, 30, 22)          # 밝은 하늘 위 짙은 갈색 글씨
WHITE = (255, 250, 242)
GOLD = (217, 163, 91)       # 홈페이지 --gold
RED = (229, 9, 20)          # 홈페이지 --red


def font(path, size, weight):
    f = ImageFont.truetype(path, size, index=1)
    f.set_variation_by_name(weight)
    return f


def tracked(d, cx, y, text, f, fill, track):
    ws = [d.textlength(c, font=f) for c in text]
    x = cx - (sum(ws) + track * (len(text) - 1)) / 2
    for c, w in zip(text, ws):
        d.text((x, y), c, font=f, fill=fill, anchor="ls")
        x += w + track


img = Image.open(HERE / "images/keyart_dawn_flux31.jpg").convert("RGB")
s = max(W / img.width, H / img.height)
img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
SHIFT = 430                      # 하늘을 조금 잘라 인물을 위로 올리고 아래에 제목 자리를 만든다
img = img.crop(((img.width - W) // 2, SHIFT, (img.width - W) // 2 + W, SHIFT + H))
img = ImageEnhance.Contrast(img).enhance(1.05)

# 아래쪽은 짙게 눌러 제목 자리, 위쪽은 살짝 밝게 해 카피를 받친다
mask = Image.new("L", (W, H))
md = ImageDraw.Draw(mask)
for y in range(H):
    t = max(0.0, (y - 2080) / 480)
    md.line([(0, y), (W, y)], fill=int(min(1, t) ** 1.1 * 255))
img = Image.composite(Image.new("RGB", (W, H), (14, 10, 9)), img, mask)
top = Image.new("L", (W, H))
td = ImageDraw.Draw(top)
for y in range(700):
    td.line([(0, y), (W, y)], fill=int((1 - y / 700) ** 1.5 * 120))
img = Image.composite(Image.new("RGB", (W, H), (250, 238, 220)), img, top)

d = ImageDraw.Draw(img)

# ── 위: 카피 ────────────────────────────────────────
tracked(d, W / 2, 150, "A  NEW  BEGINNING", font(SANS, 30, "Bold"), INK + (), 10)
fc = font(SERIF, 84, "SemiBold")
tracked(d, W / 2, 330, "운동화 끈을 묶던 새벽,", fc, INK, 4)
tracked(d, W / 2, 450, "아빠는 다시 태어났다", fc, INK, 4)

# ── 아래: 제목 ───────────────────────────────────────
ft_small = font(SANS, 44, "Bold")
tracked(d, W / 2, 2460, "휴먼 · 가족 미니시리즈 4부작", ft_small, GOLD, 10)
ft = font(SANS, 236, "Black")
title = "다시 태어난 아빠"
shadow = Image.new("L", (W, H))
sd = ImageDraw.Draw(shadow)
tracked(sd, W / 2, 2720, title, ft, 255, -10)
shadow = shadow.filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * .6))
img.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), shadow)
d = ImageDraw.Draw(img)
tracked(d, W / 2, 2720, title, ft, WHITE, -10)
# 붉은 짧은 막대(홈페이지 브랜드 표시)
d.rectangle([W / 2 - 40, 2770, W / 2 + 40, 2778], fill=RED)

# ── 빌링 블록 ────────────────────────────────────────
fb = font(SANS, 30, "Regular")
fbb = font(SANS, 30, "Bold")
line = [("원작", fb), (" 회고록 「newborn」   ", fbb), ("편성", fb), (" 4부작   ", fbb),
        ("장르", fb), (" 휴먼 · 가족 · 성장", fbb)]
x = W / 2 - sum(d.textlength(t, font=f) for t, f in line) / 2
for t, f in line:
    d.text((x, 2850), t, font=f, fill=(200, 190, 178) if f is fb else WHITE, anchor="ls")
    x += d.textlength(t, font=f)
tracked(d, W / 2, 2925, "2026  토 · 일 밤 9시", font(SANS, 46, "Black"), WHITE, 8)

img.save(OUT / "movie_poster.png", optimize=True)
img.save(OUT / "movie_poster.jpg", quality=90)
img.resize((800, 1200), Image.LANCZOS).save(OUT / "movie_poster_thumb.jpg", quality=86)
print("saved", OUT / "movie_poster.png")
