# 홍보용 이미지: og.jpg(링크 미리보기 1200x630), 정사각 1080 카드, 세로 포스터 1080x1350
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F='/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc'
def font(sz,w='Black'):
    for i in range(12):
        try:
            f=ImageFont.truetype(F,sz,index=i)
            if 'KR' in f.getname()[0]:
                try:f.set_variation_by_name(w)
                except Exception:f.set_variation_by_name('Bold')
                return f
        except Exception:break
    return ImageFont.truetype(F,sz)
GOLD=(255,209,102);WHITE=(255,255,255);SUB=(207,210,255);BG=(29,31,74)
def cover(im,w,h):
    r=max(w/im.width,h/im.height);im=im.resize((round(im.width*r),round(im.height*r)),Image.LANCZOS)
    x=(im.width-w)//2;y=(im.height-h)//2;return im.crop((x,y,x+w,y+h))
def shade(base,box,a=200):
    o=Image.new('RGBA',base.size,(0,0,0,0));ImageDraw.Draw(o).rounded_rectangle(box,36,fill=BG+(a,));return Image.alpha_composite(base,o)
def pill(d,x,y,t,f):
    w=d.textlength(t,font=f);d.rounded_rectangle((x,y,x+w+36,y+f.size+24),(f.size+24)//2,fill=(255,229,0));d.text((x+18,y+10),t,font=f,fill=(58,29,29));return x+w+36
hero=Image.open('art/hero1.png').convert('RGBA')
URL='marketerya-lang.github.io/horongi'
# 1) 링크 미리보기
W,H=1200,630;im=Image.new('RGBA',(W,H),BG+(255,))
h=cover(hero,640,630);im.paste(h,(560,0))
g=Image.new('L',(140,H));[g.putpixel((x,y),int(255*x/139)) for x in range(140) for y in range(H)]
im.paste(Image.new('RGBA',(140,H),BG+(255,)),(560,0),Image.eval(g,lambda v:255-v))
d=ImageDraw.Draw(im)
d.text((56,70),'🏮'.replace('🏮',''),font=font(40))
d.text((56,92),'호롱이',font=font(104),fill=GOLD);d.text((56,212),'수학 모험',font=font(104),fill=WHITE)
d.text((60,360),'그림책 속 동물 친구들과 하는',font=font(34,'Medium'),fill=SUB)
d.text((60,404),'덧셈 · 뺄셈 · 구구단 셈놀이',font=font(34,'Medium'),fill=SUB)
x=60
for t in ['무료','광고 없음','가입 없이 바로']:x=pill(d,x,486,t,font(28,'Bold'))+12
im.convert('RGB').save('promo/og.jpg',quality=88)
# 2) 정사각 카드(인스타·밴드·카페)
S=1080;im=cover(hero,S,S);im=shade(im,(60,S-470,S-60,S-60),215);d=ImageDraw.Draw(im)
d.text((110,S-430),'호롱이 수학 모험',font=font(88),fill=GOLD)
d.text((112,S-318),'5~9세 덧셈·뺄셈·구구단 그림책 게임',font=font(38,'Bold'),fill=WHITE)
x=112
for t in ['무료','광고 없음','가입 없이']:x=pill(d,x,S-250,t,font(32,'Bold'))+14
d.text((112,S-160),URL,font=font(34,'Medium'),fill=SUB)
im.convert('RGB').save('promo/card-square.jpg',quality=90)
# 3) 세로 포스터(맘카페·인스타 피드 4:5)
W,H=1080,1350;im=Image.new('RGBA',(W,H),BG+(255,));im.paste(cover(hero,W,760),(0,0))
fade=Image.new('L',(W,200));[fade.putpixel((x,y),int(255*y/199)) for x in range(W) for y in range(200)]
im.paste(Image.new('RGBA',(W,200),BG+(255,)),(0,560),fade)
d=ImageDraw.Draw(im)
d.text((70,720),'호롱이 수학 모험',font=font(100),fill=GOLD)
lines=['🌙'and'· 동물 친구들이 문제를 읽어 주는 그림책 셈놀이','· 10까지 → 100까지, 아이 속도에 맞춰 6단계','· 타임어택 · 랭킹 · 따라 그리기 · 출석 스티커','· 부모님 리포트로 틀린 문제 확인']
for i,t in enumerate(lines):d.text((76,860+i*62),t,font=font(38,'Bold'),fill=WHITE)
x=76
for t in ['무료','광고 없음','가입 없이 바로']:x=pill(d,x,1130,t,font(34,'Bold'))+14
d.text((76,1230),URL,font=font(38,'Medium'),fill=SUB)
im.convert('RGB').save('promo/poster.jpg',quality=90)
print('ok')
