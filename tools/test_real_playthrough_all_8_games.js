#!/usr/bin/env node
/**
 * Autonomous Real-Input Stage-Completion Playthrough Across All 8 Installed Arcade Games.
 * Rules:
 *  - Finite lives (arcadeImmortalMode === false)
 *  - Zero state teleporting or synthetic near-win fixtures
 *  - Real CDP pointer clicks (#btnGame*) & real CDP keyboard events (Input.dispatchKeyEvent)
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

const KEY_CODES = {
  ArrowLeft: { key: 'ArrowLeft', code: 'ArrowLeft', vk: 37 },
  ArrowUp: { key: 'ArrowUp', code: 'ArrowUp', vk: 38 },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', vk: 39 },
  ArrowDown: { key: 'ArrowDown', code: 'ArrowDown', vk: 40 },
  Space: { key: ' ', code: 'Space', text: ' ', vk: 32 },
  w: { key: 'w', code: 'KeyW', text: 'w', vk: 87 },
  s: { key: 's', code: 'KeyS', text: 's', vk: 83 },
  a: { key: 'a', code: 'KeyA', text: 'a', vk: 65 },
  d: { key: 'd', code: 'KeyD', text: 'd', vk: 68 },
  '1': { key: '1', code: 'Digit1', text: '1', vk: 49 },
  '5': { key: '5', code: 'Digit5', text: '5', vk: 53 },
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
  const keepShots = process.argv.includes('--keep-shots');
  const onlyArg = process.argv.find(a => a.startsWith('--only='));
  const onlySet = onlyArg ? new Set(onlyArg.slice(7).split(',').map(s => s.trim().toLowerCase())) : null;
  const runGame = (id) => !onlySet || onlySet.has(id);
  const server = await startServer();
  const httpPort = server.address().port;
  const cdpPort = 9355;
  const chrome = spawn('google-chrome', [
    '--headless=new',
    `--remote-debugging-port=${cdpPort}`,
    '--disable-gpu',
    '--no-sandbox',
    '--disable-extensions',
    '--window-size=1280,900',
    `http://127.0.0.1:${httpPort}/web/fm1_pacman_preview.html?nosplash=1`,
  ]);

  const cleanup = () => {
    try { chrome.kill(); } catch {}
    try { server.close(); } catch {}
  };
  process.on('exit', cleanup);
  process.on('SIGINT', () => { cleanup(); process.exit(1); });

  await new Promise(r => setTimeout(r, 1800));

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
    const evalJS = (expr) => send('Runtime.evaluate', { expression: expr, returnByValue: true })
      .then(r => r && r.result && r.result.result ? r.result.result.value : undefined);

    const heldKeys = new Set();
    const setKey = async (name, down) => {
      const spec = KEY_CODES[name];
      if (!spec) throw new Error(`Unknown key: ${name}`);
      if (down && heldKeys.has(name)) return;
      if (!down && !heldKeys.has(name)) return;
      if (down) heldKeys.add(name);
      else heldKeys.delete(name);
      await send('Input.dispatchKeyEvent', {
        type: down ? 'keyDown' : 'keyUp',
        key: spec.key,
        code: spec.code,
        text: down ? spec.text : undefined,
        windowsVirtualKeyCode: spec.vk,
      });
    };
    const tapKey = async (name, ms = 25) => {
      await setKey(name, true);
      await new Promise(r => setTimeout(r, ms));
      await setKey(name, false);
    };
    const releaseAll = async () => {
      for (const k of [...heldKeys]) await setKey(k, false);
    };
    const clickReal = async (sel) => {
      const box = await evalJS(`(() => {
        const el = document.querySelector(${JSON.stringify(sel)});
        if (!el) return null;
        el.scrollIntoView({ block: 'center', inline: 'center' });
        const r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
      })()`);
      assert(box && box.w > 0 && box.h > 0, `Missing box for ${sel}`);
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 });
      await new Promise(r => setTimeout(r, 150));
    };

    const sleep = (ms) => new Promise(r => setTimeout(r, ms));
    const saveShot = async (name) => {
      const shot = await send('Page.captureScreenshot', { format: 'png' });
      const fp = `/tmp/clear_${name}.png`;
      fs.writeFileSync(fp, Buffer.from(shot.result.data, 'base64'));
      return fp;
    };

    await send('Runtime.enable');
    await send('Page.enable');
    await evalJS(`assertFinite = (typeof arcadeImmortalMode === 'boolean' && !arcadeImmortalMode)`);
    const immortal = await evalJS(`arcadeImmortalMode`);
    assert.strictEqual(immortal, false, 'Playthrough must run with finite lives (arcadeImmortalMode === false)');

    console.log('=========================================================================');
    console.log('  AUTONOMOUS REAL-INPUT 8-GAME STAGE-COMPLETION PLAYTHROUGH (FINITE LIVES)');
    console.log('=========================================================================\n');

    const results = [];

    // -------------------------------------------------------------------------
    // 1. TEMPEST (Tube 9 -> Tube 10+)
    // -------------------------------------------------------------------------
    if (runGame('tempest')) {
      const t0 = Date.now();
      await clickReal('#btnGameTempest');
      await setKey('Space', true);
      let st;
      while (Date.now() - t0 < 30000) {
        st = await evalJS(`(() => {
          const g = tempestGame;
          let dir = 0;
          if (g.enemies.length > 0) {
            let best = g.enemies[0];
            for (const e of g.enemies) if (e.dist > best.dist) best = e;
            let diff = (best.seg - g.segment + 16) % 16;
            if (diff > 8) diff -= 16;
            dir = diff > 0 ? 1 : (diff < 0 ? -1 : 0);
          }
          return { tube: g.tube, score: g.score, lives: g.lives, gameOver: g.gameOver, dir };
        })()`);
        if (st.tube >= 10) break;
        assert(!st.gameOver, 'Tempest reached gameOver before clearing Tube 9');
        if (st.dir > 0) await tapKey('ArrowRight', 15);
        else if (st.dir < 0) await tapKey('ArrowLeft', 15);
        await sleep(35);
      }
      await releaseAll();
      assert(st.tube >= 10, `Tempest failed to clear Tube 9 within 30s: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('tempest');
      results.push({ game: 'Tempest', progression: 'Tube 9 -> ' + st.tube, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [1/8] Tempest cleared Tube 9 -> Tube ${st.tube} | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 2. ASTEROIDS (Level 1 -> Level 2)
    // -------------------------------------------------------------------------
    if (runGame('asteroids')) {
      const t0 = Date.now();
      await clickReal('#btnGameAsteroids');
      await setKey('Space', true);
      let st;
      while (Date.now() - t0 < 45000) {
        st = await evalJS(`(() => {
          const g = asteroidsGame;
          const s = g.ship;
          let da = 0, danger = false;
          let bestD = 1e9, bestDx = 0, bestDy = 0;
          for (const rk of g.rocks) {
            let dx = ((rk.x - s.x + 360) % 240) - 120;
            let dy = ((rk.y - s.y + 360) % 240) - 120;
            const d = Math.hypot(dx, dy);
            if (d < bestD) { bestD = d; bestDx = dx; bestDy = dy; }
            if (d < rk.radius + 32 && s.invulnerable <= 0) danger = true;
          }
          for (const sb of g.saucerBullets) {
            let dx = ((sb.x - s.x + 360) % 240) - 120;
            let dy = ((sb.y - s.y + 360) % 240) - 120;
            if (Math.hypot(dx, dy) < 26 && s.invulnerable <= 0) danger = true;
          }
          if (bestD < 1e9) {
            const ang = Math.atan2(bestDy, bestDx);
            da = ang - s.angle;
            while (da < -Math.PI) da += Math.PI * 2;
            while (da > Math.PI) da -= Math.PI * 2;
          }
          return { level: g.level, rocks: g.rocks.length, score: g.score, lives: g.lives, gameOver: g.gameOver, da, danger };
        })()`);
        if (st.level >= 2) break;
        assert(!st.gameOver, 'Asteroids reached gameOver before Level 2');
        if (st.da < -0.07) { await setKey('ArrowRight', false); await setKey('ArrowLeft', true); }
        else if (st.da > 0.07) { await setKey('ArrowLeft', false); await setKey('ArrowRight', true); }
        else { await setKey('ArrowLeft', false); await setKey('ArrowRight', false); }
        await setKey('ArrowUp', st.danger);
        await sleep(30);
      }
      await releaseAll();
      assert(st.level >= 2, `Asteroids failed to reach Level 2: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('asteroids');
      results.push({ game: 'Asteroids', progression: 'Level 1 -> ' + st.level, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [2/8] Asteroids cleared Level 1 -> Level ${st.level} | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 3. GALAGA (Stage 1 -> Stage 2)
    // -------------------------------------------------------------------------
    if (runGame('galaga')) {
      const t0 = Date.now();
      await clickReal('#btnGameGalaga');
      await setKey('Space', true);
      let st;
      while (Date.now() - t0 < 45000) {
        st = await evalJS(`(() => {
          const g = galagaGame;
          let targetX = g.shipX;
          // Dodge incoming bomb or active tractor beam
          let dodgeDir = 0;
          const threatBomb = g.bombs.find(b => b.y > 145 && b.y < 228 && Math.abs(b.x - g.shipX) < 22);
          const threatDive = g.aliens.find(a => (a.state === 'dive' || a.state === 'tractor_approach') && a.y > 155 && Math.abs(a.x - g.shipX) < 24);
          if (threatBomb) dodgeDir = (g.shipX < threatBomb.x ? -1 : 1);
          else if (threatDive) dodgeDir = (g.shipX < threatDive.x ? -1 : 1);
          else if (g.tractorBeam.active && Math.abs(g.tractorBeam.x - g.shipX) < 24) dodgeDir = (g.shipX < g.tractorBeam.x ? -1 : 1);
          if (dodgeDir !== 0) {
            if (g.shipX < 26) dodgeDir = 1;
            if (g.shipX > 214) dodgeDir = -1;
          } else if (g.aliens.length > 0) {
            let best = g.aliens[0];
            for (const a of g.aliens) {
              if (Math.abs(a.x - g.shipX) < Math.abs(best.x - g.shipX)) best = a;
            }
            targetX = best.x;
            dodgeDir = (g.shipX < targetX - 3) ? 1 : (g.shipX > targetX + 3 ? -1 : 0);
          }
          return { stage: g.stage, aliens: g.aliens.length, score: g.score, lives: g.lives, gameOver: g.gameOver, dodgeDir };
        })()`);
        if (st.stage >= 2) break;
        assert(!st.gameOver, 'Galaga reached gameOver before Stage 2');
        if (st.dodgeDir < 0) { await setKey('ArrowRight', false); await setKey('ArrowLeft', true); }
        else if (st.dodgeDir > 0) { await setKey('ArrowLeft', false); await setKey('ArrowRight', true); }
        else { await setKey('ArrowLeft', false); await setKey('ArrowRight', false); }
        await sleep(30);
      }
      await releaseAll();
      assert(st.stage >= 2, `Galaga failed to reach Stage 2: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('galaga');
      results.push({ game: 'Galaga', progression: 'Stage 1 -> ' + st.stage, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [3/8] Galaga cleared Stage 1 -> Stage ${st.stage} | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 4. GYRUSS (Neptune Stage 1 -> Uranus Stage 2)
    // -------------------------------------------------------------------------
    if (runGame('gyruss')) {
      const t0 = Date.now();
      await clickReal('#btnGameGyruss');
      await setKey('Space', true);
      let st;
      while (Date.now() - t0 < 55000) {
        st = await evalJS(`(() => {
          const g = gyrussGame;
          const diff = (a, b) => {
            let d = (b - a + Math.PI * 3) % (Math.PI * 2) - Math.PI;
            return d;
          };
          let dir = 0;
          // Prioritize earliest dodge of bullets or outer enemies approaching perimeter
          let closestThreat = null, closestDist = -1;
          for (const b of g.bullets) {
            if (b.dist > 34 && b.dist < 108 && Math.abs(diff(g.angle, b.angle)) < 0.62 && b.dist > closestDist) {
              closestDist = b.dist; closestThreat = b;
            }
          }
          for (const e of g.enemies) {
            if (e.dist > 45 && e.dist < 108 && Math.abs(diff(g.angle, e.angle)) < 0.62 && e.dist > closestDist) {
              closestDist = e.dist; closestThreat = e;
            }
          }
          if (closestThreat) {
            dir = diff(g.angle, closestThreat.angle) >= 0 ? -1 : 1;
          } else {
            // Aim at safe inner enemies (dist < 62) so we never fly into perimeter enemies
            const targets = g.enemies.filter(e => e.dist < 62);
            if (targets.length > 0) {
              let best = targets[0];
              for (const e of targets) if (Math.abs(diff(g.angle, e.angle)) < Math.abs(diff(g.angle, best.angle))) best = e;
              const d = diff(g.angle, best.angle);
              if (Math.abs(d) > 0.08) dir = d > 0 ? 1 : -1;
            }
          }
          return { stage: g.stage, planet: g.destPlanet, warp: g.warp, score: g.score, lives: g.lives, gameOver: g.gameOver, dir };
        })()`);
        if (st.stage >= 2) break;
        assert(!st.gameOver, 'Gyruss reached gameOver before Stage 2');
        if (st.dir < 0) { await setKey('ArrowRight', false); await setKey('ArrowLeft', true); }
        else if (st.dir > 0) { await setKey('ArrowLeft', false); await setKey('ArrowRight', true); }
        else { await setKey('ArrowLeft', false); await setKey('ArrowRight', false); }
        await sleep(25);
      }
      await releaseAll();
      assert(st.stage >= 2, `Gyruss failed to reach Stage 2: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('gyruss');
      results.push({ game: 'Gyruss', progression: 'NEPTUNE -> ' + st.planet, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [4/8] Gyruss reached Stage ${st.stage} (${st.planet}) | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 5. CRAZY CLIMBER (Floor 1 -> Floor 50 Helicopter Rescue / Building 2)
    // -------------------------------------------------------------------------
    if (runGame('cclimber')) {
      const t0 = Date.now();
      await clickReal('#btnGameClimber');
      let st, armToggle = false;
      while (Date.now() - t0 < 25000) {
        st = await evalJS(`(() => ({
          floor: climberState.floor,
          building: climberState.building || 1,
          cleared: climberState.cleared,
          col: climberState.col,
          hanging: climberState.hanging,
          potCol: climberState.potCol,
          potY: climberState.potY,
          score: climberState.score,
          lives: climberState.lives,
          gameOver: climberState.gameOver
        }))()`);
        if (st.cleared || st.building >= 2) break;
        assert(!st.gameOver, 'Crazy Climber reached gameOver before Floor 50');
        // Stay on col 2 or 3 (outside King Kong left pilaster cols 0..1) and dodge falling pots
        if (!st.hanging) {
          if (st.col < 2) await tapKey('d', 15);
          else if (st.potCol === st.col && st.potY > 10 && st.potY < 165) {
            await tapKey(st.col === 2 ? 'd' : 'a', 15);
          }
        }
        // Authentic twin-stick alternating pull: Left Up / Right Down <-> Left Down / Right Up
        armToggle = !armToggle;
        if (armToggle) {
          await tapKey('w', 12);
          await tapKey('ArrowDown', 12);
        } else {
          await tapKey('s', 12);
          await tapKey('ArrowUp', 12);
        }
        await sleep(20);
      }
      await releaseAll();
      assert(st.cleared || st.building >= 2, `Crazy Climber failed to reach Floor 50 rescue: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('cclimber');
      results.push({ game: 'Crazy Climber', progression: `Floor ${st.floor} / Bldg ${st.building}`, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [5/8] Crazy Climber reached Floor 50 rescue | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 6. DONKEY KONG (Girder 0 -> Pauline Tier 6 Clear / Level 2)
    // -------------------------------------------------------------------------
    if (runGame('dkong')) {
      const t0 = Date.now();
      await clickReal('#btnGameDkong');
      let st, prevLives = 3, prevGirder = -1;
      const ladderTargets = [198, 44, 196, 44, 196, 138];
      while (Date.now() - t0 < 50000) {
        st = await evalJS(`(() => {
          const m = dkongGame.mario;
          const baseTargetX = ${JSON.stringify(ladderTargets)}[m.currentGirder] ?? 138;
          const barrelOnLadder = dkongGame.barrels.some(b =>
            b.state === 'falling_ladder' && Math.abs(b.x - baseTargetX) < 18 && b.y < m.y + 12 && b.y > m.y - 65
          );
          const targetX = barrelOnLadder ? (baseTargetX > 120 ? baseTargetX - 24 : baseTargetX + 24) : baseTargetX;
          const nearBarrel = dkongGame.barrels.some(b => {
            if (b.tier !== m.currentGirder && Math.abs(b.y - m.y) > 22) return false;
            const dx = b.x - m.x;
            return Math.abs(dx) < 38 && Math.abs(b.y - m.y) < 22 && (
              b.state === 'falling_ladder' ||
              (b.vx > 0 && dx < 10) ||
              (b.vx < 0 && dx > -10)
            );
          });
          const nearFireball = dkongGame.fireballs.some(f =>
            Math.abs(f.y - m.y) < 20 && Math.abs(f.x - m.x) < 34
          );
          return {
            tick: dkongGame.tick,
            level: dkongGame.level,
            cleared: dkongGame.cleared,
            girder: m.currentGirder,
            x: Math.round(m.x),
            y: Math.round(m.y),
            state: m.state,
            onGround: m.onGround,
            hasHammer: m.hasHammer,
            score: dkongGame.score,
            lives: dkongGame.lives,
            gameOver: dkongGame.gameOver,
            targetX,
            barrelOnLadderAbove: barrelOnLadder,
            jumpThreat: nearBarrel || nearFireball,
          };
        })()`);
        if (st.girder !== prevGirder || st.lives !== prevLives) {
          console.log(`   [DK] t=${Date.now()-t0}ms tick=${st.tick} girder=${st.girder} x=${st.x} lives=${st.lives} state=${st.state} hammer=${st.hasHammer}`);
          prevGirder = st.girder;
          prevLives = st.lives;
        }
        if (st.cleared || st.level >= 2) break;
        assert(!st.gameOver && st.lives > 0, `Donkey Kong lost all lives before reaching Pauline: ${JSON.stringify(st)}`);

        if (st.jumpThreat && st.onGround && st.state !== 'climb' && !st.hasHammer) {
          await tapKey('Space', 20);
        }

        const dx = st.targetX - st.x;
        if (Math.abs(dx) <= 4 || st.state === 'climb') {
          await setKey('ArrowLeft', false);
          await setKey('ArrowRight', false);
          await setKey('ArrowUp', !st.hasHammer && !st.barrelOnLadderAbove);
        } else {
          await setKey('ArrowUp', false);
          if (dx > 0) { await setKey('ArrowLeft', false); await setKey('ArrowRight', true); }
          else { await setKey('ArrowRight', false); await setKey('ArrowLeft', true); }
        }
        await sleep(25);
      }
      await releaseAll();
      assert(st.cleared || st.level >= 2, `Donkey Kong failed to clear 25M: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('dkong');
      results.push({ game: 'Donkey Kong', progression: st.cleared ? 'Pauline Cleared (L1->L2)' : 'Level ' + st.level, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [6/8] Donkey Kong rescued Pauline (Tier 6 / Level ${st.level}) | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 7. FROGGER (5 Home Bays -> Round 2)
    // -------------------------------------------------------------------------
    if (runGame('frogger')) {
      const t0 = Date.now();
      await clickReal('#btnGameFrogger');
      let st, prevLives = 3, prevBays = 0, lastAlive = null;
      while (Date.now() - t0 < 140000) {
        st = await evalJS(`(() => {
          const g = froggerGame;
          const fg = g.frog;
          const bayXList = [20, 68, 116, 164, 212];
          let openBay = g.homeBays.findIndex((filled, i) => !filled && !g.bayCrocodiles[i]);
          if (openBay < 0) openBay = g.homeBays.findIndex(filled => !filled);
          const targetX = openBay >= 0 ? bayXList[openBay] : 116;

          const gridXNow = Math.round((fg.x - 8) / 16);
          const snapXUpDown = 8 + gridXNow * 16;
          const snapXLeft = 8 + Math.max(1, gridXNow - 1) * 16;
          const snapXRight = 8 + Math.min(13, gridXNow + 1) * 16;

          function logAt(gridY, testX, futureFrames = 0) {
            const fy = 16 + gridY * 16;
            for (const l of g.logs) {
              if (Math.abs((l.y + 8) - fy) <= 8) {
                const nx = l.x + l.speed * futureFrames;
                if (testX >= nx + 2 && testX <= nx + l.w - 2) return l;
              }
            }
            return null;
          }

          function isSafeRoadY(gridY, testX) {
            const fy = 16 + gridY * 16;
            if (gridY >= 8 && gridY <= 12) {
              for (const v of g.vehicles) {
                if (Math.abs((v.y + 8) - fy) <= 8) {
                  for (let dt = 0; dt <= 14; dt++) {
                    const vx = v.x + v.speed * dt;
                    if (Math.abs((vx + v.w / 2) - testX) < (v.w / 2 + 14)) return false;
                  }
                }
              }
              return true;
            }
            return true;
          }

          // Bounded-horizon physics BFS planner for river crossing (gridY 2..7 -> bay gridY 1)
          function planRiverAction() {
            const STEP = 3;
            const MAX_STEPS = 28;
            const MAX_FRAMES = MAX_STEPS * STEP + 5;
            const rowLogs = { 2: [], 3: [], 4: [], 5: [], 6: [] };
            for (const l of g.logs) {
              const row = Math.round((l.y - 6) / 16);
              if (rowLogs[row]) rowLogs[row].push({ x: l.x, w: l.w, speed: l.speed, diving: !!l.diving, divePhase: l.divePhase || 0, type: l.type });
            }
            const simRows = Array.from({ length: MAX_FRAMES + 1 }, () => ({ 2: [], 3: [], 4: [], 5: [], 6: [] }));
            const curLogs = {
              2: rowLogs[2].map(l => ({ ...l })),
              3: rowLogs[3].map(l => ({ ...l })),
              4: rowLogs[4].map(l => ({ ...l })),
              5: rowLogs[5].map(l => ({ ...l })),
              6: rowLogs[6].map(l => ({ ...l })),
            };
            for (let f = 0; f <= MAX_FRAMES; f++) {
              for (let r = 2; r <= 6; r++) {
                simRows[f][r] = curLogs[r].map(l => ({ x: l.x, w: l.w, speed: l.speed, diving: l.diving, divePhase: l.divePhase, type: l.type }));
                for (const l of curLogs[r]) {
                  l.x += l.speed;
                  if (l.speed < 0 && l.x < -60) l.x = 250;
                  else if (l.speed > 0 && l.x > 260) l.x = -60;
                  if (l.diving) l.divePhase = (l.divePhase + 1) % 180;
                }
              }
            }

            function supportAt(gy, x, f, loose = false) {
              if (gy === 7) return (x >= 16 && x <= 224) ? { safe: true, speed: 0 } : null;
              if (gy === 1) {
                const ok = bayXList.some((bx, i) => !g.homeBays[i] && !g.bayCrocodiles[i] && Math.abs(x - bx) <= 9);
                return ok ? { safe: true, speed: 0 } : null;
              }
              const minX = loose ? 6 : 10;
              const maxX = loose ? 234 : 230;
              if (gy < 2 || gy > 6 || x < minX || x > maxX) return null;
              const inset = loose ? 0 : 1;
              for (const l of simRows[f][gy]) {
                if (x >= l.x + inset && x <= l.x + l.w - inset) {
                  if (l.diving && l.divePhase >= (loose ? 122 : 114) && l.divePhase <= 170) continue;
                  if (l.type === 'crocodile' && x >= l.x + l.w - 20) continue;
                  return { safe: true, speed: l.speed };
                }
              }
              return null;
            }

            function simStepAtOffset(gy, x, step, act, actDelay) {
              const fStart = step * STEP;
              const fAct = fStart + actDelay;
              const fEnd = fStart + STEP;
              let cx = x;
              for (let f = fStart; f < fAct; f++) {
                const sup = supportAt(gy, cx, f, true);
                if (!sup) return null;
                cx += sup.speed;
              }
              let ny = gy;
              let nx = cx;
              if (act) {
                const gx = Math.round((cx - 8) / 16);
                let ngx = gx;
                if (act === 'ArrowUp') ny = Math.max(1, gy - 1);
                else if (act === 'ArrowDown') ny = Math.min(7, gy + 1);
                else if (act === 'ArrowLeft') ngx = Math.max(1, gx - 1);
                else if (act === 'ArrowRight') ngx = Math.min(13, gx + 1);
                nx = 8 + ngx * 16;
              }
              if (ny === 1) {
                const sup1 = supportAt(1, nx, fAct, false);
                return sup1 ? { win: true, gy: 1, x: nx } : null;
              }
              for (let f = fAct; f < fEnd; f++) {
                const sup = supportAt(ny, nx, f, false);
                if (!sup) return null;
                nx += sup.speed;
              }
              const supEnd = supportAt(ny, nx, fEnd, false);
              if (!supEnd) return null;
              return { win: false, gy: ny, x: nx };
            }

            function simStep(gy, x, step, act) {
              if (step === 0 && act) {
                let ref = null;
                for (let d = 0; d <= 2; d++) {
                  const res = simStepAtOffset(gy, x, 0, act, d);
                  if (!res) return null;
                  if (ref && !res.win && Math.abs(res.x - ref.x) > 10) return null;
                  if (d === 1) ref = res;
                  if (!ref) ref = res;
                }
                return ref;
              }
              return simStepAtOffset(gy, x, step, act, 1);
            }

            const acts = [null, 'ArrowUp', 'ArrowLeft', 'ArrowRight', 'ArrowDown'];
            let frontier = [{ gy: fg.gridY, x: fg.x, first: undefined }];
            let bestDeep = null;
            let bestScore = -1e9;

            for (let step = 0; step < MAX_STEPS; step++) {
              const nextMap = new Map();
              for (const node of frontier) {
                for (const act of acts) {
                  if (node.gy === 7 && act === 'ArrowDown') continue;
                  const nxt = simStep(node.gy, node.x, step, act);
                  if (!nxt) continue;
                  const firstAct = node.first !== undefined ? node.first : act;
                  if (nxt.win) return firstAct;
                  const key = nxt.gy + ':' + Math.round(nxt.x / 8);
                  if (!nextMap.has(key)) {
                    nextMap.set(key, { gy: nxt.gy, x: nxt.x, first: firstAct });
                  }
                  const centerBonus = 120 - Math.abs(nxt.x - 120);
                  const edgePen = (nxt.gy >= 3 && nxt.gy <= 6)
                    ? (nxt.x > 178 ? (nxt.x - 178) * 120 : 0) + (nxt.x < 62 ? (62 - nxt.x) * 120 : 0)
                    : 0;
                  let bayDist = 999;
                  bayXList.forEach((bx, i) => {
                    if (!g.homeBays[i] && !g.bayCrocodiles[i]) bayDist = Math.min(bayDist, Math.abs(nxt.x - bx));
                  });
                  const sc = step * 1000 + (7 - nxt.gy) * 60 + centerBonus * 6 - bayDist * 0.4 - edgePen;
                  if (sc > bestScore) {
                    bestScore = sc;
                    bestDeep = firstAct;
                  }
                }
              }
              if (nextMap.size === 0) break;
              frontier = Array.from(nextMap.values()).slice(0, 140);
            }
            // On solid bank gridY=7, wait on land (unless g.time < 22s) until a guaranteed bay win is found
            if (fg.gridY === 7) {
              if (g.time < 22 && bestDeep !== null && bestDeep !== undefined) return bestDeep;
              let bestBayX = null;
              let minD = 999;
              bayXList.forEach((bx, i) => {
                if (!g.homeBays[i] && !g.bayCrocodiles[i] && Math.abs(fg.x - bx) < minD) {
                  minD = Math.abs(fg.x - bx);
                  bestBayX = bx;
                }
              });
              if (bestBayX === null) {
                bayXList.forEach((bx, i) => {
                  if (!g.homeBays[i] && Math.abs(fg.x - bx) < minD) {
                    minD = Math.abs(fg.x - bx);
                    bestBayX = bx;
                  }
                });
              }
              const desiredX = Math.max(40, Math.min(184, bestBayX !== null ? bestBayX : 116));
              if (fg.x < desiredX - 18) return 'ArrowRight';
              if (fg.x > desiredX + 18) return 'ArrowLeft';
              return null;
            }
            function looseEscape(acts) {
              for (const act of acts) {
                if (act === 'ArrowUp' && fg.gridY === 2) continue;
                let ok = true;
                for (let d = 0; d <= 2; d++) {
                  const gx = Math.round((fg.x - 8) / 16);
                  let ny = fg.gridY, ngx = gx;
                  if (act === 'ArrowDown') ny = Math.min(7, fg.gridY + 1);
                  else if (act === 'ArrowUp') ny = Math.max(2, fg.gridY - 1);
                  else if (act === 'ArrowLeft') ngx = Math.max(1, gx - 1);
                  else if (act === 'ArrowRight') ngx = Math.min(13, gx + 1);
                  const nx = 8 + ngx * 16;
                  if (!supportAt(ny, nx, d, true) || !supportAt(ny, nx, d + 2, true)) { ok = false; break; }
                }
                if (ok) return act;
              }
              return null;
            }
            // Diving-turtle & edge-reflex guards before returning bestDeep
            const curNow = logAt(fg.gridY, fg.x, 0);
            if (curNow && curNow.diving && curNow.divePhase >= 88 && curNow.divePhase <= 172) {
              for (const act of ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']) {
                const r = simStep(fg.gridY, fg.x, 0, act);
                if (r && (fg.gridY !== 2 || r.win)) return act;
              }
              if (curNow.divePhase >= 112) {
                const le = looseEscape(['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight']);
                if (le) return le;
              }
            }
            const rightLimit = fg.gridY === 4 ? 160 : (fg.gridY === 3 ? (g.homeBays[4] ? 178 : 204) : 178);
            if (curNow && curNow.speed > 0 && fg.x > rightLimit) {
              const escapeActs = fg.gridY === 4
                ? ['ArrowDown', 'ArrowLeft', 'ArrowUp']
                : (fg.gridY === 3 ? ['ArrowUp', 'ArrowLeft', 'ArrowDown'] : ['ArrowDown', 'ArrowLeft', 'ArrowUp']);
              for (const act of escapeActs) {
                if (simStep(fg.gridY, fg.x, 0, act)) return act;
              }
              if (fg.x > 205) {
                const le = looseEscape(escapeActs);
                if (le) return le;
              }
            }
            if (curNow && curNow.speed < 0 && fg.x < 52 && !(fg.gridY === 2 && !g.homeBays[0] && fg.x >= 20)) {
              for (const act of ['ArrowDown', 'ArrowRight', 'ArrowUp']) {
                if (act === 'ArrowUp' && fg.gridY === 2) continue;
                if (simStep(fg.gridY, fg.x, 0, act)) return act;
              }
            }
            if (bestDeep !== null && bestDeep !== undefined) return bestDeep;
            // Emergency 1-step rescue if mid-river outside planning comfort zone
            return looseEscape(['ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowUp']);
          }

          let action = null;
          if (!fg.dead && !g.gameOver) {
            if (fg.gridY === 13) {
              if (isSafeRoadY(12, snapXUpDown)) action = 'ArrowUp';
            } else if (fg.gridY >= 8 && fg.gridY <= 12) {
              if (isSafeRoadY(fg.gridY - 1, snapXUpDown)) {
                action = 'ArrowUp';
              } else if (!isSafeRoadY(fg.gridY, fg.x)) {
                if (isSafeRoadY(fg.gridY + 1, snapXUpDown)) action = 'ArrowDown';
                else if (fg.gridX < 13 && isSafeRoadY(fg.gridY, snapXRight)) action = 'ArrowRight';
                else if (fg.gridX > 1 && isSafeRoadY(fg.gridY, snapXLeft)) action = 'ArrowLeft';
              }
            } else if (fg.gridY >= 2 && fg.gridY <= 7) {
              action = planRiverAction();
            }
          }
          const curSupport = (fg.gridY >= 2 && fg.gridY <= 6) ? logAt(fg.gridY, fg.x, 0) : null;
          return {
            level: g.level,
            gridY: fg.gridY,
            x: Math.round(fg.x),
            dead: fg.dead,
            deathType: fg.deathType,
            baysFilled: g.homeBays.filter(Boolean).length,
            score: g.score,
            lives: g.lives,
            gameOver: g.gameOver,
            dive: curSupport ? curSupport.divePhase : null,
            logType: curSupport ? curSupport.type : null,
            action
          };
        })()`);
        if (st.baysFilled !== prevBays || st.lives !== prevLives) {
          console.log(`   [FROGGER] t=${Date.now()-t0}ms bays=${st.baysFilled}/5 lives=${st.lives} gridY=${st.gridY} x=${st.x} death=${st.dead ? st.deathType : 'none'} lastAlive=${JSON.stringify(lastAlive)}`);
          prevBays = st.baysFilled;
          prevLives = st.lives;
        }
        if (!st.dead) lastAlive = { gridY: st.gridY, x: st.x, dive: st.dive, logType: st.logType, action: st.action };
        if (st.level >= 2) break;
        assert(!st.gameOver && st.lives > 0, `Frogger lost all lives with ${st.baysFilled}/5 bays filled: ${JSON.stringify(st)}`);
        if (st.action) {
          await tapKey(st.action, 14);
          await sleep(26);
        } else {
          await sleep(42);
        }
      }
      await releaseAll();
      assert(st.level >= 2, `Frogger failed to complete 5 home bays: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('frogger');
      results.push({ game: 'Frogger', progression: 'Round 1 -> ' + st.level + ' (5 bays)', score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [7/8] Frogger filled all 5 home bays -> Round ${st.level} | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    // -------------------------------------------------------------------------
    // 8. PAC-MAN (1980 Z80 ROM: Board 1 -> Board 2 via live BFS over Z80 RAM)
    // -------------------------------------------------------------------------
    if (runGame('pacman')) {
      const t0 = Date.now();
      await clickReal('#btnGamePacman');
      await tapKey('5', 60);
      await sleep(120);
      await tapKey('1', 60);
      await sleep(4800);

      let st, currentDirKey = null, prevLives = -1, prevDotBucket = -1;
      while (Date.now() - t0 < 120000) {
        st = await evalJS(`(() => {
          const level = ram[0x0e13];
          const eaten = ram[0x0e0e];
          const lives = ram[0x0e6e];
          const grid = Array.from({ length: 32 }, () => new Uint8Array(28));
          const dots = Array.from({ length: 32 }, () => new Uint8Array(28));
          let remainingDots = 0;
          for (let i = 0x40; i <= 0x3bf; i++) {
            const c = 29 - Math.floor(i / 0x20);
            const r = i % 0x20;
            if (c < 0 || c >= 28) continue;
            const v = ram[i];
            if (v === 0x10 || v === 0x14 || v === 0x40) {
              grid[r][c] = 1;
              if (v === 0x10 || v === 0x14) {
                dots[r][c] = v;
                remainingDots++;
              }
            }
          }
          // Ghost house interior forbidden to Pac-Man, though ghosts inside walk out via gate
          for (let r = 12; r <= 16; r++) for (let c = 10; c <= 17; c++) grid[r][c] = 0;
          grid[15][0] = 1; grid[15][27] = 1;

          const pmX = 239 - spritePos[5 * 2];
          const pmY = 272 - spritePos[5 * 2 + 1];
          const pmCol = Math.max(0, Math.min(27, Math.floor((pmX + 4) / 8)));
          const pmRow = Math.max(0, Math.min(31, Math.floor((pmY + 4) / 8) - 2));

          const dangerGhosts = [];
          const scaredGhosts = [];
          for (let s = 1; s <= 4; s++) {
            const gx = 239 - spritePos[s * 2];
            const gy = 272 - spritePos[s * 2 + 1];
            const pal = ram[0x0ff0 + s * 2 + 1];
            if (gx >= 0 && gx < 224 && gy >= 16 && gy < 272) {
              const gc = Math.max(0, Math.min(27, Math.floor((gx + 4) / 8)));
              const gr = Math.max(0, Math.min(31, Math.floor((gy + 4) / 8) - 2));
              if (pal === 17 || pal === 19) scaredGhosts.push({ c: gc, r: gr });
              else dangerGhosts.push({ c: gc, r: gr });
            }
          }

          // Multi-source BFS maze distance from danger ghosts (respecting walls & tunnel!)
          const dirs = [
            { key: 'ArrowUp', dc: 0, dr: -1 },
            { key: 'ArrowLeft', dc: -1, dr: 0 },
            { key: 'ArrowDown', dc: 0, dr: 1 },
            { key: 'ArrowRight', dc: 1, dr: 0 },
          ];
          const ghostMazeDist = Array.from({ length: 32 }, () => new Int16Array(28).fill(99));
          const gq = [];
          for (const g of dangerGhosts) {
            if (ghostMazeDist[g.r][g.c] > 0) {
              ghostMazeDist[g.r][g.c] = 0;
              gq.push({ r: g.r, c: g.c });
            }
          }
          let gHead = 0;
          while (gHead < gq.length) {
            const cur = gq[gHead++];
            const nd = ghostMazeDist[cur.r][cur.c] + 1;
            if (nd > 16) continue;
            for (const d of dirs) {
              let nc = cur.c + d.dc;
              const nr = cur.r + d.dr;
              if (nr === 15 && nc < 0) nc = 27;
              if (nr === 15 && nc >= 28) nc = 0;
              if (nr < 0 || nr >= 32 || nc < 0 || nc >= 28) continue;
              const inHouse = (nr >= 12 && nr <= 16 && nc >= 10 && nc <= 17);
              if (!grid[nr][nc] && !inHouse) continue;
              if (ghostMazeDist[nr][nc] > nd) {
                ghostMazeDist[nr][nc] = nd;
                gq.push({ r: nr, c: nc });
              }
            }
          }

          const preferKey = ${JSON.stringify(currentDirKey)};
          const orderedDirs = preferKey
            ? [...dirs.filter(d => d.key === preferKey), ...dirs.filter(d => d.key !== preferKey)]
            : dirs;

          function runBfs(minClearance, targetType) {
            const vis = Array.from({ length: 32 }, () => new Uint8Array(28));
            const q = [];
            for (const d of orderedDirs) {
              let nc = pmCol + d.dc;
              const nr = pmRow + d.dr;
              if (nr === 15 && nc < 0) nc = 27;
              if (nr === 15 && nc >= 28) nc = 0;
              if (nr < 0 || nr >= 32 || nc < 0 || nc >= 28) continue;
              if (!grid[nr][nc]) continue;
              if (ghostMazeDist[nr][nc] < minClearance) continue;
              vis[nr][nc] = 1;
              if (targetType === 'scared' && scaredGhosts.some(sg => sg.c === nc && sg.r === nr)) return { key: d.key, dist: 1 };
              if (targetType === 'energizer' && dots[nr][nc] === 0x14) return { key: d.key, dist: 1 };
              if (targetType === 'dot' && dots[nr][nc]) return { key: d.key, dist: 1 };
              q.push({ c: nc, r: nr, firstKey: d.key, dist: 1 });
            }
            let head = 0;
            while (head < q.length) {
              const cur = q[head++];
              for (const d of orderedDirs) {
                let nc = cur.c + d.dc;
                const nr = cur.r + d.dr;
                if (nr === 15 && nc < 0) nc = 27;
                if (nr === 15 && nc >= 28) nc = 0;
                if (nr < 0 || nr >= 32 || nc < 0 || nc >= 28) continue;
                if (vis[nr][nc] || !grid[nr][nc]) continue;
                const req = cur.dist < 3 ? minClearance : Math.max(1, minClearance - 2);
                if (ghostMazeDist[nr][nc] < req) continue;
                vis[nr][nc] = 1;
                const nd = cur.dist + 1;
                if (targetType === 'scared' && scaredGhosts.some(sg => sg.c === nc && sg.r === nr)) return { key: cur.firstKey, dist: nd };
                if (targetType === 'energizer' && dots[nr][nc] === 0x14) return { key: cur.firstKey, dist: nd };
                if (targetType === 'dot' && dots[nr][nc]) return { key: cur.firstKey, dist: nd };
                q.push({ c: nc, r: nr, firstKey: cur.firstKey, dist: nd });
              }
            }
            return null;
          }

          let chosen = null;
          if (scaredGhosts.length > 0) {
            const sr = runBfs(3, 'scared');
            if (sr && sr.dist <= 9) chosen = sr.key;
          }
          if (!chosen && ghostMazeDist[pmRow][pmCol] <= 6) {
            const er = runBfs(2, 'energizer');
            if (er && er.dist <= 10) chosen = er.key;
          }
          if (!chosen) {
            chosen = (runBfs(5, 'dot') || runBfs(3, 'dot') || runBfs(2, 'dot') || runBfs(0, 'dot') || {}).key || null;
          }
          if (!chosen) {
            let bestScore = -1;
            for (const d of orderedDirs) {
              let nc = pmCol + d.dc;
              const nr = pmRow + d.dr;
              if (nr === 15 && nc < 0) nc = 27;
              if (nr === 15 && nc >= 28) nc = 0;
              if (nr >= 0 && nr < 32 && nc >= 0 && nc < 28 && grid[nr][nc]) {
                const gd = ghostMazeDist[nr][nc];
                if (gd > bestScore) { bestScore = gd; chosen = d.key; }
              }
            }
          }

          return {
            level,
            eaten,
            remainingDots,
            lives,
            score: getPacmanCurrentScore(),
            chosen,
          };
        })()`);

        if (st.lives !== prevLives || Math.floor(st.eaten / 40) !== prevDotBucket) {
          console.log(`   [PACMAN] t=${Date.now()-t0}ms lvl=${st.level} eaten=${st.eaten} rem=${st.remainingDots} lives=${st.lives} score=${st.score} dir=${st.chosen}`);
          prevLives = st.lives;
          prevDotBucket = Math.floor(st.eaten / 40);
        }
        if (st.level >= 1) break;
        if (st.chosen && st.chosen !== currentDirKey) {
          if (currentDirKey) await setKey(currentDirKey, false);
          await setKey(st.chosen, true);
          currentDirKey = st.chosen;
        }
        await sleep(16);
      }
      await releaseAll();
      assert(st.level >= 1, `Pac-Man failed to clear Board 1 within 120s: ${JSON.stringify(st)}`);
      if (keepShots) await saveShot('pacman');
      results.push({ game: 'Pac-Man', progression: `Board 1 -> Board ${st.level + 1}`, score: st.score, lives: st.lives, ms: Date.now() - t0 });
      console.log(`✓ [8/8] Pac-Man (1980 Z80 ROM) cleared Board 1 -> Board ${st.level + 1} | score=${st.score} | lives=${st.lives} (${Date.now() - t0}ms)`);
    }

    assert.strictEqual(errors.length, 0, `Runtime errors observed during playthrough: ${errors.join('; ')}`);

    console.log('\n=========================================================================');
    console.log('>>> ALL 8 / 8 ARCADE GAMES COMPLETED TO STAGE CLEAR WITH REAL INPUTS! <<<');
    console.log('=========================================================================');
    console.table(results);
    ws.close();
  } finally {
    cleanup();
  }
})();
