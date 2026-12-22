"""직접 녹음한 대사(voice/_rec/*.mp3)를 줄별로 잘라 voice/rec.mp3 스프라이트로 묶고 voice.json에 더한다.
기계 목소리(기기 음성 합성)로 나오던 고정 대사를 녹음으로 바꾸는 용도. 사용: python3 tools/make_rec.py (games/moonlit-alley 폴더에서)
- voice/_rec/words.json: 받아쓰기 낱말 시간표(파일별 [시작, 끝, 낱말]). 낱말 사이가 0.8초 넘게 비면 다음 줄로 본다.
- make_voice.py를 다시 돌리면 voice.json이 새로 써지므로 그 뒤에 이 스크립트를 한 번 더 돌린다."""
import json, os, subprocess, wave
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(ROOT, "voice", "_rec"); TMP = os.path.join(REC, "cut"); os.makedirs(TMP, exist_ok=True)
IDS = {
 "261222_1222.mp3": ["r_go_fox", "r_go_haku", "r_lock1", "r_lock2"] + [f"r_lv{i}" for i in range(1, 12)],
 "261222_1223.mp3": ["hk_endmain", "hk_endgrow"] + [f"hk_endevo{i}" for i in range(1, 5)] + [f"hk_feedevo{i}" for i in range(1, 5)] + ["hk_feedyum"],
 "261222_1224.mp3": ["r_ok", "r_once", "r_found", "r_onemore", "r_allfound", "r_spark", "r_read", "r_vfy", "r_vfyintro", "r_crank", "r_cap",
                     "r_capgold", "r_drw1", "r_drw2", "r_paint", "r_done", "r_colored", "r_review", "r_fb", "r_timeup"],
}
W = json.load(open(os.path.join(REC, "words.json"), encoding="utf-8"))
def lines(ws):
    out, cur = [], [ws[0]]
    for a, b in zip(ws, ws[1:]):
        if b[0] - a[1] >= 0.8: out.append(cur); cur = []
        cur.append(b)
    out.append(cur); return [(l[0][0], l[-1][1], " ".join(w[2] for w in l)) for l in out]
TRIM = ("silenceremove=start_periods=1:start_threshold=-38dB:start_silence=0.04,areverse,"
        "silenceremove=start_periods=1:start_threshold=-38dB:start_silence=0.08,areverse,volume=-3dB,alimiter=limit=0.89,afade=t=in:d=0.02")
gap = 0.18; sil = os.path.join(TMP, "_sil.wav")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(gap), sil], check=True)
clips, t, lst = {}, gap, os.path.join(TMP, "_rec.txt")
with open(lst, "w") as f:
    f.write(f"file '{sil}'\n")
    for fn, ids in IDS.items():
        ls = lines(W[fn]); assert len(ls) == len(ids), (fn, len(ls), len(ids))
        for k, (i, (a, b, txt)) in enumerate(zip(ids, ls)):
            lo = max(ls[k - 1][1] + 0.3 if k else 0, a - 1.0); hi = min(ls[k + 1][0] - 0.3 if k + 1 < len(ls) else b + 0.6, b + 0.6)
            w = os.path.join(TMP, i + ".wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{lo:.2f}", "-to", f"{hi:.2f}", "-i", os.path.join(REC, fn), "-af", TRIM, "-ac", "1", "-ar", "24000", w], check=True)
            with wave.open(w) as wf: d = wf.getnframes() / wf.getframerate()
            clips[i] = ["rec", round(t, 3), round(d, 3)]; f.write(f"file '{w}'\nfile '{sil}'\n"); t += d + gap
            print(f"{i:12s} {d:5.2f}s  {txt}")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", "64k", os.path.join(ROOT, "voice", "rec.mp3")], check=True)
p = os.path.join(ROOT, "voice", "voice.json"); j = json.load(open(p, encoding="utf-8"))
j["sprites"]["rec"] = "voice/rec.mp3"; j["clips"] = {k: v for k, v in j["clips"].items() if v[0] != "rec"}; j["clips"].update(clips)
json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(clips), "clips,", round(t, 1), "s")
