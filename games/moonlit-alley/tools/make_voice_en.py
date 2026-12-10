"""영어판 캐릭터 음성 스프라이트 생성기 (voice_en/).

한국어판(make_voice.py)과 같은 클립 번호를 쓰고, 대사는 i18n/voice_en.tsv,
문제 문장 조각은 i18n/build_en.py의 영어 QT/JQT 표에서 잘라 쓴다.
아이 이름은 음성에 넣지 않는다(화면 문장의 ${n} 자리는 표에서 뺐음).
사용: python3 tools/make_voice_en.py   (games/moonlit-alley 폴더에서)
"""
import asyncio, csv, json, os, re, subprocess, sys, wave
import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "voice_en")
TMP = os.path.join(OUT, "_tmp")
os.makedirs(TMP, exist_ok=True)

# 캐릭터별 영어 목소리 (voice, rate, pitch) — 키는 한국어판과 같음
V = {
    "child":  ("en-US-AnaNeural", "+0%", "+0Hz"),        # 문제 읽기·칭찬·호롱이
    "fox":    ("en-US-AvaNeural", "-4%", "+10Hz"),
    "acorn":  ("en-US-AnaNeural", "+8%", "+30Hz"),
    "otter":  ("en-US-RogerNeural", "+2%", "+6Hz"),
    "granny": ("en-GB-SoniaNeural", "-12%", "-12Hz"),
    "kasa":   ("en-US-BrianNeural", "+8%", "+20Hz"),
    "whale":  ("en-US-ChristopherNeural", "-12%", "-18Hz"),
    "cat":    ("en-GB-LibbyNeural", "-8%", "-4Hz"),
    "v0":     ("en-US-GuyNeural", "+0%", "-10Hz"),      # 먹구름 도깨비
    "v1":     ("en-US-BrianNeural", "+12%", "+28Hz"),   # 까마귀
    "v2":     ("en-US-EmmaNeural", "+4%", "+20Hz"),     # 안개 장난꾸러기
}

L = {}
for r in csv.DictReader(open(os.path.join(ROOT, "i18n/voice_en.tsv"), encoding="utf-8"), delimiter="\t"):
    L[r["id"]] = (r["voice"], r["en"])

# 문제 문장: 영어 템플릿을 ${a}, ${b} 자리에서 세 조각으로 자른다 (빈 조각은 클립 없음)
src = open(os.path.join(ROOT, "i18n/build_en.py"), encoding="utf-8").read()
for tbl, pre in (("JQT", "qj"), ("QT", "q")):
    body = re.search(r"const " + tbl + r"=\{(.*?)\};", src, re.S).group(1)
    for k, t in re.findall(r"'(\d[+-])':\(a,b\)=>`([^`]*)`", body):
        parts = re.split(r"\$\{[ab]\}", t)
        assert len(parts) == 3, t
        for j, p in enumerate(parts):
            p = p.strip(" ,")
            if p:
                L[f"{pre}{k}{j}"] = ("child", p)

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
def words(n):
    if n == 100: return "one hundred"
    if n < 20: return ONES[n]
    t, o = divmod(n, 10)
    return TENS[t] + ("-" + ONES[o] if o else "")
N = {f"n{n}": ("child", words(n) + ".") for n in range(0, 101)}


# 음성 엔진에 보낼 글만 고침 (화면 글은 그대로): ~ 를 "틸드"로 읽는 문제, 이름 발음
SAY = [(r"~+", ","), (r"Tu-tu-tu", "Too-too-too"), (r"\bTutu\b", "Too-too"), (r"Caaaw", "Caw"),
       (r"Horongi", "Ho-rong-ee"), (r",\s*([!?.])", r"\1"), (r",\s*$", "!")]
def say_text(t):
    for a, b in SAY: t = re.sub(a, b, t)
    return t.strip()


# 받아쓰기 검사에서 잘 안 들린 짧은 외침은 천천히·다른 말투로 (id: (읽을 글 또는 None, 빠르기, 높낮이))
OVR = {
    "feedlv": ("Yum, yum! Ho-rong-ee leveled up!", "-6%", None),
    "spell0": ("Ember heal!", "-12%", None),
    "spell1": ("The Eye of Wisdom!", "-8%", None),
    "mv4": ("Wing... Gust!", "-8%", None),
    "vhit10": (None, "+4%", "+20Hz"),
    "vhit12": ("Caw! Too bright!", "+4%", "+20Hz"),
    "howmuch": (None, "-8%", None),
}
SLOW = re.compile(r"^(mv|spell|got_)")  # 기술·아이템 이름은 조금 천천히


async def gen(i, v, t, sem):
    t = say_text(t)
    voice, rate, pitch = V[v]
    if SLOW.match(i): rate = "-10%"
    if i in OVR:
        o = OVR[i]; t = o[0] or t; rate = o[1] or rate; pitch = o[2] or pitch
    path = os.path.join(TMP, i + ".mp3")
    if os.path.exists(path) and os.path.getsize(path) > 0: return
    async with sem:
        for attempt in range(4):
            try:
                await edge_tts.Communicate(t, voice, rate=rate, pitch=pitch).save(path)
                return
            except Exception:
                if attempt == 3: raise
                await asyncio.sleep(1.5 * (attempt + 1))


def trimmed_wav(i):
    src = os.path.join(TMP, i + ".mp3"); dst = os.path.join(TMP, i + ".wav")
    af = ("silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,"
          "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-af", af, "-ac", "1", "-ar", "24000", dst], check=True)
    return dst


def build(name, ids):
    gap = 0.18
    sil = os.path.join(TMP, "_sil.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(gap), sil], check=True)
    lst = os.path.join(TMP, f"_{name}.txt"); clips = {}; t = gap
    with open(lst, "w") as f:
        f.write(f"file '{sil}'\n")
        for i in ids:
            w = trimmed_wav(i)
            with wave.open(w) as wf: d = wf.getnframes() / wf.getframerate()
            clips[i] = [name, round(t, 3), round(d, 3)]
            f.write(f"file '{w}'\nfile '{sil}'\n"); t += d + gap
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", "48k", os.path.join(OUT, f"{name}.mp3")], check=True)
    return clips


async def main():
    sem = asyncio.Semaphore(6)
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for i in only:  # 다시 만들 클립
        p = os.path.join(TMP, i + ".mp3")
        if os.path.exists(p): os.remove(p)
    await asyncio.gather(*(gen(i, v, t, sem) for i, (v, t) in {**L, **N}.items()))
    clips = {}
    clips.update(build("lines", list(L)))
    clips.update(build("nums", list(N)))
    with open(os.path.join(OUT, "voice.json"), "w") as f:
        json.dump({"sprites": {"lines": "voice_en/lines.mp3", "nums": "voice_en/nums.mp3"}, "clips": clips}, f, separators=(",", ":"))
    with open(os.path.join(TMP, "texts.json"), "w") as f:
        json.dump({i: t for i, (v, t) in {**L, **N}.items()}, f, ensure_ascii=False)
    print(len(L), "lines,", len(N), "numbers")

if __name__ == "__main__":
    asyncio.run(main())
