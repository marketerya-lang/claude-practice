// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');
const fs = require('fs');

// 로컬 실행 시 이 폴더부터 위로 올라가며 처음 만나는 .env 를 읽는다 (프로젝트 루트 .env 의 FAL_API_KEY).
// Vercel 에서는 프로젝트 설정의 환경변수를 쓴다.
for (let dir = __dirname; ; dir = path.dirname(dir)) {
  const envPath = path.join(dir, '.env');
  if (fs.existsSync(envPath)) { process.loadEnvFile(envPath); break; }
  if (path.dirname(dir) === dir) break;
}

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const FAL_KEY = (process.env.FAL_API_KEY || process.env.FAL_KEY || '').trim();
const FAL_ENDPOINT = 'google/nano-banana-3/edit';
const MAX_IMAGE_BYTES = 4 * 1024 * 1024;          // 브라우저가 1024px JPEG 로 줄여 보내므로 넉넉하다
const RATE_LIMIT = { max: 10, windowMs: 60 * 60 * 1000 }; // IP 하나당 1시간에 10장 (키 요금 보호)

// ── In-memory data stores ────────────────────
const STYLES = {
  classic: 'classic claymation: soft matte modeling clay with subtle fingerprint texture, warm studio lighting, like a stop-motion film character',
  pastel:  'pastel clay: soft candy-colored polymer clay in light pastel tones, gentle diffused lighting, cute and dreamy',
  toy:     'vivid toy clay: glossy, saturated plasticine like a collectible vinyl toy, bold primary colors, crisp studio lighting',
  terra:   'terracotta clay: hand-sculpted unglazed terracotta and earthy ceramic clay, warm orange-brown tones, artisan pottery feel',
};
const BACKGROUNDS = {
  photo: 'Keep the original background and composition, also rendered in the same clay style.',
  peach: 'Replace the background with a smooth seamless soft peach color studio backdrop.',
  mint:  'Replace the background with a smooth seamless soft mint green studio backdrop.',
  sky:   'Replace the background with a smooth seamless soft sky blue studio backdrop.',
};
const ASPECTS = ['1:1', '3:4', '4:3', '2:3', '3:2', '9:16', '16:9'];
const hits = new Map(); // ip → [timestamps]

// ── Helpers ──────────────────────────────────
function buildPrompt({ style, background, strength }) {
  const fidelity = strength < 35
    ? 'Stay very close to the original photo: keep the exact pose, facial features, hairstyle, clothing and proportions.'
    : strength < 70
      ? 'Keep the pose, hairstyle, clothing and recognizable facial features, with slightly rounded, chunky clay proportions.'
      : 'Make it a chubby, cute clay figurine with a big head and simplified rounded shapes, while keeping the hairstyle, clothing colors and recognizable features.';
  return [
    'Transform this photo into a 3D clay-style character render.',
    `Style: ${STYLES[style]}.`,
    fidelity,
    BACKGROUNDS[background],
    'Handmade clay look with soft rounded edges, visible sculpting marks, shallow depth of field, high quality 3D render. No text, no watermark.',
  ].join(' ');
}

function rateLimited(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter((t) => now - t < RATE_LIMIT.windowMs);
  if (list.length >= RATE_LIMIT.max) { hits.set(ip, list); return true; }
  list.push(now);
  hits.set(ip, list);
  return false;
}

async function callFal(body) {
  const res = await fetch(`https://fal.run/${FAL_ENDPOINT}`, {
    method: 'POST',
    headers: { Authorization: `Key ${FAL_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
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
  if (!url) throw new Error('fal 응답에 이미지가 없어요.');
  return url;
}

// 결과 이미지를 받아 data URL 로 돌려준다 → 브라우저가 바로 저장·비교할 수 있다 (다른 도메인 다운로드 제한 회피)
async function toDataUrl(url) {
  const res = await fetch(url, { signal: AbortSignal.timeout(60_000) });
  if (!res.ok) throw new Error(`결과 이미지 다운로드 실패: ${res.status}`);
  const type = res.headers.get('content-type') || 'image/jpeg';
  const buf = Buffer.from(await res.arrayBuffer());
  return `data:${type};base64,${buf.toString('base64')}`;
}

// ── Middleware ───────────────────────────────
app.use(express.json({ limit: '6mb' }));
// 폴더 전체를 공개하지 않는다: server.js·node_modules 가 새지 않도록 화면은 아래 fallback 에서 index.html 만 보낸다

// ── API routes ───────────────────────────────
app.get('/api/health', (_req, res) => {
  res.json({ success: true, data: { ready: !!FAL_KEY, model: FAL_ENDPOINT } });
});

app.post('/api/generate', async (req, res) => {
  const { image, style = 'classic', background = 'photo', strength = 50, aspect = '1:1' } = req.body || {};

  // 입력 검증
  const m = typeof image === 'string' && image.match(/^data:(image\/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$/);
  if (!m) return res.status(400).json({ success: false, message: 'JPG·PNG·WEBP 사진을 보내 주세요.' });
  if (Buffer.byteLength(m[2], 'base64') > MAX_IMAGE_BYTES) {
    return res.status(413).json({ success: false, message: '사진이 너무 커요. 4MB 이하로 보내 주세요.' });
  }
  if (!STYLES[style]) return res.status(400).json({ success: false, message: '알 수 없는 스타일이에요.' });
  if (!BACKGROUNDS[background]) return res.status(400).json({ success: false, message: '알 수 없는 배경이에요.' });
  const s = Number(strength);
  if (!Number.isFinite(s) || s < 0 || s > 100) return res.status(400).json({ success: false, message: '말랑함 정도는 0~100 이어야 해요.' });
  const aspectRatio = ASPECTS.includes(aspect) ? aspect : '1:1';

  if (!FAL_KEY) return res.status(500).json({ success: false, message: '서버에 fal API 키가 설정되지 않았어요.' });
  if (rateLimited(req.ip)) {
    return res.status(429).json({ success: false, message: '잠시 쉬었다 해 주세요. 1시간에 10장까지 만들 수 있어요.' });
  }

  const started = Date.now();
  try {
    const prompt = buildPrompt({ style, background, strength: s });
    const url = await callFal({
      prompt,
      image_urls: [image],
      aspect_ratio: aspectRatio,
      output_format: 'jpeg',
      resolution: '1K',
    });
    const dataUrl = await toDataUrl(url);
    res.json({ success: true, data: { image: dataUrl, model: FAL_ENDPOINT, seconds: Math.round((Date.now() - started) / 100) / 10 } });
  } catch (err) {
    console.error('[generate]', err.message);
    const message =
      err.status === 401 || err.status === 403 ? 'fal API 키가 올바르지 않아요.'
      : err.status === 422 ? '이 사진으로는 만들 수 없었어요. 다른 사진으로 시도해 주세요.'
      : err.name === 'TimeoutError' ? '생성 시간이 너무 오래 걸렸어요. 다시 시도해 주세요.'
      : '이미지를 만들지 못했어요. 잠시 뒤 다시 시도해 주세요.';
    res.status(502).json({ success: false, message });
  }
});

app.all('/api/{*splat}', (_req, res) => {
  res.status(404).json({ success: false, message: '없는 API 경로예요.' });
});

// ── SPA fallback (Express 5 문법) ─────────────
app.get('/{*splat}', (_req, res) => {
  res.sendFile(path.join(__dirname, 'index.html'));
});

// ── Error handler ────────────────────────────
app.use((err, _req, res, _next) => {
  if (err.type === 'entity.too.large') {
    return res.status(413).json({ success: false, message: '사진이 너무 커요.' });
  }
  console.error(err);
  res.status(500).json({ success: false, message: '서버 오류가 발생했어요.' });
});

// ── Startup & export ─────────────────────────
if (require.main === module) {
  app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}  (fal key: ${FAL_KEY ? 'OK' : 'missing'})`));
}
module.exports = app;
