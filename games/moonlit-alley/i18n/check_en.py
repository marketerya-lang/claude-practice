import json,re,glob
ko=json.load(open('i18n/ko_strings.json'))
def load():
    T={}
    for f in sorted(glob.glob('i18n/en/p*.txt')):
        cur=None;buf=[]
        for line in open(f,encoding='utf-8').read().split('\n'):
            m=re.match(r'^@@ (\d+)( =)?$',line)
            if m:
                if cur is not None: T[cur]=('\n'.join(buf)).rstrip('\n') if buf!=None else None
                cur=int(m.group(1)); buf=None if m.group(2) else []
            elif buf is not None: buf.append(line)
        if cur is not None: T[cur]=('\n'.join(buf)).rstrip('\n') if buf is not None else None
    return T
def exprs(s):
    out=[];i=0
    while True:
        j=s.find('${',i)
        if j<0:break
        d=0;k=j
        while k<len(s):
            if s[k]=='{':d+=1
            elif s[k]=='}':
                d-=1
                if d==0:break
            k+=1
        out.append(s[j:k+1]);i=k+1
    return out
if __name__=='__main__':
    T=load()
    miss=[i for i in range(len(ko)) if i not in T]
    print('total',len(T),'missing',miss[:20])
    hang=re.compile('[가-힣]')
    for i,v in T.items():
        if v is None: continue
        s=ko[i]['ko']
        if hang.search(v): print('KOREAN LEFT',i,hang.findall(v)[:8])
        if s[0]=='`':
            a=[e for e in exprs(s[1:-1]) if not hang.search(e)];b=exprs(v)
            for e in a:
                if e not in b: print('EXPR MISSING',i,e[:70])
