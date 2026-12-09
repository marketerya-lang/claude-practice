"""정글 장면 38장 생성 (있으면 건너뜀). venv: ~/comfyui-mcp/venv/bin/python tools/gen_jungle.py"""
import sys, json, os
sys.path.insert(0, os.path.expanduser("~/comfyui-mcp"))
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import server, jungle_prompts as jp
OUT = os.path.join(os.path.dirname(HERE), "art/lv")
COMBOS = [(4, 3), (5, 3), (5, 4), (6, 4), (6, 3)]
jobs = [(b, c, i, f"b{b}c{c}-{i}") for b, c in COMBOS for i in range(7)] + [(b, 0, 7, f"b{b}-end") for b in (4, 5, 6)]
only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
gen = getattr(server.generate_image, "fn", server.generate_image)
for n, (b, c, i, name) in enumerate(jobs, 1):
    if only and name not in only: continue
    if not only and os.path.exists(os.path.join(OUT, name + ".png")): continue
    r = gen(prompt=jp.prompt(b, c, i), output_dir=OUT, filename=name, model="dev", aspect="16:9")
    try: json.loads(r)["path"]
    except Exception: print("FAIL", name, r[:300], flush=True); continue
    print(f"[{n}/{len(jobs)}] {name}", flush=True)
print("ALL DONE", flush=True)
