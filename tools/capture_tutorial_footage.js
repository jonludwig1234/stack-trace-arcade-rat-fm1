#!/usr/bin/env node
/**
 * Headless Chrome CDP Footage Capture for the 6-Episode Arcade Rat v2.0 Tutorial Series.
 * Captures crisp 1440x900 UI states + real 60Hz requestAnimationFrame 360x360 CRT frame
 * sequences covering Portal, Configurator, Arcade Vault (incl. Zoom/Rewind/Glitch),
 * all 5 Synth Engines + ARP/LFO + Vector XY Oscilloscope, multiple Tracker patterns,
 * 14-Song Jukebox sections, all 4 SFX Banks (108 pads), and Attract Tour.
 *
 * Output directory: /tmp/fm1_tut_build/capture
 */
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const WEB_DIR = path.join(ROOT, 'web');
const OUT_DIR = '/tmp/fm1_tut_build/capture';
fs.mkdirSync(OUT_DIR, { recursive: true });

const MIME = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.png': 'image/png',
  '.gif': 'image/gif',
  '.mp3': 'audio/mpeg',
  '.mid': 'audio/midi',
  '.json': 'application/json',
  '.fwsc': 'application/octet-stream',
};

function startServer() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      const rel = cleanUrl === '/' ? 'index.html' : cleanUrl.replace(/^\/+/, '');
      let target = path.join(ROOT, rel);
      if (!fs.existsSync(target) || fs.statSync(target).isDirectory()) target = path.join(WEB_DIR, rel);
      if (!fs.existsSync(target) || fs.statSync(target).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(target).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(target).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve({ server: srv, port: srv.address().port }));
  });
}

function getWSJson(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => {
      let data = '';
      res.on('data', (c) => (data += c));
      res.on('end', () => {
        try {
          resolve(JSON.parse(data));
        } catch (e) {
          reject(e);
        }
      });
    }).on('error', reject);
  });
}

async function main() {
  const { server, port } = await startServer();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'fm1-tut-chrome-'));
  const cdpPort = 9392 + Math.floor(Math.random() * 400);
  const chrome = spawn('/usr/bin/google-chrome', [
    '--headless=new',
    '--no-sandbox',
    '--disable-gpu',
    '--autoplay-policy=no-user-gesture-required',
    `--remote-debugging-port=${cdpPort}`,
    `--user-data-dir=${userDataDir}`,
    '--window-size=1440,900',
    'about:blank',
  ], { stdio: 'ignore' });

  const cleanup = () => {
    try { chrome.kill('SIGKILL'); } catch {}
    try { server.close(); } catch {}
    try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
  };

  try {
    let wsUrl = null;
    for (let i = 0; i < 40; i++) {
      try {
        const list = await getWSJson(`http://127.0.0.1:${cdpPort}/json`);
        const page = list.find((t) => t.type === 'page') || list[0];
        if (page && page.webSocketDebuggerUrl) { wsUrl = page.webSocketDebuggerUrl; break; }
      } catch {}
      await new Promise((r) => setTimeout(r, 200));
    }
    if (!wsUrl) throw new Error('Chrome DevTools WS did not start');

    const ws = new WebSocket(wsUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

    let mid = 1;
    const pending = new Map();
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.id && pending.has(m.id)) {
        const { res, rej } = pending.get(m.id);
        pending.delete(m.id);
        if (m.error) rej(new Error(m.error.message));
        else res(m.result);
      }
    };
    const send = (method, params = {}) => new Promise((res, rej) => {
      const id = mid++;
      pending.set(id, { res, rej });
      ws.send(JSON.stringify({ id, method, params }));
    });
    const evalJS = async (expression) => {
      const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(`JS error: ${r.exceptionDetails.text}`);
      return r.result ? r.result.value : undefined;
    };

    const clickReal = async (sel) => {
      const box = await evalJS(`(() => {
        const el = document.querySelector(${JSON.stringify(sel)});
        if (!el) return null;
        el.scrollIntoView({ block: 'center' });
        const r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
      })()`);
      if (!box || box.w <= 0) return false;
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await new Promise((r) => setTimeout(r, 140));
      return true;
    };

    const keyTap = async (key, code, vk, holdMs = 80) => {
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: vk });
      await new Promise((r) => setTimeout(r, holdMs));
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: vk });
    };

    const rects = {};
    const snapUI = async (name, scrollTarget = '#sim-device', block = 'center') => {
      await evalJS(`(() => {
        const el = document.querySelector(${JSON.stringify(scrollTarget)});
        if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} });
      })()`);
      await new Promise((r) => setTimeout(r, 150));
      const box = await evalJS(`(() => {
        const getR = (sel) => {
          const el = document.querySelector(sel);
          if (!el) return null;
          const r = el.getBoundingClientRect();
          if (r.width <= 0 || r.height <= 0) return null;
          return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) };
        };
        return { canvas: getR('#tftCanvas'), device: getR('#sim-device'), bezel: getR('#screenBezel') };
      })()`);
      const shot = await send('Page.captureScreenshot', { format: 'png' });
      const b64 = shot && shot.result ? shot.result.data : shot && shot.data;
      if (!b64) throw new Error(`captureScreenshot empty for ${name}: ${JSON.stringify(shot)}`);
      fs.writeFileSync(path.join(OUT_DIR, `${name}.png`), Buffer.from(b64, 'base64'));
      rects[name] = box;
      console.log(`  UI -> ${name}.png`, box.canvas ? `crt=${box.canvas.w}x${box.canvas.h}@(${box.canvas.x},${box.canvas.y})` : '');
    };

    const captureCrtFrames = async (clipName, totalFrames, keyDriver = null) => {
      const clipDir = path.join(OUT_DIR, `crt_${clipName}`);
      fs.mkdirSync(clipDir, { recursive: true });
      await evalJS(`if (typeof ctx !== 'undefined') ctx.textAlign = 'left';`);
      const batchSize = 60;
      let frameIdx = 0;
      for (let b = 0; b < totalFrames; b += batchSize) {
        const n = Math.min(batchSize, totalFrames - b);
        const capPromise = evalJS(`(async () => {
          const src = document.getElementById('tftCanvas');
          const tmp = document.createElement('canvas');
          tmp.width = 360; tmp.height = 360;
          const ctx = tmp.getContext('2d');
          ctx.imageSmoothingEnabled = false;
          const out = [];
          for (let i = 0; i < ${n}; i++) {
            await new Promise(r => requestAnimationFrame(r));
            ctx.drawImage(src, 0, 0, 360, 360);
            out.push(tmp.toDataURL('image/png').slice(22));
          }
          return out;
        })()`);
        if (keyDriver) await keyDriver(b);
        const frames = await capPromise;
        for (const b64 of frames) {
          fs.writeFileSync(path.join(clipDir, `f_${String(frameIdx++).padStart(4, '0')}.png`), Buffer.from(b64, 'base64'));
        }
      }
      console.log(`  CRT -> crt_${clipName} (${frameIdx} live frames)`);
    };

    await send('Runtime.enable');
    await send('Page.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    // 1. Portal & Configurator (with presets & mapping focus)
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/index.html` });
    await new Promise((r) => setTimeout(r, 800));
    await snapUI('ui_landing', 'body', 'start');

    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/configurator.html` });
    await new Promise((r) => setTimeout(r, 800));
    await snapUI('ui_configurator_1', '#slotsGrid', 'center');
    await clickReal('#presetAllstar');
    await clickReal('#btnExportBin');
    await snapUI('ui_configurator_2', '#btnExportBin', 'center');

    // 2. Splash -> Simulator ready
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/fm1_pacman_preview.html` });
    await new Promise((r) => setTimeout(r, 700));
    await captureCrtFrames('boot', 90);
    await snapUI('ui_splash', '#sim-device', 'center');

    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/fm1_pacman_preview.html?nosplash=1` });
    for (let i = 0; i < 40; i++) {
      const ok = await evalJS(`Boolean(document.querySelector('#tabDemo') && document.querySelectorAll('#shelfSongPills .synth-chip-btn').length >= 14)`);
      if (ok) break;
      await new Promise((r) => setTimeout(r, 200));
    }

    // 3. Arcade Cores (Pac-Man, Galaga, Gyruss, 2x Zoom, Rewind, Glitch)
    await clickReal('#tabArcade');
    await clickReal('#btnGamePacman');
    await evalJS(`if (typeof ensurePastBoot === 'function') ensurePastBoot(); if (typeof quickPlay === 'function') quickPlay();`);
    await new Promise((r) => setTimeout(r, 400));
    const pKeys = [['ArrowRight', 'ArrowRight', 39], ['ArrowDown', 'ArrowDown', 40], ['ArrowLeft', 'ArrowLeft', 37]];
    let kIdx = 0;
    await captureCrtFrames('pacman', 180, async () => {
      const k = pKeys[kIdx++ % pKeys.length];
      await keyTap(k[0], k[1], k[2], 70);
    });
    await snapUI('ui_arcade_pacman', '#sim-device', 'end');

    await clickReal('#ctrlBtnZoom');
    await snapUI('ui_zoom_pacman', '#screenBezel', 'center');
    await keyTap('Escape', 'Escape', 27, 60);

    await clickReal('#btnGameGalaga');
    await evalJS(`if (typeof ensurePastBoot === 'function') ensurePastBoot(); if (typeof quickPlay === 'function') quickPlay();`);
    await new Promise((r) => setTimeout(r, 350));
    await captureCrtFrames('galaga', 120, async () => { await keyTap(' ', 'Space', 32, 60); });
    await snapUI('ui_arcade_galaga', '#sim-device', 'end');

    // Rewind + Glitch (real gameplay frame history, zero timer spawn)
    await clickReal('#btnGamePacman');
    await evalJS(`if (typeof ensurePastBoot === 'function') ensurePastBoot(); if (typeof quickPlay === 'function') quickPlay();`);
    await keyTap('ArrowRight', 'ArrowRight', 39, 120);
    await new Promise((r) => setTimeout(r, 1000));
    await evalJS(`if (typeof setMode === 'function') setMode('rewind');`);
    await captureCrtFrames('rewind', 180);
    await snapUI('ui_rewind', '#sim-device', 'center');

    await evalJS(`if (typeof setMode === 'function') setMode('arcade'); if (typeof triggerCircuitBending === 'function') triggerCircuitBending(); if (typeof setMode === 'function') setMode('glitch');`);
    await captureCrtFrames('glitch', 120);
    await snapUI('ui_glitch', '#sim-device', 'center');
    await evalJS(`if (typeof setMode === 'function') setMode('arcade');`);

    // 4. All 5 Synth Engines + Envelopes + ARP/LFO + Vector XY Oscilloscope
    await clickReal('#tabSynth');
    const engines = ['wsg', 'ay8910', 'pokey', 'dac', 'fm'];
    for (let i = 0; i < engines.length; i++) {
      await evalJS(`if (typeof setSynthEngine === 'function') setSynthEngine('${engines[i]}'); if (typeof playSynthNote === 'function') playSynthNote(62);`);
      await captureCrtFrames(`synth_${i}`, 90);
      await snapUI(`ui_synth_${i}`, '#sim-device', 'end');
    }
    await evalJS(`if (typeof setSynthEngine === 'function') setSynthEngine('fm'); if (typeof setEnvelope === 'function') setEnvelope('pad'); if (typeof toggleArp === 'function' && !liveSynth.arp.active) toggleArp(); if (typeof toggleLfo === 'function' && !liveSynth.lfo.active) toggleLfo();`);
    await captureCrtFrames('synth_arp_lfo', 90);
    await snapUI('ui_synth_arp_lfo', '#sim-device', 'end');
    await evalJS(`if (typeof toggleArp === 'function' && liveSynth.arp.active) toggleArp(); if (typeof toggleLfo === 'function' && liveSynth.lfo.active) toggleLfo(); if (typeof setMode === 'function') setMode('vector');`);
    await captureCrtFrames('vector_osc', 90);
    await snapUI('ui_vector_osc', '#sim-device', 'end');

    // 5. 16-Step Tracker across distinct factory patterns
    await clickReal('#tabTracker');
    for (const pat of [0, 1, 2, 7]) {
      await evalJS(`if (typeof selectTrackerPattern === 'function') selectTrackerPattern(${pat}); if (typeof trackerEngine !== 'undefined' && !trackerEngine.playing && typeof toggleTracker === 'function') toggleTracker();`);
      if (pat === 0) await captureCrtFrames('tracker', 120);
      await snapUI(`ui_tracker_p${pat}`, '#sim-device', 'end');
    }
    await evalJS(`if (typeof trackerEngine !== 'undefined' && trackerEngine.playing && typeof toggleTracker === 'function') toggleTracker();`);

    // 6. 14-Song Jukebox & Silicon Overture sections
    await clickReal('#tabDemo');
    await evalJS(`if (typeof ctx !== 'undefined') ctx.textAlign = 'left';`);
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(14)');
    await new Promise((r) => setTimeout(r, 600));
    await snapUI('ui_juke_intro', '#sim-device', 'end');
    await evalJS(`if (typeof jumpDemoSection === 'function') jumpDemoSection(7);`);
    await snapUI('ui_juke_bridge', '#sim-device', 'end');
    await evalJS(`if (typeof jumpDemoSection === 'function') jumpDemoSection(8);`);
    await captureCrtFrames('juke_overture', 150);
    await snapUI('ui_juke_final', '#sim-device', 'end');
    await clickReal('#btnShelfStop');

    // 7. All 4 SFX Soundboard Banks (108 pads)
    await clickReal('#tabSoundboard');
    const bankSfx = [
      { idx: 0, sfx: 'COIN', tag: 'bank1' },
      { idx: 1, sfx: 'DK-JUMP', tag: 'bank2' },
      { idx: 2, sfx: 'TEM-ZAP', tag: 'bank3' },
      { idx: 3, sfx: 'OUTRUN-REV', tag: 'bank4' },
    ];
    for (const b of bankSfx) {
      await evalJS(`if (typeof switchSfxBank === 'function') switchSfxBank(${b.idx}); if (typeof playArcadeSfx === 'function') playArcadeSfx('${b.sfx}');`);
      await captureCrtFrames(`sfx_${b.tag}`, 90);
      await snapUI(`ui_sfx_${b.tag}`, '#sim-device', 'end');
    }

    // 8. Attract Tour
    await clickReal('#tabTour');
    await captureCrtFrames('tour', 150);
    await snapUI('ui_tour', '#sim-device', 'center');

    fs.writeFileSync(path.join(OUT_DIR, 'rects.json'), JSON.stringify(rects, null, 2));
    console.log('\n>>> TUTORIAL BROWSER CAPTURE COMPLETE IN ' + OUT_DIR + ' <<<');
    ws.close();
  } finally {
    cleanup();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
