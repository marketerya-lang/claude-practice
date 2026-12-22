"""여행 지도 배경 3장 생성 (있으면 건너뜀). ~/comfyui-mcp/venv/bin/python tools/gen_maps.py [이름,…]"""
import sys, json, os
sys.path.insert(0, os.path.expanduser("~/comfyui-mcp"))
HERE = os.path.dirname(os.path.abspath(__file__))
import server
OUT = os.path.join(os.path.dirname(HERE), "art/map")
os.makedirs(OUT, exist_ok=True)
STYLE = ("Soft children's storybook illustration, gentle painterly digital art, rounded friendly shapes, "
         "seen from high above like a board game map, one wide pale winding path snaking from the top of the picture "
         "to the bottom in gentle S curves, the path is empty, no characters, no people, no animals, no text, no letters, no numbers, no UI")
JOBS = {
 "map1": "A cozy Korean night alley village under a big full moon, small tiled-roof houses and paper lanterns glowing warm gold along a cobblestone path, deep navy blue night, fireflies. ",
 "map2": "A lush green tropical jungle, a sandy dirt trail between giant leaves, colorful flowers, a small blue stream with a wooden bridge, warm sunlight through the canopy. ",
 "map3": "An underground burrow world seen in cross-section, a winding earthen tunnel between tree roots, glowing golden and teal mushrooms like lamps, sparkling crystals in warm brown soil, cozy and safe. ",
}
only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
gen = getattr(server.generate_image, "fn", server.generate_image)
for name, p in JOBS.items():
    if only and name not in only: continue
    if not only and os.path.exists(os.path.join(OUT, name + ".png")): continue
    r = gen(prompt=p + STYLE, output_dir=OUT, filename=name, model="dev", aspect="3:4")
    try: json.loads(r)["path"]
    except Exception: print("FAIL", name, r[:300], flush=True); continue
    print("done", name, flush=True)
print("ALL DONE", flush=True)
