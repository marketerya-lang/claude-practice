"""[ComfyUI 백엔드] 내 PC의 ComfyUI(로컬 API)로 Qwen-Image-Edit-2511 Lightning 4-step 을 돌린다. common.generate 가 호출한다.
단독 사용: python3 -I comfy.py --ref A.png [--ref B.png] --prompt "..." --out out.png [--seed 1 --w 1024 --h 1024]
프롬프트에서 참조 이미지는 'Picture 1', 'Picture 2' 로 가리킨다 (최대 3장).
"""
import argparse, json, os, shutil, time, urllib.error, urllib.request, uuid

HOST = os.environ.get("COMFY_HOST", "http://127.0.0.1:8188")
UNET = "qwen_image_edit_2511_fp8_e4m3fn_scaled_lightning_comfyui_4steps_v1.0.safetensors"
CLIP = "qwen_2.5_vl_7b_fp8_scaled.safetensors"
VAE = "qwen_image_vae.safetensors"


def upload(path):
    b = uuid.uuid4().hex
    name = f"ref_{uuid.uuid4().hex[:8]}_{os.path.basename(path)}"
    with open(path, "rb") as f:
        data = f.read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            "Content-Type: image/png\r\n\r\n").encode() + data + \
        f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"{HOST}/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.load(urllib.request.urlopen(req))["name"]


def build(refs, prompt, seed, w, h, steps):
    g = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": UNET, "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": CLIP, "type": "qwen_image"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
        "msa": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["unet", 0], "shift": 3.1}},
        "cfgn": {"class_type": "CFGNorm", "inputs": {"model": ["msa", 0], "strength": 1.0}},
    }
    imgs = {}
    for i, r in enumerate(refs):
        g[f"load{i}"] = {"class_type": "LoadImage", "inputs": {"image": r}}
        imgs[f"image{i+1}"] = [f"load{i}", 0]
    for k, p in (("pos", prompt), ("neg", "")):
        g[k] = {"class_type": "TextEncodeQwenImageEditPlus",
                "inputs": {"clip": ["clip", 0], "prompt": p, "vae": ["vae", 0], **imgs}}
    g.update({
        "lat": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "ks": {"class_type": "KSampler", "inputs": {"model": ["cfgn", 0], "seed": seed, "steps": steps, "cfg": 1.0,
                                                   "sampler_name": "euler", "scheduler": "simple",
                                                   "positive": ["pos", 0], "negative": ["neg", 0],
                                                   "latent_image": ["lat", 0], "denoise": 1.0}},
        "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "photo_manga"}},
    })
    return g


def queue(graph, save="save"):
    """그래프를 큐에 넣고 끝날 때까지 기다린 뒤 save 노드의 이미지 목록을 돌려준다."""
    req = urllib.request.Request(f"{HOST}/prompt", data=json.dumps({"prompt": graph}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        pid = json.load(urllib.request.urlopen(req))["prompt_id"]
    except urllib.error.HTTPError as e:
        raise SystemExit(e.read().decode()[:2000])
    while True:
        hist = json.load(urllib.request.urlopen(f"{HOST}/history/{pid}"))
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                raise SystemExit(json.dumps(st, ensure_ascii=False)[:2000])
            ims = hist[pid]["outputs"].get(save, {}).get("images", [])
            if ims:
                return ims
        time.sleep(2)


def fetch(im, out):
    url = f"{HOST}/view?filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with urllib.request.urlopen(url) as r, open(out, "wb") as f:
        shutil.copyfileobj(r, f)


def run(refs, prompt, out, seed=1, w=1024, h=1024, steps=4):
    names = [upload(r) for r in refs]
    t0 = time.time()
    fetch(queue(build(names, prompt, seed, w, h, steps))[0], out)
    print(f"saved {out} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", action="append", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--w", type=int, default=1024)
    ap.add_argument("--h", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=4)
    a = ap.parse_args()
    run(a.ref, a.prompt, a.out, a.seed, a.w, a.h, a.steps)
