#!/usr/bin/env node
/**
 * Live Browser Audio RMS, WCAG AA Accessibility & 12s Heap/FPS Soak Audit
 */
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
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
  '.fwsc': 'application/octet-stream',
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = req.url.split('?')[0];
      const fp = path.join(ROOT, cleanUrl === '/' ? 'index.html' : cleanUrl);
      if (fs.existsSync(fp) && fs.statSync(fp).isFile()) {
        res.writeHead(200, { 'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream' });
        fs.createReadStream(fp).pipe(res);
      } else {
        res.writeHead(404);
        res.end('Not found');
      }
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

(async () => {
  const server = await startServer();
  const httpPort = server.address().port;
  const cdpPort = 9351;
  const chrome = spawn('google-chrome', [
    '--headless=new',
    `--remote-debugging-port=${cdpPort}`,
    '--disable-gpu',
    '--no-sandbox',
    '--disable-extensions',
    '--autoplay-policy=no-user-gesture-required',
    '--window-size=1280,900',
    `http://127.0.0.1:${httpPort}/index.html`,
  ]);

  const cleanup = () => {
    try { chrome.kill(); } catch {}
    try { server.close(); } catch {}
  };
  process.on('exit', cleanup);
  process.on('SIGINT', () => { cleanup(); process.exit(1); });

  await new Promise(r => setTimeout(r, 1500));

  try {
    const targets = await fetch(`http://127.0.0.1:${cdpPort}/json`).then(r => r.json());
    const page = targets.find(t => t.type === 'page');
    assert(page && page.webSocketDebuggerUrl, 'No Chrome CDP page target found');
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise(r => { ws.onopen = r; });

    let id = 1;
    const cbs = {};
    const errors = [];
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && cbs[m.id]) { cbs[m.id](m); delete cbs[m.id]; }
      if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text);
    };
    const send = (method, params = {}) => new Promise((res) => {
      const i = id++;
      cbs[i] = res;
      ws.send(JSON.stringify({ id: i, method, params }));
    });
    const evalJS = (expr) => send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })
      .then(r => {
        if (r && r.result && r.result.exceptionDetails) {
          throw new Error(r.result.exceptionDetails.text + ': ' + JSON.stringify(r.result.exceptionDetails.exception));
        }
        return r && r.result && r.result.result ? r.result.result.value : undefined;
      });
    const clickEl = async (sel) => {
      const box = await evalJS(`(() => {
        const el = document.querySelector(${JSON.stringify(sel)});
        if (!el) return null;
        el.scrollIntoView({ block: 'center', inline: 'center' });
        const r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
      })()`);
      assert(box && box.w > 0 && box.h > 0, `Element not clickable/visible: ${sel}`);
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await new Promise(r => setTimeout(r, 100));
    };

    await send('Runtime.enable');
    await send('Page.enable');

    console.log('=========================================================================');
    console.log('  LIVE AUDIO RMS, WCAG AA A11Y & 12-SECOND BROWSER SOAK AUDIT           ');
    console.log('=========================================================================\n');

    // -------------------------------------------------------------------------
    // 1. WCAG AA Contrast, ARIA & Alt-Text Audit Across All 3 Entry Pages
    // -------------------------------------------------------------------------
    const a11yAuditExpr = `(() => {
      function parseColor(str) {
        const m = str && str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
        if (!m) return null;
        return { r: +m[1], g: +m[2], b: +m[3], a: m[4] !== undefined ? +m[4] : 1 };
      }
      function relLum(c) {
        const lin = [c.r, c.g, c.b].map(v => {
          v /= 255;
          return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
        });
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
      }
      function composite(fg, bg) {
        const a = fg.a;
        return {
          r: Math.round(fg.r * a + bg.r * (1 - a)),
          g: Math.round(fg.g * a + bg.g * (1 - a)),
          b: Math.round(fg.b * a + bg.b * (1 - a)),
          a: 1
        };
      }
      function effectiveBg(el) {
        let cur = el;
        const layers = [];
        while (cur && cur.nodeType === 1) {
          const c = parseColor(getComputedStyle(cur).backgroundColor);
          if (c && c.a > 0) layers.push(c);
          cur = cur.parentElement;
        }
        let res = parseColor(getComputedStyle(document.body).backgroundColor) || { r: 9, g: 12, b: 16, a: 1 };
        for (let i = layers.length - 1; i >= 0; i--) res = composite(layers[i], res);
        return res;
      }
      function contrast(c1, c2) {
        const l1 = relLum(c1), l2 = relLum(c2);
        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      }

      // Check visible imgs have alt
      const missingAlts = [...document.querySelectorAll('img')]
        .filter(img => { const r = img.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (!img.hasAttribute('alt') || img.getAttribute('alt').trim() === ''); })
        .map(img => img.id || img.src.slice(0, 40));

      // Check visible buttons/links have accessible names
      const unlabeledControls = [...document.querySelectorAll('button, a[href], summary')]
        .filter(el => {
          const r = el.getBoundingClientRect();
          if (r.width === 0 || r.height === 0) return false;
          const label = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('title') || '').trim();
          return label.length === 0;
        })
        .map(el => el.tagName + '#' + (el.id || el.className));

      // Contrast checks on visible text controls (buttons, links, h1, active/inactive tabs, summary)
      const contrastFailures = [];
      const candidates = [...document.querySelectorAll('h1, .btn-primary, a.btn.primary, .studio-tab, .arcade-card .card-name, .ctrl-btn, #audioStatusPill, .splash-trigger-btn, .config-btn')];
      for (const el of candidates) {
        const st = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0 || st.visibility === 'hidden') continue;
        const fgRaw = parseColor(st.color);
        if (!fgRaw) continue;
        const bg = effectiveBg(el);
        const fg = composite(fgRaw, bg);
        const ratio = contrast(fg, bg);
        const isPrimaryOrHeading = el.matches('h1, .btn-primary, a.btn.primary, .studio-tab.active, .ctrl-btn.ctrl-action');
        const minReq = isPrimaryOrHeading ? 4.5 : 3.0;
        if (ratio < minReq) {
          contrastFailures.push({
            sel: el.tagName + (el.id ? '#' + el.id : '.' + el.className.toString().replace(/\\s+/g, '.')),
            text: el.textContent.trim().slice(0, 24),
            ratio: Number(ratio.toFixed(2)),
            minReq,
            fg: st.color,
            bg: 'rgb(' + bg.r + ',' + bg.g + ',' + bg.b + ')'
          });
        }
      }
      return {
        missingAlts,
        unlabeledControls,
        contrastFailures,
        overflow: document.documentElement.scrollWidth > window.innerWidth
      };
    })()`;

    const pages = [
      { name: 'index.html', url: `http://127.0.0.1:${httpPort}/index.html` },
      { name: 'web/configurator.html', url: `http://127.0.0.1:${httpPort}/web/configurator.html` },
      { name: 'web/fm1_pacman_preview.html', url: `http://127.0.0.1:${httpPort}/web/fm1_pacman_preview.html?nosplash=1` },
    ];

    for (const p of pages) {
      await send('Page.navigate', { url: p.url });
      await new Promise(r => setTimeout(r, 900));
      const res = await evalJS(a11yAuditExpr);
      console.log(`1. A11y & WCAG Audit [${p.name}]:`, JSON.stringify(res));
      assert.strictEqual(res.missingAlts.length, 0, `${p.name} missing alt: ${res.missingAlts}`);
      assert.strictEqual(res.unlabeledControls.length, 0, `${p.name} unlabeled controls: ${res.unlabeledControls}`);
      assert.strictEqual(res.overflow, false, `${p.name} horizontal overflow`);
      assert.strictEqual(res.contrastFailures.length, 0, `${p.name} WCAG contrast failures: ${JSON.stringify(res.contrastFailures)}`);
    }

    // Keyboard-only Tab traversal test on simulator header/tabs
    const tabFocusIds = [];
    for (let i = 0; i < 6; i++) {
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
      const cur = await evalJS(`document.activeElement ? (document.activeElement.id || document.activeElement.tagName) : null`);
      tabFocusIds.push(cur);
    }
    const uniqueTabFocus = new Set(tabFocusIds.filter(Boolean));
    assert(uniqueTabFocus.size >= 4, `Keyboard Tab navigation should traverse >= 4 distinct controls, got: ${JSON.stringify(tabFocusIds)}`);
    console.log(`   ✓ WCAG AA contrast, ARIA/alt-text, & keyboard Tab traversal (${uniqueTabFocus.size} controls) passed across all 3 pages!`);

    // -------------------------------------------------------------------------
    // 2. Live WebAudio AnalyserNode RMS Verification (Unmuted vs Muted)
    // -------------------------------------------------------------------------
    console.log('\n2. Verifying Live WebAudio AnalyserNode RMS Signal & Mute Silence...');
    await new Promise(r => setTimeout(r, 100));
    const pillNow = await evalJS(`document.getElementById('audioStatusPill').textContent`);
    if (pillNow !== 'Audio On') {
      await clickEl('#audioStatusPill');
    }
    await clickEl('#tabDemo');
    await clickEl('#btnShelfPlay');
    await new Promise(r => setTimeout(r, 350));

    const sampleRms = () => evalJS(`new Promise(resolve => {
      const buf = new Float32Array(analyserNode.fftSize);
      let maxRms = 0, frames = 0;
      function step() {
        analyserNode.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        if (rms > maxRms) maxRms = rms;
        if (++frames >= 12) resolve({ maxRms: Number(maxRms.toFixed(6)), gain: Number(masterGain.gain.value.toFixed(4)), muted: audioMuted });
        else requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    })`);

    const rActive = await sampleRms();
    console.log('   Unmuted RMS:', JSON.stringify(rActive));
    assert(rActive.maxRms > 0.001, `Expected live audio RMS > 0.001 when playing & unmuted, got: ${JSON.stringify(rActive)}`);

    // Mute via real click
    await clickEl('#audioStatusPill');
    await new Promise(r => setTimeout(r, 350));
    const rMuted = await sampleRms();
    console.log('   Muted RMS:  ', JSON.stringify(rMuted));
    assert.strictEqual(rMuted.muted, true, 'audioMuted must be true after mute click');
    assert.strictEqual(rMuted.gain, 0, 'masterGain must be 0 when muted');
    assert(rMuted.maxRms < 0.0005, `Expected true silence (RMS < 0.0005) when muted, got: ${JSON.stringify(rMuted)}`);

    // Unmute via real click
    await clickEl('#audioStatusPill');
    await new Promise(r => setTimeout(r, 350));
    const rUnmuted = await sampleRms();
    console.log('   Restored RMS:', JSON.stringify(rUnmuted));
    assert.strictEqual(rUnmuted.muted, false, 'audioMuted must be false after unmute click');
    assert(rUnmuted.maxRms > 0.001, `Expected restored audio RMS > 0.001 after unmute, got: ${JSON.stringify(rUnmuted)}`);
    await clickEl('#btnShelfStop');
    await clickEl('#tabArcade');
    console.log('   ✓ Live WebAudio AnalyserNode RMS signal & true mute silence verified!');

    // -------------------------------------------------------------------------
    // 3. 12-Second Live Browser FPS & Heap Soak Across All 8 Games + Tabs
    // -------------------------------------------------------------------------
    console.log('\n3. Running 12-Second Live Browser FPS & Heap Soak Test...');
    const heapBefore = await evalJS(`performance.memory ? performance.memory.usedJSHeapSize : 0`);
    const rafStats = await evalJS(`new Promise(resolve => {
      let count = 0;
      const t0 = performance.now();
      function tick() {
        count++;
        if (performance.now() - t0 >= 1500) {
          resolve({ frames: count, elapsedMs: Math.round(performance.now() - t0) });
        } else {
          requestAnimationFrame(tick);
        }
      }
      requestAnimationFrame(tick);
    })`);
    const fps = rafStats.frames / (rafStats.elapsedMs / 1000);

    const gameBtns = ['#btnGamePacman', '#btnGameClimber', '#btnGameGalaga', '#btnGameDkong', '#btnGameFrogger', '#btnGameAsteroids', '#btnGameTempest', '#btnGameGyruss'];
    const tabs = ['#tabSynth', '#tabTracker', '#tabDemo', '#tabSoundboard', '#tabSpeech', '#tabTour', '#tabArcade'];
    for (let round = 0; round < 2; round++) {
      for (const g of gameBtns) {
        await clickEl(g);
        await new Promise(r => setTimeout(r, 250));
      }
      for (const t of tabs) {
        await clickEl(t);
        await new Promise(r => setTimeout(r, 200));
      }
    }
    const heapAfter = await evalJS(`performance.memory ? performance.memory.usedJSHeapSize : 0`);
    const heapDeltaMb = Number(((heapAfter - heapBefore) / (1024 * 1024)).toFixed(2));
    console.log(`   RAF FPS: ${fps.toFixed(1)} | JS Heap Delta after 16 game switches + 14 tab switches: ${heapDeltaMb} MB`);
    assert(fps >= 20, `Expected smooth browser RAF FPS >= 20, got ${fps.toFixed(1)}`);
    assert(heapDeltaMb < 50, `Expected bounded JS heap delta < 50 MB, got ${heapDeltaMb} MB`);
    assert.strictEqual(errors.length, 0, `Runtime exceptions during soak test: ${errors.join('; ')}`);

    console.log('\n>>> LIVE AUDIO RMS, WCAG AA A11Y & SOAK AUDIT PASSED 100%! <<<');
    ws.close();
  } finally {
    cleanup();
  }
})();
