/**
 * Zero-dependency Node 24 renderer using local Chrome DevTools Protocol (CDP)
 * Renders exact 1920x1080 60fps JPEG (or PNG) frames into output/frames/
 * Supports --preview flag to render only keyframe snapshots for rapid QA!
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';

const WORK_DIR = process.cwd();
const OUT_DIR = path.join(WORK_DIR, 'output');
const FRAMES_DIR = path.join(OUT_DIR, 'frames');
const PREVIEW_DIR = path.join(OUT_DIR, 'preview');
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const USER_DATA = path.join(OUT_DIR, '.chrome_profile');

const args = process.argv.slice(2);
const isPreview = args.includes('--preview');
const usePng = args.includes('--png');
const getArg = (prefix, fallback) => {
  const hit = args.find(a => a.startsWith(prefix));
  return hit ? hit.slice(prefix.length) : fallback;
};
const step = parseInt(getArg('--step=', '1'), 10);
const htmlFile = getArg('--html=', 'showreel.html');
const width = parseInt(getArg('--w=', '1920'), 10);
const height = parseInt(getArg('--h=', '1080'), 10);
const customOut = getArg('--out=', '');

fs.mkdirSync(isPreview ? PREVIEW_DIR : (customOut ? path.resolve(WORK_DIR, customOut) : FRAMES_DIR), { recursive: true });
fs.mkdirSync(USER_DATA, { recursive: true });

// Minimal local static HTTP server so fetch() and file paths work cleanly
const server = http.createServer((req, res) => {
  const urlPath = (req.url || '/').split('?')[0];
  const filePath = path.join(WORK_DIR, urlPath === '/' ? 'showreel.html' : urlPath.replace(/^\/+/, ''));
  if (!filePath.startsWith(WORK_DIR) || !fs.existsSync(filePath)) {
    res.writeHead(404); res.end('Not found'); return;
  }
  const ext = path.extname(filePath);
  const mime = ext === '.html' ? 'text/html'
    : ext === '.json' ? 'application/json'
    : ext === '.wav' ? 'audio/wav'
    : 'application/octet-stream';
  res.writeHead(200, { 'Content-Type': mime });
  fs.createReadStream(filePath).pipe(res);
});

await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;
const debugPort = 9222 + Math.floor(Math.random() * 500);
const targetUrl = `http://127.0.0.1:${port}/${htmlFile}?headless=1`;

const chromeArgs = [
  '--headless=new',
  `--remote-debugging-port=${debugPort}`,
  `--user-data-dir=${USER_DATA}`,
  `--window-size=${width},${height}`,
  '--force-device-scale-factor=1',
  '--disable-gpu-sandbox',
  '--no-sandbox',
  '--no-first-run',
  '--disable-default-apps',
  '--disable-extensions',
  '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding',
  '--mute-audio',
  targetUrl,
];

const chrome = spawn(CHROME_PATH, chromeArgs, { stdio: ['ignore', 'ignore', 'pipe'] });
let chromeErr = '';
chrome.stderr.on('data', d => { chromeErr += d.toString(); });

async function waitForDebugger() {
  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${debugPort}/json/list`);
      if (r.ok) {
        const list = await r.json();
        const page = list.find(t => t.type === 'page' && t.url.includes(htmlFile));
        if (page && page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
      }
    } catch {}
    await new Promise(r => setTimeout(r, 150));
  }
  throw new Error(`Timed out waiting for Chrome CDP.\n${chromeErr.slice(0, 600)}`);
}

try {
  const wsUrl = await waitForDebugger();
  const ws = new WebSocket(wsUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true });
    ws.addEventListener('error', reject, { once: true });
  });

  let nextId = 1;
  const pending = new Map();
  ws.addEventListener('message', ev => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message));
      else resolve(msg.result);
    }
  });
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });

  const evalJs = async (expression) => {
    const res = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (res.exceptionDetails) throw new Error(JSON.stringify(res.exceptionDetails));
    return res.result?.value;
  };

  // Wait for canvas & renderFrame to be ready
  for (let i = 0; i < 40; i++) {
    const ready = await evalJs('typeof window.renderFrame === "function"');
    if (ready) break;
    await new Promise(r => setTimeout(r, 100));
  }

  // Inject real beat_data.json into window.BEAT_DATA
  const beatJson = fs.readFileSync(path.join(OUT_DIR, 'beat_data.json'), 'utf8');
  await evalJs(`window.BEAT_DATA = ${beatJson}; true;`);

  // Ensure viewport matches target dimensions
  await send('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: false,
  });

  const totalFrames = await evalJs('window.TOTAL_FRAMES');
  const formatMime = usePng ? 'image/png' : 'image/jpeg';
  const ext = usePng ? 'png' : 'jpg';
  const qArg = usePng ? '' : ', 0.96';

  const frameList = isPreview
    ? [
        38,   // 0.63s Scene 1: MOTION
        90,   // 1.50s Scene 1: REEL '26
        132,  // 2.20s Scene 2: FORM
        192,  // 3.20s Scene 2: TIMING
        252,  // 4.20s Scene 2: Lockup
        330,  // 5.50s Scene 3: Morph + Bezier
        450,  // 7.50s Scene 4: 3D Helix
        534,  // 8.90s Scene 4: 3D Voxel Monolith
        650,  // 10.83s Scene 5: UI Dashboard
        790,  // 13.17s Scene 6: Liquid Flow
        874,  // 14.57s Scene 7: DESIGN (Lime)
        892,  // 14.87s Scene 7: ANIMATE (Vermilion)
        922,  // 15.37s Scene 7: RENDER (Cyan 3D)
        990,  // 16.50s Scene 7: QUAD SCREEN
        1090, // 18.17s Scene 8: End Card
      ]
    : Array.from({ length: Math.ceil(totalFrames / step) }, (_, i) => i * step);

  const saveDir = isPreview
    ? (customOut ? path.resolve(WORK_DIR, customOut) : PREVIEW_DIR)
    : (customOut ? path.resolve(WORK_DIR, customOut) : FRAMES_DIR);
  fs.mkdirSync(saveDir, { recursive: true });

  const t0 = Date.now();
  for (let idx = 0; idx < frameList.length; idx++) {
    const f = frameList[idx];
    const dataUrl = await evalJs(`(window.renderFrame(${f}), document.getElementById('c').toDataURL('${formatMime}'${qArg}))`);
    const b64 = dataUrl.slice(dataUrl.indexOf(',') + 1);
    const outName = isPreview
      ? `shot_${String(idx).padStart(2, '0')}_f${String(f).padStart(4, '0')}.${ext}`
      : `frame_${String(idx).padStart(4, '0')}.${ext}`;
    fs.writeFileSync(path.join(saveDir, outName), Buffer.from(b64, 'base64'));
    if (!isPreview && (idx % 120 === 0 || idx === frameList.length - 1)) {
      const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
      const fpsRate = ((idx + 1) / Math.max(0.1, (Date.now() - t0) / 1000)).toFixed(1);
      console.log(`Rendered ${idx + 1}/${frameList.length} (${elapsed}s, ${fpsRate} fps)`);
    }
  }

  console.log(`Done! Saved ${frameList.length} ${ext.toUpperCase()} frames to ${saveDir} in ${((Date.now() - t0) / 1000).toFixed(2)}s`);
  ws.close();
} finally {
  chrome.kill();
  server.close();
}
