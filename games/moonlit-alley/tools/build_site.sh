#!/bin/bash
# 게임을 GitHub Pages 사이트(../horongi-site)로 복사해서 올려요.
set -e
SRC=$(cd "$(dirname "$0")/.." && pwd); DST="$SRC/../horongi-site"
python3 "$SRC/i18n/build_en.py"
mkdir -p "$DST/art/lv" "$DST/art/fx" "$DST/art/map" "$DST/voice" "$DST/en"
cp "$SRC/en/index.html" "$SRC/en/privacy.html" "$DST/en/"
mkdir -p "$DST/voice_en"; cp "$SRC/voice_en/lines.mp3" "$SRC/voice_en/nums.mp3" "$SRC/voice_en/voice.json" "$DST/voice_en/"
cp "$SRC/index.html" "$SRC/privacy.html" "$SRC/robots.txt" "$SRC/sitemap.xml" "$DST/"; for f in "$SRC"/verify/*; do [ -e "$f" ] && cp "$f" "$DST/"; done
cp "$SRC"/art/*.webp "$DST/art/"; cp "$SRC"/art/lv/*.webp "$DST/art/lv/"; cp "$SRC"/art/fx/*.webp "$DST/art/fx/"; cp "$SRC"/art/map/*.webp "$DST/art/map/"
cp "$SRC/voice/lines.mp3" "$SRC/voice/nums.mp3" "$SRC/voice/voice.json" "$SRC/voice/rec.mp3" "$SRC/voice/rec2.mp3" "$DST/voice/"
mkdir -p "$DST/icons"; cp "$SRC"/icons/*.png "$DST/icons/"; cp "$SRC/manifest.webmanifest" "$SRC/sw.js" "$DST/"; cp "$SRC/en/manifest.webmanifest" "$DST/en/"
cp "$SRC/promo/og.jpg" "$DST/"; touch "$DST/.nojekyll"
cd "$DST"; [ -d .git ] || git init -q -b main
git add -A; git -c user.name=marketerya-lang -c user.email=marketerya-lang@users.noreply.github.com commit -qm "${1:-게임 업데이트}

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" || echo "no changes"
git remote get-url origin >/dev/null 2>&1 && git push -q
