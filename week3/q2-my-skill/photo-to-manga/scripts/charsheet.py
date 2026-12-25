#!/usr/bin/env python3
"""사진 속 인물 → 캐릭터 시트(정면·3/4·옆·뒤 전신 + 표정 3개).
사용: python3 charsheet.py <out폴더> 이름=사진경로[@x0,y0,x1,y1] [--profile 이름=키,몸무게,특징 ...] [--style realistic|bw] [--seed N]
- --profile 이름=175,70,특징(예: 짧은 머리·안경·왼쪽 눈 밑 점). 키(cm)·몸무게(kg)는 비워도 된다(=,,특징). <out>/profiles.json 에 저장돼 convert.py 가 장면에도 같이 쓴다
- @x0,y0,x1,y1 은 단체사진에서 그 사람만 잘라 쓰는 비율 좌표(0~1, 왼쪽 위 기준). 예: 민수=a.jpg@0.1,0.0,0.4,1.0
- 얼굴이 또렷하고 상반신 이상 나온 사진을 고른다. 결과: <out>/characters/<이름>_sheet.png
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("people", nargs="+"); ap.add_argument("--profile", action="append", default=[]); C.add_backend_args(ap)
ap.add_argument("--style", default="realistic", choices=C.STYLES); ap.add_argument("--seed", type=int, default=900)
a = ap.parse_args()
C.use_backend(a)
for spec in a.profile:
    nm, v = spec.split("=", 1)
    h, w, notes = (v.split(",", 2) + ["", ""])[:3]
    C.save_profile(a.out, nm, float(h) if h else None, float(w) if w else None, notes)
prof = C.load_profiles(a.out)
for i, spec in enumerate(a.people):
    name, rest = spec.split("=", 1)
    path, _, crop = rest.partition("@")
    im = C.load(path, [float(v) for v in crop.split(",")] if crop else None)
    ref = C.stage(im, os.path.join(a.out, "_tmp", f"{name}.png"))
    prompt = (f"Create a character reference sheet of the person in {C.pic(1)}, on a plain white background. "
              "Top row: full-body standing turnaround, exactly four figures in this order: front view, three-quarter view, side view, back view, same outfit. "
              "Bottom row: three face close-ups with expressions neutral, smiling and surprised. "
              "Keep the face, hairstyle, body type and outfit exactly as in the photo. "
              + C.body_rules(prof, [name]) + " Draw the whole body at realistic proportions for these numbers, not idealized. "
              + C.STYLES[a.style] + " " + C.NO_TEXT)
    C.generate([ref], prompt, os.path.join(a.out, "characters", f"{name}_sheet.png"), a.seed + i, 1248, 832)
