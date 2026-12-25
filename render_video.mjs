import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { chromium } from 'playwright';

const WIDTH = 1080;
const HEIGHT = 1920;
const FPS = 30;
const DURATION = JSON.parse(fs.readFileSync('scenes.json', 'utf8')).totalDuration || 30.0;
const TOTAL_FRAMES = Math.round(DURATION * FPS);

const ROOT = process.cwd();
const FRAMES_DIR = path.join(ROOT, 'frames');
const OUT_DIR = path.join(ROOT, 'out');
fs.mkdirSync(FRAMES_DIR, { recursive: true });
fs.mkdirSync(OUT_DIR, { recursive: true });

// Start a lightweight static server via Node http so we have zero CORS issues
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.mp3': 'audio/mpeg',
  '.wav': 'audio/wav',
  '.js': 'application/javascript',
  '.json': 'application/json; charset=utf-8',
};

const server = http.createServer((req, res) => {
  const urlPath = (req.url || '/').split('?')[0];
  const rel = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
  const full = path.join(ROOT, rel);
  if (!fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }
  const ext = path.extname(full).toLowerCase();
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const baseUrl = `http://127.0.0.1:${port}/index.html?render=1`;
console.log(`[INFO] Serving at ${baseUrl}`);

const browser = await chromium.launch({
  args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
});
const page = await browser.newPage({
  viewport: { width: WIDTH, height: HEIGHT },
  deviceScaleFactor: 1,
});

await page.goto(baseUrl, { waitUntil: 'networkidle' });
await page.waitForFunction(() => window.__renderReady && window.__renderReady(), { timeout: 15000 }).catch(() => {
  console.log('[WARN] Stickers took longer than 15s; continuing with fallback/loaded sprites.');
});

console.log(`[INFO] Rendering ${TOTAL_FRAMES} frames at ${WIDTH}x${HEIGHT} @ ${FPS}fps...`);
for (let i = 0; i < TOTAL_FRAMES; i++) {
  const t = i / FPS;
  await page.evaluate((time) => window.__renderFrame(time), t);
  const framePath = path.join(FRAMES_DIR, `frame_${String(i).padStart(5, '0')}.jpg`);
  await page.screenshot({ path: framePath, type: 'jpeg', quality: 92 });
  if (i % 90 === 0 || i === TOTAL_FRAMES - 1) {
    console.log(`[PROGRESS] ${i + 1}/${TOTAL_FRAMES} (${Math.round(((i + 1) / TOTAL_FRAMES) * 100)}%)`);
  }
}

await browser.close();
server.close();
console.log('[OK] All frames rendered!');
