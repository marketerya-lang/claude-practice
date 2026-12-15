// 우리 아이 동화 그림책 — 화면 로직
const $ = (s) => document.querySelector(s);
const state = { messages: [], book: null, playing: null };

// ───────── 화면 전환 ─────────
function show(id) {
  for (const s of document.querySelectorAll(".screen")) s.classList.toggle("hidden", s.id !== id);
  if (id === "home") loadShelf();
}
document.querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => show(b.dataset.go)));

async function api(url, body, method = body ? "POST" : "GET") {
  const r = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `요청 실패 (${r.status})`);
  return data;
}

// ───────── ComfyUI 상태 ─────────
async function checkComfy() {
  const el = $("#comfy-status");
  try {
    const s = await api("/api/comfy/status");
    el.className = `status ${s.ok ? "ok" : "bad"}`;
    el.textContent = s.ok ? `🎨 ComfyUI 연결됨${s.customWorkflow ? " · 내 워크플로" : s.using ? ` · ${s.using}` : ""}` : "🎨 ComfyUI 꺼짐";
    el.title = s.ok ? s.url : `${s.url} 에 연결할 수 없어요: ${s.error}`;
  } catch {
    el.className = "status bad";
    el.textContent = "서버 연결 안 됨";
  }
}

// ───────── 홈 / 책장 ─────────
async function loadShelf() {
  const books = await api("/api/books").catch(() => []);
  const shelf = $("#shelf");
  if (!books.length) return (shelf.innerHTML = '<p class="muted">아직 만든 그림책이 없어요.</p>');
  shelf.innerHTML = "";
  for (const b of books) {
    const div = document.createElement("div");
    div.className = "shelf-item";
    div.innerHTML = `<div class="cover"></div><p></p>`;
    const cover = div.querySelector(".cover");
    if (b.cover) cover.style.backgroundImage = `url(${b.cover})`;
    else cover.textContent = "📖";
    div.querySelector("p").textContent = b.title;
    div.onclick = async () => openBook(await api(`/api/books/${b.id}`));
    shelf.append(div);
  }
}

$("#start").onclick = () => {
  state.messages = [];
  $("#messages").innerHTML = "";
  $("#make-book").disabled = true;
  show("chat");
  const hello = "안녕! 나는 이야기 친구 토리야 🐻 우리 같이 동화를 만들어 볼까?\n주인공은 누구로 할까?\nA. 깡충깡충 토끼\nB. 쿵쾅쿵쾅 아기 공룡\nC. 반짝반짝 꼬마 로봇";
  const spoken = showTori(addBubble("assistant", ""), hello);
  state.messages.push({ role: "assistant", content: hello });
  speakIfOn(spoken);
  $("#input").focus();
};

// ───────── 대화 ─────────
function addBubble(role, text) {
  const div = document.createElement("div");
  div.className = `bubble ${role}`;
  div.textContent = text;
  $("#messages").append(div);
  div.scrollIntoView({ behavior: "smooth", block: "end" });
  return div;
}

// 토리 말에서 "A. 보기" 줄을 골라내 세로 버튼으로 보여 준다
function parseReply(text) {
  const opts = [], body = [];
  for (const line of String(text).split("\n")) {
    const m = line.match(/^\s*([A-Da-d])\s*[.)．:]\s*(.+)$/);
    if (m) opts.push({ k: m[1].toUpperCase(), t: m[2].trim() });
    else if (line.trim()) body.push(line.trim());
  }
  return { body: body.join("\n"), opts };
}
function lockChoices() {
  document.querySelectorAll(".choices button").forEach((b) => (b.disabled = true));
}
function showTori(el, text) {
  const { body, opts } = parseReply(text);
  el.textContent = "";
  const q = document.createElement("div");
  q.textContent = body;
  el.append(q);
  if (opts.length) {
    const box = document.createElement("div");
    box.className = "choices";
    for (const o of opts) {
      const b = document.createElement("button");
      const k = document.createElement("b");
      k.textContent = o.k;
      const t = document.createElement("span");
      t.textContent = o.t;
      b.append(k, t);
      b.onclick = () => {
        lockChoices();
        b.classList.add("pick");
        sendMessage(o.t, true);
      };
      box.append(b);
    }
    const tip = document.createElement("p");
    tip.className = "tip";
    tip.textContent = "다른 생각이 있으면 아래에 직접 말해 줘도 돼!";
    box.append(tip);
    el.append(box);
  }
  el.scrollIntoView({ behavior: "smooth", block: "end" });
  return body + (opts.length ? " " + opts.map((o) => `${o.k}, ${o.t}.`).join(" ") : "");
}

async function sendMessage(text, picked = false) {
  text = text.trim();
  if (!text) return;
  if (!picked) $("#input").value = "";
  lockChoices();
  addBubble("user", text);
  state.messages.push({ role: "user", content: text });
  const typing = addBubble("assistant typing", "생각하는 중…");
  $("#send").disabled = true;
  try {
    const { reply } = await api("/api/chat", { messages: state.messages });
    typing.remove();
    const spoken = showTori(addBubble("assistant", ""), reply);
    state.messages.push({ role: "assistant", content: reply });
    speakIfOn(spoken);
  } catch (e) {
    typing.remove();
    addBubble("assistant", `앗, 문제가 생겼어요: ${e.message}`);
  } finally {
    $("#send").disabled = false;
    $("#make-book").disabled = state.messages.filter((m) => m.role === "user").length < 3;
  }
}
$("#send").onclick = () => sendMessage($("#input").value);
$("#input").onkeydown = (e) => e.key === "Enter" && !e.isComposing && sendMessage($("#input").value);

// 음성 입력 (Chrome·Edge·Safari)
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!Recognition) $("#mic").classList.add("hidden");
else {
  const rec = new Recognition();
  rec.lang = "ko-KR";
  rec.interimResults = true;
  let listening = false;
  rec.onresult = (e) => ($("#input").value = [...e.results].map((r) => r[0].transcript).join(""));
  rec.onend = () => {
    listening = false;
    $("#mic").classList.remove("listening");
    if ($("#input").value.trim()) sendMessage($("#input").value);
  };
  $("#mic").onclick = () => {
    if (listening) return rec.stop();
    speechSynthesis.cancel();
    $("#input").value = "";
    listening = true;
    $("#mic").classList.add("listening");
    rec.start();
  };
}

// ───────── 읽어 주기 (브라우저 TTS) ─────────
function koVoice() {
  const voices = speechSynthesis.getVoices().filter((v) => v.lang.startsWith("ko"));
  return voices.find((v) => /yuna|sunhi|heami|female|google/i.test(v.name)) || voices[0];
}
function speak(text, { onend, rate = 0.9 } = {}) {
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "ko-KR";
  u.voice = koVoice() || null;
  u.rate = rate;
  u.pitch = 1.1;
  if (onend) u.onend = u.onerror = onend;
  speechSynthesis.speak(u);
  return u;
}
function speakIfOn(text) {
  if ($("#speak-replies").checked) speak(text, { rate: 1 });
}
speechSynthesis.getVoices();

// ───────── 그림책 만들기 ─────────
$("#make-book").onclick = async () => {
  const btn = $("#make-book");
  btn.disabled = true;
  btn.textContent = "📖 그림책 원고 쓰는 중…";
  try {
    const book = await api("/api/storybook", { messages: state.messages, style: $("#style").value });
    openBook(book);
    drawAll();
  } catch (e) {
    alert(e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "📖 그림책으로 만들기";
  }
};

function openBook(book) {
  state.book = book;
  $("#book-title").textContent = book.title;
  const wrap = $("#pages");
  wrap.innerHTML = "";
  book.pages.forEach((p, i) => {
    const el = document.createElement("div");
    el.className = "page";
    el.innerHTML = `<div class="pic"></div><div class="body"><div class="num">${i + 1}쪽</div><textarea></textarea><button class="redo">🔄 다시 그리기</button></div>`;
    const ta = el.querySelector("textarea");
    ta.value = p.text;
    ta.onchange = () => {
      p.text = ta.value;
      api(`/api/books/${book.id}/pages/${i}`, { text: p.text }, "PUT").catch((e) => alert(e.message));
    };
    el.querySelector(".redo").onclick = () => drawPage(i);
    wrap.append(el);
    setPic(i);
  });
  updateProgress();
  refreshGames();
  show("book");
}

function setPic(i, loading = false) {
  const pic = $("#pages").children[i]?.querySelector(".pic");
  if (!pic) return;
  const img = state.book.pages[i].image;
  pic.classList.toggle("loading", loading);
  pic.style.backgroundImage = img && !loading ? `url(${img})` : "";
  pic.textContent = !img && !loading ? "아직 그림이 없어요" : "";
}

function updateProgress(msg) {
  const done = state.book.pages.filter((p) => p.image).length;
  $("#book-progress").textContent = msg || `그림 ${done} / ${state.book.pages.length}장 완성`;
}

async function drawPage(i) {
  setPic(i, true);
  try {
    const { image } = await api(`/api/books/${state.book.id}/pages/${i}/image`, {});
    state.book.pages[i].image = image;
  } catch (e) {
    updateProgress(`⚠️ ${i + 1}쪽 그림 실패: ${e.message}`);
    setPic(i);
    throw e;
  }
  setPic(i);
  updateProgress();
}

async function drawAll() {
  const btn = $("#draw-all");
  btn.disabled = true;
  try {
    for (let i = 0; i < state.book.pages.length; i++) {
      if (!state.book.pages[i].image) await drawPage(i);
    }
  } catch {
    /* 메시지는 drawPage에서 표시 */
  } finally {
    btn.disabled = false;
  }
}
$("#draw-all").onclick = drawAll;

// ───────── 따라 말하기 ─────────
// 토리가 읽기 → 아이가 [따라 말하기]를 눌러 녹음(+음성 인식) → 별. 저절로 다음 쪽으로 넘어가지 않는다.
const PRAISE = ["우와, 또박또박 정말 잘했어!", "멋지다! 별 하나 줄게!", "토리도 깜짝 놀랐어! 최고야!", "목소리가 아주 씩씩해!"];
const norm = (s) => String(s).replace(/[^가-힣a-zA-Z0-9]/g, "").toLowerCase();
function lcs(a, b) {
  const row = new Array(b.length + 1).fill(0);
  for (let i = 1; i <= a.length; i++) {
    let prev = 0;
    for (let j = 1; j <= b.length; j++) {
      const t = row[j];
      row[j] = a[i - 1] === b[j - 1] ? prev + 1 : Math.max(row[j], row[j - 1]);
      prev = t;
    }
  }
  return row[b.length];
}
const wordHit = (w, heard) => { const n = norm(w); return !n || heard.includes(n) || (n.length >= 3 && lcs(n, heard) / n.length >= 0.75); };
function lightWords(heard) {
  const h = norm(heard);
  let all = true;
  document.querySelectorAll("#words .w").forEach((w) => { const hit = wordHit(w.textContent, h); w.classList.toggle("lit", hit); if (!hit) all = false; });
  return all;
}
const hint = (t) => ($("#hint").textContent = t);
function speakAsync(text, rate = 0.9) {
  return new Promise((ok) => speak(text, { rate, onend: () => ok() }));
}
function renderStars(box, total, got, now) {
  box.innerHTML = "";
  for (let i = 0; i < total; i++) { const s = document.createElement("span"); s.textContent = "★"; s.className = got[i] ? "on" : i === now ? "now" : ""; box.append(s); }
}

const P = { i: 0, got: [], tries: 0, heard: "", voices: [], token: null, lid: 0 };
const R = { active: false, stream: null, media: null, recog: null, timer: null };

function openPractice() {
  Object.assign(P, { i: 0, got: [], tries: 0, heard: "", voices: [] });
  state.playing = P;
  $("#player").classList.remove("hidden");
  $("#pdone").classList.add("hidden");
  $("#ppage").style.display = "contents";
  showPage(0);
}
function closePlayer() {
  stopRec(true);
  state.playing = null;
  speechSynthesis.cancel();
  $("#player").classList.add("hidden");
}
async function showPage(i) {
  const pages = state.book.pages;
  if (i < 0) i = 0;
  if (i >= pages.length) return finish();
  stopRec(true);
  Object.assign(P, { i, tries: 0, heard: "" });
  const token = (P.token = {});
  $("#player-img").src = pages[i].image || "";
  const words = $("#words");
  words.innerHTML = "";
  pages[i].text.split(/\s+/).filter(Boolean).forEach((w) => { const s = document.createElement("span"); s.className = "w"; s.textContent = w; words.append(s); });
  $("#mine").disabled = !P.voices[i];
  $("#next").classList.remove("ready");
  $("#prev").disabled = i === 0;
  renderStars($("#stars"), pages.length, P.got, i);
  await listen(token, 0.85);
}
async function listen(token, rate) {
  if (P.token !== token || !state.playing) return;
  $("#rec").classList.remove("turn");
  $("#words").classList.add("say");
  document.querySelectorAll("#words .w").forEach((w) => w.classList.remove("lit"));
  hint("토리가 읽어 줄게. 잘 들어 봐!");
  const id = ++P.lid;
  await speakAsync(state.book.pages[P.i].text, rate);
  if (P.token !== token || P.lid !== id || !state.playing || R.active) return;
  $("#words").classList.remove("say");
  $("#rec").classList.add("turn");
  hint("이제 네 차례! 빨간 단추를 누르면 녹음이 시작돼.");
}

async function startRec() {
  if (R.active) return stopRec();
  speechSynthesis.cancel();
  P.heard = "";
  document.querySelectorAll("#words .w").forEach((w) => w.classList.remove("lit"));
  $("#words").classList.remove("say");
  R.active = true;
  $("#rec").classList.remove("turn");
  $("#rec").classList.add("on");
  $("#rec").innerHTML = "다 했어";
  hint("녹음 중… 또박또박 따라 말해 봐!");
  const page = P.i;
  // 1) 목소리 녹음
  try {
    R.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (!R.active) { R.stream.getTracks().forEach((t) => t.stop()); return; }
    const chunks = [];
    R.media = new MediaRecorder(R.stream);
    R.media.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    R.media.onstop = () => {
      if (chunks.length) {
        if (P.voices[page]) URL.revokeObjectURL(P.voices[page]);
        P.voices[page] = URL.createObjectURL(new Blob(chunks, { type: chunks[0].type }));
        if (P.i === page) $("#mine").disabled = false;
      }
    };
    R.media.start();
  } catch (e) {
    R.media = null;
    if (!Recognition) {
      R.active = false;
      resetRecButton();
      hint("마이크를 켤 수 없어요. 주소창 옆 마이크 권한을 '허용'으로 바꿔 주세요.");
      return;
    }
  }
  // 2) 음성 인식 (낱말 불 켜기·판정)
  if (Recognition) {
    const r = (R.recog = new Recognition());
    r.lang = "ko-KR";
    r.interimResults = true;
    r.continuous = true;
    r.onresult = (e) => {
      P.heard = [...e.results].map((x) => x[0].transcript).join(" ");
      if (lightWords(P.heard)) setTimeout(() => stopRec(), 400);
    };
    r.onerror = (e) => { if (e.error === "not-allowed") hint("마이크 권한을 '허용'으로 바꿔 주세요."); };
    r.onend = () => R.active && R.recog === r && stopRec();
    try { r.start(); } catch {}
  }
  R.timer = setTimeout(() => stopRec(), 12000); // 너무 길어지지 않게
}
function resetRecButton() {
  $("#rec").classList.remove("on");
  $("#rec").innerHTML = "따라<br />말하기";
}
function stopRec(silent = false) {
  if (!R.active) return;
  R.active = false;
  clearTimeout(R.timer);
  const recog = R.recog;
  R.recog = null;
  try { recog && recog.stop(); } catch {}
  try { R.media && R.media.state !== "inactive" && R.media.stop(); } catch {}
  R.stream && R.stream.getTracks().forEach((t) => t.stop());
  R.stream = R.media = null;
  resetRecButton();
  if (!silent) judge();
}
async function judge() {
  const token = P.token;
  const total = state.book.pages.length;
  if (Recognition && !norm(P.heard)) {
    hint("토리가 잘 못 들었어. 빨간 단추를 누르고 조금 더 크게 말해 줘!");
    $("#rec").classList.add("turn");
    return;
  }
  const target = norm(state.book.pages[P.i].text);
  const ok = !Recognition || lightWords(P.heard) || (target && lcs(target, norm(P.heard)) / target.length >= 0.7);
  if (ok || P.tries >= 1) {
    P.got[P.i] = true;
    renderStars($("#stars"), total, P.got, P.i);
    document.querySelectorAll("#words .w").forEach((w) => w.classList.add("lit"));
    const msg = ok ? PRAISE[Math.floor(Math.random() * PRAISE.length)] : "열심히 했으니 별 하나!";
    hint(`${msg} 내 목소리도 들어 보고, 다음 쪽으로 가자!`);
    $("#next").classList.add("ready");
    await speakAsync(msg, 1);
  } else {
    P.tries++;
    hint("거의 다 왔어! 토리랑 한 번 더 해 볼까?");
    await speakAsync("거의 다 왔어! 토리랑 한 번 더 해 볼까?", 1);
    listen(token, 0.72);
  }
}
function finish() {
  stopRec(true);
  speechSynthesis.cancel();
  const n = P.got.filter(Boolean).length;
  $("#ppage").style.display = "none";
  $("#pdone").classList.remove("hidden");
  renderStars($("#stars"), state.book.pages.length, P.got, -1);
  renderStars($("#done-stars"), state.book.pages.length, P.got, -1);
  $("#done-msg").textContent = `${state.book.title} — 별 ${n}개를 모았어!`;
  speak(`다 해냈어! 별 ${n}개를 모았어. 정말 멋지다!`, { rate: 1 });
}

// ───────── 국어 놀이 (games.js) ─────────
function refreshGames() {
  const ok = window.ToriGames && state.book ? ToriGames.available(state.book, state.book.pages.map((p) => p.text)) : {};
  document.querySelectorAll("[data-game]").forEach((b) => (b.hidden = !ok[b.dataset.game]));
}
function openGame(kind) {
  if (!window.ToriGames || !state.book) return;
  stopRec(true);
  speechSynthesis.cancel();
  ToriGames.open(kind, {
    book: state.book,
    lines: state.book.pages.map((p) => p.text),
    say: (t, r) => speakAsync(t, r),
    pic: (i) => state.book.pages[i]?.image || "",
  });
}
document.querySelectorAll("[data-game]").forEach((b) => (b.onclick = () => openGame(b.dataset.game)));

$("#play").onclick = openPractice;
$("#replay").onclick = openPractice;
$("#rec").onclick = startRec;
$("#again").onclick = () => { stopRec(true); listen(P.token, 0.85); };
$("#mine").onclick = () => { const u = P.voices[P.i]; if (u) { speechSynthesis.cancel(); new Audio(u).play().catch(() => {}); } };
$("#prev").onclick = () => showPage(P.i - 1);
$("#next").onclick = () => showPage(P.i + 1);
$("#close").onclick = closePlayer;
document.addEventListener("keydown", (e) => {
  if (!state.playing) return;
  if (e.key === "Escape") closePlayer();
});

// 크롬 "앱 설치"용 서비스 워커
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

checkComfy();
setInterval(checkComfy, 15000);
show("home");
