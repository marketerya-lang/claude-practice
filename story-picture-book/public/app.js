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
  if (onend) u.onend = onend;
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

// ───────── 영상처럼 보기 ─────────
function playPage(i) {
  const pages = state.book.pages;
  if (i < 0) i = 0;
  if (i >= pages.length) return closePlayer();
  state.playing = { index: i, paused: false };
  const img = $("#player-img");
  img.className = "";
  void img.offsetWidth; // 애니메이션 다시 시작
  img.src = pages[i].image || "";
  img.className = pages[i].image ? "fade kenburns" : "";
  $("#player-text").textContent = pages[i].text;
  $("#pause").textContent = "⏸";
  // 따라 말하기: 토리가 읽고 → 아이가 따라 말할 시간(문장 길이만큼) → 다음 쪽
  const line = pages[i].text;
  const repeatMs = 2000 + line.replace(/\s/g, "").length * 450;
  speak(line, {
    rate: 0.82,
    onend: () => {
      if (!state.playing || state.playing.index !== i || state.playing.paused) return;
      $("#player-text").textContent = `${line}\n🎤 따라 말해 봐!`;
      setTimeout(() => state.playing?.index === i && !state.playing.paused && playPage(i + 1), repeatMs);
    },
  });
}
function closePlayer() {
  state.playing = null;
  speechSynthesis.cancel();
  $("#player").classList.add("hidden");
  document.fullscreenElement && document.exitFullscreen();
}
$("#play").onclick = () => {
  $("#player").classList.remove("hidden");
  $("#player").requestFullscreen?.().catch(() => {});
  playPage(0);
};
$("#prev").onclick = () => playPage(state.playing.index - 1);
$("#next").onclick = () => playPage(state.playing.index + 1);
$("#close").onclick = closePlayer;
$("#pause").onclick = () => {
  const p = state.playing;
  p.paused = !p.paused;
  if (p.paused) {
    speechSynthesis.pause();
    $("#player-img").style.animationPlayState = "paused";
  } else {
    speechSynthesis.resume();
    $("#player-img").style.animationPlayState = "running";
  }
  $("#pause").textContent = p.paused ? "▶" : "⏸";
};
document.addEventListener("keydown", (e) => {
  if (!state.playing) return;
  if (e.key === "Escape") closePlayer();
  if (e.key === "ArrowRight") playPage(state.playing.index + 1);
  if (e.key === "ArrowLeft") playPage(state.playing.index - 1);
});

checkComfy();
setInterval(checkComfy, 15000);
show("home");
