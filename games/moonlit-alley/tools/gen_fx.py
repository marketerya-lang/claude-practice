"""배틀 효과 스프라이트 생성 (검은 배경 → 나중에 밝기로 투명 처리). venv: ~/comfyui-mcp/venv/bin/python"""
import sys, os, json
sys.path.insert(0, os.path.expanduser("~/comfyui-mcp"))
import server
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "art/fx")
B = "Anime magic visual effect illustration, glowing energy, highly detailed, centered single object, isolated on a pure solid black background, no ground, no text. "
JOBS = {
 "h1": "A small cute round orange fireball with soft flickering flame tongues and a few tiny sparks",
 "h2": "A blazing fireball with a long swirling spiral flame tail, bright orange and crimson flames, flying embers",
 "h3": "A bright blue and white flame orb wrapped in swirling wind currents and glowing feathers made of light",
 "h4": "A radiant golden flame orb shaped like a small phoenix bird with nine streaming flame tails and star sparkles",
 "h5": "A magnificent moonfire comet: violet and cyan flames around a glowing crescent moon core, aurora ribbons and tiny stars swirling around it",
 "w0": "A spiky wooden goblin club wrapped in a dark storm cloud with crackling yellow lightning bolts",
 "w1": "A sharp black crow feather dart glowing with purple dark energy and a streaking trail",
 "w2": "A swirling purple and grey mist orb with two mischievous glowing eyes and wispy smoke tendrils",
}
gen = getattr(server.generate_image, "fn", server.generate_image)
for k, p in JOBS.items():
    if os.path.exists(os.path.join(OUT, k + ".png")): continue
    r = gen(prompt=B + p, output_dir=OUT, filename=k, model="dev", aspect="1:1")
    print(k, r[:80], flush=True)
print("FX DONE", flush=True)
