"""웹 게임 index.html → 앱판 index.html (사용: app_patch.py 원본 결과 ko|en)"""
import sys
src, dst, lang = sys.argv[1:4]
s = open(src, encoding='utf-8').read()
SITE = 'https://marketerya-lang.github.io/horongi/'
def rep(a, b):
    global s
    n = s.count(a)
    if n != 1: sys.exit(f'{lang}: count {n}: {a[:60]}')
    s = s.replace(a, b)
# 서비스 워커는 앱에서 쓰지 않음 (게임 파일이 이미 앱 안에 있음)
rep("<script>if('serviceWorker' in navigator)addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}))</script>\n", '')
rep('<link rel="manifest"', '<link rel="x-manifest"')
# 앱 안 파일 서버는 폴더 주소(en/)를 index.html로 바꿔 주지 않아서 파일 이름까지 씀
if lang == 'ko':
    rep("location.replace('en/'+(h==='en'", "location.replace('en/index.html'+(h==='en'")
    rep('href="en/" lang="en"', 'href="en/index.html" lang="en"')
else:
    rep('class="langsw" href="./?lang=ko"', 'class="langsw" href="index.html?lang=ko"')
    rep('<a href="./?lang=ko"', '<a class="hlko" href="index.html?lang=ko"')  # '한국어로 볼까요?' 띠
APP = """/* 앱판 전용 (Google Play 아동용 정책)
 - 로그인(카카오/구글) 숨김: 앱 안 화면에서는 구글이 로그인을 막고, 아이 앱은 기기 저장만으로 충분
 - 공유하기·바깥 링크는 부모님 확인(곱셈 문제) 뒤에만 */
window.HAPP=1;
kakaoBox=function(){return ''};
(function(){
 var send=kakaoSend;
 kakaoSend=function(txt,out){return new Promise(function(res){gate(function(){$('pc').hidden=true;send(txt,out).then(res,res)},function(){$('pc').hidden=true;res()})})};
 kakaoBind=function(el,link,txt,out,before){if(!el)return;el.onclick=function(){before&&before();kakaoSend(txt,out||el.parentNode)}};
 document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href]');if(!a||a.classList.contains('langsw')||a.classList.contains('hlko'))return;
  var h=a.getAttribute('href');if(!h||h.charAt(0)==='#')return;var u=new URL(a.href,location.href);
  if(u.origin===location.origin)u=new URL(u.pathname.replace(/^\\//,''),'SITE');
  e.preventDefault();e.stopPropagation();gate(function(){$('pc').hidden=true;location.href=u.href},function(){$('pc').hidden=true})},true);
 try{kakaoUI()}catch(e){}
})();
""".replace('SITE', SITE)
# 게임 코드는 <script>\n{ … }\n</script> 블록 안에 있어서, 함수를 바꿔 끼우려면 그 블록 끝에 넣어야 함
i = s.index('<script>\n{\n')
j = s.index('</script>', i)
k = s.rindex('}', i, j)
assert s[k+1:j].strip() == '', repr(s[k-20:j])
s = s[:k] + APP + s[k:]
open(dst, 'w', encoding='utf-8').write(s)
print(lang, 'ok')
