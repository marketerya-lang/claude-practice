"""index.html(한국어판)에서 영어판 en/index.html을 만든다.

1) i18n/ko_strings.json 번호마다 i18n/en/p*.txt에 적은 영어 번역으로 문자열을 바꾸고
2) 한국어 문법(조사·고유어 수사)·음성·카카오 관련 코드를 영어용으로 고친 뒤
3) 주석·정규식 밖에 한글이 남았는지 검사한다.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path.insert(0, HERE)
from extract import collect, js_literals
from check_en import load

KO = re.compile(r'[가-힣]')
src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
ko = json.load(open(os.path.join(HERE, 'ko_strings.json'), encoding='utf-8'))
T = load()
idx = {x['ko']: i for i, x in enumerate(ko)}


def esc_q(s, q):
    return re.sub(r'(?<!\\)' + re.escape(q), '\\\\' + q, s)


# 1) 문자열 바꾸기 (뒤에서부터)
items = sorted(collect(src), key=lambda x: -x[1])
out = src
for kind, s, e, t in items:
    i = idx.get(t)
    if i is None:
        sys.exit(f'not in ko_strings: {t[:60]}')
    tr = T.get(i)
    if tr is None:  # '=': 아래 코드 패치에서 처리
        continue
    if kind == 'js':
        q = t[0]
        rep = q + (tr if q == '`' else esc_q(tr, q)) + q
    elif kind == 'attr':
        rep = tr.replace('"', '&quot;')
    else:
        rep = tr
    out = out[:s] + rep + out[e:]

# 0) 한국어판 전용 언어 이동 코드는 빼기
out = re.sub(r'<script id="hlsw">.*?</script>\n', '', out, count=1, flags=re.S)
out = re.sub(r'<a class="langsw" id="langsw".*?</style><script>.*?</script>\n', '', out, count=1, flags=re.S)
out = re.sub(r'<link rel="alternate" hreflang=[^>]*>\n', '', out)

# 2) 코드 패치: (찾을 글, 바꿀 글) — 꼭 한 번씩 있어야 함
BASE = 'https://marketerya-lang.github.io/horongi/'
GOOGLE_NOTE = ''
P = [
    ('<html lang="ko">', '<html lang="en">'),
    (f'<link rel="canonical" href="{BASE}">',
     f'<base href="../">\n<link rel="canonical" href="{BASE}en/">\n'
     f'<link rel="alternate" hreflang="ko" href="{BASE}">\n<link rel="alternate" hreflang="en" href="{BASE}en/">\n'
     f'<link rel="alternate" hreflang="x-default" href="{BASE}en/">'),
    ('<link rel="manifest" href="manifest.webmanifest">', '<link rel="manifest" href="en/manifest.webmanifest">'),
    (f'<meta property="og:url" content="{BASE}">', f'<meta property="og:url" content="{BASE}en/">'),
    ('<meta property="og:locale" content="ko_KR">', '<meta property="og:locale" content="en_US">'),
    ("u.lang='ko-KR';u.rate=.92;u.pitch=1.15", "u.lang='en-US';u.rate=.95;u.pitch=1.1"),
    ("u.lang='ko-KR';u.rate=.85", "u.lang='en-US';u.rate=.9"),
    ("TTSC.speak(text,{language:'ko',rate:.85})", "TTSC.speak(text,{language:'en',rate:.9})"),
    # 한국어 캐릭터 음성 대신 영어 음성 폴더(없으면 기기 영어 음성)
    ("fetch('voice/voice.json')", "fetch('voice_en/voice.json')"),
    # 조사·수사
    ("const jo=(w,a,b)=>{const c=w.charCodeAt(w.length-1)-0xAC00;return w+(c>=0&&c<11172&&c%28?a:b)};", "const jo=(w,a,b)=>w;"),
    ("const NO=['','한','두','세','네','다섯','여섯','일곱','여덟','아홉'],NT=['','열','스물','서른','마흔','쉰','예순','일흔','여든','아흔'];", "const NO=[],NT=[];"),
    ("const native=n=>n===100?'백':n%10===0?(n===20?'스무':NT[n/10]):NT[Math.floor(n/10)]+NO[n%10];", "const native=n=>String(n);"),
    ("const SNU='일이삼사오육칠팔구';", "const SNU='';"),
    (re.compile(r"const sino=n=>\{.*?return s\|\|'영'\};"), "const sino=n=>String(n);"),
    ("JUNIT=['개','개','송이','개','개','개','개'];", "JUNIT=['','','','','','',''];"),
    ("const UNIT=['개','개','송이','꼬치','개','개','개'];", "const UNIT=['','','','','','',''];"),
    (re.compile(r"const JQT=\{.*?\};\n", re.S), """const JQT={'0+':(a,b)=>`${a} glow-fruits are hanging, and ${b} more grow. How many glow-fruits are there in all?`,
 '1+':(a,b)=>`We picked ${a} bananas, then picked ${b} more. How many bananas in all?`,'1-':(a,b)=>`There were ${a} bananas, and a baby monkey ate ${b}. How many bananas are left?`,
 '3+':(a,b)=>`We picked ${a} mangoes in the morning and ${b} in the evening. How many mangoes in all?`,'3-':(a,b)=>`There were ${a} mangoes, and customers bought ${b}. How many mangoes are left?`,
 '4-':(a,b)=>`There were ${a} mushrooms, and the rain washed ${b} away. How many mushrooms are left?`,
 '6+':(a,b)=>`${a} jewels are set in the wall, and we found ${b} more. How many jewels in all?`,'6-':(a,b)=>`There were ${a} jewels, and a naughty monkey took ${b}. How many jewels are left?`};
"""),
    (re.compile(r"const QT=\{.*?\};\n", re.S), """const QT={'0+':(a,b)=>`${a} lanterns are lit, and ${b} more light up. How many lanterns are there in all?`,
 '1+':(a,b)=>`We gathered ${a} acorns, then picked up ${b} more. How many acorns in all?`,'1-':(a,b)=>`There were ${a} acorns, and ${b} rolled away. How many acorns are left?`,
 '2+':(a,b)=>`${a} lotus flowers are blooming, and ${b} more bloom. How many lotus flowers in all?`,'2-':(a,b)=>`There were ${a} lotus flowers, and a fish carried ${b} away. How many lotus flowers are left?`,
 '3+':(a,b)=>`We made ${a} dumpling skewers in the morning and ${b} in the evening. How many skewers in all?`,'3-':(a,b)=>`There were ${a} dumpling skewers, and customers bought ${b}. How many skewers are left?`,
 '4-':(a,b)=>`There were ${a} umbrellas, and the wind blew ${b} away. How many umbrellas are left?`,
 '5+':(a,b)=>`${a} stars were in the sky, and ${b} more came out. How many stars in all?`,'5-':(a,b)=>`There were ${a} stars, and ${b} fell as shooting stars. How many stars are left?`,
 '6+':(a,b)=>`${a} bells are hanging, and ${b} more were hung. How many bells in all?`,'6-':(a,b)=>`There were ${a} bells, and the wind knocked ${b} down. How many bells are left?`};
"""),
    (re.compile(r"function qText\(i,op,a,b,spoken\)\{.*?\}\n"), "function qText(i,op,a,b){return qP(i,op)(a,b)}\n"),
    # 공유: 카카오 중계 페이지 대신 기기 공유/복사
    (f"const SHARE_URL='{BASE}'", f"const SHARE_URL='{BASE}en/'"),
    (re.compile(r"function kakaoBind\(el,link,txt,out,before\)\{.*?kakaoSend\(txt,out\)\}\}\n", re.S),
     "function kakaoBind(el,link,txt,out,before){if(!el)return;el.onclick=()=>{before&&before();kakaoSend(txt,out||el.parentNode)}}\n"),
    # 로그인: 카카오 → 구글, 누르기 전에 어른 확인
    # 영어 문제 문장은 숫자로 시작하기도 해서 빈 조각(클립 없음)은 건너뛰기
    ("`q${k}2`]}", "`q${k}2`].filter(x=>!/^q/.test(x)||!VO.clips||VO.clips[x])}"),
    ("provider:'kakao'", "provider:'google'"),
    ("b.onclick=()=>b.dataset.kk==='in'?kakaoLogin():kakaoLogout()",
     "b.onclick=()=>b.dataset.kk==='in'?gate(()=>{$('pc').hidden=true;kakaoLogin()},()=>{$('pc').hidden=true},'Grown-up check · Sign in'):kakaoLogout()"),
    # 노란 카카오 버튼 색 → 구글 흰 버튼 / 금색 공유 버튼
    ("border-radius:12px;background:#FEE500;color:#191919;", "border-radius:12px;background:#fff;color:#1f1f1f;border:1px solid #747775;"),
    ("background:#FEE500;color:#3a1d1d;font:400 21px Jua", "background:#ffd166;color:#3a1d1d;font:400 21px Jua"),
]
for a, b in P:
    if isinstance(a, str):
        n = out.count(a)
        if n != 1:
            sys.exit(f'patch count {n}: {a[:70]}')
        out = out.replace(a, b)
    else:
        out, n = a.subn(lambda m: b, out, count=1)
        if n != 1:
            sys.exit(f'patch regex miss: {a.pattern[:70]}')

# 카카오 말풍선 아이콘 → 공유 아이콘 (여러 곳)
KK = 'M12 4C6.8 4 3 7.2 3 11c0 2.5 1.6 4.6 4 5.8l-.9 3.4 3.9-2.6c.6.1 1.3.2 2 .2 5.2 0 9-3.2 9-7.1S17.2 4 12 4z'
SHARE = 'M18 16a3 3 0 0 0-2.4 1.2l-6.7-3.4a3 3 0 0 0 0-1.6l6.7-3.4A3 3 0 1 0 15 7a3 3 0 0 0 .1.8L8.4 11.2a3 3 0 1 0 0 3.6l6.7 3.4A3 3 0 1 0 18 16z'
out = out.replace(KK, SHARE)
out = out.replace('<text x="12" y="13.6" font-size="5.2" text-anchor="middle" fill="#3a1d1d" font-weight="700" font-family="sans-serif">TALK</text>', '').replace(SHARE + '" fill="#FEE500"', SHARE + '" fill="#ffd166"')

# 언어 고르기 (오른쪽 아래 작은 버튼) + 처음 고른 언어 기억
LANG = ('<a class="langsw" href="./?lang=ko" lang="ko" onclick="try{localStorage.setItem(\'hl\',\'ko\')}catch(e){}">🌐 한국어</a>'
        '<style>.langsw{position:fixed;right:10px;bottom:10px;z-index:50;padding:6px 12px;border-radius:16px;background:#0008;color:#fff;font:14px system-ui,sans-serif;text-decoration:none}@media(max-width:600px){.langsw{position:absolute;top:calc(16px + env(safe-area-inset-top));bottom:auto}}.fr{position:relative}.fr .langsw{position:absolute;top:10px;right:10px;bottom:auto;z-index:3}body.pre>.langsw{display:none}</style><script>(function(){var o=document.getElementById(\'langsw\')||document.querySelector(\'body>.langsw\'),f=document.getElementById(\'front\');if(!o||!f)return;function put(){var c=f.querySelector(\'.fr\');if(c&&!c.querySelector(\'.langsw\')){var k=o.cloneNode(true);k.removeAttribute(\'id\');c.appendChild(k)}var a=document.getElementById(\'hlask\');if(c&&a&&!c.querySelector(\'.hlask\')){var k2=a.cloneNode(true);k2.removeAttribute(\'id\');c.appendChild(k2)}}new MutationObserver(put).observe(f,{childList:true});put();window.langPut=put})()</script>')
out = out.replace('</body>', LANG + '\n</body>', 1)
# 영어판에 들어오면 '영어' 선택을 기억
# 브라우저 언어 때문에 저절로 넘어온 경우(?auto=1)는 '영어'로 기억하지 않고, 위에 한국어 선택 띠를 보여 줘요
out = out.replace('<script>', "<script>try{var hla=/[?&]auto=1/.test(location.search);if(hla)history.replaceState(null,'',location.pathname+location.hash);else if(!localStorage.getItem('hl'))localStorage.setItem('hl','en');window.HL_AUTO=hla}catch(e){}</script>\n<script>", 1)
AUTO = ('<div class="hlask" id="hlask" lang="ko"><span>🌐 한국어로 볼까요?</span>'
        '<a href="./?lang=ko" onclick="try{localStorage.setItem(\'hl\',\'ko\')}catch(e){}">한국어</a>'
        '<button type="button" lang="en" onclick="try{localStorage.setItem(\'hl\',\'en\')}catch(e){}document.body.classList.remove(\'hlauto\')">English</button></div>'
        '<style>.hlask{display:none}body.hlauto .langsw{display:none}'
        'body.hlauto .fr .hlask{display:flex;position:absolute;left:50%;top:10px;transform:translateX(-50%);z-index:4;align-items:center;gap:8px;'
        'padding:7px 8px 7px 14px;border-radius:24px;background:#fffaf0;color:#3a2a20;box-shadow:0 6px 18px #0008;font:15px system-ui,sans-serif;white-space:nowrap}'
        '.hlask a,.hlask button{border:0;border-radius:16px;padding:7px 14px;font:600 15px system-ui,sans-serif;text-decoration:none;cursor:pointer}'
        '.hlask a{background:#ff8a3d;color:#fff}.hlask button{background:#e8e2d6;color:#3a2a20}</style>'
        '<script>try{if(window.HL_AUTO){document.body.classList.add(\'hlauto\');window.langPut&&langPut()}}catch(e){}</script>')
out = out.replace('</body>', AUTO + '\n</body>', 1)

# 3) 검사: 주석·정규식 밖의 한글
left = []
for m in re.finditer(r'<script>(.*?)</script>', out, re.S):
    for s, e, t in js_literals(m.group(1), m.start(1)):
        if KO.search(t) and '한국어' not in t:
            left.append(t[:80])
mask = re.sub(r'<(script|style)\b.*?</\1>', lambda m: ' ' * len(m.group(0)), out, flags=re.S)
mask = re.sub(r'<!--.*?-->', lambda m: ' ' * len(m.group(0)), mask, flags=re.S)
for m in re.finditer(r'>([^<>]*[가-힣][^<>]*)<', mask):
    if '한국어' not in m.group(1):
        left.append('HTML:' + m.group(1)[:80])
os.makedirs(os.path.join(ROOT, 'en'), exist_ok=True)
open(os.path.join(ROOT, 'en', 'index.html'), 'w', encoding='utf-8').write(out)
print('wrote en/index.html', len(out), 'chars; Korean left:', len(left))
for x in left[:30]:
    print('  ', x)
