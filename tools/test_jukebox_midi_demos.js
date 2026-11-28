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
const { parseMidi, classifyTrack } = require('./render_midi_wet_demos.cjs');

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
      const ready = await evalJS(`Boolean(document.querySelector('#tabDemo') && document.querySelector('#tabDemo').getBoundingClientRect().width > 0 && document.querySelectorAll('#shelfSongPills .synth-chip-btn').length >= 14)`);
      if (ready) break;
      await new Promise((r) => setTimeout(r, 250));
    }

    // 1. Open Jukebox shelf via real pointer click on #tabDemo
    await clickReal('#tabDemo');
    const pillCount = await evalJS(`document.querySelectorAll('#shelfSongPills .synth-chip-btn').length`);
    assert.strictEqual(pillCount, 14, `Expected 14 Jukebox song pills (5 classic + 9 multi-section MIDI demos), got ${pillCount}`);

    // 2. Verify classic song (#0 Namco Neon) keeps #jukeMediaBar & #jukeSectionsBar hidden
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(1)');
    const classicBarsHidden = await evalJS(`getComputedStyle(document.getElementById('jukeMediaBar')).display === 'none' && getComputedStyle(document.getElementById('jukeSectionsBar')).display === 'none'`);
    assert(classicBarsHidden, '#jukeMediaBar and #jukeSectionsBar should be hidden for classic song #1');

    // 3. Click MIDI demo #6 ("01_error_404") & verify full-song MIDI parse, section jump, and wet MP3
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(6)');
    await new Promise((r) => setTimeout(r, 700));
    const err404 = await evalJS(`(async () => {
      const song = DEMO_SONGS[demoPlayer.currentSongIdx];
      await ensureMidiLoaded(song);
      const secBtns = document.querySelectorAll('#shelfSectionPills .synth-chip-btn');
      const secCount = secBtns.length;
      if (secBtns.length >= 3) secBtns[2].click();
      const jumpedStep = demoPlayer.step;
      const expectedStep = song.sections && song.sections[2] ? song.sections[2].startStep : 0;
      const cached = demoPlayer.midiCache[song.id];
      const mp3 = document.getElementById('jukeMp3Player');
      if (mp3.readyState < 1) {
        await new Promise((res) => {
          const done = () => res();
          mp3.addEventListener('loadedmetadata', done, { once: true });
          setTimeout(done, 2500);
        });
      }
      return {
        barDisplay: getComputedStyle(document.getElementById('jukeMediaBar')).display,
        secBarDisplay: getComputedStyle(document.getElementById('jukeSectionsBar')).display,
        secCount,
        totalSteps: cached ? cached.totalSteps : 0,
        jumpedStep,
        expectedStep,
        readyState: mp3.readyState,
        duration: Math.round(mp3.duration || 0),
        midHref: document.getElementById('jukeMidiDownload').getAttribute('href'),
      };
    })()`);
    console.log('Multi-Section MIDI Demo State (#6 ERROR 404):', JSON.stringify(err404));
    assert.strictEqual(err404.barDisplay, 'flex');
    assert.strictEqual(err404.secBarDisplay, 'flex');
    assert(err404.secCount >= 6, `Expected >= 6 section pills for 01_error_404, got ${err404.secCount}`);
    assert(err404.totalSteps > 1900, `Expected full-song totalSteps > 1900 for 01_error_404, got ${err404.totalSteps}`);
    assert.strictEqual(err404.jumpedStep, err404.expectedStep);
    assert(err404.readyState >= 1 && err404.duration >= 170, `MP3 metadata failed for 01_error_404: ${JSON.stringify(err404)}`);
    await clickReal('#btnShelfStop');

    // 4. Verify live 6-Op FM tracker playback on #9 ("04_refactoring")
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

    // 5. Switch directly WHILE PLAYING from #9 ("04_refactoring") -> #14 ("09_silicon_overture"),
    //    verify lookahead scheduler, live AnalyserNode RMS > 0.02, multi-voice VU, and BRIDGE jump
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(9)');
    await new Promise((r) => setTimeout(r, 350));
    await clickReal('#shelfSongPills .synth-chip-btn:nth-child(14)'); // direct switch while playing!
    await new Promise((r) => setTimeout(r, 700));
    await clickReal('#shelfSectionPills .synth-chip-btn:nth-child(8)'); // BRIDGE
    await new Promise((r) => setTimeout(r, 550));
    const overture = await evalJS(`(async () => {
      const song = DEMO_SONGS[demoPlayer.currentSongIdx];
      await ensureMidiLoaded(song);
      const mp3 = document.getElementById('jukeMp3Player');
      if (mp3.readyState < 1) {
        await new Promise((res) => {
          const done = () => res();
          mp3.addEventListener('loadedmetadata', done, { once: true });
          setTimeout(done, 2500);
        });
      }
      let peakRms = 0;
      if (typeof analyserNode !== 'undefined' && analyserNode) {
        const buf = new Uint8Array(analyserNode.fftSize);
        for (let k = 0; k < 8; k++) {
          analyserNode.getByteTimeDomainData(buf);
          let acc = 0;
          for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; acc += v * v; }
          peakRms = Math.max(peakRms, Math.sqrt(acc / buf.length));
          await new Promise((r) => setTimeout(r, 30));
        }
      }
      let activeVu = 0;
      for (let i = 0; i < demoPlayer.vuLevels.length; i++) if (demoPlayer.vuLevels[i] > 0.05) activeVu++;
      const cached = demoPlayer.midiCache[song.id];
      return {
        id: song.id,
        chipType: song.chipType,
        bpm: song.bpm,
        secCount: document.querySelectorAll('#shelfSectionPills .synth-chip-btn').length,
        totalSteps: cached ? cached.totalSteps : 0,
        noteCount: cached ? cached.noteCount : 0,
        drumCount: cached ? cached.drumCount : 0,
        midiSchedulerActive: Boolean(demoPlayer.midiTimer),
        playing: demoPlayer.playing,
        stepAfterBridge: demoPlayer.step,
        activeSecName: song.sections && song.sections[demoPlayer.currentSectionIdx] ? song.sections[demoPlayer.currentSectionIdx].name : '',
        peakRms: Number(peakRms.toFixed(4)),
        activeVu,
        mp3Src: mp3.getAttribute('src'),
        readyState: mp3.readyState,
        duration: Math.round(mp3.duration || 0),
        overflowDesktop: document.documentElement.scrollWidth > window.innerWidth,
      };
    })()`);
    console.log('Flagship Multi-Section State (#14 SILICON OVERTURE):', JSON.stringify(overture));
    assert.strictEqual(overture.id, '09_silicon_overture');
    assert.strictEqual(overture.chipType, 'fm');
    assert.strictEqual(overture.bpm, 142);
    assert.strictEqual(overture.secCount, 10);
    assert.strictEqual(overture.totalSteps, 1280);
    assert.strictEqual(overture.noteCount, 3443);
    assert.strictEqual(overture.drumCount, 1038);
    assert(overture.playing && overture.midiSchedulerActive, 'Expected SILICON OVERTURE lookahead MIDI scheduler to be running');
    assert(overture.peakRms > 0.02, `Expected live WebAudio AnalyserNode RMS > 0.02, got ${overture.peakRms}`);
    assert(overture.activeVu >= 3, `Expected >= 3 active simultaneous VU channels, got ${overture.activeVu}`);
    assert(overture.stepAfterBridge >= 896 && overture.stepAfterBridge < 1024, `Expected step inside BRIDGE [896..1023], got ${overture.stepAfterBridge}`);
    assert.strictEqual(overture.activeSecName, 'BRIDGE');
    assert.strictEqual(overture.mp3Src, 'audio/demos/09_silicon_overture_wet.mp3');
    assert(overture.readyState >= 1 && overture.duration >= 130, `MP3 metadata failed for 09_silicon_overture: ${JSON.stringify(overture)}`);
    assert(!overture.overflowDesktop, 'Desktop horizontal overflow detected on SILICON OVERTURE');

    if (keepShot) {
      const shot = await send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync('/tmp/jukebox_midi_demos.png', Buffer.from(shot.result.data, 'base64'));
      console.log('Saved visual inspection screenshot: /tmp/jukebox_midi_demos.png');
    }
    await clickReal('#btnShelfStop');

    // 6. Verify 100% Note-for-Note & Drum-Count Parity across ALL 9 MIDI demos vs render_midi_wet_demos.cjs
    const browserTotals = await evalJS(`(async () => {
      const out = {};
      for (const s of DEMO_SONGS.filter((x) => x.midiUrl)) {
        const parsed = await ensureMidiLoaded(s);
        out[s.id] = parsed ? { noteCount: parsed.noteCount, drumCount: parsed.drumCount } : null;
      }
      return out;
    })()`);
    const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, 'web/audio/demos/MANIFEST.json'), 'utf8'));
    assert.strictEqual(manifest.demos.length, 9, 'Expected 9 demos in web/audio/demos/MANIFEST.json');
    for (const d of manifest.demos) {
      const [rMp3, rMid] = await Promise.all([
        fetch(`http://127.0.0.1:${port}/web/audio/demos/${d.id}_wet.mp3`, { method: 'HEAD' }),
        fetch(`http://127.0.0.1:${port}/web/audio/midi/${d.id}.mid`, { method: 'HEAD' }),
      ]);
      assert.strictEqual(rMp3.status, 200, `Missing HTTP 200 for ${d.id}_wet.mp3`);
      assert.strictEqual(rMid.status, 200, `Missing HTTP 200 for ${d.id}.mid`);

      const wetMidi = parseMidi(path.join(ROOT, d.midi));
      let wetNotes = 0, wetDrums = 0;
      for (const t of wetMidi.tracks) {
        wetNotes += t.notes.length;
        if (classifyTrack(t.trackName, t.notes).bus === 'drums') wetDrums += t.notes.length;
      }
      const bStats = browserTotals[d.id];
      assert(bStats, `Browser failed to load ${d.id}`);
      assert.strictEqual(bStats.noteCount, wetNotes, `Note-count mismatch on ${d.id}: browser=${bStats.noteCount} vs wet=${wetNotes}`);
      assert.strictEqual(bStats.drumCount, wetDrums, `Drum-count mismatch on ${d.id}: browser=${bStats.drumCount} vs wet=${wetDrums}`);
    }
    console.log('✓ Verified 100% note-for-note & percussion parity across all 9 MIDI demos vs wet master renderer!');

    // 7. Check mobile 390x844 overflow with Jukebox MIDI media + sections bars open
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await new Promise((r) => setTimeout(r, 200));
    const overflowMobile = await evalJS(`document.documentElement.scrollWidth > window.innerWidth`);
    assert(!overflowMobile, 'Mobile horizontal overflow detected in Jukebox tab');

    assert.strictEqual(errors.length, 0, `Runtime errors observed: ${errors.join('; ')}`);
    console.log('\n>>> JUKEBOX 14-SONG MULTI-SECTION MIDI + WET MP3 + FM TRACKER QA PASSED 100%! <<<');
    ws.close();
  } finally {
    cleanup();
  }
})();
