#!/bin/bash
# 게임 파일(../moonlit-alley)을 앱 안에 넣을 www 폴더로 복사하고 앱판 전용 패치를 넣어요.
# 앱판: 로그인 숨김 · 공유와 바깥 링크는 부모님 확인 뒤에만 · 서비스 워커 끔
set -e
APP=$(cd "$(dirname "$0")" && pwd); SRC="$APP/../moonlit-alley"
(cd "$SRC" && python3 i18n/build_en.py >/dev/null)
rm -rf "$APP/www"; mkdir -p "$APP/www/en" "$APP/www/art/lv" "$APP/www/art/fx" "$APP/www/art/map" "$APP/www/voice" "$APP/www/voice_en" "$APP/www/icons"
cp "$SRC"/art/*.webp "$APP/www/art/"; cp "$SRC"/art/lv/*.webp "$APP/www/art/lv/"; cp "$SRC"/art/fx/*.webp "$APP/www/art/fx/"; cp "$SRC"/art/map/*.webp "$APP/www/art/map/"
cp "$SRC"/voice/{lines.mp3,nums.mp3,rec.mp3,rec2.mp3,voice.json} "$APP/www/voice/"; cp "$SRC"/voice_en/{lines.mp3,nums.mp3,voice.json} "$APP/www/voice_en/"
cp "$SRC"/icons/*.png "$APP/www/icons/"; cp "$SRC/app-icon.png" "$APP/www/"
python3 "$APP/app_patch.py" "$SRC/index.html" "$APP/www/index.html" ko
python3 "$APP/app_patch.py" "$SRC/en/index.html" "$APP/www/en/index.html" en
echo "www ready: $(du -sh "$APP/www" | cut -f1)"
