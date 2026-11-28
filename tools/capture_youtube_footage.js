#!/usr/bin/env node
/**
 * Real Headless Chrome CDP Capture for YouTube Walkthrough (1080p60) & Short (9:16 60fps).
 * Captures:
 *   1. Crisp 1440x900 full-viewport UI backdrops across Landing, all 8 Arcade Engines,
 *      2x Zoom, Rewind, Glitch, 5-Chip Synth, Tracker, 14-Song Multi-Section Jukebox
 *      (including Silicon Overture section pills), 4-Bank Soundboard, Attract Tour,
 *      and Firmware Configurator — with exact #tftCanvas & #sim-device bounding boxes in rects.json.
 *   2. Real 60Hz requestAnimationFrame CRT PNG frame sequences (360x360) driven by genuine
 *      CDP pointer clicks & keyboard inputs across every game, Rewind, Glitch, Synth, and Jukebox.
 */
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const OUT_DIR = '/tmp/fm1_yt_build/capture';
fs.mkdirSync(OUT_DIR, { recursive: true });

const MIME = {
  '.html': 'text/html',
  '.js': 'application/javascript',
  '.css': 'text/css',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.json': 'application/json',
  '.mid': 'audio/midi',
  '.mp3': 'audio/mpeg',
  '.wav': 'audio/wav',
  '.fwsc': 'application/octet-stream',
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = decodeURIComponent(req.url.split('?')[0]);
      const fp = path.join(ROOT, cleanUrl === '/' ? 'index.html' : cleanUrl);
      if (fs.existsSync(fp) && fs.statSync(fp).isFile()) {
        const stat = fs.statSync(fp);
        res.writeHead(200, { 'Content-Length': stat.size, 'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream' });
        fs.createReadStream(fp).pipe(res);
      } else {
        res.writeHead(404);
        res.end('Not found');
      }
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

async function main() {
  const server = await startServer();
  const port = server.address().port;
  const cdpPort = 9388;
  const chrome = spawn('google-chrome', [
    '--headless=new',
    `--remote-debugging-port=${cdpPort}`,
    '--disable-gpu',
    '--no-sandbox',
    '--disable-extensions',
    '--autoplay-policy=no-user-gesture-required',
    '--window-size=1440,900',
    `http://127.0.0.1:${port}/web/fm1_pacman_preview.html`,
  ]);

  const cleanup = () => {
    try { chrome.kill(); } catch {}
    try { server.close(); } catch {}
  };
  process.on('exit', cleanup);

  await new Promise((r) => setTimeout(r, 1400));

  try {
    let page = null;
    for (let i = 0; i < 25; i++) {
      try {
        const targets = await fetch(`http://127.0.0.1:${cdpPort}/json`).then((r) => r.json());
        page = targets.find((t) => t.type === 'page');
        if (page && page.webSocketDebuggerUrl) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 200));
    }
    if (!page) throw new Error('Failed to connect to Chrome CDP page target');

    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((r) => { ws.onopen = r; });

    let id = 1;
    const cbs = {};
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && cbs[m.id]) { cbs[m.id](m); delete cbs[m.id]; }
    };
    const send = (method, params = {}) => new Promise((res) => {
      const mid = id++;
      cbs[mid] = res;
      ws.send(JSON.stringify({ id: mid, method, params }));
    });
    const evalJS = async (expr) => {
      const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
      if (r && r.result && r.result.exceptionDetails) {
        throw new Error(`Eval exception: ${JSON.stringify(r.result.exceptionDetails)}`);
      }
      return r && r.result && r.result.result ? r.result.result.value : undefined;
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
      await new Promise((r) => setTimeout(r, 150));
      return true;
    };

    const keyTap = async (key, code, vk, holdMs = 90) => {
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
      await new Promise((r) => setTimeout(r, 160));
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
      fs.writeFileSync(path.join(OUT_DIR, `${name}.png`), Buffer.from(shot.result.data, 'base64'));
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
        if (keyDriver) {
          await keyDriver(b);
        }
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

    // 1. Landing Page (index.html)
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/index.html` });
    await new Promise((r) => setTimeout(r, 900));
    await snapUI('ui_landing', 'body', 'start');

    // 2. Configurator Page (web/configurator.html)
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/configurator.html` });
    await new Promise((r) => setTimeout(r, 900));
    await snapUI('ui_configurator_1', '#slotsGrid', 'center');
    await clickReal('#presetAllstar');
    await clickReal('#btnExportBin');
    await snapUI('ui_configurator_2', '#btnExportBin', 'center');

    // 3. Simulator (cold splash -> nosplash workspace)
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/fm1_pacman_preview.html` });
    await new Promise((r) => setTimeout(r, 700));
    await captureCrtFrames('boot', 90);
    await snapUI('ui_splash', '#sim-device', 'center');

    // Navigate cleanly past boot
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/fm1_pacman_preview.html?nosplash=1` });
    for (let i = 0; i < 40; i++) {
      const ok = await evalJS(`Boolean(document.querySelector('#tabDemo') && document.querySelectorAll('#shelfSongPills .synth-chip-btn').length >= 14)`);
      if (ok) break;
      await new Promise((r) => setTimeout(r, 200));
    }

    // 4. All 8 Arcade Engines (real clicks, coin/start, real directional & action inputs)
    const games = [
      { id: 'pacman', btn: '#btnGamePacman', frames: 240, keys: [['ArrowRight', 'ArrowRight', 39], ['ArrowDown', 'ArrowDown', 40], ['ArrowLeft', 'ArrowLeft', 37], ['ArrowUp', 'ArrowUp', 38]] },
      { id: 'galaga', btn: '#btnGameGalaga', frames: 180, keys: [['ArrowLeft', 'ArrowLeft', 37], [' ', 'Space', 32], ['ArrowRight', 'ArrowRight', 39], [' ', 'Space', 32]] },
      { id: 'dkong', btn: '#btnGameDkong', frames: 180, keys: [['ArrowRight', 'ArrowRight', 39], [' ', 'Space', 32], ['ArrowLeft', 'ArrowLeft', 37], [' ', 'Space', 32]] },
      { id: 'frogger', btn: '#btnGameFrogger', frames: 180, keys: [['ArrowUp', 'ArrowUp', 38], ['ArrowRight', 'ArrowRight', 39], ['ArrowUp', 'ArrowUp', 38], ['ArrowLeft', 'ArrowLeft', 37]] },
      { id: 'cclimber', btn: '#btnGameClimber', frames: 180, keys: [['w', 'KeyW', 87], ['ArrowUp', 'ArrowUp', 38], ['s', 'KeyS', 83], ['ArrowDown', 'ArrowDown', 40]] },
      { id: 'asteroids', btn: '#btnGameAsteroids', frames: 180, keys: [['ArrowRight', 'ArrowRight', 39], ['ArrowUp', 'ArrowUp', 38], [' ', 'Space', 32], ['ArrowLeft', 'ArrowLeft', 37]] },
      { id: 'tempest', btn: '#btnGameTempest', frames: 180, keys: [['ArrowRight', 'ArrowRight', 39], [' ', 'Space', 32], ['ArrowLeft', 'ArrowLeft', 37], [' ', 'Space', 32]] },
      { id: 'gyruss', btn: '#btnGameGyruss', frames: 180, keys: [['ArrowRight', 'ArrowRight', 39], [' ', 'Space', 32], ['ArrowLeft', 'ArrowLeft', 37], [' ', 'Space', 32]] },
    ];

    await clickReal('#tabArcade');
    for (const g of games) {
      await clickReal(g.btn);
      await evalJS(`if (typeof ensurePastBoot === 'function') ensurePastBoot(); if (typeof quickPlay === 'function') quickPlay();`);
      await new Promise((r) => setTimeout(r, 450));
      let kIdx = 0;
      await captureCrtFrames(g.id, g.frames, async () => {
        const k = g.keys[kIdx++ % g.keys.length];
        await keyTap(k[0], k[1], k[2], 70);
      });
      await snapUI(`ui_arcade_${g.id}`, '#sim-device', 'end');
    }

    // 5. 2X CRT Zoom on Pac-Man + Rewind Time Machine + RAM Glitch Bender
    await clickReal('#btnGamePacman');
    await evalJS(`if (typeof ensurePastBoot === 'function') ensurePastBoot(); if (typeof quickPlay === 'function') quickPlay();`);
    await new Promise((r) => setTimeout(r, 450));
    await clickReal('#ctrlBtnZoom');
    await snapUI('ui_zoom_pacman', '#screenBezel', 'center');
    await keyTap('Escape', 'Escape', 27, 60);

    // Rewind capture: advance real gameplay briefly then trigger Rewind mode (never spawn extra mainLoop timers!)
    await keyTap('ArrowRight', 'ArrowRight', 39, 120);
    await new Promise((r) => setTimeout(r, 1200));
    await evalJS(`if (typeof setMode === 'function') setMode('rewind');`);
    await captureCrtFrames('rewind', 180);
    await snapUI('ui_rewind', '#sim-device', 'center');

    // Glitch capture
    await evalJS(`if (typeof setMode === 'function') setMode('arcade'); if (typeof triggerCircuitBending === 'function') triggerCircuitBending(); if (typeof setMode === 'function') setMode('glitch');`);
    await captureCrtFrames('glitch', 120);
    await snapUI('ui_glitch', '#sim-device', 'center');
    await evalJS(`if (typeof setMode === 'function') setMode('arcade');`);

    // 6. 5-Chip Live Synth & 16-Step Tracker
    await clickReal('#tabSynth');
    for (let eng = 0; eng < 5; eng++) {
      if (eng > 0) await evalJS(`if (typeof cycleSynthEngine === 'function') cycleSynthEngine();`);
      await evalJS(`if (typeof playSynthNote === 'function') playSynthNote(62);`);
      await captureCrtFrames(`synth_${eng}`, 90);
      await snapUI(`ui_synth_${eng}`, '#sim-device', 'end');
    }

    await clickReal('#tabTracker');
    await evalJS(`if (typeof trackerEngine !== 'undefined' && !trackerEngine.playing && typeof toggleTracker === 'function') toggleTracker();`);
    await captureCrtFrames('tracker', 120);
    await snapUI('ui_tracker', '#sim-device', 'end');
    await evalJS(`if (typeof trackerEngine !== 'undefined' && trackerEngine.playing && typeof toggleTracker === 'function') toggleTracker();`);

    // 7. 14-Song Multi-Section Jukebox (Silicon Overture sections!)
    await clickReal('#tabDemo');
    await evalJS(`if (typeof ctx !== 'undefined') ctx.textAlign = 'left';`);
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(14)');
    await new Promise((r) => setTimeout(r, 700));
    await snapUI('ui_juke_intro', '#sim-device', 'end');
    await evalJS(`if (typeof jumpDemoSection === 'function') jumpDemoSection(3);`);
    await snapUI('ui_juke_chorus', '#sim-device', 'end');
    await evalJS(`if (typeof jumpDemoSection === 'function') jumpDemoSection(7);`);
    await snapUI('ui_juke_bridge', '#sim-device', 'end');
    await evalJS(`if (typeof jumpDemoSection === 'function') jumpDemoSection(8);`);
    await captureCrtFrames('juke_overture', 180);
    await snapUI('ui_juke_final', '#sim-device', 'end');
    await clickReal('#btnShelfStop');

    // 8. 4-Bank Soundboard (Banks 1 & 3) & Attract Tour
    await clickReal('#tabSoundboard');
    await evalJS(`if (typeof switchSfxBank === 'function') switchSfxBank(0); if (typeof playArcadeSfx === 'function') playArcadeSfx('COIN');`);
    await captureCrtFrames('sfx', 120);
    await snapUI('ui_sfx_bank1', '#sim-device', 'end');

    await evalJS(`if (typeof switchSfxBank === 'function') switchSfxBank(2); if (typeof playArcadeSfx === 'function') playArcadeSfx('TEM-ZAP');`);
    await captureCrtFrames('sfx_bank3', 90);
    await snapUI('ui_sfx_bank3', '#sim-device', 'end');

    await clickReal('#tabTour');
    await captureCrtFrames('tour', 180);
    await snapUI('ui_tour', '#sim-device', 'center');

    fs.writeFileSync(path.join(OUT_DIR, 'rects.json'), JSON.stringify(rects, null, 2));
    console.log('\n>>> LIVE BROWSER CAPTURE COMPLETE IN ' + OUT_DIR + ' <<<');
    ws.close();
  } finally {
    cleanup();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
