"""땅굴 마을 장면 8장 생성 (있으면 건너뜀). ~/comfyui-mcp/venv/bin/python tools/gen_underground.py [이름,…]"""
import sys, json, os
sys.path.insert(0, os.path.expanduser("~/comfyui-mcp"))
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import server, underground_prompts as up
OUT = os.path.join(os.path.dirname(HERE), "art/lv")
jobs = [(i, f"b7c5-{i}") for i in range(7)] + [(7, "b7-end")]
only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
gen = getattr(server.generate_image, "fn", server.generate_image)
for n, (i, name) in enumerate(jobs, 1):
    if only and name not in only: continue
    if not only and os.path.exists(os.path.join(OUT, name + ".png")): continue
    r = gen(prompt=up.prompt(i), output_dir=OUT, filename=name, model="dev", aspect="16:9")
    try: json.loads(r)["path"]
    except Exception: print("FAIL", name, r[:300], flush=True); continue
    print(f"[{n}/{len(jobs)}] {name}", flush=True)
print("ALL DONE", flush=True)
