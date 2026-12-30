// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');
const fs = require('fs');

// 로컬 실행 시 이 폴더부터 위로 올라가며 처음 만나는 .env 를 읽는다 (API 키는 여기서만 읽는다).
for (let dir = __dirname; ; dir = path.dirname(dir)) {
  const envPath = path.join(dir, '.env');
  if (fs.existsSync(envPath)) { process.loadEnvFile(envPath); break; }
  if (path.dirname(dir) === dir) break;
}

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const FAL_KEY = (process.env.FAL_API_KEY || process.env.FAL_KEY || '').trim();
const FAL_ENDPOINT = 'fal-ai/flux/dev';   // schnell(4단계)보다 프롬프트 반영이 훨씬 좋다
const ANTHROPIC_KEY = (process.env.ANTHROPIC_API_KEY || '').trim();
const MAX_PROMPT = 500;
const RATE_LIMIT = { max: 20, windowMs: 60 * 60 * 1000 }; // IP 당 1시간 20장 (키 요금 보호)

// ── In-memory data stores ────────────────────
// 스타일 버튼 id → 프롬프트 뒤에 붙는 문구 (서버가 붙인다)
const STYLES = {
  watercolor: 'watercolor painting, soft translucent washes, paper texture, delicate brush strokes',
  pixel: 'pixel art, 16-bit retro game style, crisp square pixels, limited color palette',
  anime3d: '3D animation style, Pixar-like render, vibrant colors, soft cinematic lighting',
  sketch: 'black and white pencil sketch, hand-drawn ink lines, cross-hatching, monochrome',
};
let gallery = [];   // 최신이 맨 앞
let nextId = 1;
const hits = new Map();

// ── Helpers ──────────────────────────────────
function rateLimited(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter((t) => now - t < RATE_LIMIT.windowMs);
  if (list.length >= RATE_LIMIT.max) { hits.set(ip, list); return true; }
  list.push(now);
  hits.set(ip, list);
  return false;
}

// 한글 프롬프트를 이미지 모델이 잘 알아듣는 영어 묘사로 바꾼다 (키가 없거나 실패하면 원문 그대로)
async function toEnglishPrompt(prompt) {
  if (!ANTHROPIC_KEY) return prompt;
  // 네트워크가 가끔 끊겨도(fetch failed) 3번까지 다시 시도한다
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      const res = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'x-api-key': ANTHROPIC_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json' },
        body: JSON.stringify({
          model: 'claude-haiku-5-5', max_tokens: 300,
          system: 'You convert a user idea (any language) into one concise English image-generation prompt. Keep EVERY subject, count, color, action and place the user mentioned; do not add new subjects. Output only the prompt.',
          messages: [{ role: 'user', content: prompt }],
        }),
        signal: AbortSignal.timeout(15_000),
      });
      if (!res.ok) { console.error('translate', res.status, (await res.text()).slice(0, 200)); if (res.status < 500) return prompt; continue; }
      const j = await res.json();
      return (j.content?.[0]?.text || '').trim() || prompt;
    } catch (e) {
      console.error(`translate 실패(${attempt}/3):`, e.message, e.cause?.code || '');
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  return prompt;
}

async function callFal(prompt) {
  const res = await fetch(`https://fal.run/${FAL_ENDPOINT}`, {
    method: 'POST',
    headers: { Authorization: `Key ${FAL_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt, image_size: 'square_hd', num_images: 1, num_inference_steps: 28, guidance_scale: 4, enable_safety_checker: true }),
    signal: AbortSignal.timeout(120_000),
  });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch { /* 아래에서 처리 */ }
  if (!res.ok) {
    const err = new Error(`fal ${res.status}: ${text.slice(0, 300)}`);
    err.status = res.status;
    throw err;
  }
  const url = json?.images?.[0]?.url;
  if (!url) throw new Error('이미지가 만들어지지 않았어요.');
  return url;
}

// ── Middleware ───────────────────────────────
app.use(express.json({ limit: '10kb' }));

// ── API routes ───────────────────────────────
app.get('/api/gallery', (_req, res) => {
  res.json({ success: true, data: gallery });
});

app.post('/api/imagine', async (req, res) => {
  try {
    const prompt = typeof req.body?.prompt === 'string' ? req.body.prompt.trim() : '';
    const style = req.body?.style || null;
    if (!prompt) return res.status(400).json({ success: false, message: '프롬프트를 입력해 주세요.' });
    if (prompt.length > MAX_PROMPT) return res.status(400).json({ success: false, message: `프롬프트는 ${MAX_PROMPT}자 이하로 써 주세요.` });
    if (style && !STYLES[style]) return res.status(400).json({ success: false, message: '알 수 없는 스타일이에요.' });
    if (!FAL_KEY) return res.status(500).json({ success: false, message: '서버에 API 키가 설정되지 않았어요.' });
    if (rateLimited(req.ip)) return res.status(429).json({ success: false, message: '잠시 후 다시 시도해 주세요. (시간당 생성 한도)' });

    const english = await toEnglishPrompt(prompt);
    const fullPrompt = style ? `${english}, ${STYLES[style]}` : english;
    const url = await callFal(fullPrompt);
    const item = { id: nextId++, prompt, style, fullPrompt, url, createdAt: new Date().toISOString() };
    gallery.unshift(item);
    gallery = gallery.slice(0, 100);
    res.status(201).json({ success: true, data: item });
  } catch (err) {
    console.error(err.message);
    res.status(502).json({ success: false, message: '그림 생성에 실패했어요. 잠시 후 다시 시도해 주세요.' });
  }
});

// ── Static file serving (index.html 만 공개) ──
app.get('/', (_req, res) => res.sendFile(path.join(__dirname, 'index.html')));

// ── Error handler ────────────────────────────
app.use((err, _req, res, _next) => {
  console.error(err.message);
  res.status(err.status === 400 ? 400 : 500).json({ success: false, message: '요청을 처리하지 못했어요.' });
});

// ── Startup & export ─────────────────────────
if (require.main === module) {
  app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`));
}
module.exports = app;
