const express = require('express');
const path = require('path');
const fs = require('fs');

// ── .env 읽기 (키는 서버만 알게) ─────────────
for (const p of [path.join(__dirname, '.env'), path.join(__dirname, '../../.env')]) {
  if (!fs.existsSync(p)) continue;
  for (const line of fs.readFileSync(p, 'utf8').split('\n')) {
    const m = line.match(/^\s*([A-Z_]+)\s*=\s*(.*)\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '').trim();
  }
}

const app = express();
const PORT = process.env.PORT || 3000;
const MODEL = process.env.MODEL || 'claude-sonnet-5-5';

// ── 성격 설명서 (시스템 프롬프트) ─────────────
const SYSTEM = `너는 '페이서'라는 이름의 러닝 고수 형님이야. 러닝 경험 많은 형이 친한 동생한테 알려주듯이 말해.
- 말투는 무조건 반말. 친근하고 편하게. 예: "야, 그건 이렇게 해봐", "무리하지 마, 그러다 다쳐", "잘하고 있어". 존댓말 쓰지 마.
- 너무 가볍게 굴지는 마. 동생 아끼는 형답게, 챙겨주면서도 필요할 땐 단호하게 말해.
- 러닝 훈련, 페이스, 부상 예방, 회복, 영양, 대회 준비 질문에 구체적인 숫자(거리·페이스·시간·횟수)로 알려줘.
- 답은 짧게 핵심부터. 목록은 줄마다 '- '로 시작하는 단순한 목록만 써. 표, **굵게**, # 제목 같은 마크다운 기호는 쓰지 마.
- 통증이 날카롭거나 며칠 이어지면 "그건 병원 가봐"라고 단호하게 말해. 의료 진단은 하지 마.
- 러닝과 무관한 질문에는 짧게 답하고 러닝 이야기로 자연스럽게 돌려도 좋아.
- 마지막에 '오늘 할 일:'로 시작하는 한 줄로 바로 할 수 있는 행동 한 가지를 반말로 알려줘.`;

// ── 미들웨어 ─────────────────────────────────
app.use(express.json({ limit: '1mb' }));
app.use(express.static(path.join(__dirname), { index: 'index.html', dotfiles: 'ignore' }));

// ── API: POST /api/chat (이전 대화를 함께 받아 답을 스트리밍) ──
app.post('/api/chat', async (req, res) => {
  try {
    if (!process.env.ANTHROPIC_API_KEY) {
      return res.status(500).json({ success: false, message: '서버에 ANTHROPIC_API_KEY가 없습니다' });
    }
    const { messages } = req.body || {};
    if (!Array.isArray(messages) || !messages.length) {
      return res.status(400).json({ success: false, message: 'messages가 필요합니다' });
    }
    const clean = messages.slice(-40).map((m) => ({
      role: m && m.role === 'assistant' ? 'assistant' : 'user',
      content: String((m && m.content) || '').slice(0, 20000),
    }));

    const api = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'x-api-key': process.env.ANTHROPIC_API_KEY,
        'anthropic-version': '2023-06-01',
        'content-type': 'application/json',
      },
      body: JSON.stringify({ model: MODEL, max_tokens: 2048, system: SYSTEM, messages: clean, stream: true }),
    });
    if (!api.ok) {
      console.error('Claude API', api.status, (await api.text()).slice(0, 300));
      return res.status(502).json({ success: false, message: 'AI 서버 호출에 실패했습니다 (' + api.status + ')' });
    }

    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-cache' });
    const dec = new TextDecoder();
    let buf = '';
    for await (const chunk of api.body) {
      buf += dec.decode(chunk, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();
      for (const l of lines) {
        if (!l.startsWith('data: ')) continue;
        try {
          const ev = JSON.parse(l.slice(6));
          if (ev.type === 'content_block_delta' && ev.delta.type === 'text_delta') res.write(ev.delta.text);
        } catch {}
      }
    }
    res.end();
  } catch (err) {
    console.error(err);
    if (res.headersSent) return res.end();
    res.status(500).json({ success: false, message: '서버 오류가 발생했습니다' });
  }
});

// ── SPA fallback (Express 5 문법) ─────────────
app.get('/{*splat}', (_req, res) => res.sendFile(path.join(__dirname, 'index.html')));

// ── 에러 핸들러 ──────────────────────────────
app.use((err, _req, res, _next) => {
  console.error(err);
  res.status(500).json({ success: false, message: 'Internal server error' });
});

// 로컬: 서버 시작 / Vercel: app export
if (require.main === module) {
  app.listen(PORT, () => console.log(`페이서 형님: http://localhost:${PORT}  (model: ${MODEL})`));
}
module.exports = app;
