"""게임 음성 클립(voice/_tmp/*.wav)을 녹음 목소리로 바꾼다 — seed-vc(f0 모델) 일괄 변환.

실행: ~/voice-tools/venv/bin/python tools/batch_vc.py   (games/moonlit-alley 폴더에서)
모델은 한 번만 올리고, 캐릭터별 참고 음성(voice/_ref/*.wav)과 반음 이동을 적용한다.
"""
import os, sys, json, glob, argparse, shutil
SEED = os.path.expanduser("~/voice-tools/seed-vc")
GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(SEED); sys.path.insert(0, SEED)
import inference as I
import soundfile as _sf
def _save(path, wav, sr, *a, **k):  # torchaudio.save 대신 (torchcodec 없이 저장)
    _sf.write(path, wav.squeeze(0).cpu().numpy(), sr, subtype='FLOAT')
I.torchaudio.save = _save

# 게임 목소리 키 -> (참고 역할, 반음 이동)
ROLE = {
    "child": ("hokyung", 0), "acorn": ("hokyung", 4),
    "fox": ("narr", 2), "granny": ("narr", -1), "cat": ("narr", 0),
    "otter": ("minjae", 0), "kasa": ("minjae", 3), "v1": ("minjae", 2), "v2": ("minjae", 4),
    "whale": ("hyung", -3), "v0": ("hyung", -1),
}
ap = argparse.ArgumentParser(); ap.add_argument("--only", default=""); ap.add_argument("--steps", type=int, default=30); ap.add_argument("--speech", action="store_true"); ap.add_argument("--out", default="voice/_vc")
cli = ap.parse_args()
vmap = json.load(open(os.path.join(GAME, "voice/_tmp/map.json")))
ids = [i for i in vmap if not cli.only or i in cli.only.split(",")]
out_dir = os.path.join(GAME, cli.out); os.makedirs(out_dir, exist_ok=True)
tmp_out = os.path.join(GAME, "voice/_vcraw"); os.makedirs(tmp_out, exist_ok=True)

args = argparse.Namespace(checkpoint=None, config=None, fp16=True, f0_condition=not cli.speech, auto_f0_adjust=True,
                          semi_tone_shift=0, diffusion_steps=cli.steps, length_adjust=1.0, inference_cfg_rate=0.7,
                          output=tmp_out, source="", target="")
models = I.load_models(args)
I.load_models = lambda a: models
done = 0
for i in ids:
    dst = os.path.join(out_dir, i + ".wav")
    if os.path.exists(dst) and not cli.only: done += 1; continue
    if cli.only and os.path.exists(dst): os.remove(dst)
    role, shift = ROLE[vmap[i]]
    args.source = os.path.join(GAME, "voice/_tmp", i + ".wav")
    args.target = os.path.join(GAME, "voice/_ref", role + ".wav")
    args.semi_tone_shift = 0 if cli.speech else shift
    for f in glob.glob(os.path.join(tmp_out, "*.wav")): os.remove(f)
    I.main(args)
    got = glob.glob(os.path.join(tmp_out, "*.wav"))[0]
    shutil.move(got, dst); done += 1
    if done % 25 == 0: print("converted", done, "/", len(ids), flush=True)
print("all done", done)
