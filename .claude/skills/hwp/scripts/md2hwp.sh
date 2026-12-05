#!/usr/bin/env bash
# 마크다운을 HWP(한글 5.0) 파일로 변환한다.
# 사용법: bash md2hwp.sh [--compact] [--font 글꼴] input.md output.hwp
set -euo pipefail
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JAR="$SKILL_DIR/lib/hwplib-1.1.11.jar"
if [ ! -f "$JAR" ]; then
  echo "hwplib이 없습니다: $JAR" >&2
  echo "먼저 'bash $SKILL_DIR/scripts/fetch_hwplib.sh' 로 받아 주세요." >&2
  exit 1
fi
exec java -cp "$JAR" "$SKILL_DIR/scripts/Md2Hwp.java" "$@"
