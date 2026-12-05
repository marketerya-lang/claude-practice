#!/usr/bin/env bash
# hwplib(Apache-2.0, https://github.com/neolord0/hwplib)을 공식 Maven 저장소에서 받아
# lib/ 에 저장하고 SHA-1 체크섬을 확인한다. 이미 있고 체크섬이 맞으면 아무것도 하지 않는다.
set -euo pipefail
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VER=1.1.11
SHA1=7d7a8887220640738110875d29adc086cffc2012
JAR="$SKILL_DIR/lib/hwplib-$VER.jar"
URL="https://repo1.maven.org/maven2/kr/dogfoot/hwplib/$VER/hwplib-$VER.jar"

if [ -f "$JAR" ] && echo "$SHA1  $JAR" | sha1sum -c --status; then
  echo "이미 있음(체크섬 일치): $JAR"
  exit 0
fi
mkdir -p "$SKILL_DIR/lib"
curl -sSfL -o "$JAR.part" "$URL"
if ! echo "$SHA1  $JAR.part" | sha1sum -c --status; then
  echo "체크섬이 맞지 않아 지웁니다: $URL" >&2
  rm -f "$JAR.part"
  exit 1
fi
mv "$JAR.part" "$JAR"
echo "저장함: $JAR"
