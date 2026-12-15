// 토리 국어 놀이 — 문장 만들기 · 낱말 카드 · 이야기 퀴즈
// 체험판(play/)과 로컬 버전(public/)이 함께 쓰는 파일.
// 사용: ToriGames.open("build" | "words" | "quiz", { book, lines, say, pic })
//   book  : { title, words: [{word, meaning}], quiz: [{q, options, answer}] }
//   lines : 쪽마다 따라 말할 문장 배열
//   say   : (text, rate) => Promise  — 읽어 주기
//   pic   : (i) => 그림 URL 또는 ""
(() => {
  const CSS = `
.tg{position:fixed;inset:0;z-index:20;background:var(--bg,#fbf6ee);color:var(--ink,#2e2620);display:flex;flex-direction:column;align-items:center;padding:14px 16px 24px;overflow-y:auto;font-family:"Gowun Dodum",system-ui,sans-serif;word-break:keep-all}
.tg[hidden]{display:none}
.tg *{box-sizing:border-box;min-width:0}
.tg button{font:17px Jua,system-ui,sans-serif;border:0;border-radius:999px;padding:10px 20px;min-height:44px;cursor:pointer;background:var(--line,#efe5d8);color:inherit}
.tg button:focus-visible{outline:3px solid #ff7a59;outline-offset:2px}
.tg .tg-top{width:100%;max-width:720px;display:flex;justify-content:space-between;align-items:center;gap:8px}
.tg .tg-top b{font:20px Jua,sans-serif;font-weight:400}
.tg .tg-x{background:none;color:#9a8b7e}
.tg .tg-stars{display:flex;gap:5px;font-size:20px}.tg .tg-stars span{color:#e6dccd}.tg .tg-stars span.on{color:#ffb020}
.tg .tg-body{width:100%;max-width:720px;flex:1;display:flex;flex-direction:column;align-items:center;gap:16px;margin-top:10px}
.tg .tg-pic{width:min(100%,420px);aspect-ratio:4/3;border-radius:24px;overflow:hidden;background:#e9f3ec}
.tg .tg-pic img{width:100%;height:100%;object-fit:cover;display:block}
.tg .tg-hint{min-height:1.6em;text-align:center;color:#9a8b7e;font-size:18px;margin:0}
.tg .tg-go{background:#2f6b4f;color:#fff}
.tg .tg-row{display:flex;gap:10px;flex-wrap:wrap;justify-content:center}
/* 문장 만들기 */
.tg .slots{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;min-height:64px}
.tg .slot{min-width:64px;min-height:56px;border-radius:16px;border:3px dashed #e2d3bf;display:grid;place-items:center;padding:4px 12px;font:clamp(24px,5vw,36px) Jua,sans-serif}
.tg .slot.fill{border:3px solid #2f6b4f;background:#2f6b4f;color:#fff}
.tg .chips{display:flex;flex-wrap:wrap;justify-content:center;gap:10px}
.tg .chip{font:clamp(24px,5vw,34px) Jua,sans-serif;background:#fff;border-radius:16px;padding:8px 16px;box-shadow:0 3px 0 #e2d3bf}
.tg .chip.used{visibility:hidden}
.tg .chip.no{animation:tg-shake .35s}
@keyframes tg-shake{25%{transform:translateX(-6px)}75%{transform:translateX(6px)}}
/* 낱말 카드 */
.tg .card{width:min(100%,460px);background:#fff;border-radius:28px;padding:26px 20px;text-align:center;box-shadow:0 10px 30px -18px #6b4b2a66}
.tg .syl{display:flex;justify-content:center;gap:8px;flex-wrap:wrap}
.tg .sy{font:clamp(40px,11vw,64px) Jua,sans-serif;min-width:1.4em;padding:6px 8px 10px;border-radius:18px;background:#fbf6ee;position:relative}
.tg .sy.bat{background:#fff1c9}
.tg .sy.bat::after{content:"";position:absolute;left:30%;right:30%;bottom:6px;height:5px;border-radius:3px;background:#ff7a59}
.tg .sy.on{background:#2f6b4f;color:#fff}
.tg .mean{font-size:20px;line-height:1.5;margin:18px 0 4px}
.tg .legend{font-size:14px;color:#9a8b7e;margin:8px 0 0}
.tg .legend i{display:inline-block;width:18px;height:5px;border-radius:3px;background:#ff7a59;vertical-align:middle;margin-right:4px}
/* 받아쓰기 */
.tg .seg{display:flex;gap:4px;background:var(--line,#efe5d8);border-radius:999px;padding:4px}
.tg .seg button{min-height:36px;padding:6px 14px;font-size:15px;background:none;color:#9a8b7e}
.tg .seg button[aria-pressed=true]{background:#fff;color:inherit;box-shadow:0 1px 4px #0001}
.tg .num{font:18px Jua,sans-serif;color:#9a8b7e;margin:0}
.tg .pad{position:relative;width:100%;touch-action:none;border-radius:20px;background:#fff;box-shadow:0 1px 0 #e2d3bf}
.tg .pad canvas{position:absolute;inset:0;width:100%;height:100%;border-radius:20px}
.tg .ans{display:flex;justify-content:center;gap:6px;flex-wrap:wrap}
.tg .ans .sy{font-size:clamp(34px,9vw,54px)}
.tg .ans .sp{width:18px}
/* 퀴즈 */
.tg .q{font:clamp(22px,4.5vw,30px)/1.35 Jua,sans-serif;text-align:center;margin:0}
.tg .opts{display:flex;flex-direction:column;gap:10px;width:min(100%,460px)}
.tg .opt{display:flex;gap:12px;align-items:center;text-align:start;background:#fff;border-radius:20px;font:20px "Gowun Dodum",sans-serif;padding:12px 16px}
.tg .opt b{flex:none;display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:#2f6b4f;color:#fff;font:17px Jua,sans-serif}
.tg .opt.right{background:#2f6b4f;color:#fff}.tg .opt.right b{background:#fff;color:#2f6b4f}
.tg .opt.wrong{opacity:.35}
.tg .tg-done{text-align:center;margin:auto}.tg .tg-done h2{font:clamp(30px,6vw,44px) Jua,sans-serif;margin:0 0 10px}
.tg .tg-done .tg-stars{justify-content:center;font-size:36px;margin:10px 0 20px}
@media (prefers-color-scheme:dark){.tg .chip,.tg .card,.tg .opt{background:#221f2e}.tg .sy{background:#17151f}.tg .sy.bat{background:#4a3d18}}
@media (prefers-reduced-motion:reduce){.tg *{animation:none!important}}`;

  const PRAISE = ["딩동댕! 정말 잘했어!", "우와, 최고야!", "맞았어! 멋지다!", "척척박사네!"];
  const pick = (a) => a[Math.floor(Math.random() * a.length)];
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const hasBatchim = (ch) => { const c = ch.charCodeAt(0); return c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 !== 0; };
  const shuffle = (arr) => { const a = arr.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  let root = null, ctx = null, run = 0;
  function ensure() {
    if (!document.getElementById("tg-css")) { const s = el("style"); s.id = "tg-css"; s.textContent = CSS; document.head.append(s); }
    if (!root) { root = el("div", "tg"); root.setAttribute("role", "dialog"); document.body.append(root); }
    root.hidden = false; root.innerHTML = "";
    return root;
  }
  function close() { run++; if (root) { root.hidden = true; root.innerHTML = ""; } try { speechSynthesis.cancel(); } catch {} ctx && ctx.onClose && ctx.onClose(); }
  function frame(title) {
    const r = ensure();
    const top = el("div", "tg-top"), stars = el("div", "tg-stars"), x = el("button", "tg-x", "닫기 ✕");
    x.onclick = close; top.append(el("b", "", title), stars, x);
    const body = el("div", "tg-body");
    r.append(top, body);
    return { body, stars };
  }
  function drawStars(box, n, got) { box.innerHTML = ""; for (let i = 0; i < n; i++) { const s = el("span", got[i] ? "on" : "", "★"); box.append(s); } }
  function done(title, got, total, again) {
    const r = ensure(), d = el("div", "tg-done"), st = el("div", "tg-stars"), n = got.filter(Boolean).length;
    drawStars(st, total, got);
    const row = el("div", "tg-row"), a = el("button", "tg-go", "한 번 더"), x = el("button", "", "그만하기");
    a.onclick = again; x.onclick = close; row.append(a, x);
    d.append(el("h2", "", title), el("p", "", `별 ${n}개를 모았어!`), st, row); r.append(d);
    ctx.say(`${title} 별 ${n}개를 모았어!`, 1);
  }

  // ① 문장 만들기: 섞인 낱말을 순서대로 눌러 문장 완성 (어순·띄어쓰기)
  function build() {
    const my = ++run;
    const rounds = ctx.lines.map((t, i) => ({ i, words: String(t).split(/\s+/).filter(Boolean) })).filter((r) => r.words.length >= 2);
    const got = [];
    const { body, stars } = frame("🧩 문장 만들기");
    const step = async (k) => {
      if (my !== run) return;
      if (k >= rounds.length) return done("문장 박사가 됐어!", got, rounds.length, build);
      drawStars(stars, rounds.length, got);
      const R = rounds[k]; body.innerHTML = "";
      const url = ctx.pic(R.i);
      if (url) { const p = el("div", "tg-pic"), img = el("img"); img.src = url; img.alt = ""; p.append(img); body.append(p); }
      const slots = el("div", "slots"), chips = el("div", "chips"), hint = el("p", "tg-hint", "토리가 읽어 줄게. 낱말을 순서대로 눌러 봐!");
      const row = el("div", "tg-row"), again = el("button", "", "다시 듣기"), next = el("button", "tg-go", "다음 →");
      next.hidden = true; row.append(again, next);
      R.words.forEach(() => slots.append(el("div", "slot")));
      let order = shuffle(R.words.map((w, j) => j));
      if (order.every((v, j) => v === j)) order.reverse();
      let at = 0, misses = 0;
      order.forEach((j) => {
        const c = el("button", "chip", R.words[j]);
        c.onclick = () => {
          if (c.classList.contains("used") || at >= R.words.length) return;
          if (c.textContent === R.words[at]) {
            c.classList.add("used"); const s = slots.children[at]; s.textContent = c.textContent; s.classList.add("fill"); at++;
            if (at === R.words.length) {
              got[k] = true; drawStars(stars, rounds.length, got);
              const m = misses ? "다 맞췄어! 잘했어!" : pick(PRAISE);
              hint.textContent = m; next.hidden = false;
              ctx.say(m, 1).then(() => my === run && ctx.say(R.words.join(" "), 0.85));
            }
          } else {
            misses++; c.classList.remove("no"); void c.offsetWidth; c.classList.add("no");
            hint.textContent = `음, "${R.words[at]}"부터 찾아볼까?`;
          }
        };
        chips.append(c);
      });
      again.onclick = () => ctx.say(R.words.join(" "), 0.8);
      next.onclick = () => step(k + 1);
      body.append(slots, chips, hint, row);
      ctx.say(R.words.join(" "), 0.85);
    };
    step(0);
  }

  // ② 낱말 카드: 글자 나눠 보기, 받침 있는 글자 표시, 쉬운 뜻
  function words() {
    const my = ++run, list = (ctx.book.words || []).filter((w) => w && w.word);
    const seen = [];
    const { body, stars } = frame("📖 낱말 카드");
    const show = (k) => {
      if (my !== run) return;
      if (k >= list.length) return done("낱말 카드를 다 봤어!", seen, list.length, words);
      seen[k] = true; drawStars(stars, list.length, seen);
      const W = list[k]; body.innerHTML = "";
      const card = el("div", "card"), syl = el("div", "syl");
      [...String(W.word)].filter((ch) => ch.trim()).forEach((ch) => {
        const b = el("button", "sy" + (hasBatchim(ch) ? " bat" : ""), ch);
        b.setAttribute("aria-label", `${ch}${hasBatchim(ch) ? ", 받침 있는 글자" : ""}`);
        b.onclick = () => { b.classList.add("on"); ctx.say(ch, 0.7).then(() => b.classList.remove("on")); };
        syl.append(b);
      });
      const bats = [...new Set([...String(W.word)].filter(hasBatchim))];
      card.append(syl, el("p", "mean", W.meaning || ""));
      if (bats.length) { const lg = el("p", "legend"); lg.append(el("i"), document.createTextNode(`받침 있는 글자: ${bats.join(", ")}`)); card.append(lg); }
      const row = el("div", "tg-row"), prev = el("button", "", "← 앞"), hear = el("button", "", "🔊 듣기"), next = el("button", "tg-go", k === list.length - 1 ? "다 봤어!" : "다음 →");
      prev.disabled = k === 0;
      prev.onclick = () => show(k - 1); next.onclick = () => show(k + 1);
      hear.onclick = () => ctx.say(`${W.word}. ${W.meaning || ""}`, 0.85);
      row.append(prev, hear, next);
      body.append(card, el("p", "tg-hint", "글자를 하나씩 눌러 소리를 들어 봐!"), row);
      ctx.say(`${W.word}. ${W.meaning || ""}`, 0.85);
    };
    show(0);
  }

  // ③ 이야기 퀴즈: 누가·어디서·무슨 일·기분 (이해력)
  function quiz() {
    const my = ++run, list = (ctx.book.quiz || []).filter((q) => q && q.q && Array.isArray(q.options) && q.options.length >= 2 && q.options[q.answer] != null);
    const got = [];
    const { body, stars } = frame("❓ 이야기 퀴즈");
    const ask = (k) => {
      if (my !== run) return;
      if (k >= list.length) return done("이야기를 아주 잘 기억했어!", got, list.length, quiz);
      drawStars(stars, list.length, got);
      const Q = list[k]; body.innerHTML = "";
      const opts = el("div", "opts"), hint = el("p", "tg-hint", ""), next = el("button", "tg-go", "다음 문제 →");
      next.hidden = true; next.onclick = () => ask(k + 1);
      let tries = 0, solved = false;
      Q.options.forEach((t, j) => {
        const b = el("button", "opt"), key = el("b", "", "ABCD"[j]); b.append(key, el("span", "", String(t)));
        b.onclick = () => {
          if (solved || b.classList.contains("wrong")) return;
          if (j === Q.answer) {
            solved = true; b.classList.add("right"); if (tries === 0) got[k] = true; drawStars(stars, list.length, got);
            const m = tries === 0 ? pick(PRAISE) : "맞아, 바로 그거야!"; hint.textContent = m; next.hidden = false; ctx.say(m, 1);
          } else { tries++; b.classList.add("wrong"); hint.textContent = "다시 생각해 볼까?"; ctx.say("다시 생각해 볼까?", 1); }
        };
        opts.append(b);
      });
      const hear = el("button", "", "🔊 문제 듣기");
      const speakQ = () => ctx.say(`${Q.q} ${Q.options.map((t, j) => `${"ABCD"[j]}, ${t}.`).join(" ")}`, 0.9);
      hear.onclick = speakQ;
      const row = el("div", "tg-row"); row.append(hear, next);
      body.append(el("p", "q", Q.q), opts, hint, row);
      speakQ();
    };
    ask(0);
  }

  // ④ 받아쓰기: 토리가 불러 주면 손으로 쓰거나(✍️) 맞는 글자를 골라요(👆)
  const J = { ga: 0xac00 };
  const split3 = (ch) => { const c = ch.charCodeAt(0) - J.ga; return [Math.floor(c / 588), Math.floor((c % 588) / 28), c % 28]; };
  const join3 = (a, b, c) => String.fromCharCode(J.ga + a * 588 + b * 28 + c);
  const isH = (ch) => { const c = ch.charCodeAt(0); return c >= 0xac00 && c <= 0xd7a3; };
  const JONG_TO_CHO = { 1: 0, 2: 1, 4: 2, 7: 3, 8: 5, 16: 6, 17: 7, 19: 9, 20: 10, 22: 12, 23: 14, 24: 15, 25: 16, 26: 17, 27: 18 };
  const JONG_SWAP = [[1, 24, 2], [4, 21], [17, 26], [7, 19, 20, 22, 23, 25, 27], [8, 0]];
  const JUNG_SWAP = [[1, 5], [3, 7], [10, 11, 15], [4, 8], [13, 18]];
  const CHO_SWAP = [[0, 1, 15], [3, 4, 16], [7, 8, 17], [9, 10], [12, 13, 14]];
  const alt = (groups, v) => { const g = groups.find((x) => x.includes(v)); return g ? g.filter((x) => x !== v) : []; };
  // 7살이 자주 헷갈리는 틀린 글자 만들기: 소리 나는 대로(연음) → 받침 → 모음(ㅐ/ㅔ) → 된소리
  function wrongSpellings(word) {
    const cs = [...word], out = new Set();
    for (let i = 0; i < cs.length - 1; i++) {
      if (!isH(cs[i]) || !isH(cs[i + 1])) continue;
      const [a, b, c] = split3(cs[i]), [d, e, f] = split3(cs[i + 1]);
      if (c && d === 11 && JONG_TO_CHO[c] != null) { const w = cs.slice(); w[i] = join3(a, b, 0); w[i + 1] = join3(JONG_TO_CHO[c], e, f); out.add(w.join("")); }
    }
    const good = [], weak = [];
    cs.forEach((ch, i) => {
      if (!isH(ch)) return;
      const [a, b, c] = split3(ch);
      const put = (list, x) => { const w = cs.slice(); w[i] = x; list.push(w.join("")); };
      if (c) alt(JONG_SWAP, c).forEach((x) => put(good, join3(a, b, x)));
      else if (i < cs.length - 1) put(weak, join3(a, b, 4));
      alt(JUNG_SWAP, b).forEach((x) => put(good, join3(a, x, c)));
      alt(CHO_SWAP, a).forEach((x) => put(weak, join3(x, b, c)));
    });
    [...shuffle(good), ...shuffle(weak)].forEach((w) => out.add(w));
    out.delete(word);
    return [...out];
  }
  function dictItems() {
    const clean = (t) => String(t).replace(/[^가-힣\s]/g, "").trim().replace(/\s+/g, " ");
    const fromWords = (ctx.book.words || []).map((w) => clean(w && w.word));
    const fromLines = ctx.lines.flatMap((t) => clean(t).split(" "));
    const seen = new Set(), list = [];
    for (const w of [...fromWords, ...fromLines]) {
      const n = w.replace(/\s/g, "").length;
      if (n < 2 || n > 6 || seen.has(w) || wrongSpellings(w).length < 2) continue;
      seen.add(w); list.push(w);
    }
    // 받침 있는 낱말을 앞쪽에
    return list.sort((x, y) => [...y].filter(hasBatchim).length - [...x].filter(hasBatchim).length).slice(0, 6);
  }
  function syllables(word) {
    const box = el("div", "ans");
    [...word].forEach((ch) => box.append(ch === " " ? el("span", "sp") : el("span", "sy" + (hasBatchim(ch) ? " bat" : ""), ch)));
    return box;
  }
  function makePad(cells) {
    const pad = el("div", "pad"), cv = el("canvas");
    pad.style.height = "min(46vw, 220px)";
    pad.append(cv);
    let g = null, drawing = false, inked = false;
    const guide = () => {
      const r = pad.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
      cv.width = r.width * dpr; cv.height = r.height * dpr; g = cv.getContext("2d"); g.scale(dpr, dpr);
      const size = Math.min(r.height - 20, (r.width - 20) / cells), x0 = (r.width - size * cells) / 2, y0 = (r.height - size) / 2;
      g.strokeStyle = "#e9dcc8"; g.lineWidth = 2; g.setLineDash([]);
      for (let k = 0; k < cells; k++) g.strokeRect(x0 + k * size, y0, size, size);
      g.setLineDash([6, 6]); g.lineWidth = 1;
      for (let k = 0; k < cells; k++) { g.beginPath(); g.moveTo(x0 + k * size + size / 2, y0 + 6); g.lineTo(x0 + k * size + size / 2, y0 + size - 6); g.moveTo(x0 + k * size + 6, y0 + size / 2); g.lineTo(x0 + (k + 1) * size - 6, y0 + size / 2); g.stroke(); }
      g.setLineDash([]); g.strokeStyle = "#2e2620"; g.lineWidth = Math.max(5, size / 16); g.lineCap = g.lineJoin = "round"; inked = false;
    };
    const pt = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener("pointerdown", (e) => { drawing = true; cv.setPointerCapture(e.pointerId); const [x, y] = pt(e); g.beginPath(); g.moveTo(x, y); g.lineTo(x + 0.1, y + 0.1); g.stroke(); inked = true; });
    cv.addEventListener("pointermove", (e) => { if (!drawing) return; const [x, y] = pt(e); g.lineTo(x, y); g.stroke(); });
    const up = () => (drawing = false);
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
    requestAnimationFrame(guide);
    return { pad, clear: guide, inked: () => inked };
  }
  let dictMode = "write";
  function dictation() {
    const my = ++run, items = dictItems(), got = [];
    const { body, stars } = frame("✏️ 받아쓰기");
    const read = (k) => ctx.say(`${k + 1}번. ${items[k]}. ${items[k]}.`, 0.8);
    const step = (k) => {
      if (my !== run) return;
      if (k >= items.length) return done("받아쓰기 끝! 정말 잘했어!", got, items.length, dictation);
      drawStars(stars, items.length, got);
      const W = items[k]; body.innerHTML = "";
      const seg = el("div", "seg"), mw = el("button", "", "✍️ 손으로 쓰기"), mp = el("button", "", "👆 골라 쓰기");
      mw.setAttribute("aria-pressed", String(dictMode === "write")); mp.setAttribute("aria-pressed", String(dictMode === "pick"));
      mw.onclick = () => { dictMode = "write"; step(k); }; mp.onclick = () => { dictMode = "pick"; step(k); };
      seg.append(mw, mp);
      const hint = el("p", "tg-hint", ""), row = el("div", "tg-row"), again = el("button", "", "🔊 다시 듣기"), next = el("button", "tg-go", k === items.length - 1 ? "다 했어!" : "다음 →");
      again.onclick = () => read(k); next.onclick = () => step(k + 1); next.hidden = true;
      body.append(seg, el("p", "num", `${k + 1}번`));
      const finish = (ok, msg) => { if (ok) got[k] = true; drawStars(stars, items.length, got); hint.textContent = msg; next.hidden = false; ctx.say(msg, 1); };
      if (dictMode === "write") {
        const cells = W.replace(/\s/g, "").length, P = makePad(cells), answer = el("div");
        const clear = el("button", "", "지우기"), check = el("button", "tg-go", "다 썼어!");
        hint.textContent = "잘 듣고 네모 칸에 손가락으로 써 봐!";
        clear.onclick = () => P.clear();
        check.onclick = () => {
          if (!P.inked()) { hint.textContent = "먼저 칸에 써 봐!"; return; }
          answer.innerHTML = ""; answer.append(el("p", "num", "정답"), syllables(W));
          const yes = el("button", "tg-go", "⭕ 똑같이 썼어"), no = el("button", "", "✏️ 다시 써 볼래");
          yes.onclick = () => { row.innerHTML = ""; row.append(again, next); finish(true, pick(PRAISE)); };
          no.onclick = () => { answer.innerHTML = ""; P.clear(); row.innerHTML = ""; row.append(again, clear, check); hint.textContent = "괜찮아! 정답을 떠올리며 다시 써 보자."; read(k); };
          row.innerHTML = ""; row.append(yes, no);
          hint.textContent = "내가 쓴 글자랑 똑같은지 비교해 봐! 받침도 살펴봐.";
          ctx.say(`정답은 ${W}. 내가 쓴 거랑 똑같은지 볼까?`, 0.9);
        };
        row.append(again, clear, check);
        body.append(P.pad, answer, hint, row);
      } else {
        const opts = el("div", "opts"), choices = shuffle([W, ...wrongSpellings(W).slice(0, 2)]);
        let tries = 0, solved = false;
        hint.textContent = "잘 듣고 맞게 쓴 글자를 골라 봐!";
        choices.forEach((t, j) => {
          const b = el("button", "opt"); b.append(el("b", "", "ABC"[j]), el("span", "", t)); b.style.fontSize = "clamp(24px,6vw,32px)";
          b.onclick = () => {
            if (solved || b.classList.contains("wrong")) return;
            if (t === W) { solved = true; b.classList.add("right"); opts.after(syllables(W)); finish(tries === 0, tries === 0 ? pick(PRAISE) : "맞아! 받침을 잘 기억해 두자."); }
            else { tries++; b.classList.add("wrong"); hint.textContent = "소리는 비슷하지만 글자가 달라. 다시 골라 볼까?"; ctx.say("다시 골라 볼까?", 1); }
          };
          opts.append(b);
        });
        row.append(again);
        body.append(opts, hint, row);
        row.append(next);
      }
      read(k);
    };
    step(0);
  }

  window.ToriGames = {
    // 이 책으로 할 수 있는 놀이 목록
    available(book, lines) {
      return {
        build: (lines || []).some((t) => String(t).trim().split(/\s+/).length >= 2),
        words: Array.isArray(book && book.words) && book.words.some((w) => w && w.word),
        quiz: Array.isArray(book && book.quiz) && book.quiz.length > 0,
        dictation: (() => { const keep = ctx; ctx = { book: book || {}, lines: lines || [] }; try { return dictItems().length > 0; } finally { ctx = keep; } })(),
      };
    },
    open(kind, opts) {
      ctx = { pic: () => "", say: () => Promise.resolve(), ...opts };
      ({ build, words, quiz, dictation })[kind]?.();
    },
    close,
  };
})();
