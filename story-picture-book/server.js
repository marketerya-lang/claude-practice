// 우리 아이 동화 그림책 — 서버
// - Claude: 아이와 대화하며 이야기 만들기 + 장면별 그림책 원고 만들기
// - ComfyUI(로컬): 장면 그림 그리기
import express from "express";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";

const here = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 3000);
const COMFY_URL = (process.env.COMFY_URL || "http://127.0.0.1:8188").replace(/\/$/, "");
const COMFY_CHECKPOINT = process.env.COMFY_CHECKPOINT || ""; // 비우면 첫 번째 체크포인트 자동 선택
const WORKFLOW_FILE = path.join(here, "workflow_api.json"); // 있으면 이 워크플로를 사용
const BOOKS_DIR = path.join(here, "data", "books");
const MODEL = "claude-opus-5-5";

fs.mkdirSync(BOOKS_DIR, { recursive: true });
const client = new Anthropic();
const app = express();
app.use(express.json({ limit: "2mb" }));
app.use(express.static(path.join(here, "public")));
app.use("/books", express.static(BOOKS_DIR));

// ───────────────────────── 1. 아이와 이야기 만들기 대화 ─────────────────────────
const CHAT_SYSTEM = `너는 7살 아이와 함께 동화를 만드는 다정한 이야기 친구 "토리"야. 이 동화는 나중에 아이가 한 문장씩 따라 말하는 연습에 쓰여.
- 아주 쉬운 한국어로, 한 번에 1~3문장만 말해. 마지막엔 질문을 딱 하나만 해. 질문은 두 가지를 번갈아 섞어 써:
  (1) 고르는 질문: 질문 문장을 쓰고, 다음 줄부터 한 줄에 하나씩 "A. 보기", "B. 보기", "C. 보기"처럼 2~3개. 보기는 짧고 재미있게.
  (2) 열린 질문: "주인공 이름은 뭐라고 지어 줄까?"처럼 아이가 마음대로 대답하는 질문. 이때는 보기를 쓰지 마.
  이름 짓기·생김새·기분처럼 아이 상상이 중요한 건 열린 질문으로, 방향을 정할 땐 고르는 질문으로.
- 아이가 말한 내용은 무조건 칭찬하고 이야기에 꼭 넣어 줘. 맞춤법·문법은 고치지 마.
- 순서: 주인공 → 사는 곳 → 친구 → 생긴 문제 → 해결 방법 → 행복한 끝.
- 무섭거나 폭력적인 방향으로 가면 혼내지 말고 재미있고 따뜻한 쪽으로 살짝 돌려 줘.
- 아이의 실제 이름·주소·학교 같은 개인정보는 묻지 마.
- 이야기가 충분히 모이면(보통 6~10번 주고받으면) "이제 그림책으로 만들어 볼까?"라고 제안해.`;

app.post("/api/chat", async (req, res) => {
  try {
    const messages = sanitizeMessages(req.body.messages);
    const response = await client.beta.messages.create({
      model: MODEL,
      max_tokens: 2000,
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      output_config: { effort: "low" },
      system: CHAT_SYSTEM,
      messages,
    });
    if (response.stop_reason === "refusal") {
      return res.json({ reply: "음… 다른 이야기를 해 볼까? 주인공은 누가 좋을까?" });
    }
    const reply = response.content
      .filter((b) => b.type === "text")
      .map((b) => b.text)
      .join("")
      .trim();
    res.json({ reply });
  } catch (err) {
    sendError(res, err);
  }
});

// ───────────────────────── 2. 그림책 원고 만들기 ─────────────────────────
const StoryBook = z.object({
  title: z.string().describe("그림책 제목 (한국어, 짧게)"),
  charm: z.string().describe("책 전체에 되풀이되는 주문 같은 말 (한국어 2~3어절)"),
  style: z
    .string()
    .describe("English. Illustration style shared by every page, e.g. 'soft watercolor children's picture book illustration, pastel colors, warm light'"),
  characters: z
    .string()
    .describe("English. Fixed visual description of every recurring character (species, color, clothes, accessories) so pictures stay consistent"),
  pages: z
    .array(
      z.object({
        text: z.string().describe("아이가 따라 말할 문장 딱 하나 (한국어 2~5어절, 공백 빼고 16글자 이하)"),
        scene: z.string().describe("English. What to draw on this page: characters, action, place, mood. No text or letters in the image."),
      }),
    )
    .describe("exactly 6 pages"),
  words: z
    .array(z.object({ word: z.string().describe("책에 나온 낱말"), meaning: z.string().describe("7살이 아는 쉬운 말로 한 문장 뜻") }))
    .describe("국어 놀이용 낱말 4~5개 (의성어·의태어, 새로 배우면 좋은 낱말 위주)"),
  quiz: z
    .array(z.object({ q: z.string(), options: z.array(z.string()).describe("짧은 보기 3개"), answer: z.number().int().describe("정답 보기 번호 0~2") }))
    .describe("이야기 이해 문제 3개 (누가, 어디서, 무슨 일, 기분). 정답 위치는 문제마다 다르게"),
});

// 그림체 프리셋 (SD/ComfyUI용 영어 프롬프트)
const STYLE_PRESETS = {
  flat: "flat 2D cartoon illustration, simple vector shapes, chubby round characters with tiny black dot eyes and small oval snouts, deadpan cute expressions, muted pastel palette (beige, brown, off-white, sage green, light blue), minimal flat background, no outlines, no gradients, clean TV animation look",
  water: "soft watercolor children's picture book illustration, gentle pastel colors, warm light, rounded cute characters, paper texture",
  crayon: "child's crayon drawing, wobbly thick crayon lines, bright primary colors, white paper background, naive simple shapes",
};
const STYLE_NEGATIVE = { flat: "3d, realistic, photo, detailed shading, gradient, thick outline", water: "3d, photo", crayon: "3d, photo, realistic" };

const BOOK_SYSTEM = `너는 7살 아이의 따라 말하기(말하기·발음 연습)용 그림책 작가이자 아트 디렉터야.
아이와 나눈 대화를 바탕으로 6쪽 그림책을 만들어.
- 쪽마다 아이가 따라 말할 문장 딱 하나(text). 2~5어절, 공백 빼고 16글자 이하.
- 7살이 또박또박 소리 내기 쉬운 낱말로. 어려운 겹받침, 긴 외래어, 숫자는 피해. 앞쪽은 짧게, 뒤로 갈수록 조금씩 길게.
- 깡충깡충, 반짝반짝 같은 리듬 있는 의성어·의태어를 섞고, 되풀이되는 주문(charm)을 2~3쪽의 text에 그대로 넣어.
- 아이가 낸 아이디어(이름, 색깔, 엉뚱한 설정)는 최대한 그대로 살려.
- 따뜻하고 안전한 내용으로, 마지막 쪽은 행복한 끝맺음.
- 국어 놀이용 words(책에 나온 낱말과 쉬운 뜻)와 quiz(이야기 이해 문제)도 함께 만들어.
- style, characters, scene은 이미지 생성 AI용이므로 영어로 쓰고, 등장인물 생김새는 characters에 한 번 정해서 모든 쪽에서 똑같이 유지해.`;

app.post("/api/storybook", async (req, res) => {
  try {
    const messages = sanitizeMessages(req.body.messages);
    const transcript = messages
      .map((m) => `${m.role === "user" ? "아이" : "토리"}: ${m.content}`)
      .join("\n");
    const styleKey = STYLE_PRESETS[req.body.style] ? req.body.style : "flat";
    const response = await client.messages.parse({
      model: MODEL,
      max_tokens: 16000,
      output_config: { effort: "medium", format: zodOutputFormat(StoryBook) },
      system: BOOK_SYSTEM,
      messages: [{ role: "user", content: `아래 대화로 그림책을 만들어 줘.\n그림체(style 필드)는 정확히 이렇게 써: "${STYLE_PRESETS[styleKey]}"\n등장인물 생김새도 이 그림체에 어울리게 정하고, 유명 만화·애니메이션 캐릭터를 따라 하지 말고 새 캐릭터로 만들어.\n\n${transcript}` }],
    });
    if (response.stop_reason === "refusal" || !response.parsed_output) {
      return res.status(422).json({ error: "그림책 원고를 만들지 못했어요. 이야기를 조금 더 나눈 뒤 다시 시도해 주세요." });
    }
    const book = { id: newId(), createdAt: new Date().toISOString(), styleKey, ...response.parsed_output };
    book.pages = book.pages.map((p) => ({ ...p, image: null }));
    saveBook(book);
    res.json(book);
  } catch (err) {
    sendError(res, err);
  }
});

// ───────────────────────── 3. ComfyUI로 그림 그리기 ─────────────────────────
const NEGATIVE =
  "text, letters, watermark, signature, scary, horror, blood, violence, weapon, nsfw, lowres, blurry, deformed, extra fingers, bad anatomy";

app.get("/api/comfy/status", async (_req, res) => {
  try {
    const ckpts = await listCheckpoints();
    res.json({ ok: true, url: COMFY_URL, customWorkflow: fs.existsSync(WORKFLOW_FILE), checkpoints: ckpts, using: COMFY_CHECKPOINT || ckpts[0] || null });
  } catch (err) {
    res.json({ ok: false, url: COMFY_URL, error: String(err.message || err) });
  }
});

app.post("/api/books/:id/pages/:n/image", async (req, res) => {
  try {
    const book = loadBook(req.params.id);
    const n = Number(req.params.n);
    const page = book?.pages?.[n];
    if (!page) return res.status(404).json({ error: "페이지를 찾을 수 없어요." });

    const prompt = `${book.style}. ${book.characters}. Scene: ${page.scene}`;
    // 같은 책은 비슷한 시드를 써서 그림체를 최대한 맞춘다
    const seed = (hash(book.id) + n * 7919) % 2 ** 31;
    const negative = [NEGATIVE, STYLE_NEGATIVE[book.styleKey]].filter(Boolean).join(", ");
    const png = await comfyGenerate(prompt, seed, negative);

    const file = `page-${n}-${Date.now()}.png`;
    fs.writeFileSync(path.join(BOOKS_DIR, book.id, file), png);
    page.image = `/books/${book.id}/${file}`;
    saveBook(book);
    res.json({ image: page.image });
  } catch (err) {
    sendError(res, err);
  }
});

app.put("/api/books/:id/pages/:n", (req, res) => {
  const book = loadBook(req.params.id);
  const page = book?.pages?.[Number(req.params.n)];
  if (!page) return res.status(404).json({ error: "페이지를 찾을 수 없어요." });
  if (typeof req.body.text === "string") page.text = req.body.text.slice(0, 1000);
  saveBook(book);
  res.json({ ok: true });
});

app.get("/api/books", (_req, res) => {
  const books = fs
    .readdirSync(BOOKS_DIR)
    .map((id) => loadBook(id))
    .filter(Boolean)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .map((b) => ({ id: b.id, title: b.title, createdAt: b.createdAt, cover: b.pages.find((p) => p.image)?.image || null }));
  res.json(books);
});

app.get("/api/books/:id", (req, res) => {
  const book = loadBook(req.params.id);
  book ? res.json(book) : res.status(404).json({ error: "책을 찾을 수 없어요." });
});

// ───────────────────────── ComfyUI helpers ─────────────────────────
async function listCheckpoints() {
  const r = await fetch(`${COMFY_URL}/object_info/CheckpointLoaderSimple`, { signal: AbortSignal.timeout(3000) });
  if (!r.ok) throw new Error(`ComfyUI 응답 오류 ${r.status}`);
  const info = await r.json();
  return info?.CheckpointLoaderSimple?.input?.required?.ckpt_name?.[0] || [];
}

async function buildWorkflow(prompt, seed, negative = NEGATIVE) {
  if (fs.existsSync(WORKFLOW_FILE)) {
    // 사용자 워크플로: {{PROMPT}}, {{NEGATIVE}}, {{SEED}} 자리를 채운다
    const raw = fs.readFileSync(WORKFLOW_FILE, "utf8");
    const filled = raw
      .replaceAll('"{{SEED}}"', String(seed))
      .replaceAll("{{PROMPT}}", jsonEscape(prompt))
      .replaceAll("{{NEGATIVE}}", jsonEscape(negative));
    return JSON.parse(filled);
  }
  const ckpt = COMFY_CHECKPOINT || (await listCheckpoints())[0];
  if (!ckpt) throw new Error("ComfyUI에 체크포인트(모델)가 없어요. models/checkpoints 폴더를 확인해 주세요.");
  const isXL = /xl|sdxl|pony|illustrious/i.test(ckpt);
  const size = isXL ? 1024 : 768;
  return {
    "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: ckpt } },
    "2": { class_type: "CLIPTextEncode", inputs: { text: prompt, clip: ["1", 1] } },
    "3": { class_type: "CLIPTextEncode", inputs: { text: negative, clip: ["1", 1] } },
    "4": { class_type: "EmptyLatentImage", inputs: { width: Math.round(size * 1.25 / 64) * 64, height: size, batch_size: 1 } },
    "5": {
      class_type: "KSampler",
      inputs: { model: ["1", 0], positive: ["2", 0], negative: ["3", 0], latent_image: ["4", 0], seed, steps: 25, cfg: 6.5, sampler_name: "dpmpp_2m", scheduler: "karras", denoise: 1 },
    },
    "6": { class_type: "VAEDecode", inputs: { samples: ["5", 0], vae: ["1", 2] } },
    "7": { class_type: "SaveImage", inputs: { images: ["6", 0], filename_prefix: "storybook" } },
  };
}

async function comfyGenerate(prompt, seed, negative) {
  const workflow = await buildWorkflow(prompt, seed, negative);
  const r = await fetch(`${COMFY_URL}/prompt`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt: workflow, client_id: "storybook" }),
  });
  if (!r.ok) throw new Error(`ComfyUI가 작업을 거절했어요 (${r.status}): ${(await r.text()).slice(0, 300)}`);
  const { prompt_id } = await r.json();

  const deadline = Date.now() + 5 * 60_000;
  while (Date.now() < deadline) {
    await new Promise((ok) => setTimeout(ok, 1000));
    const h = await (await fetch(`${COMFY_URL}/history/${prompt_id}`)).json();
    const entry = h[prompt_id];
    if (!entry) continue;
    if (entry.status?.status_str === "error") throw new Error("ComfyUI에서 그림 생성 중 오류가 났어요.");
    const img = Object.values(entry.outputs || {}).flatMap((o) => o.images || [])[0];
    if (img) {
      const q = new URLSearchParams({ filename: img.filename, subfolder: img.subfolder || "", type: img.type || "output" });
      const v = await fetch(`${COMFY_URL}/view?${q}`);
      return Buffer.from(await v.arrayBuffer());
    }
  }
  throw new Error("그림 생성이 5분 넘게 걸려서 멈췄어요.");
}

// ───────────────────────── 기타 ─────────────────────────
function sanitizeMessages(list) {
  if (!Array.isArray(list) || list.length === 0) throw badRequest("대화 내용이 비어 있어요.");
  const msgs = list
    .filter((m) => (m.role === "user" || m.role === "assistant") && typeof m.content === "string" && m.content.trim())
    .slice(-60)
    .map((m) => ({ role: m.role, content: m.content.slice(0, 2000) }));
  while (msgs.length && msgs[0].role !== "user") msgs.shift(); // 첫 메시지는 user여야 함
  if (!msgs.length) throw badRequest("아이의 말이 아직 없어요.");
  return msgs;
}
function saveBook(book) {
  const dir = path.join(BOOKS_DIR, book.id);
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, "book.json"), JSON.stringify(book, null, 2));
}
function loadBook(id) {
  if (!/^[a-z0-9-]+$/.test(id)) return null;
  const f = path.join(BOOKS_DIR, id, "book.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null;
}
const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
const hash = (s) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);
const jsonEscape = (s) => JSON.stringify(s).slice(1, -1);
function badRequest(msg) {
  return Object.assign(new Error(msg), { status: 400 });
}
function sendError(res, err) {
  console.error(err);
  let msg = err.message || String(err);
  if (err instanceof Anthropic.AuthenticationError) msg = "Claude API 인증에 실패했어요. ANTHROPIC_API_KEY를 확인해 주세요.";
  else if (err instanceof Anthropic.RateLimitError) msg = "요청이 너무 많아요. 잠시 후 다시 시도해 주세요.";
  else if (err.cause?.code === "ECONNREFUSED") msg = `ComfyUI(${COMFY_URL})에 연결할 수 없어요. ComfyUI가 켜져 있는지 확인해 주세요.`;
  res.status(err.status && err.status < 600 ? err.status : 500).json({ error: msg });
}

app.listen(PORT, () => {
  console.log(`\n📚 우리 아이 동화 그림책: http://localhost:${PORT}`);
  console.log(`🎨 ComfyUI: ${COMFY_URL}${fs.existsSync(WORKFLOW_FILE) ? " (workflow_api.json 사용)" : ""}\n`);
});
