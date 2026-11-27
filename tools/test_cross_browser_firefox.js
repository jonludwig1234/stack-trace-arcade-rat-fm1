#!/usr/bin/env node
/**
 * Cross-Browser Headless Firefox Rendering Audit
 * Stages web entry files into Firefox's snap-accessible directory when needed,
 * renders index.html, web/configurator.html, and web/fm1_pacman_preview.html
 * in Mozilla Firefox --headless --screenshot, and verifies valid non-blank PNGs.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const assert = require('assert');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');

(async () => {
  console.log('=========================================================================');
  console.log('  CROSS-BROWSER HEADLESS FIREFOX RENDERING AUDIT                         ');
  console.log('=========================================================================\n');
  const keepShots = process.argv.includes('--keep-shots');

  const snapBase = path.join(os.homedir(), 'snap', 'firefox', 'common');
  const workDir = fs.existsSync(snapBase)
    ? path.join(snapBase, `ff_qa_${Date.now()}`)
    : path.join(os.tmpdir(), `ff_qa_${Date.now()}`);
  const stageDir = path.join(workDir, 'site');
  fs.mkdirSync(path.join(stageDir, 'web', 'images'), { recursive: true });

  // Copy entry HTML + images so relative asset paths resolve cleanly under Snap confinement
  fs.copyFileSync(path.join(ROOT, 'index.html'), path.join(stageDir, 'index.html'));
  fs.copyFileSync(path.join(ROOT, 'web', 'configurator.html'), path.join(stageDir, 'web', 'configurator.html'));
  fs.copyFileSync(path.join(ROOT, 'web', 'fm1_pacman_preview.html'), path.join(stageDir, 'web', 'fm1_pacman_preview.html'));
  fs.copyFileSync(path.join(ROOT, 'web', 'catalog_data.json'), path.join(stageDir, 'web', 'catalog_data.json'));
  const imgDir = path.join(ROOT, 'web', 'images');
  if (fs.existsSync(imgDir)) {
    for (const f of fs.readdirSync(imgDir)) {
      fs.copyFileSync(path.join(imgDir, f), path.join(stageDir, 'web', 'images', f));
    }
  }

  const targets = [
    { name: 'index', url: `file://${path.join(stageDir, 'index.html')}`, out: path.join(workDir, 'ff_index.png') },
    { name: 'configurator', url: `file://${path.join(stageDir, 'web', 'configurator.html')}`, out: path.join(workDir, 'ff_configurator.png') },
    { name: 'simulator', url: `file://${path.join(stageDir, 'web', 'fm1_pacman_preview.html')}?nosplash=1`, out: path.join(workDir, 'ff_simulator.png') },
  ];

  try {
    for (const t of targets) {
      const profileDir = path.join(workDir, `prof_${t.name}`);
      fs.mkdirSync(profileDir, { recursive: true });
      execFileSync('firefox', [
        '--headless',
        '--no-remote',
        '--new-instance',
        '--profile', profileDir,
        '--window-size=1280,900',
        '--screenshot', t.out,
        t.url,
      ], { stdio: 'pipe', timeout: 30000 });
      assert(fs.existsSync(t.out), `Firefox failed to write screenshot ${t.out}`);
      const buf = fs.readFileSync(t.out);
      const isPng = buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47;
      assert(isPng, `${t.out} is not a valid PNG`);
      assert(buf.length > 20000, `${t.out} looks too small/blank: ${buf.length} bytes`);
      if (keepShots) {
        const tmpCopy = `/tmp/ff_${t.name}.png`;
        fs.copyFileSync(t.out, tmpCopy);
        console.log(`   ✓ Firefox rendered ${t.name} -> ${tmpCopy} (${buf.length} bytes)`);
      } else {
        console.log(`   ✓ Firefox rendered ${t.name} (${buf.length} bytes valid PNG)`);
      }
    }
    console.log('\n>>> HEADLESS FIREFOX CROSS-BROWSER RENDERING AUDIT PASSED 100%! <<<');
  } finally {
    fs.rmSync(workDir, { recursive: true, force: true });
  }
})();
