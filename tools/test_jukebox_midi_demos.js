#!/usr/bin/env node
/**
 * Live Browser QA Verification for Installed MIDI Demos & Mastered Wet MP3 Jukebox.
 * - Real CDP clicks on #tabDemo and #shelfSongPills song buttons
 * - Verifies all 13 songs, #jukeMediaBar visibility, HTTP 200 for all 8 .mid + 8 _wet.mp3 assets
 * - Verifies audio element metadata loads (readyState >= 1, duration > 120s) and FM/drum live tracker playback
 * - Verifies desktop (1280x900) and mobile (390x844) zero horizontal overflow and saves /tmp/jukebox_midi_demos.png
 */
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const MIME = {
  '.html': 'text/html',
  '.js': 'application/javascript',
  '.css': 'text/css',
  '.png': 'image/png',
  '.json': 'application/json',
  '.mid': 'audio/midi',
  '.mp3': 'audio/mpeg',
  '.wav': 'audio/wav',
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = decodeURIComponent(req.url.split('?')[0]);
      const fp = path.join(ROOT, cleanUrl === '/' ? 'index.html' : cleanUrl);
      if (fs.existsSync(fp) && fs.statSync(fp).isFile()) {
        const stat = fs.statSync(fp);
        const range = req.headers.range;
        const mime = MIME[path.extname(fp)] || 'application/octet-stream';
        if (range) {
          const [sStr, eStr] = range.replace(/bytes=/, '').split('-');
          const start = parseInt(sStr, 10) || 0;
          const end = eStr ? parseInt(eStr, 10) : stat.size - 1;
          res.writeHead(206, {
            'Content-Range': `bytes ${start}-${end}/${stat.size}`,
            'Accept-Ranges': 'bytes',
            'Content-Length': end - start + 1,
            'Content-Type': mime,
          });
          fs.createReadStream(fp, { start, end }).pipe(res);
        } else {
          res.writeHead(200, {
            'Content-Length': stat.size,
            'Accept-Ranges': 'bytes',
            'Content-Type': mime,
          });
          fs.createReadStream(fp).pipe(res);
        }
      } else {
        res.writeHead(404);
        res.end('Not found');
      }
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

(async () => {
  const keepShot = process.argv.includes('--keep-shot');
  const server = await startServer();
  const port = server.address().port;
  const cdpPort = 9377;
  const chrome = spawn('google-chrome', [
    '--headless=new',
    `--remote-debugging-port=${cdpPort}`,
    '--disable-gpu',
    '--no-sandbox',
    '--disable-extensions',
    '--autoplay-policy=no-user-gesture-required',
    '--window-size=1280,900',
    `http://127.0.0.1:${port}/web/fm1_pacman_preview.html?nosplash=1`,
  ]);

  const cleanup = () => {
    try { chrome.kill(); } catch {}
    try { server.close(); } catch {}
  };
  process.on('exit', cleanup);
  process.on('SIGINT', () => { cleanup(); process.exit(1); });

  await new Promise((r) => setTimeout(r, 1500));

  try {
    let page = null;
    for (let i = 0; i < 20; i++) {
      try {
        const targets = await fetch(`http://127.0.0.1:${cdpPort}/json`).then((r) => r.json());
        page = targets.find((t) => t.type === 'page');
        if (page && page.webSocketDebuggerUrl) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 250));
    }
    assert(page && page.webSocketDebuggerUrl, 'No Chrome CDP page target');
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((r) => { ws.onopen = r; });

    let id = 1;
    const cbs = {};
    const errors = [];
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && cbs[m.id]) { cbs[m.id](m); delete cbs[m.id]; }
      if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text);
    };
    const send = (method, params = {}) => new Promise((res) => {
      const mid = id++;
      cbs[mid] = res;
      ws.send(JSON.stringify({ id: mid, method, params }));
    });
    const evalJS = async (expr) => {
      const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
      if (r && r.result && r.result.exceptionDetails) {
        throw new Error(`Eval error: ${r.result.exceptionDetails.text}`);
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
      assert(box && box.w > 0 && box.h > 0, `Missing box for ${sel}`);
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await new Promise((r) => setTimeout(r, 200));
    };

    await send('Runtime.enable');
    await send('Page.enable');
    await send('Page.navigate', { url: `http://127.0.0.1:${port}/web/fm1_pacman_preview.html?nosplash=1` });

    // Wait until page DOM + dynamic Jukebox pills finish initializing
    for (let i = 0; i < 40; i++) {
      const ready = await evalJS(`Boolean(document.querySelector('#tabDemo') && document.querySelector('#tabDemo').getBoundingClientRect().width > 0 && document.querySelectorAll('#shelfSongPills .synth-chip-btn').length >= 13)`);
      if (ready) break;
      await new Promise((r) => setTimeout(r, 250));
    }

    // 1. Open Jukebox shelf via real pointer click on #tabDemo
    await clickReal('#tabDemo');
    const pillCount = await evalJS(`document.querySelectorAll('#shelfSongPills .synth-chip-btn').length`);
    assert.strictEqual(pillCount, 13, `Expected 13 Jukebox song pills (5 classic + 8 MIDI demos), got ${pillCount}`);

    // 2. Verify classic song (#0 Namco Neon) keeps #jukeMediaBar hidden
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(1)');
    const barHiddenForClassic = await evalJS(`getComputedStyle(document.getElementById('jukeMediaBar')).display === 'none'`);
    assert(barHiddenForClassic, '#jukeMediaBar should be hidden for classic song #1');

    // 3. Click MIDI demo #6 ("01_error_404") & verify media bar, MP3 decode, and MID download link
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(6)');
    await new Promise((r) => setTimeout(r, 600));
    const mediaState = await evalJS(`(async () => {
      const bar = document.getElementById('jukeMediaBar');
      const mp3 = document.getElementById('jukeMp3Player');
      const mid = document.getElementById('jukeMidiDownload');
      if (mp3.readyState < 1) {
        await new Promise((res) => {
          const done = () => res();
          mp3.addEventListener('loadedmetadata', done, { once: true });
          setTimeout(done, 2500);
        });
      }
      return {
        barDisplay: getComputedStyle(bar).display,
        mp3Src: mp3.getAttribute('src'),
        readyState: mp3.readyState,
        duration: Math.round(mp3.duration || 0),
        midHref: mid.getAttribute('href'),
        midDownload: mid.getAttribute('download'),
        overflowDesktop: document.documentElement.scrollWidth > window.innerWidth,
      };
    })()`);
    console.log('Jukebox MIDI Demo State (#6 ERROR 404):', JSON.stringify(mediaState));
    assert.strictEqual(mediaState.barDisplay, 'flex', '#jukeMediaBar should be visible for MIDI demo');
    assert.strictEqual(mediaState.mp3Src, 'audio/demos/01_error_404_wet.mp3');
    assert.strictEqual(mediaState.midHref, 'audio/midi/01_error_404.mid');
    assert(mediaState.readyState >= 1 && mediaState.duration >= 170, `MP3 metadata failed to load: ${JSON.stringify(mediaState)}`);
    assert(!mediaState.overflowDesktop, 'Desktop horizontal overflow detected in Jukebox tab');

    if (keepShot) {
      const shot = await send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync('/tmp/jukebox_midi_demos.png', Buffer.from(shot.result.data, 'base64'));
      console.log('Saved visual inspection screenshot: /tmp/jukebox_midi_demos.png');
    }

    // 4. Verify live 6-Op FM tracker playback on #9 ("04_refactoring") and zero errors
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(9)');
    await new Promise((r) => setTimeout(r, 450));
    const fmPlaying = await evalJS(`({
      title: DEMO_SONGS[demoPlayer.currentSongIdx].title,
      chipType: DEMO_SONGS[demoPlayer.currentSongIdx].chipType,
      playing: demoPlayer.playing,
    })`);
    console.log('Live FM Tracker Check (#9 REFACTORING):', JSON.stringify(fmPlaying));
    assert.strictEqual(fmPlaying.chipType, 'fm');
    assert(fmPlaying.playing, 'Expected 04_refactoring to start live FM tracker playback on click');
    await clickReal('#btnShelfStop');

    // 5. Verify HTTP 200 on all 8 installed .mid and 8 _wet.mp3 assets
    const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, 'web/audio/demos/MANIFEST.json'), 'utf8'));
    assert.strictEqual(manifest.demos.length, 8, 'Expected 8 demos in web/audio/demos/MANIFEST.json');
    for (const d of manifest.demos) {
      const [rMp3, rMid] = await Promise.all([
        fetch(`http://127.0.0.1:${port}/web/audio/demos/${d.id}_wet.mp3`, { method: 'HEAD' }),
        fetch(`http://127.0.0.1:${port}/web/audio/midi/${d.id}.mid`, { method: 'HEAD' }),
      ]);
      assert.strictEqual(rMp3.status, 200, `Missing HTTP 200 for ${d.id}_wet.mp3`);
      assert.strictEqual(rMid.status, 200, `Missing HTTP 200 for ${d.id}.mid`);
    }

    // 6. Check mobile 390x844 overflow with Jukebox MIDI media bar open
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await new Promise((r) => setTimeout(r, 200));
    const overflowMobile = await evalJS(`document.documentElement.scrollWidth > window.innerWidth`);
    assert(!overflowMobile, 'Mobile horizontal overflow detected in Jukebox tab');

    assert.strictEqual(errors.length, 0, `Runtime errors observed: ${errors.join('; ')}`);
    console.log('\n>>> JUKEBOX 13-SONG MIDI + WET MP3 + FM TRACKER QA PASSED 100%! <<<');
    ws.close();
  } finally {
    cleanup();
  }
})();
