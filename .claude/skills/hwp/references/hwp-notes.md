# HWP 5.0 생성 메모 (Md2Hwp.java를 고칠 때 읽기)

이 프로젝트에서 hwplib으로 HWP를 만들며 확인한 사실들이다. 근거는 hwplib 소스·예제
(github.com/neolord0/hwplib, `src/test/sample/Inserting_Table.java`, `Inserting_Image.java`)와
rhwp 문서(github.com/edwardkim/rhwp, `mydocs/eng/troubleshootings/*.md`)다.

## 목차
1. 단위와 색
2. 문서 뼈대 (BlankFileMaker)
3. 문단을 만들 때 채워야 하는 값
4. 줄 배치 정보 LINE_SEG
5. 그림
6. 표
7. 글꼴
8. rhwp 뷰어 동작
9. 검증 방법

## 1. 단위와 색

- HWPUNIT: 1pt = 100, 1mm = 7200/25.4 ≈ 283.46. A4 = 59528 × 84188.
- **문단 모양(PARA_SHAPE)의 왼쪽/오른쪽 여백·들여쓰기·문단 위/아래 간격은 HWPUNIT의 2배로 저장**한다
  (예: 10pt → 2000). 기본 '개요 1'(10pt)이 2000, '본문'(15pt)이 3000으로 저장된 것으로 확인했다.
  표 셀 안쪽 여백, 쪽 여백, 개체 크기는 그대로 HWPUNIT이다.
- 색은 COLORREF `0x00BBGGRR`. 예: `#8B2E16` → `0x00162E8B`. 배경 없음은 `-1`.
- 줄 간격(퍼센트 방식)의 실제 간격 = 글자 크기 × (비율 − 100)%. 10pt·160%면 600.

## 2. 문서 뼈대

`BlankFileMaker.make()`가 HWP 5.0.3.4 빈 문서를 만든다.
- 글꼴: 언어별(7개) 목록에 0=함초롬돋움, 1=함초롬바탕.
- 글자 모양 0~4, 문단 모양 0~11, 스타일(0=바탕글 → 문단 모양 3, 글자 모양 0).
  새 모양은 `getCharShapeList().get(0).clone()`, `getParaShapeList().get(3).clone()`으로 복제해 목록에 추가한다
  (`copy()` 메서드는 없다).
- 구역의 첫 문단에 구역 정의(secd)와 단 정의(cold) 컨트롤이 들어 있다(확장 문자 2개 = 16 WCHAR).
  **첫 블록(제목·그림·표)은 이 첫 문단에 이어 넣는다.** 새 문단을 따로 만들면 맨 위에 빈 줄이 생기고,
  그림을 나중에 첫 문단에 넣으면 문서 순서가 뒤바뀐다(실제로 겪은 버그).
- 쪽 설정: `((ControlSectionDefine) 첫문단.getControlList().get(0)).getPageDef()`.
  본문 시작 위치 = 위쪽 여백 + 머리말 여백.

## 3. 문단을 만들 때 채워야 하는 값

hwplib writer는 아래 값을 자동으로 계산하지 않는다. 틀리면 파일이 깨진다.
- `characterCount` = `ParaText.getCharSize()` (확장 컨트롤 문자 8, 문단 끝 0x0D 1 포함).
  PARA_TEXT 레코드 크기가 이 값 × 2로 기록된다.
- `controlMask` = 문단 안 컨트롤 문자 코드들의 비트 OR (0x0D 제외). 구역/단 정의 = bit 2, 표·그림 = bit 11.
- `charShapeCount` = 글자 모양 구간 수, `lineAlignCount` = LINE_SEG 줄 수.
- `lastInList` = 그 목록(구역, 셀)의 마지막 문단만 true.
- 글자 모양 구간(PARA_CHAR_SHAPE)의 첫 위치는 항상 0이어야 한다(앞의 컨트롤 문자까지 포함).
- `ParaText.addString()`은 코드포인트를 short로 잘라 넣어 이모지(BMP 밖 글자)가 깨진다.
  UTF-16 단위로 `addNewNormalChar().setCode(...)`를 직접 쓰고 마지막에 0x0D를 붙인다.
- 문단 모양 속성: 한글 줄 나눔은 어절(ByWord)로 설정했다. 기본 '바탕글'은 글자 단위다.
- 한글의 내어쓰기: indent < 0이면 **첫 줄은 왼쪽 여백에서 시작하고 둘째 줄부터 |indent|만큼 안쪽**에서
  시작한다(워드와 반대). 글머리표 문단은 왼쪽 여백 = 글머리표 위치, indent = −(글머리표+공백 폭).

## 4. 줄 배치 정보 LINE_SEG

- 한 줄당 9개 값(36바이트): 시작 글자 위치, 세로 위치, 줄 높이, 글자 부분 높이, 기준선 거리,
  줄 간격, 단 기준 x 위치, 줄 폭, 태그.
- 한글은 열 때 항상 다시 계산한다. LINE_SEG는 캐시일 뿐이다(rhwp 문서 project_hancom_lineseg_behavior).
- rhwp는 저장된 LINE_SEG를 캐시로 쓰며, (줄 수, 단 기준 x, 줄 폭)이 자기 계산과 정확히 같을 때만 그대로
  쓰고 아니면 다시 계산한다. LINE_SEG가 아예 없으면 직접 줄을 나눈다(NO_LS 경로).
  한 줄짜리 기본값만 넣으면 긴 문단이 한 줄로 그려질 위험이 있어서, 이 생성기는 줄을 직접 계산해 넣는다.
- 세로 위치는 쪽 본문 위쪽 기준 누적값이고, **새 쪽의 첫 줄은 0**으로 돌아가며 태그 bit0(쪽 첫 줄)·
  bit1(단 첫 줄)을 켠다. 태그 bit17·18(줄의 첫/마지막 조각)은 항상 켠다(0x60000).
  세로 위치를 모두 0으로 두면 문단마다 새 쪽으로 해석될 수 있다.
- 글자 폭은 맑은 고딕 기준 근사(한글 1em, 숫자 0.57em, 공백 0.3em 등, 굵게 +4%)로 약간 넉넉하게 잡는다.
  넘치는 것보다 일찍 줄이 바뀌는 쪽이 안전하기 때문이다.
- '다음 문단과 함께'(소제목, 그림 앞 단계 설명)는 쪽 나눔 계산에도 반영해야 저장된 쪽 나눔이 한글과 비슷해진다.

## 5. 그림 (GSO `$pic`, 글자처럼 취급)

- `BinData` 스트림 이름 `BIN0001.jpg` 형식, DocInfo에 BinData 항목 추가(id는 1부터).
- 개체 공통 속성: 글자처럼 취급(likeWord), **너비·높이 기준 = 절대값(Absolute)**.
  기준이 '종이'면 크기가 퍼센트로 해석되어 425%처럼 커진다(rhwp picture_save_hancom_compatibility).
- `ShapeComponent`: `setMatrixsNormal()`로 이동·크기·회전 행렬을 넣는다(행렬이 비면 한글에서 깨짐).
  처음/현재 크기를 같게, 회전 중심 = 가운데.
- `ShapeComponentPicture`: 네 꼭짓점 (0,0)(w,0)(w,h)(0,h), 자르기 영역 = 원본 픽셀 × 75,
  이미지 크기 = 픽셀 × 75, 테두리 없음, 그림 효과 RealPicture, 개체 고유 id.
- 그림만 있는 문단의 LINE_SEG 줄 높이·글자 높이 = 그림 높이, 기준선 = 높이 × 0.85, 줄 폭 = 본문 폭.
  텍스트 기본값(1000)을 넣으면 한글이 그림 자리를 확보하지 못한다.
- 그림 설명(대체 텍스트)은 `getExplanation().fromUTF16LEString(...)`.

## 6. 표 (글자처럼 취급)

- 표 하나를 문단 하나에 넣는다: `addExtendCharForTable()` + `addNewControl(ControlType.Table)`.
- 셀마다 `ListHeaderForCell`: 행·열 위치, 너비·높이, 안쪽 여백, 테두리/배경 id, 글자 영역 폭(너비 − 좌우 여백),
  문단 수(`paraCount`)가 실제 문단 수와 같아야 한다. 셀 문단 목록도 `lastInList`를 맞춘다.
- 행 높이는 셀 내용의 줄 배치를 먼저 계산해 정한다(안쪽 여백 + 줄 높이·간격 합). 표 높이 = 행 높이 합,
  표를 담은 문단의 LINE_SEG 높이 = 표 높이.
- 테두리/배경(BorderFill) id는 1부터. 단색 배경은 PatternFill(무늬 없음) + 배경색.
- 쪽 경계에서 나누지 않음(NoDivide)으로 두었다. 긴 표를 넣을 때는 셀 단위 나눔과 쪽 나눔 계산을 손봐야 한다.

## 7. 글꼴

- 7개 언어 목록마다 같은 글꼴을 추가하고 글자 모양의 글꼴 id를 모두 그 글꼴로 맞춘다.
- 함초롬돋움을 복제해 이름만 바꾸고 '기본 글꼴'(없을 때 대신 쓸 글꼴)을 함초롬돋움으로 둔다.

## 8. rhwp 뷰어 동작

- 주소: https://edwardkim.github.io/rhwp/ (rhwp-studio). `?url=<주소>&filename=<이름>`이면 그 주소를
  `fetch`해서 연다. 파일 입력은 .hwp/.hwpx/.hml/.pdf를 받는다.
- Claude 앱 내장 브라우저에서는 이 페이지가 127.0.0.1 등 내 컴퓨터 주소로 보내는 요청이
  `ERR_BLOCKED_BY_CLIENT`로 막힌다(보안 정책, 우회 금지). 사용자가 `파일 → 열기`로 직접 연다.
- 메뉴: 파일(새로 만들기, 열기, 저장, HWP/HWPX 형식으로 저장, PDF 저장, Word 문서로 내보내기), 편집, 보기 등.

## 9. 검증 방법

- `inspect_hwp.sh`: hwplib으로 다시 읽기(파일 구조가 맞는지), 본문 추출(글자 누락 확인),
  `--lines`로 LINE_SEG·쪽 나눔 확인.
- LibreOffice는 HWP 5를 열지 못한다(옛 HWP 97만 지원). 이 PC에서 HWP를 그림으로 그려 볼 방법은
  rhwp뿐이다.
- 생성기를 고친 뒤에는 `assets/sample.md`와 기존 결과물(예: `week-1/mission/닭볶음탕.md`)을 다시 변환해
  `inspect_hwp.sh` 출력이 이전과 같은지 `diff`로 비교한다.
