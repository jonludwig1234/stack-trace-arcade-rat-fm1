const http = require('http');
const { spawn } = require('child_process');
const assert = require('assert');

console.log("=========================================================================");
console.log("TEST: HEADLESS CHROME E2E BROWSER DOM & CANVAS PIXEL AUDIT BATTERY");
console.log("=========================================================================");

const port = 9334;
const url = `http://localhost:8085/fm1_pacman_preview.html?nosplash=1`;

async function runE2E() {
  const chrome = spawn('google-chrome', [
    '--headless=new',
    `--remote-debugging-port=${port}`,
    '--disable-gpu',
    '--no-sandbox',
    '--disable-extensions',
    '--window-size=1200,900',
    url
  ]);

  let killed = false;
  function cleanup() {
    if (!killed) {
      killed = true;
      try { chrome.kill(); } catch (e) {}
    }
  }

  process.on('exit', cleanup);
  process.on('SIGINT', cleanup);

  // Wait for Chrome to boot
  await new Promise(r => setTimeout(r, 1500));

  // Query CDP targets
  http.get(`http://127.0.0.1:${port}/json`, (res) => {
    let data = '';
    res.on('data', chunk => data += chunk);
    res.on('end', async () => {
      let targets = [];
      try { targets = JSON.parse(data); } catch(e) {}
      const pageTarget = targets.find(t => t.type === 'page' && t.url.includes('8085')) || targets.find(t => t.type === 'page');
      if (!pageTarget || !pageTarget.webSocketDebuggerUrl) {
        console.error("❌ Could not connect to Chrome CDP WebSocket target!");
        cleanup();
        process.exit(1);
      }

      const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
      let msgId = 1;
      const callbacks = {};
      const consoleErrors = [];

      function sendCmd(method, params = {}) {
        return new Promise((resolve) => {
          const id = msgId++;
          callbacks[id] = resolve;
          ws.send(JSON.stringify({ id, method, params }));
        });
      }

      function evaluate(expr) {
        return sendCmd('Runtime.evaluate', { expression: expr, returnByValue: true }).then(r => {
          if (r && r.result && r.result.result) return r.result.result.value;
          return (r && r.result) ? r.result.value : r;
        });
      }

      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.id && callbacks[msg.id]) {
          callbacks[msg.id](msg);
          delete callbacks[msg.id];
        }
        if (msg.method === 'Runtime.exceptionThrown') {
          consoleErrors.push(msg.params.exceptionDetails.text);
        }
      };

      ws.onopen = async () => {
        try {
          await sendCmd('Runtime.enable');
          await sendCmd('Console.enable');

          console.log("\n1. Verifying Zero Console Errors & Page Initialization...");
          assert.strictEqual(consoleErrors.length, 0, `Page loaded with console errors: ${consoleErrors.join(', ')}`);
          console.log("   ✓ Zero console errors on initial load!");

          console.log("\n2. Checking Canvas Geometry & Hardware Cockpit Layout in Live DOM...");
          const canvasCheck = await evaluate(`
            const c = document.getElementById('tftCanvas');
            ({ width: c.width, height: c.height, id: c.id, hasCtx: !!c.getContext('2d') })
          `);
          assert(canvasCheck && canvasCheck.width === 720 && canvasCheck.height === 720, `Canvas must be 720x720 HiDPI, got: ${JSON.stringify(canvasCheck)}`);
          console.log(`   ✓ #tftCanvas verified in DOM: 720x720 HiDPI pixels with 2D rendering context!`);

          console.log("\n3. Testing Real Pixel Rendering Across All 8 Arcade Games...");
          const games = ['pacman', 'cclimber', 'galaga', 'dkong', 'frogger', 'asteroids', 'tempest', 'gyruss'];
          for (const g of games) {
            // Switch game and render 3 frames
            await evaluate(`
              switchActiveGame('${g}');
              if ('${g}' === 'pacman') ensurePastBoot();
              renderArcadeFrame();
              renderArcadeFrame();
              renderArcadeFrame();
            `);
            await new Promise(r => setTimeout(r, 80));

            // Extract pixel buffer
            const resVal = await evaluate(`
              (() => {
                const c = document.getElementById('tftCanvas');
                const ctx = c.getContext('2d');
                const img = ctx.getImageData(0, 0, 240, 240);
                let nonZero = 0;
                for (let i = 0; i < img.data.length; i += 4) {
                  if (img.data[i] > 0 || img.data[i+1] > 0 || img.data[i+2] > 0) nonZero++;
                }
                return { total: img.data.length / 4, coloredPixels: nonZero, active: activeGame };
              })()
            `);

            assert(resVal && resVal.coloredPixels > 100, `Game ${g} rendered blank screen! Colored pixels: ${resVal ? resVal.coloredPixels : 'null'}`);
            console.log(`   ✓ ${g.padEnd(10)}: activeGame='${resVal.active}' -> ${resVal.coloredPixels} active colored pixels rendered to hardware frame!`);
          }

          console.log("\n4. Testing Real DOM Keyboard Events (Coin & 1P Start)...");
          await evaluate(`
            window.dispatchEvent(new KeyboardEvent('keydown', { key: '5', code: 'Digit5', bubbles: true }));
            window.dispatchEvent(new KeyboardEvent('keyup', { key: '5', code: 'Digit5', bubbles: true }));
            window.dispatchEvent(new KeyboardEvent('keydown', { key: '1', code: 'Digit1', bubbles: true }));
            window.dispatchEvent(new KeyboardEvent('keyup', { key: '1', code: 'Digit1', bubbles: true }));
          `);
          console.log("   ✓ Dispatched Coin (<kbd>5</kbd>) and 1P Start (<kbd>1</kbd>) to window cleanly!");

          console.log("\n5. Testing WebMIDI Handler & Rotary Encoder in Live Browser...");
          const midiResult = await evaluate(`
            (() => {
              handleMidiMessage({ data: [0xB0, 74, 96] }); // CC 74 LPF Knob 1
              return document.getElementById('valKnob1').textContent;
            })()
          `);
          assert(midiResult && midiResult.includes('kHz'), `WebMIDI message must update Knob 1 in live DOM, got: ${midiResult}`);
          console.log(`   ✓ WebMIDI CC 74 updated Knob 1 in live browser: ${midiResult}`);

          console.log("\n6. Testing High Score NVRAM Persistence in Live Browser...");
          const nvramCheck = await evaluate(`
            (() => {
              submitHighScore('pacman', 'E2E', 999990);
              return localStorage.getItem('fm1_arcade_nvram_leaderboard');
            })()
          `);
          assert(nvramCheck && nvramCheck.includes('999990'), `NVRAM localStorage must record new high score, got: ${nvramCheck}`);
          console.log("   ✓ Live browser localStorage saved NVRAM high score record intact!");

          console.log("\n7. Full DOM Click Sweep Across All Studio Tabs, Encoders, Jukebox & Tracker...");
          const clickSweep = await evaluate(`
            (() => {
              const idsToClick = [
                'btnVolDown', 'btnVolUp', 'btnPrevGame', 'btnNextGame',
                'btnPrevSong', 'btnNextSong', 'btnPrevMode', 'btnNextMode',
                'btnShelfPlay', 'btnShelfPause', 'btnShelfStop',
                'btnTrackerPlay', 'btnScl', 'btnEnv', 'btnLfo', 'btnArp',
                'btnOctMinus', 'btnOctPlus', 'btnFxScanlines',
                'ctrlBtnCoin', 'ctrlBtnStart', 'ctrlBtnImmortal', 'ctrlBtnLevelSkip'
              ];
              let clicked = 0;
              for (const id of idsToClick) {
                const el = document.getElementById(id);
                if (el && typeof el.click === 'function') {
                  el.click();
                  clicked++;
                }
              }
              // Click through all 6 Studio Tabs and verify tabSpeech is removed
              const tabs = document.querySelectorAll('.studio-tab');
              tabs.forEach(t => { t.click(); clicked++; });
              const tabSpeechExists = Boolean(document.getElementById('tabSpeech') || document.getElementById('shelfSpeech'));
              // Test Synth QWERTY keydown/keyup in live DOM
              setMode('synth');
              if (liveSynth.arp && liveSynth.arp.active) toggleArp();
              window.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', bubbles: true }));
              const synthActive = liveSynth.activeVoices.size;
              window.dispatchEvent(new KeyboardEvent('keyup', { key: 'z', bubbles: true }));
              const synthReleased = liveSynth.activeVoices.size;
              return { clicked, tabCount: tabs.length, tabSpeechExists, synthActive, synthReleased, masterGainVal: masterGain ? masterGain.gain.value : -1 };
            })()
          `);
          assert(clickSweep && clickSweep.clicked >= 28, `Expected >= 28 DOM controls clicked, got: ${JSON.stringify(clickSweep)}`);
          assert.strictEqual(clickSweep.tabCount, 6, `Expected 6 studio tabs in v2.0, got: ${clickSweep.tabCount}`);
          assert.strictEqual(clickSweep.tabSpeechExists, false, "Legacy #tabSpeech / #shelfSpeech must not exist in v2.0");
          assert.strictEqual(clickSweep.synthActive, 1, "Live DOM QWERTY keydown 'z' in synth mode must activate 1 voice");
          assert.strictEqual(clickSweep.synthReleased, 0, "Live DOM QWERTY keyup 'z' in synth mode must release voice");
          assert(clickSweep.masterGainVal > 0, "Live Web Audio masterGain must be active and > 0");
          console.log(`   ✓ Clicked ${clickSweep.clicked} live DOM controls & 6 tabs + verified live Web Audio Synth & MasterGain!`);

          console.log("\n7b. Testing Real Pointer Click + Space Jump & Edge Clamping in Donkey Kong...");
          await evaluate(`
            setMode('arcade');
            switchActiveGame('pacman');
          `);
          await new Promise(r => setTimeout(r, 80));

          const clickReal = async (selector) => {
            const box = await evaluate(`
              (() => {
                const el = document.querySelector('${selector}');
                if (!el) return null;
                el.scrollIntoView({ block: 'center', inline: 'center' });
                const r = el.getBoundingClientRect();
                return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
              })()
            `);
            assert(box && box.w > 0 && box.h > 0, `Control ${selector} must have visible layout box, got: ${JSON.stringify(box)}`);
            await sendCmd('Input.dispatchMouseEvent', { type: 'mouseMoved', x: box.x, y: box.y, button: 'none' });
            await sendCmd('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 });
            await sendCmd('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 });
          };

          await clickReal('#btnGameDkong');
          await new Promise(r => setTimeout(r, 250));
          const afterCard = await evaluate(`({ activeGame, tick: dkongGame.tick, activeId: document.activeElement ? document.activeElement.id : '' })`);
          assert.strictEqual(afterCard.activeGame, 'dkong', 'Clicking #btnGameDkong must activate Donkey Kong');
          assert(afterCard.tick >= 5, `Donkey Kong tick must advance after card click, got: ${afterCard.tick}`);
          assert.notStrictEqual(afterCard.activeId, 'btnGameDkong', '#btnGameDkong must not hold DOM focus after click');

          await sendCmd('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', text: ' ', windowsVirtualKeyCode: 32 });
          await new Promise(r => setTimeout(r, 60));
          const afterJump1 = await evaluate(`({ tick: dkongGame.tick, state: dkongGame.mario.state, vy: dkongGame.mario.vy, y: dkongGame.mario.y })`);
          await sendCmd('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 });
          assert(afterJump1.state === 'jump' || afterJump1.vy < 0 || afterJump1.y < 218, `Mario must jump on Space, got: ${JSON.stringify(afterJump1)}`);
          assert(afterJump1.tick > afterCard.tick, `Donkey Kong must not reset on Space jump (${afterCard.tick} -> ${afterJump1.tick})`);

          await new Promise(r => setTimeout(r, 500));
          await clickReal('#ctrlBtnStart');
          await new Promise(r => setTimeout(r, 250));
          const afterStart = await evaluate(`({ tick: dkongGame.tick, activeId: document.activeElement ? document.activeElement.id : '' })`);
          assert(afterStart.tick >= 5, `Donkey Kong tick must advance after #ctrlBtnStart click, got: ${afterStart.tick}`);
          assert.notStrictEqual(afterStart.activeId, 'ctrlBtnStart', '#ctrlBtnStart must not hold DOM focus after click');

          await sendCmd('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', text: ' ', windowsVirtualKeyCode: 32 });
          await new Promise(r => setTimeout(r, 60));
          const afterJump2 = await evaluate(`({ tick: dkongGame.tick, state: dkongGame.mario.state, vy: dkongGame.mario.vy, y: dkongGame.mario.y })`);
          await sendCmd('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 });
          assert(afterJump2.state === 'jump' || afterJump2.vy < 0 || afterJump2.y < 218, `Mario must jump on Space after #ctrlBtnStart click, got: ${JSON.stringify(afterJump2)}`);
          assert(afterJump2.tick > afterStart.tick, `Donkey Kong must not reset on Space after #ctrlBtnStart (${afterStart.tick} -> ${afterJump2.tick})`);

          const clampRes = await evaluate(`
            (() => {
              initDonkeyKongGame();
              dkongGame.barrels = [];
              dkongGame.fireballs = [];
              const m = dkongGame.mario;
              m.currentGirder = 0; m.x = 20; m.y = getGirderY(20, 0) - 6; m.onGround = true; m.state = 'stand'; m.vx = 0; m.vy = 0;
              arcadeKeysDown['arrowleft'] = true;
              updateDonkeyKongGame();
              dkongJump();
              let minX = m.x;
              for (let i = 0; i < 30; i++) { updateDonkeyKongGame(); if (m.x < minX) minX = m.x; }
              delete arcadeKeysDown['arrowleft'];

              initDonkeyKongGame();
              dkongGame.barrels = [];
              dkongGame.fireballs = [];
              m.currentGirder = 0; m.x = 220; m.y = getGirderY(220, 0) - 6; m.onGround = true; m.state = 'stand'; m.vx = 0; m.vy = 0;
              arcadeKeysDown['arrowright'] = true;
              updateDonkeyKongGame();
              dkongJump();
              let maxX = m.x;
              for (let i = 0; i < 30; i++) { updateDonkeyKongGame(); if (m.x > maxX) maxX = m.x; }
              delete arcadeKeysDown['arrowright'];
              return { minX, maxX };
            })()
          `);
          assert(clampRes.minX >= 18, `Mario jumped off left edge: minX=${clampRes.minX}`);
          assert(clampRes.maxX <= 222, `Mario jumped off right edge: maxX=${clampRes.maxX}`);
          console.log(`   ✓ Real pointer click + Space jump (card & START) non-resetting + jump edge clamping verified (minX=${clampRes.minX}, maxX=${clampRes.maxX})!`);

          console.log("\n8. Final Console Stability Check...");
          assert.strictEqual(consoleErrors.length, 0, `Errors occurred during run: ${consoleErrors.join('; ')}`);
          console.log("   ✓ 0 runtime exceptions or uncaught promise rejections observed throughout entire E2E session!");

          console.log("\n=========================================================================");
          console.log(">>> ALL HEADLESS CHROME E2E BROWSER & PIXEL TESTS PASSED 100%! <<<");
          console.log("=========================================================================");

          ws.close();
          cleanup();
          process.exit(0);
        } catch (err) {
          console.error("❌ E2E Test Assertion Error:", err);
          cleanup();
          process.exit(1);
        }
      };
    });
  }).on('error', (err) => {
    console.error("❌ HTTP error connecting to Chrome debugging port:", err);
    cleanup();
    process.exit(1);
  });
}

runE2E();
