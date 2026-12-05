#!/usr/bin/env bash
# HWP 파일을 다시 읽어 구조·본문 글자·예상 쪽수를 출력한다.
# 사용법: bash inspect_hwp.sh [--lines] [--no-text] file.hwp
set -euo pipefail
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JAR="$SKILL_DIR/lib/hwplib-1.1.11.jar"
if [ ! -f "$JAR" ]; then
  echo "hwplib이 없습니다: $JAR" >&2
  echo "먼저 'bash $SKILL_DIR/scripts/fetch_hwplib.sh' 로 받아 주세요." >&2
  exit 1
fi
exec java -cp "$JAR" "$SKILL_DIR/scripts/InspectHwp.java" "$@"
