#!/usr/bin/env node
/**
 * Build Stem-Mixed 48 kHz / 24-bit Stereo Audio Scores for:
 *   1. YouTube Walkthrough Demo (345.00s / 5:45):
 *      Multi-engine suite anchored by 09_silicon_overture, 01_error_404, 06_arcade_rat,
 *      and 04_refactoring stems + raw 5-chip WebAudio-equivalent dry auditions,
 *      rhythmic arcade SFX, reverse tape rewind, RAM glitch, and synthetic formant vocoder.
 *   2. YouTube Short (44.00s, locked to 142 BPM):
 *      High-retention beat-locked cutdown of 09_silicon_overture with seamless loop wrap.
 *
 * Output:
 *   /tmp/fm1_yt_build/walkthrough_raw.wav
 *   /tmp/fm1_yt_build/short_raw.wav
 */
'use strict';

const fs = require('fs');
const path = require('path');
const dsp = require('./render_midi_wet_demos.cjs');

const {
  SR,
  m2f,
  clamp,
  panG,
  rand,
  parseMidi,
  addTonalVoice,
  addDrumHit,
  applyStereoChorus,
  applyPingPongDelay,
  applyFreeverb,
  writeWav24,
  classifyTrack,
} = dsp;

const ROOT = path.resolve(__dirname, '..');
const MIDI_DIR = path.join(ROOT, 'web', 'audio', 'midi');
const OUT_DIR = '/tmp/fm1_yt_build';
fs.mkdirSync(OUT_DIR, { recursive: true });

function renderMidiToStems(midPath, synthStr, minDurSec = 0) {
  const chip = /POKEY/i.test(synthStr) ? 'pokey' : /FM/i.test(synthStr) ? 'fm' : 'ay8910';
  const midi = parseMidi(midPath);
  const totalSamples = Math.ceil((Math.max(minDurSec, midi.maxEndSec) + 3.0) * SR);

  const drumL = new Float32Array(totalSamples), drumR = new Float32Array(totalSamples);
  const bassL = new Float32Array(totalSamples), bassR = new Float32Array(totalSamples);
  const melL = new Float32Array(totalSamples), melR = new Float32Array(totalSamples);
  const padL = new Float32Array(totalSamples), padR = new Float32Array(totalSamples);
  const delInL = new Float32Array(totalSamples), delInR = new Float32Array(totalSamples);
  const revInL = new Float32Array(totalSamples), revInR = new Float32Array(totalSamples);
  const kickImp = new Float32Array(totalSamples);

  for (const trk of midi.tracks) {
    const cfg = classifyTrack(trk.trackName, trk.notes);
    if (cfg.bus === 'drums') {
      for (const n of trk.notes) addDrumHit(drumL, drumR, revInL, revInR, delInL, delInR, kickImp, n);
    } else {
      const bL = cfg.bus === 'bass' ? bassL : cfg.bus === 'pads' ? padL : melL;
      const bR = cfg.bus === 'bass' ? bassR : cfg.bus === 'pads' ? padR : melR;
      for (const n of trk.notes) {
        addTonalVoice(bL, bR, delInL, delInR, revInL, revInR, n, chip, cfg.role, cfg.pan, cfg.vol, cfg.del, cfg.rev, cfg.chorus);
      }
    }
  }

  const [chPadL, chPadR] = applyStereoChorus(padL, padR, 0.44, 0.36);
  const [delOutL, delOutR] = applyPingPongDelay(delInL, delInR, midi.bpm || 132);
  const [revOutL, revOutR] = applyFreeverb(revInL, revInR, 0.79, 0.38);

  return {
    bpm: midi.bpm,
    totalSamples,
    drumL, drumR,
    bassL, bassR,
    melL, melR,
    padL, padR,
    chPadL, chPadR,
    delOutL, delOutR,
    revOutL, revOutR,
    kickImp,
  };
}

function mixStemWindow(stems, srcStartSec, dstL, dstR, dstStartSec, durSec, opts = {}) {
  const {
    drumG = 0.80,
    bassG = 1.0,
    melG = 0.74,
    padG = 1.0,
    wetG = 0.85,
    delG = 0.42,
    useChorusPad = true,
    fadeInSec = 0.04,
    fadeOutSec = 0.12,
    melGainAtRelSec = null,
    masterGain = 1.0,
  } = opts;

  const n = Math.floor(durSec * SR);
  const s0 = Math.floor(srcStartSec * SR);
  const d0 = Math.floor(dstStartSec * SR);
  const fIn = Math.max(1, Math.floor(fadeInSec * SR));
  const fOut = Math.max(1, Math.floor(fadeOutSec * SR));
  let duckEnv = 0;
  const scRel = Math.exp(-1 / (0.115 * SR));
  const pL = useChorusPad ? stems.chPadL : stems.padL;
  const pR = useChorusPad ? stems.chPadR : stems.padR;

  for (let i = 0; i < n; i++) {
    const si = s0 + i;
    const di = d0 + i;
    if (si < 0 || si >= stems.totalSamples || di < 0 || di >= dstL.length) continue;

    if (stems.kickImp[si] > duckEnv) duckEnv = stems.kickImp[si];
    else duckEnv *= scRel;
    const scBass = 1 - duckEnv * 0.28;
    const scPad = 1 - duckEnv * 0.32;

    let win = 1.0;
    if (i < fIn) win *= Math.sin((i / fIn) * (Math.PI / 2));
    if (i > n - fOut) win *= Math.sin(((n - i) / fOut) * (Math.PI / 2));

    const mMult = melGainAtRelSec ? melGainAtRelSec(i / SR, durSec) : 1.0;

    const l =
      stems.drumL[si] * drumG +
      stems.bassL[si] * bassG * scBass +
      stems.melL[si] * melG * mMult +
      pL[si] * padG * scPad +
      (stems.delOutL[si] * delG + stems.revOutL[si] * wetG);
    const r =
      stems.drumR[si] * drumG +
      stems.bassR[si] * bassG * scBass +
      stems.melR[si] * melG * mMult +
      pR[si] * padG * scPad +
      (stems.delOutR[si] * delG + stems.revOutR[si] * wetG);

    dstL[di] += Math.tanh(l * 0.72) * 0.72 * win * masterGain;
    dstR[di] += Math.tanh(r * 0.72) * 0.72 * win * masterGain;
  }
}

// ---------------- Native WebAudio-Equivalent SFX, Raw Chips & Vocoder ----------------
function addOscSweep(dstL, dstR, startSec, durSec, f0, f1, type, amp, pan = 0, attackSec = 0.005) {
  const i0 = Math.floor(startSec * SR);
  const len = Math.floor(durSec * SR);
  const atk = Math.max(1, Math.floor(attackSec * SR));
  const [pL, pR] = panG(pan);
  let ph = 0;
  for (let j = 0; j < len && i0 + j < dstL.length; j++) {
    const t = j / SR;
    const u = j / len;
    const f = f0 * Math.pow(f1 / Math.max(1, f0), u);
    ph = (ph + f / SR) % 1;
    let s = 0;
    if (type === 'sine') s = Math.sin(2 * Math.PI * ph);
    else if (type === 'triangle') s = 1 - 4 * Math.abs(Math.round(ph - 0.25) - (ph - 0.25));
    else if (type === 'saw') s = 2 * ph - 1;
    else s = ph < 0.5 ? 1 : -1;
    const env = (j < atk ? j / atk : Math.pow(1 - u, 1.35)) * amp;
    dstL[i0 + j] += s * env * pL;
    dstR[i0 + j] += s * env * pR;
  }
}

function addNoiseBurst(dstL, dstR, startSec, durSec, cutHz, mode, amp, pan = 0) {
  const i0 = Math.floor(startSec * SR);
  const len = Math.floor(durSec * SR);
  const [pL, pR] = panG(pan);
  let lp = 0, hp = 0, prev = 0;
  const alpha = clamp((2 * Math.PI * cutHz) / SR, 0.02, 0.9);
  for (let j = 0; j < len && i0 + j < dstL.length; j++) {
    const u = j / len;
    const nz = rand() * 2 - 1;
    lp += alpha * (nz - lp);
    hp = 0.88 * (hp + nz - prev);
    prev = nz;
    const s = (mode === 'hp' ? hp : lp) * (1 - u) * amp;
    dstL[i0 + j] += s * pL;
    dstR[i0 + j] += s * pR;
  }
}

function addArcadeSfx(dstL, dstR, kind, atSec, amp = 0.42, pan = 0) {
  if (kind === 'boot') {
    const notes = [523.25, 659.25, 783.99, 1046.5, 1318.5];
    notes.forEach((f, idx) => addOscSweep(dstL, dstR, atSec + idx * 0.065, 0.14, f, f * 1.005, 'triangle', amp * 0.7, 0));
  } else if (kind === 'waka') {
    for (let k = 0; k < 4; k++) {
      const t = atSec + k * 0.155;
      addOscSweep(dstL, dstR, t, 0.075, 290, 560, 'triangle', amp, pan);
      addOscSweep(dstL, dstR, t + 0.075, 0.075, 560, 260, 'triangle', amp * 0.9, pan);
    }
  } else if (kind === 'galaga') {
    addOscSweep(dstL, dstR, atSec, 0.11, 1560, 420, 'square', amp * 0.72, -0.2);
    addOscSweep(dstL, dstR, atSec + 0.055, 0.11, 1680, 440, 'square', amp * 0.65, 0.2);
  } else if (kind === 'dk_jump') {
    addOscSweep(dstL, dstR, atSec, 0.18, 220, 620, 'square', amp * 0.78, pan);
  } else if (kind === 'frogger') {
    addOscSweep(dstL, dstR, atSec, 0.09, 340, 790, 'triangle', amp * 0.85, pan);
    addOscSweep(dstL, dstR, atSec + 0.11, 0.09, 440, 880, 'triangle', amp * 0.75, -pan);
  } else if (kind === 'asteroids') {
    addOscSweep(dstL, dstR, atSec, 0.13, 1450, 180, 'saw', amp * 0.68, pan);
    addNoiseBurst(dstL, dstR, atSec + 0.06, 0.24, 340, 'lp', amp * 0.85, -pan * 0.5);
  } else if (kind === 'tempest') {
    addOscSweep(dstL, dstR, atSec, 0.22, 1800, 190, 'saw', amp * 0.75, 0.25);
  } else if (kind === 'gyruss') {
    [440, 523.25, 659.25, 880].forEach((f, idx) =>
      addOscSweep(dstL, dstR, atSec + idx * 0.05, 0.14, f, f * 1.02, 'square', amp * 0.62, (idx - 1.5) * 0.2)
    );
  } else if (kind === 'climber') {
    addOscSweep(dstL, dstR, atSec, 0.07, 480, 720, 'square', amp * 0.65, -0.25);
    addOscSweep(dstL, dstR, atSec + 0.08, 0.07, 560, 840, 'square', amp * 0.65, 0.25);
  } else if (kind === 'confirm') {
    addOscSweep(dstL, dstR, atSec, 0.09, 659.25, 659.25, 'triangle', amp * 0.65, 0);
    addOscSweep(dstL, dstR, atSec + 0.07, 0.18, 987.77, 987.77, 'triangle', amp * 0.72, 0);
  }
}

function addRewindAndGlitch(dstL, dstR, rewindStart, rewindDur, glitchStart, glitchDur) {
  // Generate genuine 48kHz arcade phrase then scrub backwards with tape slowdown
  const rawN = Math.floor(rewindDur * SR);
  const tmpL = new Float32Array(rawN);
  const tmpR = new Float32Array(rawN);
  for (let i = 0; i < 16; i++) {
    const f = m2f([62, 65, 69, 74, 72, 69, 67, 64][i % 8]);
    addOscSweep(tmpL, tmpR, i * (rewindDur / 16), 0.14, f, f * 0.98, 'triangle', 0.36, (i % 2 ? 0.25 : -0.25));
  }
  const r0 = Math.floor(rewindStart * SR);
  for (let i = 0; i < rawN && r0 + i < dstL.length; i++) {
    const srcPos = (rawN - 1) - Math.floor(i * (0.85 + 0.45 * (i / rawN))) % rawN;
    const flutter = 0.72 + 0.28 * Math.sin(2 * Math.PI * 11 * (i / SR));
    const win = Math.sin((i / rawN) * Math.PI);
    dstL[r0 + i] += tmpL[srcPos] * flutter * win * 1.15;
    dstR[r0 + i] += tmpR[srcPos] * flutter * win * 1.15;
  }

  // Z80 RAM circuit-bending stutter & register bitcrush
  const g0 = Math.floor(glitchStart * SR);
  const gN = Math.floor(glitchDur * SR);
  let holdL = 0, holdR = 0;
  let ph = 0;
  for (let i = 0; i < gN && g0 + i < dstL.length; i++) {
    const t = i / SR;
    const stepHold = 18 + Math.floor((Math.sin(t * 27) + 1) * 42);
    if (i % stepHold === 0) {
      const f = 110 + Math.floor(rand() * 14) * 95;
      ph = (ph + (f * stepHold) / SR) % 1;
      const v = (ph < 0.35 ? 1 : -1) * 0.34;
      const quant = Math.round(v * 6) / 6;
      holdL = quant * (rand() > 0.25 ? 1 : 0.4);
      holdR = quant * (rand() > 0.25 ? 1 : -0.5);
    }
    const win = Math.min(1, Math.min(i / (0.04 * SR), (gN - i) / (0.08 * SR)));
    dstL[g0 + i] += holdL * win;
    dstR[g0 + i] += holdR * win;
  }
  addArcadeSfx(dstL, dstR, 'confirm', glitchStart + glitchDur + 0.05, 0.38);
}

function addRawChipAudition(dstL, dstR, startSec) {
  // 50s total: 2:45..3:35 -> 6 slots (~8.3s each), 0% background music!
  const step = 0.115;

  // 1. Namco 3-Voice WSG (0..8.3s): 4-bit quantized triangle + walking bass + LPF sweep
  let t = startSec;
  const wsgBass = [38, 0, 38, 41, 43, 0, 45, 0, 38, 50, 48, 0, 45, 41, 43, 40];
  const wsgLead = [74, 0, 77, 81, 0, 79, 77, 76, 72, 0, 74, 0, 77, 79, 81, 84];
  for (let s = 0; s < 68; s++) {
    const nb = wsgBass[s % 16];
    const nl = wsgLead[s % 16];
    if (nb > 0) addOscSweep(dstL, dstR, t + s * step, 0.105, m2f(nb), m2f(nb), 'triangle', 0.36, -0.15);
    if (nl > 0) addOscSweep(dstL, dstR, t + s * step, 0.105, m2f(nl), m2f(nl), 'triangle', 0.34, 0.2);
  }

  // 2. AY-3-8910 x5 Baroque Arp (8.3..16.6s)
  t = startSec + 8.3;
  const ayArp = [62, 69, 74, 77, 81, 77, 74, 69, 60, 67, 72, 76, 79, 76, 72, 67];
  for (let s = 0; s < 72; s++) {
    const f = m2f(ayArp[s % 16]);
    addOscSweep(dstL, dstR, t + s * 0.105, 0.095, f, f, 'square', 0.24, (s % 2 ? 0.32 : -0.32));
    if (s % 4 === 0) addOscSweep(dstL, dstR, t + s * 0.105, 0.32, m2f(s % 32 < 16 ? 38 : 36), m2f(s % 32 < 16 ? 38 : 36), 'square', 0.28, 0);
  }

  // 3. Atari POKEY Saw + Noise Acid (16.6..24.9s)
  t = startSec + 16.6;
  const pokey = [45, 45, 57, 45, 48, 45, 55, 52, 43, 43, 55, 43, 46, 48, 50, 52];
  for (let s = 0; s < 64; s++) {
    const f = m2f(pokey[s % 16]);
    addOscSweep(dstL, dstR, t + s * 0.125, 0.11, f * 1.01, f * 0.99, 'saw', 0.28, -0.1);
    if (s % 4 === 2) addNoiseBurst(dstL, dstR, t + s * 0.125, 0.08, 3200, 'hp', 0.22, 0.3);
  }

  // 4. Nintendo 2A03 DAC Bounce (24.9..33.2s)
  t = startSec + 24.9;
  const nes = [64, 64, 0, 64, 0, 60, 64, 0, 67, 0, 0, 0, 55, 0, 0, 0];
  for (let s = 0; s < 64; s++) {
    if (nes[s % 16] > 0) addOscSweep(dstL, dstR, t + s * 0.12, 0.10, m2f(nes[s % 16]), m2f(nes[s % 16]), 'square', 0.30, 0.15);
    if (s % 4 === 0) addOscSweep(dstL, dstR, t + s * 0.12, 0.18, m2f(48 - (s % 16)), m2f(48 - (s % 16)), 'triangle', 0.32, -0.15);
    if (s % 8 === 4) addNoiseBurst(dstL, dstR, t + s * 0.12, 0.11, 2100, 'hp', 0.28, 0);
  }

  // 5. M-VAVE 6-Op FM Bell + Slap Bass (33.2..41.6s)
  t = startSec + 33.2;
  const fmNotes = [62, 69, 74, 76, 77, 81, 86, 81];
  for (let k = 0; k < 24; k++) {
    const f = m2f(fmNotes[k % fmNotes.length]);
    const st = t + k * 0.33;
    const i0 = Math.floor(st * SR);
    const len = Math.floor(0.45 * SR);
    let phC = 0, phM = 0;
    const [pL, pR] = panG((k % 3 - 1) * 0.35);
    for (let j = 0; j < len && i0 + j < dstL.length; j++) {
      const dt = j / SR;
      phC = (phC + f / SR) % 1;
      phM = (phM + (f * 2.0) / SR) % 1;
      const idx = 2.6 * Math.exp(-dt * 4.5) + 0.3;
      const sig = Math.sin(2 * Math.PI * phC + idx * Math.sin(2 * Math.PI * phM)) * Math.exp(-dt * 4.0) * 0.34;
      dstL[i0 + j] += sig * pL;
      dstR[i0 + j] += sig * pR;
    }
    if (k % 2 === 0) addOscSweep(dstL, dstR, st, 0.22, m2f(38), m2f(38), 'triangle', 0.34, 0);
  }

  // 6. 16-Step Chiptune Tracker Chase (41.6..50.0s)
  t = startSec + 41.6;
  const trkStep = 60 / 132 / 4;
  for (let s = 0; s < 72; s++) {
    const st = t + s * trkStep;
    const bassN = [38, 0, 38, 0, 41, 0, 43, 0, 45, 0, 43, 0, 41, 0, 40, 36][s % 16];
    const leadN = [62, 0, 65, 0, 67, 0, 69, 72, 74, 0, 72, 0, 69, 67, 65, 64][s % 16];
    if (bassN > 0) addOscSweep(dstL, dstR, st, trkStep * 0.9, m2f(bassN), m2f(bassN), 'triangle', 0.32, -0.15);
    if (leadN > 0) addOscSweep(dstL, dstR, st, trkStep * 0.9, m2f(leadN), m2f(leadN), 'square', 0.26, 0.18);
    if (s % 4 === 0) addOscSweep(dstL, dstR, st, 0.12, 150, 48, 'sine', 0.42, 0);
    else if (s % 4 === 2) addNoiseBurst(dstL, dstR, st, 0.08, 4800, 'hp', 0.18, 0.2);
  }
}

function addSyntheticFormantVocoder(dstL, dstR, startSec, notes, stepDur) {
  // 100% synthetic 3-formant robot chord sweeps (zero external ROM audio!)
  const formants = [
    [650, 1180, 2450],
    [480, 1750, 2600],
    [320, 920, 2250],
    [540, 1980, 2850],
  ];
  notes.forEach((m, idx) => {
    const f = m2f(m);
    const fmt = formants[idx % formants.length];
    const st = startSec + idx * stepDur;
    const i0 = Math.floor(st * SR);
    const len = Math.floor(stepDur * 0.92 * SR);
    let ph = 0;
    const [pL, pR] = panG((idx % 2 === 0 ? -0.18 : 0.18));
    for (let j = 0; j < len && i0 + j < dstL.length; j++) {
      const t = j / SR;
      const u = j / len;
      ph = (ph + f / SR) % 1;
      const saw = 2 * ph - 1;
      const formantMix =
        0.50 * Math.sin(2 * Math.PI * fmt[0] * t) +
        0.35 * Math.sin(2 * Math.PI * fmt[1] * t) +
        0.20 * Math.sin(2 * Math.PI * fmt[2] * t);
      const env = Math.sin(Math.PI * u) * 0.34;
      const s = (saw * 0.45 + saw * formantMix * 0.55) * env;
      dstL[i0 + j] += s * pL;
      dstR[i0 + j] += s * pR;
    }
  });
}

function main() {
  console.log('1/3 Rendering separated multi-bus stems from project MIDI assets...');
  const overture = renderMidiToStems(path.join(MIDI_DIR, '09_silicon_overture.mid'), 'FM-1 6-Op + Arcade', 136);
  const error404 = renderMidiToStems(path.join(MIDI_DIR, '01_error_404.mid'), 'AY-3-8910 x5', 175);
  const arcadeRat = renderMidiToStems(path.join(MIDI_DIR, '06_arcade_rat.mid'), 'AY-3-8910 x5', 353);
  const refactoring = renderMidiToStems(path.join(MIDI_DIR, '04_refactoring.mid'), '6-op FM (6 voices)', 197);

  // =========================================================================
  // A. WALKTHROUGH MASTER SCORE (345.00s / 5:45.00)
  // =========================================================================
  console.log('2/3 Composing 5:45 Walkthrough Score (stems + dry raw chips + SFX + A/B)...');
  const WT_SEC = 345.0;
  const wtL = new Float32Array(Math.ceil(WT_SEC * SR));
  const wtR = new Float32Array(Math.ceil(WT_SEC * SR));

  // 0:00..0:08 Cold Open: Silicon Overture Chorus drop + Pac-Man boot chime
  mixStemWindow(overture, 40.56, wtL, wtR, 0.0, 8.2, { fadeInSec: 0.02, fadeOutSec: 0.35, masterGain: 1.02 });
  addArcadeSfx(wtL, wtR, 'boot', 0.12, 0.44);

  // 0:08..0:32 Overview: Verse 1 groove (melody -4 dB for caption clarity)
  mixStemWindow(overture, 13.52, wtL, wtR, 8.0, 24.2, {
    melG: 0.46, padG: 0.85, fadeInSec: 0.25, fadeOutSec: 0.45,
  });

  // 0:32..1:25 Ch 2: 01_error_404 groove + Golden Age SFX pops (ducking melody briefly on SFX)
  const sfxTimesGolden = [
    { kind: 'waka', t: 36.0 },
    { kind: 'galaga', t: 48.0 },
    { kind: 'dk_jump', t: 60.0 },
    { kind: 'frogger', t: 74.0 },
  ];
  mixStemWindow(error404, 22.0, wtL, wtR, 32.0, 53.3, {
    melG: 0.62, fadeInSec: 0.35, fadeOutSec: 0.45,
    melGainAtRelSec: (rel) => {
      const absT = 32.0 + rel;
      for (const s of sfxTimesGolden) if (absT >= s.t - 0.1 && absT <= s.t + 0.8) return 0.42;
      return 1.0;
    },
  });
  sfxTimesGolden.forEach((s) => addArcadeSfx(wtL, wtR, s.kind, s.t, 0.48));

  // 1:25..2:05 Ch 3: 06_arcade_rat groove + Vector & Twin-Stick SFX
  const sfxTimesVector = [
    { kind: 'asteroids', t: 90.0 },
    { kind: 'tempest', t: 100.0 },
    { kind: 'gyruss', t: 110.0 },
    { kind: 'climber', t: 119.0 },
  ];
  mixStemWindow(arcadeRat, 44.0, wtL, wtR, 85.0, 40.3, {
    melG: 0.64, fadeInSec: 0.45, fadeOutSec: 0.45,
    melGainAtRelSec: (rel) => {
      const absT = 85.0 + rel;
      for (const s of sfxTimesVector) if (absT >= s.t - 0.1 && absT <= s.t + 0.65) return 0.42;
      return 1.0;
    },
  });
  sfxTimesVector.forEach((s) => addArcadeSfx(wtL, wtR, s.kind, s.t, 0.48));

  // 2:05..2:45 Ch 4: Intro beat (2:05..2:08) -> Rewind + Glitch (2:08..2:35) -> Slam back (2:35..2:45)
  mixStemWindow(overture, 27.04, wtL, wtR, 125.0, 3.2, { fadeInSec: 0.25, fadeOutSec: 0.25 });
  addRewindAndGlitch(wtL, wtR, 128.3, 9.5, 143.5, 9.5);
  mixStemWindow(overture, 40.56, wtL, wtR, 154.5, 10.7, { fadeInSec: 0.18, fadeOutSec: 0.35, masterGain: 1.02 });

  // 2:45..3:35 Ch 5: 0% Background music -> Raw 5-Chip Live Synth & Tracker Solo Audition!
  addRawChipAudition(wtL, wtR, 165.0);

  // 3:35..4:25 Ch 6: 14-Song Jukebox & Silicon Overture DRY (3:35..4:02) -> HARD WET SWITCH (4:02..4:25)!
  // Dry: Bridge + Chorus without wet reverb/delay/chorus
  mixStemWindow(overture, 94.65, wtL, wtR, 215.0, 27.0, {
    drumG: 0.68, bassG: 0.90, melG: 0.85, padG: 0.25, wetG: 0.0, delG: 0.0, useChorusPad: false,
    fadeInSec: 0.18, fadeOutSec: 0.03,
  });
  // Wet Switch at 242.0s (4:02) straight into Final Chorus with full studio reverb, dub delay & chorus!
  mixStemWindow(overture, 108.17, wtL, wtR, 242.0, 23.3, {
    drumG: 0.84, bassG: 1.02, melG: 0.78, padG: 1.05, wetG: 0.95, delG: 0.48, useChorusPad: true,
    fadeInSec: 0.02, fadeOutSec: 0.35, masterGain: 1.04,
  });

  // 4:25..4:50 Ch 7: Soundboard Sparse Drum Bed + SFX Pads + Synthetic Formant Vocoder
  mixStemWindow(refactoring, 36.0, wtL, wtR, 265.0, 25.3, {
    drumG: 0.78, bassG: 0.35, melG: 0.12, padG: 0.15, wetG: 0.25, delG: 0.10,
    fadeInSec: 0.25, fadeOutSec: 0.35,
  });
  ['boot', 'galaga', 'asteroids', 'tempest', 'gyruss', 'dk_jump', 'frogger', 'climber'].forEach((k, idx) =>
    addArcadeSfx(wtL, wtR, k, 267.0 + idx * 1.45, 0.50, (idx % 2 === 0 ? -0.22 : 0.22))
  );
  addSyntheticFormantVocoder(wtL, wtR, 279.2, [50, 53, 57, 62, 60, 57, 53, 50], 1.12);

  // 4:50..5:30 Ch 8: Configurator Walkthrough (04_refactoring clean FM bed)
  mixStemWindow(refactoring, 60.0, wtL, wtR, 290.0, 40.3, {
    melG: 0.56, padG: 0.85, fadeInSec: 0.30, fadeOutSec: 0.40,
  });
  addArcadeSfx(wtL, wtR, 'confirm', 302.0, 0.36);
  addArcadeSfx(wtL, wtR, 'confirm', 321.0, 0.40);

  // 5:30..5:45 Ch 9: Final Outro (09_silicon_overture ending into Dm9 resolve)
  mixStemWindow(overture, 121.69, wtL, wtR, 330.0, 15.0, {
    fadeInSec: 0.35, fadeOutSec: 1.25, masterGain: 1.0,
  });

  const wtPath = path.join(OUT_DIR, 'walkthrough_raw.wav');
  writeWav24(wtPath, wtL, wtR);
  console.log(`✓ Wrote ${wtPath} (${WT_SEC.toFixed(2)}s)`);

  // =========================================================================
  // B. YOUTUBE SHORT SCORE (44.00s, locked to 142 BPM)
  // =========================================================================
  console.log('3/3 Composing 44s Beat-Locked YouTube Short Score (09_silicon_overture)...');
  const SH_SEC = 44.0;
  const shL = new Float32Array(Math.ceil(SH_SEC * SR));
  const shR = new Float32Array(Math.ceil(SH_SEC * SR));

  // 0.00..3.38: Intro bar 7-8 snare build -> downbeat 1
  mixStemWindow(overture, 10.14, shL, shR, 0.0, 3.40, { fadeInSec: 0.08, fadeOutSec: 0.04, masterGain: 1.02 });
  addArcadeSfx(shL, shR, 'boot', 0.08, 0.36);

  // 3.38..14.00: Explosive Chorus drop + 8-game SFX pops on every 2 beats (0.845s)
  mixStemWindow(overture, 40.56, shL, shR, 3.38, 10.75, { melG: 0.72, fadeInSec: 0.02, fadeOutSec: 0.25, masterGain: 1.04 });
  ['waka', 'galaga', 'dk_jump', 'frogger', 'climber', 'asteroids', 'tempest', 'gyruss'].forEach((k, i) =>
    addArcadeSfx(shL, shR, k, 4.22 + i * 1.18, 0.44, (i % 2 ? 0.22 : -0.22))
  );

  // 14.00..21.10: Rewind + RAM Glitch twist
  addRewindAndGlitch(shL, shR, 14.1, 3.1, 17.5, 3.2);

  // 21.10..31.20: Half-time Bridge + crisp chip accent
  mixStemWindow(overture, 94.65, shL, shR, 21.10, 10.2, { fadeInSec: 0.15, fadeOutSec: 0.15, masterGain: 1.0 });

  // 31.20..39.80: Dramatic Dry -> Wet flex on beat 1 at 33.60s
  mixStemWindow(overture, 105.77, shL, shR, 31.20, 2.40, {
    drumG: 0.70, melG: 0.85, padG: 0.20, wetG: 0.0, delG: 0.0, useChorusPad: false,
    fadeInSec: 0.08, fadeOutSec: 0.02,
  });
  mixStemWindow(overture, 108.17, shL, shR, 33.60, 6.25, {
    drumG: 0.86, bassG: 1.04, melG: 0.80, padG: 1.05, wetG: 0.96, delG: 0.48,
    fadeInSec: 0.02, fadeOutSec: 0.12, masterGain: 1.05,
  });

  // 39.80..44.00: Driving Outro turnaround designed to loop back cleanly into 0.00s
  mixStemWindow(overture, 114.93, shL, shR, 39.80, 4.20, {
    fadeInSec: 0.08, fadeOutSec: 0.18, masterGain: 1.0,
  });

  const shPath = path.join(OUT_DIR, 'short_raw.wav');
  writeWav24(shPath, shL, shR);
  console.log(`✓ Wrote ${shPath} (${SH_SEC.toFixed(2)}s)`);
}

main();
