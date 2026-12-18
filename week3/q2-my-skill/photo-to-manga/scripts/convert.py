#!/usr/bin/env python3
"""사진 폴더 → 만화 장면 이미지.
사용: python3 convert.py <사진폴더> [--out 폴더] [--style realistic|bw] [--limit N] [--pick 3,5,9]
                         [--cast 이름=시트.png ...] [--seed N] [--redo]
- --out 기본: <현재 폴더>/manga/<사진폴더 이름>/
- 결과: <out>/scenes/s01.png … 와 <out>/manifest.json (원본 파일·날짜·시드 기록)
- 키·몸무게·특징: charsheet.py --profile 로 저장된 <out>/profiles.json 을 읽어 체형 묘사를 프롬프트에 붙인다
- --cast: charsheet.py 로 만든 시트를 2·3번째 참고 이미지로 함께 참조해 얼굴을 맞춘다(한 폴더 = 한 무리의 사람이라 전부에 적용)
- 이미 만든 장면은 건너뛴다(--redo 로 다시). 장면 번호는 사진 정렬 순서로 고정이라 다시 돌려도 안 바뀐다.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

ap = argparse.ArgumentParser()
ap.add_argument("folder"); ap.add_argument("--out"); ap.add_argument("--style", default="realistic", choices=C.STYLES)
ap.add_argument("--limit", type=int); ap.add_argument("--pick", help="장면 번호 쉼표목록(예: 3,5,9)")
ap.add_argument("--cast", action="append", default=[]); ap.add_argument("--seed", type=int, default=500)
ap.add_argument("--redo", action="store_true"); C.add_backend_args(ap)
ap.add_argument("--hint", help="프롬프트에 덧붙일 한 줄(예: 구도 고정 문장). 시트 때문에 구도가 서 있는 전신으로 바뀔 때 쓴다")
ap.add_argument("--no-cast", help="시트를 붙이지 않을 장면 번호(사람이 안 나오는 사진). 예: 3,4,7")
a = ap.parse_args()
C.use_backend(a)

out = a.out or os.path.join(os.getcwd(), "manga", os.path.basename(os.path.abspath(a.folder)))
files = C.photos(a.folder)
nums = [int(x) for x in a.pick.split(",")] if a.pick else list(range(1, len(files) + 1))
if a.limit: nums = nums[:a.limit]
sheets = [s.split("=", 1) for s in a.cast]
mp = os.path.join(out, "manifest.json")
man = json.load(open(mp)) if os.path.exists(mp) else {"style": a.style, "scenes": {}, "characters": {}}
for name, path in sheets: man["characters"][name] = path
tmp = os.path.join(out, "_tmp")

for n in nums:
    src = os.path.join(a.folder, files[n - 1]); dst = os.path.join(out, "scenes", f"s{n:02d}.png")
    if os.path.exists(dst) and not a.redo:
        continue
    im = C.load(src); w, h = C.size_for(im.size)
    nc = n in {int(x) for x in a.no_cast.split(",")} if a.no_cast else False
    use = [] if nc else sheets
    refs = [C.stage(im, os.path.join(tmp, f"s{n:02d}.png"))] + [p for _, p in use]
    cast = "".join(f" {C.pic(i+2)} is the character reference sheet of {nm}; keep {nm}'s face, hairstyle and outfit consistent with it."
                   for i, (nm, _) in enumerate(use))
    prof = C.load_profiles(out)
    bodies = C.body_rules(prof, [nm for nm, _ in use] or ([] if nc else list(prof)))
    prompt = (f"Redraw {C.pic(1)} as a single full-frame comic panel. Keep exactly the same composition, camera angle, "
              "number of people (never add a person who is not in " + C.pic(1) + "), poses, faces, hairstyles, clothes and background as the photo." + cast + bodies + (" " + a.hint if a.hint else "") + " "
              + C.STYLES[a.style] + " " + C.NO_TEXT)
    C.generate(refs, prompt, dst, a.seed + n, w, h)
    man["scenes"][f"s{n:02d}"] = {"source": os.path.abspath(src), "seed": a.seed + n, "size": [w, h]}
    os.makedirs(out, exist_ok=True); json.dump(man, open(mp, "w"), ensure_ascii=False, indent=1)
print("완료:", out)
