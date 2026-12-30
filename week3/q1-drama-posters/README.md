# 《다시 태어난 아빠》 포스터 3종 + 포스터 갤러리

지난 수업에 만든 웹드라마 홍보 홈페이지(`q4-drama-site`)를 바탕으로
**영화 포스터 · 무빙 포스터 · 인터랙티브 포스터** 3종을 만들고, 홈페이지에 **포스터 갤러리 탭**을 달았다.

| 포스터 | 카피(한 줄) | 파일 |
|---|---|---|
| 인터랙티브 포스터 | 해 뜨기 전이 가장 어둡다. 그래도 아빠는 달린다. | `poster-gallery/interactive.html` |
| 영화 포스터 | 운동화 끈을 묶던 새벽, 아빠는 다시 태어났다 | `poster-gallery/posters/movie_poster.png` (2000×3000) |
| 무빙 포스터 | 아이가 첫걸음을 떼던 날, 아빠도 다시 걷기 시작했다 | `poster-gallery/posters/moving_poster.mp4` (720×1080, 10초 반복) |

세 포스터 모두 드라마 제목 「다시 태어난 아빠」와 카피가 들어 있다.

## 폴더 구성

```
q1-drama-posters/
├─ q4-drama-site/          드라마 공식 홈페이지 (메뉴 끝 '포스터 갤러리' 탭)
│  └─ index.html
├─ poster-gallery/         포스터 3종과 갤러리
│  ├─ index.html           세로 갤러리: 한 장씩, 아래로 끌면 다음 포스터 (반복)
│  ├─ interactive.html     인터랙티브 포스터
│  ├─ posters/             영화 포스터(png·jpg·썸네일), 무빙 포스터(mp4·첫 화면)
│  ├─ images/              Flux 3.1로 만든 사진 (키 아트, 달리기 장면 5장, 완주 뒤 모습)
│  ├─ make_movie_poster.py   영화 포스터 만들기 (PIL)
│  └─ make_moving_poster.py  무빙 포스터 만들기 (numpy + ffmpeg)
└─ screenshots/            결과 화면·에이전트 대화 캡처
```

## 보는 법

```bash
python3 -m http.server 8773 --directory week3/q1-drama-posters
```

- 홈페이지: http://localhost:8773/q4-drama-site/ → 메뉴의 **포스터 갤러리**
- 갤러리만: http://localhost:8773/poster-gallery/

홈페이지 탭은 옆 폴더의 `poster-gallery`를 불러오므로 두 폴더를 함께 올려야 한다.

## 포스터 갤러리 (`poster-gallery/index.html`)

- 한 화면에 포스터 한 장. **아래로 끌면 다음 포스터**, 위로 끌면 이전 포스터 (인터랙티브 → 영화 → 무빙 → 처음으로).
- 마우스 휠 한 칸, ↑↓ 키, 오른쪽 번호 막대로도 넘긴다.
- 인터랙티브 포스터 위에서 끌어도 넘어간다. 스톱워치를 누르고 있을 때는 넘어가지 않는다.
- 영화·무빙 포스터는 누르면 크게 보기. 무빙 포스터는 화면에 있을 때만 재생된다.
- 휴대폰에서는 포스터를 크게, 설명은 짧게 보여 준다.
- 홈페이지 탭 안(`?embed`)에서는 갤러리 자체 메뉴를 숨긴다.

## 인터랙티브 포스터 (`poster-gallery/interactive.html`)

- **'달리기 시작'(스톱워치)을 꾹 누르고 있는 동안** 아빠가 달린다. 스페이스바를 누르고 있어도 된다. 손을 떼면 멈춘다.
- 달릴수록 시간·거리가 올라가고 길 옆 풍경이 뒤로 흘러가며 하늘이 밝아진다.
- 1km마다 장소가 바뀐다: 강변 출발점(새벽 5시) → 한강 다리 밑 → 가로수 공원길 → 해 뜨기 직전 갈대 강변 → 해가 뜬다.
- 32′14″에 5km를 완주하면 기록이 뜨고, 이어서 **1년 뒤 살이 빠진 아빠**가 같은 길 위로 나타난다 ("그리고 1년 뒤, 가벼워진 아빠").
- '다시 달리기'로 처음부터.

## 만든 도구

- 사진: fal.ai **Flux 3.1** (`.claude/skills/drama-still`). 달리기 장면과 완주 뒤 모습은 같은 사진을 참고로 넣어 얼굴·위치·자세를 맞췄다.
- 영화 포스터: Python PIL, Noto Sans/Serif CJK KR
- 무빙 포스터: 지난 수업 메인 포스터(`q4-drama-site/images/poster_main.png`)에 천천히 다가가기·눈·햇빛·카피를 얹어 ffmpeg로 mp4
- 페이지: HTML · CSS · JavaScript (빌드 없음)
