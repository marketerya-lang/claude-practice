"""달빛 골목 셈 여행 — 캐릭터 음성 스프라이트 생성기.

edge-tts(마이크로소프트 신경망 음성)로 대사·숫자 클립을 만들고,
무음을 잘라 낸 뒤 두 개의 mp3 스프라이트(lines, nums)와 voice.json(오프셋표)로 묶는다.
사용: python3 tools/make_voice.py   (games/moonlit-alley 폴더에서)
"""
import asyncio, json, os, subprocess, wave, sys
import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "voice")
TMP = os.path.join(OUT, "_tmp")
os.makedirs(TMP, exist_ok=True)

# 캐릭터별 목소리 설정 (voice, rate, pitch)
V = {
    "child":  ("ko-KR-SunHiNeural", "+6%", "+45Hz"),   # 문제 읽기·칭찬·호롱이
    "fox":    ("ko-KR-SunHiNeural", "+0%", "+22Hz"),
    "acorn":  ("ko-KR-SunHiNeural", "+16%", "+75Hz"),
    "otter":  ("ko-KR-InJoonNeural", "+6%", "+12Hz"),
    "granny": ("ko-KR-SunHiNeural", "-14%", "-28Hz"),
    "kasa":   ("ko-KR-HyunsuMultilingualNeural", "+14%", "+40Hz"),
    "whale":  ("ko-KR-InJoonNeural", "-16%", "-30Hz"),
    "cat":    ("ko-KR-SunHiNeural", "-8%", "-6Hz"),
    "v0":     ("ko-KR-InJoonNeural", "+4%", "-14Hz"),   # 먹구름 도깨비
    "v1":     ("ko-KR-HyunsuMultilingualNeural", "+16%", "+28Hz"),  # 까마귀
    "v2":     ("ko-KR-SunHiNeural", "+10%", "+30Hz"),   # 안개 장난꾸러기
}
SCENE_VOICE = ["fox", "acorn", "otter", "granny", "kasa", "whale", "cat"]

L = {}  # id -> (voiceKey, text)
def add(i, v, t): L[i] = (v, t)

INTRO = [
    "안녕! 길을 잃었구나. 나는 여우 코유키야. 해가 지기 전에 등불을 밝혀야 집으로 가는 길이 보인단다.",
    "우리는 도토리 정령이야! 다리 건너편으로 가려면 우리 도토리 세는 걸 도와줘~",
    "어이, 꼬마 손님! 연꽃 강을 건너 줄게. 대신 연꽃 수수께끼를 풀어야 해.",
    "어서 오너라. 우리 가게 경단은 이 골목에서 제일 맛있단다. 계산 좀 도와주겠니?",
    "히히! 나는 우산 요괴야. 비가 그치면 우산들이 하나둘 집에 가는데, 몇 개가 남는지 맞혀 봐!",
    "우우웅~ 나는 구름 고래. 하늘에 별을 뿌리는 게 내 일이지. 별을 함께 세어 줄래?",
    "냐옹. 여기까지 잘 왔구나. 이 방울 문제를 풀면 집으로 가는 문을 열어 주마.",
]
OUTRO = [
    "반짝반짝! 등불이 길을 비춰줘. 저 돌다리를 건너 보자!",
    "고마워! 강가에 뱃사공 아저씨가 기다리고 있어.",
    "영차영차~ 다 왔다! 저기 불빛 가득한 시장이 보이지?",
    "옳지, 똑똑하구나! 비 오는 골목에 우산 친구들이 있을 게다. 조심히 가거라.",
    "우와, 다 맞혔네! 하늘을 봐, 고래가 별을 뿜고 있어!",
    "고마워! 저 언덕 위 신사의 고양이님이 마지막 문을 지키고 있어.",
    "딸랑딸랑~ 문이 열렸다! 해가 뜨기 전에 어서 가렴.",
]
for i, (a, b) in enumerate(zip(INTRO, OUTRO)):
    add(f"intro{i}", SCENE_VOICE[i], a)
    add(f"out{i}", SCENE_VOICE[i], b)

# 난이도별 새 캐릭터 세트 (이름은 음성에 넣지 않음)
CHSETS = {
 1: [("granny", "부엉부엉, 안녕! 나는 부엉이 호호란다. 등불을 밝혀야 집으로 가는 길이 보이지. 같이 세어 볼까?", "부엉! 등불이 길을 밝혀 줬어. 저 돌다리로 가 보렴!"),
     ("acorn", "우린 다람쥐 형제야! 도토리를 잔뜩 모으는 중인데, 세는 걸 도와줄래?", "고마워! 강가에서 개구리 뱃사공이 기다리고 있어!"),
     ("otter", "개굴개굴! 꼬마 손님, 강을 건너고 싶니? 연꽃 수수께끼를 풀면 태워 줄게!", "개굴~ 다 왔다! 저기 시장 불빛이 보이지?"),
     ("fox", "어서 와요! 우리 떡집 경단은 쫄깃쫄깃하단다. 계산 좀 도와줄래요?", "고마워요! 골목 안쪽에 두꺼비 우산 장수 아저씨가 있을 거예요."),
     ("kasa", "어이쿠, 손님이네! 나는 두꺼비 우산 장수. 우산이 몇 개 남는지 맞혀 보겠나?", "허허, 다 맞혔구먼! 언덕 위를 보게, 별사슴이 별을 띄우고 있다네."),
     ("whale", "안녕, 작은 친구. 나는 별사슴이야. 내 뿔에서 별이 피어나지. 별을 함께 세어 줄래?", "고마워. 언덕 위 신사의 학 신관님이 마지막 문을 지키고 계셔."),
     ("cat", "어서 오너라. 이 방울 문제를 풀면 집으로 가는 문을 열어 주마.", "딸랑딸랑~ 문이 열렸다! 어서 집으로 가렴.")],
 2: [("acorn", "반짝반짝, 안녕! 나는 반딧불 요정 반짝이야. 등불을 밝혀서 집으로 가는 길을 찾자!", "반짝! 길이 환해졌어. 저 돌다리를 건너 보자!"),
     ("v0", "허허, 어서 오너라. 이 할아버지가 도토리를 모으는데, 숫자가 자꾸 헷갈리는구나. 도와주겠니?", "고맙구나! 강가에 백로 뱃사공이 기다리고 있단다."),
     ("kasa", "어서 타세요, 꼬마 손님. 연꽃 수수께끼를 풀면 강 건너까지 모셔다 드리지요.", "다 왔습니다! 저기 시장 불빛이 보이지요?"),
     ("otter", "어서 와! 곰 아저씨 경단은 달콤하고 따끈하단다. 계산 좀 도와줄래?", "고마워! 골목 안에 거북 할아버지가 우산을 들고 계실 거야."),
     ("whale", "어허, 천천히 오너라. 이 할아버지 우산이 하나둘 날아가는데, 몇 개 남는지 맞혀 보겠니?", "잘했다, 잘했어! 하늘을 보렴, 해파리들이 별을 뿌리고 있구나."),
     ("fox", "둥실둥실~ 우리는 하늘 해파리야. 우리 다리에서 별이 반짝반짝 떨어져. 같이 세어 볼래?", "고마워! 언덕 위 신사의 아기 용 신령님이 마지막 문을 지키고 있어."),
     ("child", "안녕! 나는 아기 용 신령이야. 방울 문제를 풀면 집으로 가는 문을 열어 줄게!", "딸랑딸랑~ 문이 열렸어! 조심히 집에 가!")],
 # 정글 세트 (보통 20까지~)
 3: [("acorn", "투투투! 안녕! 나는 큰부리새 투투야. 정글에서 길을 잃었구나? 반짝 열매를 세면서 길을 밝혀 보자!", "투투! 길이 환해졌어. 저 출렁다리를 건너 보자!"),
     ("kasa", "우끼끼! 우린 원숭이 쌍둥이야! 바나나를 잔뜩 땄는데, 몇 개인지 같이 세어 줄래?", "고마워, 우끼! 강가에 악어 아저씨가 배를 띄우고 기다려!"),
     ("v0", "어흠! 겁내지 마, 나는 착한 악어 뱃사공이란다. 연꽃 수수께끼를 풀면 강 건너까지 태워 주지!", "영차영차~ 다 왔다! 저기 과일 시장이 보이지?"),
     ("granny", "어서 오렴! 우리 가게 망고는 정글에서 제일 달콤하단다. 계산 좀 도와줄래?", "고마워! 숲속 빈터에 소나기가 오니까 청개구리들을 조심해서 지나가렴."),
     ("kasa", "개굴개굴! 소나기가 와서 우리 버섯들이 떠내려가고 있어! 몇 개 남는지 맞혀 줘!", "개굴~ 다 맞혔다! 폭포 위를 봐, 공작새가 별을 뿌리고 있어!"),
     ("fox", "안녕, 작은 친구. 나는 공작새야. 내 깃털에서 별이 피어나지. 별을 함께 세어 줄래?", "고마워. 정글 깊은 곳 옛 사원 문은 호랑이 대장님이 지키고 계셔."),
     ("whale", "어흥! 여기까지 잘 왔구나. 이 보석 문제를 풀면 집으로 가는 문을 열어 주마.", "반짝반짝~ 문이 열렸다! 어서 집으로 가렴.")],
 4: [("acorn", "안녕! 나는 카멜레온 초롱이야. 몸 색깔이 바뀌는 거 봤어? 반짝 열매를 세면서 길을 찾아 보자!", "초롱초롱! 길이 보여. 저 출렁다리로 가 보자!"),
     ("granny", "어어… 어서… 오너라… 할아버지가… 바나나를 세는데… 자꾸 졸려서… 도와주겠니?", "고맙구나… 강가에… 하마 뱃사공이… 기다린단다…"),
     ("otter", "푸하하! 어서 타라, 꼬마 손님! 연꽃 수수께끼를 풀면 강 건너까지 태워 주마!", "첨벙첨벙~ 다 왔다! 저기 과일 시장이 보이지?"),
     ("v0", "어서 와! 아저씨 망고는 말랑말랑 달콤하단다. 계산 좀 도와줄래?", "고마워! 숲속 빈터에 아기 코뿔소가 비를 맞고 있을 거야."),
     ("child", "뿌우! 소나기 때문에 내 버섯들이 떠내려가! 몇 개 남는지 같이 세어 줄래?", "뿌우~ 고마워! 하늘을 봐, 나비 요정들이 별을 뿌리고 있어!"),
     ("fox", "팔랑팔랑~ 우리는 나비 요정이야. 날갯짓할 때마다 별이 떨어져. 같이 세어 볼래?", "고마워! 정글 깊은 옛 사원에 악어 임금님이 마지막 문을 지키고 계셔."),
     ("whale", "어흠, 어서 오너라. 나는 정글의 악어 임금님이다. 이 보석 문제를 풀면 집으로 가는 문을 열어 주마.", "반짝반짝~ 문이 열렸도다! 조심히 집으로 가거라.")],
}
for c, rows in CHSETS.items():
    for i, (v, a, b) in enumerate(rows):
        add(f"c{c}intro{i}", v, a)
        add(f"c{c}out{i}", v, b)

# 문제 문장 조각 — 게임의 QT 표와 똑같아야 한다 (A·B 자리에 숫자+단위가 들어감)
QT = {
    "0+": ["등불이", "켜져 있는데,", "더 켜졌어. 등불은 모두 몇 개일까?"],
    "1+": ["도토리를", "모았는데,", "더 주웠어. 도토리는 모두 몇 개?"],
    "1-": ["도토리가", "있었는데,", "데굴데굴 굴러갔어. 남은 도토리는 몇 개?"],
    "2+": ["연꽃이", "피어 있는데,", "더 피었어. 연꽃은 모두 몇 송이?"],
    "2-": ["연꽃이", "있었는데, 물고기가", "데려갔어. 남은 연꽃은 몇 송이?"],
    "3+": ["경단을 아침에", ", 저녁에", "만들었어. 모두 몇 꼬치일까?"],
    "3-": ["경단이", "있었는데, 손님들이", "사 갔어. 남은 경단은 몇 꼬치?"],
    "4-": ["우산이", "있었는데, 바람이 불어서", "날아갔어. 남은 우산은 몇 개?"],
    "5+": ["하늘에 별이", "떠 있었는데,", "더 떠올랐어. 별은 모두 몇 개?"],
    "5-": ["별이", "있었는데,", "별똥별이 되어 떨어졌어. 남은 별은 몇 개?"],
    "6+": ["방울이", "달려 있는데,", "더 달았어. 방울은 모두 몇 개?"],
    "6-": ["방울이", "있었는데, 바람에", "떨어졌어. 남은 방울은 몇 개?"],
}
for k, parts in QT.items():
    for j, t in enumerate(parts):
        t2 = t.lstrip(", ").strip() if t.strip(", ") else t
        add(f"q{k}{j}", "child", t2)
# 정글 문제 문장 — 게임의 JQT 표와 똑같아야 한다
JQT = {
    "0+": ["반짝 열매가", "달려 있는데,", "더 열렸어. 반짝 열매는 모두 몇 개일까?"],
    "1+": ["바나나를", "땄는데,", "더 땄어. 바나나는 모두 몇 개?"],
    "1-": ["바나나가", "있었는데, 아기 원숭이가", "먹었어. 남은 바나나는 몇 개?"],
    "3+": ["망고를 아침에", ", 저녁에", "땄어. 망고는 모두 몇 개일까?"],
    "3-": ["망고가", "있었는데, 손님들이", "사 갔어. 남은 망고는 몇 개?"],
    "4-": ["버섯이", "있었는데, 소나기에", "떠내려갔어. 남은 버섯은 몇 개?"],
    "6+": ["보석이", "박혀 있는데,", "더 찾았어. 보석은 모두 몇 개?"],
    "6-": ["보석이", "있었는데, 장난꾸러기 원숭이가", "가져갔어. 남은 보석은 몇 개?"],
}
for k, parts in JQT.items():
    for j, t in enumerate(parts):
        t2 = t.lstrip(", ").strip() if t.strip(", ") else t
        add(f"qj{k}{j}", "child", t2)

for i, t in enumerate(["정답이야!", "맞았어, 대단해!", "우와, 척척박사네!", "딩동댕!"]):
    add(f"cheer{i}", "child", t)
add("retry", "child", "아깝다! 다시 골라 볼까?")
add("count", "child", "그림을 손가락으로 하나씩 세어 볼까?")
add("endmain", "fox", "모든 등불을 밝혔어! 완료 스티커를 받았단다.")
add("endgrow", "fox", "호롱이도 한 뼘 더 자랐어.")
KINDS = ["아기 호롱이", "꼬마 호롱이", "날개 호롱이", "수호신 호롱이", "달빛 대신령 호롱이"]
for i in (1, 2, 3, 4):
    add(f"endevo{i}", "fox", f"앗, 호롱이가 {KINDS[i]}로 진화했어!")
    add(f"feedevo{i}", "child", f"냠냠! 호롱이가 {KINDS[i]}로 진화했어!")
add("feedlv", "child", "냠냠! 호롱이 레벨이 올랐어!")
add("treasure", "cat", "여행을 끝까지 마친 상이다, 냐옹. 보물상자를 열어서 호롱이에게 먹여 주렴.")
add("feedyum", "child", "냠냠! 맛있다! 호롱이가 쑥쑥 자랐어!")
add("capture", "child", "와! 등불 주머니에 쏙! 이제 호롱이의 부하가 됐어!")
add("gotwear", "child", "와! 부모님 선물을 받았어! 호롱이가 입어 볼게!")
add("gotbook", "child", "마법서를 얻었어!")
for i, t in enumerate(["불씨 치유!", "지혜의 눈!", "달빛 방패!", "별똥별!", "보름달 대폭발!"]):
    add(f"spell{i}", "child", t)
add("att", "child", "오늘도 와 줬구나! 출석 등불이 켜졌어!")
add("att7", "child", "와! 일주일 연속 출석! 특별 선물이야!")
add("dmintro", "child", "오늘의 미션! 세 문제를 풀어 보자!")
add("dmdone", "child", "오늘의 미션 완료! 내일 또 만나!")
add("mulintro1", "granny", "부엉! 돌발 미션이란다! 곱하기 문제를 맞히면 성장 점수를 두 배로 받지. 하지만 틀리면 점수가 조금 깎인단다.")
add("mulintro2", "acorn", "반짝반짝! 돌발 미션이야! 곱하기 문제를 맞히면 성장 점수를 두 배로 받아! 하지만 틀리면 점수가 조금 깎여.")
add("treasure1", "cat", "여행을 끝까지 마친 상이란다. 보물상자를 열어서 호롱이에게 먹여 주렴.")
add("mulintro3", "acorn", "투투! 돌발 미션이야! 곱하기 문제를 맞히면 성장 점수를 두 배로 받아! 하지만 틀리면 점수가 조금 깎여.")
add("mulintro4", "acorn", "초롱초롱! 돌발 미션이야! 곱하기 문제를 맞히면 성장 점수를 두 배로 받아! 하지만 틀리면 점수가 조금 깎여.")
add("treasure3", "whale", "어흥! 정글 여행을 끝까지 마친 상이다. 보물상자를 열어서 호롱이에게 먹여 주렴.")
add("treasure4", "whale", "어흠, 정글 여행을 끝까지 마친 상이로다. 보물상자를 열어서 호롱이에게 먹여 주거라.")
add("treasure2", "child", "여행을 끝까지 마쳤구나! 상으로 보물상자를 줄게. 열어서 호롱이에게 먹여 줘!")
add("mulintro", "fox", "앗, 돌발 미션이야! 곱하기 문제를 맞히면 성장 점수를 두 배로 받아! 하지만 틀리면 점수가 조금 깎여.")
add("times", "child", "곱하기")
add("mulok", "child", "정답! 성장 점수 두 배!")
add("mulng", "fox", "아쉽다! 성장 점수가 조금 깎였어. 다음엔 맞힐 수 있을 거야!")
add("sticker10", "fox", "스티커 열 장을 다 모았어! 다이소나 편의점에서 선물 하나를 고를 수 있어!")

VIL = [
    dict(hi="흐흐흐! 네가 틀렸던 문제들을 먹구름 속에 숨겨 버렸지! 다시 풀 수 있겠어?",
         hit=["으윽, 구름이 걷힌다!", "앗 따가워!", "안 돼~ 비가 그친다!"],
         lose="으악, 먹구름이 다 걷혔다! 다음엔 안 질 테다~"),
    dict(hi="까악! 네가 틀렸던 문제를 내가 물어 갔지롱! 되찾아 보시지!",
         hit=["까악! 깃털이!", "으앗, 등불을 떨어뜨렸다!", "까아악~ 눈부셔!"],
         lose="까아악~ 등불 다 돌려줄게! 미안해~"),
    dict(hi="메롱~ 틀린 문제들을 안개 속에 꽁꽁 숨겼다! 찾을 수 있을까?",
         hit=["으앗, 안개가 흩어진다!", "간지러워~!", "앗, 들켰다!"],
         lose="안개가 다 사라졌어~ 너 정말 대단하다!"),
]
for i, v in enumerate(VIL):
    vk = f"v{i}"
    add(f"vhi{i}", vk, v["hi"]); add(f"vlose{i}", vk, v["lose"])
    add(f"vthink{i}", vk, "흐흐, 내가 풀어 볼까~?")
    add(f"vgot{i}", vk, "히히, 내가 맞혔지롱!")
    for j, h in enumerate(v["hit"]):
        add(f"vhit{i}{j}", vk, h)
MOVES = ["반짝 불씨", "도토리 굴리기", "꼬리 불꽃", "등불 점프", "날개 바람", "연꽃 다리", "별빛 수호", "아홉 꼬리 불꽃"]
for i, m in enumerate(MOVES):
    add(f"mv{i}", "child", m + "!")
add("shield", "child", "나뭇잎 방패가 막았어!")
add("bwrong", "child", "앗, 틀렸다! 악당 차례야.")
add("bhint", "child", "괜찮아! 그림을 하나씩 세어 보자.")
add("answer", "child", "정답은")
add("plus", "child", "더하기")
add("minus", "child", "빼기")
add("howmuch", "child", "얼마일까?")
ITEMS = {"candy": "힌트 사탕을", "leaf": "나뭇잎 방패를", "fruit": "성장 열매를", "cap": "도토리 모자를",
         "lotus": "연꽃 브로치를", "feather": "별빛 깃털을", "bell": "황금 방울을"}
for k, t in ITEMS.items():
    add(f"got_{k}", "child", f"{t} 얻었어!")

# 숫자 클립
ONE = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]
TEN = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]
def native(n):
    if n == 100: return "백"
    t, o = divmod(n, 10)
    if o == 0: return "스무" if t == 2 else TEN[t]
    return TEN[t] + ONE[o]
SD = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
def sino(n):
    if n == 100: return "백"
    t, o = divmod(n, 10)
    return ((SD[t] if t > 1 else "") + ("십" if t else "")) + SD[o]
N = {}
for n in range(1, 101):
    for u in ("개", "송이", "꼬치"):
        N[f"n{u}{n}"] = ("child", f"{native(n)} {u}")
    N[f"n{n}"] = ("child", f"{sino(n)}.")

async def gen(i, v, t, sem):
    path = os.path.join(TMP, i + ".mp3")
    if os.path.exists(path) and os.path.getsize(path) > 0: return
    voice, rate, pitch = V[v]
    async with sem:
        for attempt in range(4):
            try:
                await edge_tts.Communicate(t, voice, rate=rate, pitch=pitch).save(path)
                return
            except Exception as e:
                if attempt == 3: raise
                await asyncio.sleep(1.5 * (attempt + 1))

import re
FROM_VC = "--from-vc" in sys.argv
# 숫자·문제 문장·기술·아이템 이름, 그리고 변환 후 받아쓰기 점수가 떨어진 대사 11개는 발음이 뭉개져서 AI 음성 그대로 둔다
KEEP_AI = re.compile(r"^(n|q|mv|got_|spell)|^(answer|plus|minus|howmuch|times|c1out0|c4out0|cheer3|endmain|feedevo2|feedevo4|feedyum|att7|mulok|vhit11|vhit22)$")  # 녹음 목소리로 바꾼 voice/_vc/*.wav 로 스프라이트를 다시 묶는다

def trimmed_wav(i):
    src = os.path.join(TMP, i + ".mp3"); dst = os.path.join(TMP, i + ".wav")
    if FROM_VC and not KEEP_AI.match(i):
        src = os.path.join(OUT, "_vc", i + ".wav"); dst = os.path.join(OUT, "_vc", i + ".t.wav")
    af = (("volume=-4dB,alimiter=limit=0.89," if FROM_VC and not KEEP_AI.match(i) else "") + "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,"
          "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-af", af, "-ac", "1", "-ar", "24000", dst], check=True)
    return dst

def build(name, ids):
    gap = 0.18
    sil = os.path.join(TMP, "_sil.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", "-t", str(gap), sil], check=True)
    lst = os.path.join(TMP, f"_{name}.txt"); clips = {}; t = gap
    with open(lst, "w") as f:
        f.write(f"file '{sil}'\n")
        for i in ids:
            w = trimmed_wav(i)
            with wave.open(w) as wf: d = wf.getnframes() / wf.getframerate()
            clips[i] = [name, round(t, 3), round(d, 3)]
            f.write(f"file '{w}'\nfile '{sil}'\n"); t += d + gap
    out = os.path.join(OUT, f"{name}.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", "48k", out], check=True)
    return clips

async def main():
    sem = asyncio.Semaphore(6)
    allc = {**L, **N}
    if not FROM_VC:
        await asyncio.gather(*(gen(i, v, t, sem) for i, (v, t) in allc.items()))
    clips = {}
    clips.update(build("lines", list(L)))
    clips.update(build("nums", list(N)))
    with open(os.path.join(OUT, "voice.json"), "w") as f:
        json.dump({"sprites": {"lines": "voice/lines.mp3", "nums": "voice/nums.mp3"}, "clips": clips}, f, ensure_ascii=False, separators=(",", ":"))
    print(len(L), "lines,", len(N), "numbers")

if __name__ == "__main__":
    asyncio.run(main())
