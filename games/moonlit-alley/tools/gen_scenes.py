"""난이도별 장면 38장을 ComfyUI로 차례로 생성 (이미 있으면 건너뜀). venv: ~/comfyui-mcp/venv/bin/python"""
import sys, json, os
sys.path.insert(0, os.path.expanduser("~/comfyui-mcp"))
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import server, scene_prompts as sp
GAME = os.path.dirname(HERE); OUT = os.path.join(GAME, "art/lv")
COMBOS = [(1, 0), (1, 1), (2, 1), (2, 2), (3, 2)]
jobs = []
for b, c in COMBOS:
    for i in range(7): jobs.append((b, c, i, f"b{b}c{c}-{i}"))
for b in (1, 2, 3): jobs.append((b, 0, 7, f"b{b}-end"))
gen = getattr(server.generate_image, "fn", server.generate_image)
for n, (b, c, i, name) in enumerate(jobs, 1):
    if os.path.exists(os.path.join(OUT, name + ".png")): continue
    r = gen(prompt=sp.prompt(b, c, i), output_dir=OUT, filename=name, model="dev", aspect="16:9")
    try: path = json.loads(r)["path"]
    except Exception: print("FAIL", name, r[:300], flush=True); continue
    print(f"[{n}/{len(jobs)}] {name}", flush=True)
print("ALL DONE", flush=True)
