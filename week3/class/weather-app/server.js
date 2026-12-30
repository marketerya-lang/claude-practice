// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');
const fs = require('fs');

// 로컬 실행 시 .env 에서 OPENWEATHER_API_KEY 를 읽는다 (Vercel 은 환경변수 설정 화면 사용)
const envPath = path.join(__dirname, '.env');
if (fs.existsSync(envPath)) process.loadEnvFile(envPath);

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const API_KEY = (process.env.OPENWEATHER_API_KEY || '').trim();
const OWM_BASE = 'https://api.openweathermap.org/data/2.5';
const CACHE_TTL_MS = 10 * 60 * 1000; // 같은 도시는 10분 동안 다시 묻지 않는다

// ── In-memory data stores ────────────────────
const CITIES = {
  seoul:     { name: '서울', region: '서울특별시',     lat: 37.5665, lon: 126.9780 },
  busan:     { name: '부산', region: '부산광역시',     lat: 35.1796, lon: 129.0756 },
  jeju:      { name: '제주', region: '제주특별자치도', lat: 33.4996, lon: 126.5312 },
  gangneung: { name: '강릉', region: '강원특별자치도', lat: 37.7519, lon: 128.8761 },
  daejeon:   { name: '대전', region: '대전광역시',     lat: 36.3504, lon: 127.3845 },
  gwangju:   { name: '광주', region: '광주광역시',     lat: 35.1595, lon: 126.8526 },
  daegu:     { name: '대구', region: '대구광역시',     lat: 35.8714, lon: 128.6014 },
};
const cache = new Map(); // cityId → { at, data }

// ── Helpers ──────────────────────────────────
async function owm(endpoint, { lat, lon }) {
  const url = `${OWM_BASE}/${endpoint}?lat=${lat}&lon=${lon}&units=metric&lang=kr&appid=${API_KEY}`;
  const res = await fetch(url);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(`OpenWeather ${endpoint} 실패: ${res.status} ${body.message || ''}`.trim());
    err.status = res.status;
    throw err;
  }
  return body;
}

// OpenWeather 날씨 코드 → 화면에서 쓰는 날씨 종류
function toCond(weather) {
  const { id, icon = '' } = weather;
  const night = icon.endsWith('n');
  if (id >= 200 && id < 600) return 'rain';     // 뇌우·이슬비·비
  if (id >= 600 && id < 700) return 'snow';
  if (id >= 700 && id < 800) return 'cloudy';   // 안개·황사 등
  if (id === 800) return night ? 'clearNight' : 'sunny';
  if (id <= 802) return night ? 'clearNight' : 'partly';
  return 'cloudy';
}

// 도시 현지 시각을 시간대 표시 없는 문자열로 ("2026-12-12T21:00:00").
// 브라우저가 어느 나라에 있든 new Date() 로 읽으면 현지 시각 그대로 보인다.
const localIso = (unixSec, tzSec) => new Date((unixSec + tzSec) * 1000).toISOString().slice(0, 19);

const round = (n) => Math.round(n);
const pct = (pop = 0) => Math.round(pop * 100);

// 낮 시간대 예보 중 가장 흔한 날씨를 그날의 대표 날씨로 쓴다 (밤 표시 제외)
function dominantCond(items) {
  const counts = {};
  for (const it of items) {
    const c = toCond({ ...it.weather[0], icon: 'd' }); // 일별 아이콘은 낮 기준
    counts[c] = (counts[c] || 0) + 1;
  }
  const order = ['rain', 'snow', 'cloudy', 'partly', 'sunny']; // 동점이면 궂은 날씨 우선
  return Object.keys(counts).sort((a, b) => counts[b] - counts[a] || order.indexOf(a) - order.indexOf(b))[0];
}

function buildWeather(cityId, current, forecast) {
  const tz = current.timezone;
  const city = { id: cityId, name: CITIES[cityId].name, region: CITIES[cityId].region };

  const hourly = [
    { time: localIso(current.dt, tz), cond: toCond(current.weather[0]), temp: round(current.main.temp), rain: pct(forecast.list[0]?.pop) },
    ...forecast.list.slice(0, 8).map((it) => ({
      time: localIso(it.dt, tz),
      cond: toCond(it.weather[0]),
      temp: round(it.main.temp),
      rain: pct(it.pop),
    })),
  ];

  // 3시간 간격 예보를 현지 날짜별로 묶는다
  let byDay = new Map();
  for (const it of forecast.list) {
    const day = localIso(it.dt, tz).slice(0, 10);
    if (!byDay.has(day)) byDay.set(day, []);
    byDay.get(day).push(it);
  }
  const today = localIso(current.dt, tz).slice(0, 10);
  if (!byDay.has(today)) byDay = new Map([[today, []], ...byDay]); // 자정 직전이면 오늘 칸이 비어 있을 수 있다
  const daily = [...byDay.entries()]
    .filter(([day, items]) => day === today || items.length >= 3) // 오늘은 항상, 끝에 한두 칸만 남은 날은 뺀다
    .map(([day, items]) => {
      const temps = items.map((i) => i.main.temp);
      if (day === today) temps.push(current.main.temp);
      const daytime = items.filter((i) => i.sys?.pod === 'd');
      const pool = daytime.length ? daytime : items.length ? items : [current];
      return {
        date: `${day}T12:00:00`,
        cond: dominantCond(pool),
        high: round(Math.max(...temps)),
        low: round(Math.min(...temps)),
        rain: Math.max(0, ...items.map((i) => pct(i.pop))),
      };
    });

  return {
    city,
    current: {
      temp: round(current.main.temp),
      cond: toCond(current.weather[0]),
      description: current.weather[0].description,
      feels: round(current.main.feels_like),
      humidity: current.main.humidity,
      wind: Math.round(current.wind.speed * 10) / 10,
      rain: pct(forecast.list[0]?.pop),
    },
    hourly,
    daily,
    updatedAt: localIso(current.dt, tz),
  };
}

// ── Middleware ───────────────────────────────
app.use(express.json());
// 폴더 전체를 공개하지 않는다: server.js·.env·node_modules 가 새지 않도록 화면 파일은 아래 fallback 에서 index.html 만 보낸다

// ── API routes ───────────────────────────────
app.get('/api/cities', (_req, res) => {
  const data = Object.entries(CITIES).map(([id, c]) => ({ id, name: c.name, region: c.region }));
  res.json({ success: true, data });
});

app.get('/api/weather/:cityId', async (req, res) => {
  const { cityId } = req.params;
  if (!CITIES[cityId]) {
    return res.status(404).json({ success: false, message: '지원하지 않는 도시예요.' });
  }
  if (!API_KEY) {
    return res.status(500).json({ success: false, message: '서버에 OpenWeather API 키가 설정되지 않았어요.' });
  }

  const hit = cache.get(cityId);
  if (hit && Date.now() - hit.at < CACHE_TTL_MS) {
    return res.json({ success: true, data: hit.data, cached: true });
  }

  try {
    const [current, forecast] = await Promise.all([owm('weather', CITIES[cityId]), owm('forecast', CITIES[cityId])]);
    const data = buildWeather(cityId, current, forecast);
    cache.set(cityId, { at: Date.now(), data });
    res.json({ success: true, data });
  } catch (err) {
    console.error(err.message);
    if (hit) return res.json({ success: true, data: hit.data, stale: true }); // 실패하면 지난 값이라도 보여준다
    const message = err.status === 401
      ? 'API 키가 올바르지 않거나 아직 활성화되지 않았어요.'
      : '날씨 정보를 가져오지 못했어요. 잠시 뒤 다시 시도해 주세요.';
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
  console.error(err);
  res.status(500).json({ success: false, message: '서버 오류가 발생했어요.' });
});

// ── Startup & export ─────────────────────────
if (require.main === module) {
  app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`));
}
module.exports = app;
