"""index.html에서 한글이 들어간 JS 문자열·HTML 글자를 뽑아 i18n/ko_strings.json으로 저장."""
import re, json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'index.html')
KO = re.compile(r'[가-힣]')

def js_literals(code, base):
    """JS 코드에서 (시작, 끝, 원문) 문자열 리터럴 목록. 주석 제외, 템플릿은 바깥 것 하나로."""
    out = []; i = 0; n = len(code); prev = ''
    while i < n:
        c = code[i]
        if c == '/' and code[i+1:i+2] == '/':
            j = code.find('\n', i); i = n if j < 0 else j; continue
        if c == '/' and code[i+1:i+2] == '*':
            j = code.find('*/', i+2); i = n if j < 0 else j+2; continue
        if c in '\'"':
            j = i+1
            while j < n and code[j] != c:
                j += 2 if code[j] == '\\' else 1
            out.append((base+i, base+j+1, code[i:j+1])); i = j+1; prev = 'x'; continue
        if c == '`':
            j = i+1; depth = 0
            while j < n:
                ch = code[j]
                if ch == '\\': j += 2; continue
                if depth == 0 and ch == '`': break
                if ch == '$' and code[j+1:j+2] == '{': depth += 1; j += 2; continue
                if depth and ch == '{': depth += 1
                elif depth and ch == '}': depth -= 1
                elif depth and ch in '\'"`':
                    # 안쪽 문자열 건너뛰기
                    q = ch; k = j+1; d2 = 0
                    while k < n:
                        if code[k] == '\\': k += 2; continue
                        if q == '`' and code[k] == '$' and code[k+1:k+2] == '{': d2 += 1; k += 2; continue
                        if q == '`' and d2 and code[k] == '}': d2 -= 1; k += 1; continue
                        if code[k] == q and not d2: break
                        k += 1
                    j = k
                j += 1
            out.append((base+i, base+j+1, code[i:j+1])); i = j+1; prev = 'x'; continue
        if c == '/' and prev in '(,=:[!&|?{};+-*%<>~^' or (c == '/' and prev == ''):
            j = i+1; cls = False
            while j < n and code[j] != '\n':
                if code[j] == '\\': j += 2; continue
                if code[j] == '[': cls = True
                elif code[j] == ']': cls = False
                elif code[j] == '/' and not cls: break
                j += 1
            i = j+1; prev = 'x'; continue
        if not c.isspace():
            prev = c
            m = re.match(r'(return|typeof|case|in|of|else|do)\b', code[i:])
            if m and (i == 0 or not (code[i-1].isalnum() or code[i-1] in '_$')):
                prev = ''; i += len(m.group(0)); continue
        i += 1
    return out

def collect(src):
    items = []
    for m in re.finditer(r'<script>(.*?)</script>', src, re.S):
        for s, e, t in js_literals(m.group(1), m.start(1)):
            if KO.search(re.sub(r'//[^\n]*', '', t) if t[0] != '`' else t):
                items.append(('js', s, e, t))
    # HTML 부분(스크립트·스타일 밖): 태그 사이 글자와 속성값
    mask = re.sub(r'<(script|style)\b.*?</\1>', lambda m: ' '*len(m.group(0)), src, flags=re.S)
    mask = re.sub(r'<!--.*?-->', lambda m: ' '*len(m.group(0)), mask, flags=re.S)
    for m in re.finditer(r'>([^<>]*[가-힣][^<>]*)<', mask):
        items.append(('html', m.start(1), m.end(1), src[m.start(1):m.end(1)]))
    for m in re.finditer(r'(content|aria-label|title|alt|placeholder)="([^"]*[가-힣][^"]*)"', mask):
        items.append(('attr', m.start(2), m.end(2), src[m.start(2):m.end(2)]))
    return items

if __name__ == '__main__':
    src = open(SRC, encoding='utf-8').read()
    items = collect(src)
    uniq = {}
    for k, s, e, t in items:
        uniq.setdefault(t, {'kind': k, 'n': 0, 'line': src.count('\n', 0, s)+1})['n'] += 1
    out = [{'ko': t, **v} for t, v in sorted(uniq.items(), key=lambda kv: kv[1]['line'])]
    json.dump(out, open(os.path.join(HERE, 'ko_strings.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(items), 'occurrences,', len(out), 'unique,', sum(len(x['ko']) for x in out), 'chars')
