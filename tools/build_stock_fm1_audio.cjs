#!/usr/bin/env node
/**
 * Pure 6-Operator FM Synthesizer + 6-Block Stock FX DSP Generator
 * Produces 12 raw 48 kHz / 24-bit Stereo WAVs for the Stock M-VAVE FM-1
 * Tutorial Series + Paired Shorts in /tmp/fm1_stock_build/audio/:
 *   stock01_raw.wav (165.0s) / stock_short01_raw.wav (36.0s)
 *   stock02_raw.wav (205.0s) / stock_short02_raw.wav (38.0s)
 *   stock03_raw.wav (195.0s) / stock_short03_raw.wav (38.0s)
 *   stock04_raw.wav (165.0s) / stock_short04_raw.wav (36.0s)
 *   stock05_raw.wav (205.0s) / stock_short05_raw.wav (38.0s)
 *   stock06_raw.wav (180.0s) / stock_short06_raw.wav (38.0s)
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
  applyStereoChorus,
  applyPingPongDelay,
  applyFreeverb,
  writeWav24,
} = dsp;

const AUDIO_DIR = '/tmp/fm1_stock_build/audio';
fs.mkdirSync(AUDIO_DIR, { recursive: true });

function makeBufs(durSec) {
  const n = Math.round(durSec * SR);
  return { L: new Float32Array(n), R: new Float32Array(n), durSec, n };
}

function lfoVal(wave, ph) {
  const f = ph - Math.floor(ph);
  if (wave === 'tri') return 1 - 4 * Math.abs(f - 0.5);
  if (wave === 'sawdn') return 1 - 2 * f;
  if (wave === 'sawup') return 2 * f - 1;
  if (wave === 'sq') return f < 0.5 ? 1 : -1;
  if (wave === 'sh') return Math.sin(Math.floor(ph) * 12.9898) > 0 ? clamp(Math.sin(Math.floor(ph) * 78.233), -1, 1) : -0.6;
  return Math.sin(2 * Math.PI * f);
}

/**
 * Factory 6-Operator FM Patch Presets matching DX7 / M-VAVE FM-1 tones.
 * ops: [ratio, level, decSec, feedbackLevel, susFrac] for OP1..OP6
 * alg: 1 (lead stack 6->5->4->3 + 2->1), 5 (3x 2-op stacks), 16 (bass lattice), 32 (additive all-carriers)
 */
const PATCHES = {
  sine: {
    alg: 32, atk: 0.008, rel: 0.14,
    ops: [[1, 1.0, 2.5, 0, 0.9], [1, 0, 0.2, 0, 0], [1, 0, 0.2, 0, 0], [1, 0, 0.2, 0, 0], [1, 0, 0.2, 0, 0], [1, 0, 0.2, 0, 0]],
  },
  epiano: {
    alg: 5, atk: 0.003, rel: 0.35,
    ops: [
      [1.0, 0.85, 2.2, 0, 0.25], [14.0, 0.42, 0.11, 0, 0.0],
      [1.0, 0.78, 1.6, 0, 0.35], [1.0, 1.15, 0.85, 0, 0.18],
      [1.003, 0.55, 1.4, 0, 0.30], [2.0, 0.72, 0.45, 0.12, 0.10],
    ],
  },
  solid_bass: {
    alg: 16, atk: 0.002, rel: 0.08,
    ops: [
      [1.0, 0.95, 0.55, 0, 0.25], [1.0, 2.1, 0.18, 0, 0.18],
      [2.0, 0.65, 0.35, 0, 0.10], [0.5, 1.4, 0.28, 0.48, 0.20],
      [1.0, 0.45, 0.22, 0, 0.05], [3.0, 0.85, 0.12, 0.22, 0.0],
    ],
  },
  brass: {
    alg: 1, atk: 0.045, rel: 0.16,
    ops: [
      [1.0, 0.88, 1.6, 0, 0.78], [1.0, 1.55, 0.75, 0, 0.58],
      [1.002, 0.72, 1.4, 0, 0.75], [2.0, 1.05, 0.55, 0, 0.42],
      [1.0, 0.85, 0.65, 0, 0.35], [1.0, 0.65, 0.45, 0.35, 0.28],
    ],
  },
  glass_bell: {
    alg: 5, atk: 0.002, rel: 0.85,
    ops: [
      [1.0, 0.82, 1.8, 0, 0.12], [3.5, 1.45, 0.65, 0, 0.08],
      [2.0, 0.55, 1.2, 0, 0.06], [7.0, 0.75, 0.30, 0, 0.02],
      [1.001, 0.60, 2.0, 0, 0.15], [1.0, 0.80, 0.95, 0.10, 0.05],
    ],
  },
  pad_warm: {
    alg: 5, atk: 0.16, rel: 0.55,
    ops: [
      [1.0, 0.75, 3.0, 0, 0.86], [2.0, 0.72, 2.2, 0, 0.65],
      [0.997, 0.68, 3.0, 0, 0.85], [1.0, 0.88, 2.5, 0, 0.70],
      [1.004, 0.64, 3.0, 0, 0.84], [3.0, 0.45, 1.6, 0.22, 0.40],
    ],
  },
  organ: {
    alg: 32, atk: 0.004, rel: 0.07,
    ops: [
      [0.5, 0.42, 3.0, 0, 0.95], [1.0, 0.75, 3.0, 0, 0.95],
      [1.5, 0.32, 3.0, 0, 0.92], [2.0, 0.48, 3.0, 0, 0.92],
      [3.0, 0.24, 3.0, 0, 0.88], [4.0, 0.22, 0.045, 0, 0.04],
    ],
  },
  marimba: {
    alg: 5, atk: 0.001, rel: 0.22,
    ops: [
      [1.0, 0.90, 0.36, 0, 0.04], [4.0, 1.25, 0.055, 0, 0.0],
      [1.002, 0.52, 0.28, 0, 0.02], [1.0, 0.95, 0.14, 0, 0.0],
      [2.0, 0.25, 0.18, 0, 0.0], [10.0, 0.40, 0.02, 0, 0.0],
    ],
  },
  lead_sync: {
    alg: 1, atk: 0.006, rel: 0.12,
    ops: [
      [1.0, 0.82, 1.5, 0, 0.85], [2.0, 1.35, 0.90, 0, 0.72],
      [1.003, 0.70, 1.5, 0, 0.85], [1.0, 0.95, 0.80, 0, 0.65],
      [3.0, 0.52, 0.45, 0, 0.35], [1.0, 0.75, 0.55, 0.45, 0.50],
    ],
  },
};

function renderFmNote(L, R, startSec, midiNote, durSec, patchName, opts = {}) {
  const p = PATCHES[patchName] || PATCHES.epiano;
  const {
    vel = 0.85,
    pan = 0,
    vol = 0.22,
    algOverride = null,
    ratio2Override = null,
    modScaleFn = null,
    fbOverride = null,
    atkOverride = null,
    relOverride = null,
    detuneCents = 0,
    glideFromMidi = null,
    glideTimeSec = 0.08,
    lfo = null, // { wave, speedHz, pmdCents, amdDepth, delaySec }
    breathFn = null, // u => 0..1 multiplier for vol & mod depth
  } = opts;

  const alg = algOverride || p.alg;
  const atk = atkOverride != null ? atkOverride : p.atk;
  const rel = relOverride != null ? relOverride : p.rel;
  const totalSec = durSec + rel;
  const i0 = Math.max(0, Math.floor(startSec * SR));
  const i1 = Math.min(L.length, Math.ceil((startSec + totalSec) * SR));
  const [gL, gR] = panG(pan);

  const ph = new Float64Array(6);
  let last6 = 0;
  let prev6 = 0;

  for (let i = i0; i < i1; i++) {
    const t = i / SR - startSec;
    if (t < 0) continue;

    let env = 1.0;
    if (t < atk) env = t / Math.max(1e-4, atk);
    else if (t >= durSec) env = Math.max(0, 1 - (t - durSec) / Math.max(1e-4, rel));

    let curMidi = midiNote;
    if (glideFromMidi != null && t < glideTimeSec) {
      const gu = clamp(t / Math.max(1e-4, glideTimeSec), 0, 1);
      curMidi = glideFromMidi + (midiNote - glideFromMidi) * gu;
    }
    let freq = m2f(curMidi) * Math.pow(2, detuneCents / 1200);

    let lfoAmpMod = 1.0;
    if (lfo) {
      const lfoGate = lfo.delaySec ? clamp((t - lfo.delaySec) / 0.15, 0, 1) : 1.0;
      const lv = lfoVal(lfo.wave || 'sine', t * (lfo.speedHz || 5.2)) * lfoGate;
      if (lfo.pmdCents) freq *= Math.pow(2, (lv * lfo.pmdCents) / 1200);
      if (lfo.amdDepth) lfoAmpMod = 1.0 - lfo.amdDepth * 0.5 * (1 - lv);
    }

    const br = breathFn ? breathFn(clamp(t / Math.max(0.01, durSec), 0, 1)) : 1.0;
    const modMult = (modScaleFn ? modScaleFn(clamp(t / Math.max(0.01, durSec), 0, 1)) : 1.0) * (0.25 + 0.75 * br);

    // Compute per-op envelope amplitudes
    const opA = new Float64Array(6);
    const opR = new Float64Array(6);
    for (let k = 0; k < 6; k++) {
      const [r, lvl, dSec, _fb, sus] = p.ops[k];
      opR[k] = (k === 1 && ratio2Override != null) ? ratio2Override : r;
      const dec = sus + (1 - sus) * Math.exp(-t / Math.max(0.01, dSec));
      opA[k] = lvl * dec * env;
      ph[k] += (2 * Math.PI * freq * opR[k]) / SR;
    }

    const fbScale = fbOverride != null ? fbOverride : p.ops[5][3];
    const fbIn = fbScale * 0.5 * (last6 + prev6);
    const o6 = opA[5] * Math.sin(ph[5] + fbIn);
    prev6 = last6;
    last6 = o6;

    let sample = 0;
    if (alg === 32) {
      // Pure additive carriers 1..6 (for Alg 32 Organ + naked Sine demo)
      sample = (
        opA[0] * Math.sin(ph[0]) +
        opA[1] * Math.sin(ph[1]) +
        opA[2] * Math.sin(ph[2]) +
        opA[3] * Math.sin(ph[3]) +
        opA[4] * Math.sin(ph[4]) +
        o6
      ) * 0.42;
    } else if (alg === 5) {
      // Three 2-op pairs: 2->1, 4->3, 6->5
      const y1 = opA[0] * Math.sin(ph[0] + opA[1] * modMult * Math.sin(ph[1]));
      const y3 = opA[2] * Math.sin(ph[2] + opA[3] * modMult * Math.sin(ph[3]));
      const y5 = opA[4] * Math.sin(ph[4] + o6 * modMult);
      sample = (y1 + y3 + y5) * 0.52;
    } else if (alg === 16) {
      // Punchy bass lattice: 6->5->4 + 2 + 3 -> 1
      const y5 = opA[4] * Math.sin(ph[4] + o6 * modMult);
      const y4 = opA[3] * Math.sin(ph[3] + y5 * modMult);
      const y2 = opA[1] * Math.sin(ph[1]);
      const y3 = opA[2] * Math.sin(ph[2]);
      sample = opA[0] * Math.sin(ph[0] + (y2 + y3 + y4) * 0.55 * modMult) * 0.92;
    } else {
      // Alg 1: Stack 6->5->4->3 + Pair 2->1
      const y5 = opA[4] * Math.sin(ph[4] + o6 * modMult);
      const y4 = opA[3] * Math.sin(ph[3] + y5 * modMult);
      const y3 = opA[2] * Math.sin(ph[2] + y4 * modMult);
      const y1 = opA[0] * Math.sin(ph[0] + opA[1] * modMult * Math.sin(ph[1]));
      sample = (y1 + y3) * 0.58;
    }

    const out = sample * vel * vol * lfoAmpMod * br;
    L[i] += out * gL;
    R[i] += out * gR;
  }
}

function renderChord(L, R, t0, notes, dur, patchName, opts = {}) {
  for (let i = 0; i < notes.length; i++) {
    const pan = opts.spread ? ((i / Math.max(1, notes.length - 1)) * 2 - 1) * opts.spread : (opts.pan || 0);
    renderFmNote(L, R, t0 + (opts.strum || 0) * i, notes[i], dur, patchName, { ...opts, pan });
  }
}

function addFmDrum(L, R, t0, kind, vol = 0.34, pan = 0) {
  const i0 = Math.max(0, Math.floor(t0 * SR));
  const dur = kind === 'kick' ? 0.34 : kind === 'snare' ? 0.24 : kind === 'clap' ? 0.22 : 0.09;
  const i1 = Math.min(L.length, i0 + Math.floor(dur * SR));
  const [gL, gR] = panG(pan);
  let phC = 0, phM = 0;
  for (let i = i0; i < i1; i++) {
    const t = (i - i0) / SR;
    let s = 0;
    if (kind === 'kick') {
      const f = 48 + 125 * Math.exp(-t * 36);
      phC += (2 * Math.PI * f) / SR;
      phM += (2 * Math.PI * f * 1.5) / SR;
      const punch = 1.6 * Math.exp(-t * 48);
      s = Math.sin(phC + punch * Math.sin(phM)) * Math.exp(-t * 7.8);
    } else if (kind === 'snare') {
      phC += (2 * Math.PI * 185) / SR;
      phM += (2 * Math.PI * 332) / SR;
      const body = Math.sin(phC + 0.9 * Math.sin(phM)) * Math.exp(-t * 22);
      const nz = (rand() * 2 - 1) * Math.exp(-t * 15);
      s = body * 0.55 + nz * 0.62;
    } else {
      // Crisp FM metallic hat (inharmonic FM carriers + noise)
      phC += (2 * Math.PI * 5240) / SR;
      phM += (2 * Math.PI * 7411) / SR;
      const fm = Math.sin(phC + 2.4 * Math.sin(phM));
      s = (fm * 0.55 + (rand() * 2 - 1) * 0.45) * Math.exp(-t * 58);
    }
    L[i] += s * vol * gL;
    R[i] += s * vol * gR;
  }
}

/**
 * Stock M-VAVE FM-1 6-Block Effect Processors over a buffer window [t0, t1]
 */
function applyWindowFilter(L, R, t0, t1, cutoffFn, mode = 'lpf', res = 0.45) {
  const s0 = Math.max(0, Math.floor(t0 * SR));
  const s1 = Math.min(L.length, Math.floor(t1 * SR));
  let lpL = 0, bpL = 0, lpR = 0, bpR = 0;
  const damp = 1.65 - res * 1.15;
  for (let i = s0; i < s1; i++) {
    const u = (i - s0) / Math.max(1, s1 - s0);
    const fc = clamp(cutoffFn(u), 120, 15000);
    const f = Math.min(0.88, 2 * Math.sin((Math.PI * fc) / SR));
    const hpL = L[i] - lpL - damp * bpL;
    bpL += f * hpL;
    lpL += f * bpL;
    const hpR = R[i] - lpR - damp * bpR;
    bpR += f * hpR;
    lpR += f * bpR;
    L[i] = mode === 'hpf' ? hpL : mode === 'bpf' ? bpL * 1.6 : lpL;
    R[i] = mode === 'hpf' ? hpR : mode === 'bpf' ? bpR * 1.6 : lpR;
  }
}

function applyWindowDistortion(L, R, t0, t1, drive = 4.2, mix = 0.72) {
  const s0 = Math.max(0, Math.floor(t0 * SR));
  const s1 = Math.min(L.length, Math.floor(t1 * SR));
  for (let i = s0; i < s1; i++) {
    const xL = L[i], xR = R[i];
    const wL = Math.tanh(xL * drive) * 0.62;
    const wR = Math.tanh(xR * drive) * 0.62;
    L[i] = xL * (1 - mix) + wL * mix;
    R[i] = xR * (1 - mix) + wR * mix;
  }
}

function applyWindowPhaser(L, R, t0, t1, rateHz = 0.95, mix = 0.68) {
  const s0 = Math.max(0, Math.floor(t0 * SR));
  const s1 = Math.min(L.length, Math.floor(t1 * SR));
  const stL = [0, 0, 0, 0], stR = [0, 0, 0, 0];
  let fbL = 0, fbR = 0;
  for (let i = s0; i < s1; i++) {
    const t = (i - s0) / SR;
    const mod = 0.5 + 0.5 * Math.sin(2 * Math.PI * rateHz * t);
    const freq = 350 + mod * 2400;
    const wc = (Math.PI * freq) / SR;
    const a = (1 - wc) / (1 + wc);
    let yL = L[i] + fbL * 0.38;
    let yR = R[i] + fbR * 0.38;
    for (let s = 0; s < 4; s++) {
      const nL = -a * yL + stL[s];
      stL[s] = yL + a * nL;
      yL = nL;
      const nR = -a * yR + stR[s];
      stR[s] = yR + a * nR;
      yR = nR;
    }
    fbL = yL;
    fbR = yR;
    L[i] = L[i] * (1 - mix * 0.5) + yL * mix * 0.5;
    R[i] = R[i] * (1 - mix * 0.5) + yR * mix * 0.5;
  }
}

function applyStereoWetWindow(L, R, t0, t1, { chorus = 0, delayBpm = 0, delayMix = 0, reverbMix = 0 }) {
  const s0 = Math.max(0, Math.floor(t0 * SR));
  const padTail = Math.min(L.length, Math.floor((t1 + 2.2) * SR));
  const subL = L.slice(s0, padTail);
  const subR = R.slice(s0, padTail);
  let wL = subL.slice(), wR = subR.slice();
  if (chorus > 0) {
    const [cL, cR] = applyStereoChorus(wL, wR, 0.52, 0.42);
    for (let i = 0; i < wL.length; i++) {
      wL[i] = wL[i] * (1 - chorus * 0.45) + cL[i] * chorus;
      wR[i] = wR[i] * (1 - chorus * 0.45) + cR[i] * chorus;
    }
  }
  if (delayMix > 0) {
    const [dL, dR] = applyPingPongDelay(wL, wR, delayBpm || 120);
    for (let i = 0; i < wL.length; i++) {
      wL[i] += dL[i] * delayMix;
      wR[i] += dR[i] * delayMix;
    }
  }
  if (reverbMix > 0) {
    const [rL, rR] = applyFreeverb(wL, wR, 0.80, 0.38);
    for (let i = 0; i < wL.length; i++) {
      wL[i] += rL[i] * reverbMix;
      wR[i] += rR[i] * reverbMix;
    }
  }
  const activeEnd = Math.min(padTail - s0, Math.floor((t1 - t0 + 1.5) * SR));
  for (let i = 0; i < activeEnd; i++) {
    const fade = i > activeEnd - 4800 ? (activeEnd - i) / 4800 : 1.0;
    L[s0 + i] = L[s0 + i] * (1 - fade) + wL[i] * fade;
    R[s0 + i] = R[s0 + i] * (1 - fade) + wR[i] * fade;
  }
}

/* ========================= 1. STOCK EP 1 + SHORT 1 ========================= */
function buildStockEp01() {
  const b = makeBufs(165.0);
  // Ch1 (0-32): Front-panel overview warm E.Piano progression
  const chords = [[60, 64, 67, 71], [57, 60, 64, 69], [53, 57, 60, 64], [55, 59, 62, 67]];
  for (let i = 0; i < 8; i++) {
    renderChord(b.L, b.R, i * 4.0 + 0.4, chords[i % 4], 3.3, 'epiano', { vol: 0.22, spread: 0.35, strum: 0.03 });
    renderFmNote(b.L, b.R, i * 4.0 + 0.4, chords[i % 4][0] - 24, 3.2, 'solid_bass', { vol: 0.20 });
  }
  applyStereoWetWindow(b.L, b.R, 0, 32, { chorus: 0.55, reverbMix: 0.48 });

  // Ch2 (32-75): Audible Preset Bank A-D jumps (E.Piano -> Brass -> Solid Bass -> Glass Bell)
  renderChord(b.L, b.R, 33.0, [62, 65, 69, 72], 4.2, 'epiano', { vol: 0.24, spread: 0.4 });
  renderChord(b.L, b.R, 38.0, [62, 65, 69, 72], 4.2, 'brass', { vol: 0.24, spread: 0.35 });
  for (let k = 0; k < 8; k++) renderFmNote(b.L, b.R, 43.2 + k * 0.5, [38, 38, 41, 45, 38, 38, 43, 41][k], 0.38, 'solid_bass', { vol: 0.28 });
  [74, 77, 81, 84, 86].forEach((n, idx) => renderFmNote(b.L, b.R, 48.0 + idx * 0.55, n, 2.2, 'glass_bell', { vol: 0.22, pan: (idx - 2) * 0.25 }));
  renderChord(b.L, b.R, 54.0, [60, 64, 67, 71], 3.8, 'organ', { vol: 0.22, spread: 0.3 });
  // Audible OCT-/OCT+ & Global Transpose steps (59-74s)
  [-12, 0, 12, 24, 2, 5, 0].forEach((shift, idx) => {
    renderChord(b.L, b.R, 59.0 + idx * 2.0, [60 + shift, 64 + shift, 67 + shift], 1.7, 'epiano', { vol: 0.22, spread: 0.3 });
  });
  applyStereoWetWindow(b.L, b.R, 32, 75, { chorus: 0.42, reverbMix: 0.50 });

  // Ch3 (75-120): V15 vs V16 Firmware Update Spotlight (1-part -> 8-part 20-voice explosion!)
  // 75-92: Single part V15 baseline melody
  [60, 64, 67, 71, 69, 67, 64, 62, 60, 64, 67, 72, 71, 67, 64, 60].forEach((n, idx) => {
    renderFmNote(b.L, b.R, 76.0 + idx * 0.95, n, 0.80, 'epiano', { vol: 0.24 });
  });
  // 93-120: V16 20-Voice 8-Part arrangement launch
  const bpm = 116, step = 60 / bpm / 4;
  for (let st = 0; st < 112; st++) {
    const t = 93.0 + st * step;
    if (st % 4 === 0) addFmDrum(b.L, b.R, t, 'kick', 0.36);
    if (st % 8 === 4) addFmDrum(b.L, b.R, t, 'snare', 0.28);
    if (st % 2 === 1) addFmDrum(b.L, b.R, t, 'hat', 0.16, 0.22);
    if (st % 4 === 0) renderFmNote(b.L, b.R, t, [36, 36, 43, 41][(st >> 4) % 4], step * 3.0, 'solid_bass', { vol: 0.25 });
    if (st % 16 === 0) {
      const c = [[60, 64, 67, 71], [67, 71, 74, 78], [65, 69, 72, 76], [62, 65, 69, 72]][(st >> 4) % 4];
      renderChord(b.L, b.R, t, c, step * 14, 'pad_warm', { vol: 0.14, spread: 0.65 });
      renderChord(b.L, b.R, t, c, step * 8, 'epiano', { vol: 0.18, spread: 0.40 });
    }
    const arpN = [72, 76, 79, 83, 79, 76, 72, 84][st % 8];
    if (st % 2 === 0) renderFmNote(b.L, b.R, t, arpN, step * 1.5, 'glass_bell', { vol: 0.14, pan: Math.sin(st * 0.7) * 0.5 });
  }
  applyStereoWetWindow(b.L, b.R, 92.8, 120.5, { chorus: 0.55, delayBpm: 116, delayMix: 0.32, reverbMix: 0.52 });

  // Ch4 (120-165): Closing hardware soundcheck & community outro
  for (let bIdx = 0; bIdx < 10; bIdx++) {
    const t = 121.0 + bIdx * 4.2;
    renderChord(b.L, b.R, t, chords[bIdx % 4], 3.6, 'epiano', { vol: 0.21, spread: 0.45, strum: 0.04 });
    renderChord(b.L, b.R, t, chords[bIdx % 4].map((x) => x - 12), 3.6, 'brass', { vol: 0.14, spread: 0.3 });
    renderFmNote(b.L, b.R, t, chords[bIdx % 4][0] - 24, 3.4, 'solid_bass', { vol: 0.20 });
    renderFmNote(b.L, b.R, t + 1.0, chords[bIdx % 4][2] + 12, 1.8, 'glass_bell', { vol: 0.16, pan: 0.3 });
  }
  applyStereoWetWindow(b.L, b.R, 120.8, 164.5, { chorus: 0.60, reverbMix: 0.55 });
  writeWav24(path.join(AUDIO_DIR, 'stock01_raw.wav'), b.L, b.R);
  console.log('✓ stock01_raw.wav');

  // Short 01 (36s): Setup + V16 Upgrade Hook
  const s = makeBufs(36.0);
  renderChord(s.L, s.R, 0.3, [60, 64, 67, 71], 3.2, 'epiano', { vol: 0.24, spread: 0.4 });
  renderChord(s.L, s.R, 4.2, [60, 64, 67, 71], 3.2, 'brass', { vol: 0.24, spread: 0.4 });
  [-12, 0, 12].forEach((sh, i) => renderChord(s.L, s.R, 8.5 + i * 2.1, [60 + sh, 64 + sh, 67 + sh], 1.8, 'epiano', { vol: 0.22 }));
  // 16s drop into V16 20-voice groovebox
  for (let st = 0; st < 96; st++) {
    const t = 16.0 + st * 0.195;
    if (st % 4 === 0) addFmDrum(s.L, s.R, t, 'kick', 0.36);
    if (st % 8 === 4) addFmDrum(s.L, s.R, t, 'snare', 0.28);
    if (st % 2 === 1) addFmDrum(s.L, s.R, t, 'hat', 0.15, 0.25);
    if (st % 4 === 0) renderFmNote(s.L, s.R, t, [36, 43, 41, 43][(st >> 4) % 4], 0.55, 'solid_bass', { vol: 0.25 });
    if (st % 16 === 0) renderChord(s.L, s.R, t, [[60, 64, 67, 71], [67, 71, 74, 78]][(st >> 4) % 2], 2.8, 'pad_warm', { vol: 0.17, spread: 0.6 });
    if (st % 2 === 0) renderFmNote(s.L, s.R, t, [72, 76, 79, 83][st % 4], 0.30, 'glass_bell', { vol: 0.15, pan: (st % 4 - 1.5) * 0.25 });
  }
  applyStereoWetWindow(s.L, s.R, 0, 35.5, { chorus: 0.55, delayBpm: 120, delayMix: 0.28, reverbMix: 0.50 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short01_raw.wav'), s.L, s.R);
  console.log('✓ stock_short01_raw.wav');
}

/* ========================= 2. STOCK EP 2 + SHORT 2 ========================= */
function buildStockEp02() {
  const b = makeBufs(205.0);
  // Ch1 (0-38): Algorithms 01, 05, 16, 32 overview
  renderChord(b.L, b.R, 0.5, [62, 66, 69, 74], 7.0, 'epiano', { vol: 0.23, spread: 0.45 });
  renderFmNote(b.L, b.R, 9.0, 62, 7.0, 'brass', { vol: 0.25 });
  renderFmNote(b.L, b.R, 17.5, 38, 4.0, 'solid_bass', { vol: 0.27 });
  renderChord(b.L, b.R, 23.5, [62, 65, 69, 72], 6.5, 'organ', { vol: 0.23, spread: 0.35 });
  renderChord(b.L, b.R, 31.0, [62, 66, 69, 73], 6.0, 'epiano', { vol: 0.22, spread: 0.40 });

  // Ch2 (38-92): Naked Sine -> Live Modulator Index Sweep 0->99 -> Ratios
  renderFmNote(b.L, b.R, 39.0, 60, 7.5, 'sine', { vol: 0.24 });
  renderFmNote(b.L, b.R, 48.0, 60, 12.0, 'brass', { vol: 0.24, atkOverride: 0.02, modScaleFn: (u) => u * 1.4 });
  // Harmonic ratio ladder: 1:1 -> 2:1 -> 3:1 -> 7:1 -> 14:1
  [1.0, 2.0, 3.0, 7.0, 14.0].forEach((rat, idx) => {
    renderFmNote(b.L, b.R, 61.5 + idx * 5.8, 60, 4.8, 'epiano', {
      vol: 0.24,
      ratio2Override: rat,
      modScaleFn: () => 0.9,
    });
  });

  // Ch3 (92-145): Feedback 0 -> 7 Sweep + 3 Live Patch Recipes (Dry & Raw)
  renderFmNote(b.L, b.R, 93.0, 57, 13.0, 'lead_sync', { vol: 0.24, fbOverride: 0.08, modScaleFn: (u) => 0.4 + 0.8 * u });
  renderFmNote(b.L, b.R, 107.0, 57, 13.0, 'lead_sync', { vol: 0.24, fbOverride: 0.92, modScaleFn: (u) => 0.5 + 0.9 * u });
  // E.Piano Recipe (Alg 5)
  renderChord(b.L, b.R, 121.0, [60, 64, 67, 71], 6.5, 'epiano', { vol: 0.24, spread: 0.35, strum: 0.04 });
  // Slap Bass Recipe (Alg 16)
  [36, 36, 48, 36, 43, 46, 36, 39].forEach((n, i) => renderFmNote(b.L, b.R, 129.0 + i * 0.42, n, 0.35, 'solid_bass', { vol: 0.28 }));
  // Glass Bell Recipe (Alg 5 ratio 3.5 / 7.0)
  [72, 79, 83, 86, 84, 79].forEach((n, i) => renderFmNote(b.L, b.R, 134.0 + i * 1.4, n, 2.2, 'glass_bell', { vol: 0.22, pan: (i - 2.5) * 0.25 }));

  // Ch4 (145-205): SAVE & Full 6-Op Musical Showcase (Stereo Chorus + Hall Reverb)
  const prog = [[60, 64, 67, 71], [62, 65, 69, 72], [65, 69, 72, 76], [67, 71, 74, 79]];
  for (let pIdx = 0; pIdx < 14; pIdx++) {
    const t = 146.0 + pIdx * 4.0;
    const c = prog[pIdx % 4];
    renderChord(b.L, b.R, t, c, 3.6, 'epiano', { vol: 0.20, spread: 0.45, strum: 0.03 });
    renderChord(b.L, b.R, t, c, 3.8, 'pad_warm', { vol: 0.14, spread: 0.65 });
    renderFmNote(b.L, b.R, t, c[0] - 24, 3.2, 'solid_bass', { vol: 0.22 });
    renderFmNote(b.L, b.R, t + 1.2, c[3] + 12, 1.8, 'glass_bell', { vol: 0.16, pan: (pIdx % 2 ? 0.35 : -0.35) });
  }
  applyStereoWetWindow(b.L, b.R, 145.5, 204.5, { chorus: 0.62, delayBpm: 112, delayMix: 0.30, reverbMix: 0.56 });
  writeWav24(path.join(AUDIO_DIR, 'stock02_raw.wav'), b.L, b.R);
  console.log('✓ stock02_raw.wav');

  // Short 02 (38s): Sine -> Modulator -> Ratio -> Full DX E.Piano
  const s = makeBufs(38.0);
  renderFmNote(s.L, s.R, 0.3, 60, 5.2, 'sine', { vol: 0.25 });
  renderFmNote(s.L, s.R, 6.2, 60, 7.5, 'brass', { vol: 0.25, modScaleFn: (u) => u * 1.35 });
  [1.0, 3.0, 14.0].forEach((rat, i) => renderFmNote(s.L, s.R, 14.5 + i * 2.5, 60, 2.2, 'epiano', { vol: 0.25, ratio2Override: rat }));
  for (let k = 0; k < 4; k++) {
    renderChord(s.L, s.R, 23.0 + k * 3.5, [60, 64, 67, 71], 3.2, 'epiano', { vol: 0.22, spread: 0.45, strum: 0.03 });
    renderChord(s.L, s.R, 23.0 + k * 3.5, [48, 55, 60], 3.3, 'pad_warm', { vol: 0.16, spread: 0.6 });
  }
  applyStereoWetWindow(s.L, s.R, 22.8, 37.6, { chorus: 0.65, reverbMix: 0.55 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short02_raw.wav'), s.L, s.R);
  console.log('✓ stock_short02_raw.wav');
}

/* ========================= 3. STOCK EP 3 + SHORT 3 ========================= */
function buildStockEp03() {
  const b = makeBufs(195.0);
  // Ch1 (0-42): ENV Mode (Pluck -> Organ -> Slow Pad ADSR morph)
  [
    { atk: 0.002, dur: 0.22, rel: 0.15, n: 60 },
    { atk: 0.002, dur: 0.22, rel: 0.15, n: 64 },
    { atk: 0.002, dur: 0.22, rel: 0.15, n: 67 },
    { atk: 0.002, dur: 0.22, rel: 0.15, n: 72 },
  ].forEach((k, i) => renderFmNote(b.L, b.R, 1.0 + i * 1.1, k.n, k.dur, 'marimba', { vol: 0.26, atkOverride: k.atk, relOverride: k.rel }));
  renderChord(b.L, b.R, 7.0, [60, 64, 67, 71], 5.5, 'organ', { vol: 0.22, atkOverride: 0.01, relOverride: 0.45 });
  renderChord(b.L, b.R, 14.5, [57, 64, 69, 72], 9.0, 'pad_warm', { vol: 0.22, atkOverride: 1.4, relOverride: 2.2, spread: 0.5 });
  renderChord(b.L, b.R, 27.0, [62, 65, 69, 72], 12.0, 'epiano', { vol: 0.22, atkOverride: 0.45, relOverride: 1.8, spread: 0.45 });

  // Ch2 (42-88): LFO Wave shapes (PMD vibrato -> AMD tremolo -> Square trill -> S&H wobble)
  renderFmNote(b.L, b.R, 43.0, 64, 9.5, 'lead_sync', { vol: 0.23, lfo: { wave: 'sine', speedHz: 5.5, pmdCents: 45, amdDepth: 0, delaySec: 0.8 } });
  renderChord(b.L, b.R, 54.0, [60, 64, 67, 71], 9.5, 'epiano', { vol: 0.23, spread: 0.4, lfo: { wave: 'tri', speedHz: 6.2, pmdCents: 0, amdDepth: 0.72, delaySec: 0.2 } });
  renderFmNote(b.L, b.R, 65.0, 69, 9.5, 'brass', { vol: 0.22, lfo: { wave: 'sq', speedHz: 7.5, pmdCents: 200, amdDepth: 0.2, delaySec: 0.3 } });
  renderFmNote(b.L, b.R, 76.0, 67, 10.5, 'glass_bell', { vol: 0.24, lfo: { wave: 'sh', speedHz: 9.0, pmdCents: 350, amdDepth: 0.4, delaySec: 0.1 } });

  // Ch3 (88-135): SCL Scale Lock + 7-Mode ARP showcase (C Minor Pentatonic across octaves)
  const scale = [60, 63, 65, 67, 70, 72, 75, 79];
  const up = [...scale, ...scale];
  const dn = [...scale.slice().reverse(), ...scale.slice().reverse()];
  const incl = [...scale, ...scale.slice().reverse()];
  [up, dn, incl, up].forEach((seq, modeIdx) => {
    const tBase = 89.0 + modeIdx * 11.0;
    const patch = ['epiano', 'glass_bell', 'marimba', 'lead_sync'][modeIdx];
    seq.forEach((n, idx) => {
      renderFmNote(b.L, b.R, tBase + idx * 0.32, n, 0.26, patch, { vol: 0.22, pan: Math.sin(idx * 0.6) * 0.45 });
    });
  });

  // Ch4 (135-195): 6-Block FX Chain (Filter -> Distortion -> Chorus -> Phaser -> Delay -> Reverb)
  // Block 1: LPF Filter Sweep (136-148s)
  for (let i = 0; i < 6; i++) renderChord(b.L, b.R, 136.0 + i * 2.0, [58, 62, 65, 70], 1.85, 'brass', { vol: 0.25, spread: 0.35 });
  applyWindowFilter(b.L, b.R, 136.0, 148.0, (u) => 280 + Math.pow(u, 1.8) * 9500, 'lpf', 0.68);
  // Block 2: Distortion Overdrive (148-159s)
  for (let k = 0; k < 20; k++) renderFmNote(b.L, b.R, 148.2 + k * 0.5, [36, 48, 39, 43][k % 4], 0.42, 'solid_bass', { vol: 0.26 });
  applyWindowDistortion(b.L, b.R, 148.0, 159.0, 5.2, 0.78);
  // Block 3: Phaser (159-170s)
  renderChord(b.L, b.R, 159.5, [60, 64, 67, 71], 4.8, 'pad_warm', { vol: 0.24, spread: 0.5 });
  renderChord(b.L, b.R, 164.5, [58, 62, 65, 70], 4.8, 'pad_warm', { vol: 0.24, spread: 0.5 });
  applyWindowPhaser(b.L, b.R, 159.2, 170.0, 0.85, 0.82);
  // Block 4-6: Chorus + Ping-Pong Delay + Hall Reverb Finale (170-195s)
  for (let bIdx = 0; bIdx < 6; bIdx++) {
    const t = 170.5 + bIdx * 4.0;
    renderChord(b.L, b.R, t, [[60, 64, 67, 71], [62, 65, 69, 72]][bIdx % 2], 3.4, 'epiano', { vol: 0.20, spread: 0.45 });
    renderFmNote(b.L, b.R, t + 0.5, 72 + (bIdx % 3) * 4, 0.45, 'glass_bell', { vol: 0.20, pan: -0.3 });
    renderFmNote(b.L, b.R, t + 2.0, 79 - (bIdx % 3) * 2, 0.45, 'glass_bell', { vol: 0.20, pan: 0.35 });
  }
  applyStereoWetWindow(b.L, b.R, 170.0, 194.5, { chorus: 0.72, delayBpm: 120, delayMix: 0.48, reverbMix: 0.62 });
  writeWav24(path.join(AUDIO_DIR, 'stock03_raw.wav'), b.L, b.R);
  console.log('✓ stock03_raw.wav');

  // Short 03 (38s): Pluck->Pad ENV, LFO PMD, 6-Block FX Drop
  const s = makeBufs(38.0);
  renderChord(s.L, s.R, 0.3, [58, 62, 65, 70], 8.5, 'brass', { vol: 0.25, spread: 0.4 });
  applyWindowFilter(s.L, s.R, 0.0, 9.0, (u) => 300 + u * 8500, 'lpf', 0.65);
  renderChord(s.L, s.R, 9.5, [60, 64, 67, 71], 8.0, 'epiano', { vol: 0.24, spread: 0.4, lfo: { wave: 'tri', speedHz: 6.0, pmdCents: 35, amdDepth: 0.68 } });
  const arp = [60, 63, 67, 70, 72, 75, 79, 75, 72, 70, 67, 63];
  for (let i = 0; i < 48; i++) renderFmNote(s.L, s.R, 18.0 + i * 0.28, arp[i % arp.length], 0.24, 'glass_bell', { vol: 0.21, pan: Math.sin(i * 0.5) * 0.5 });
  applyStereoWetWindow(s.L, s.R, 17.8, 37.5, { chorus: 0.68, delayBpm: 128, delayMix: 0.45, reverbMix: 0.58 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short03_raw.wav'), s.L, s.R);
  console.log('✓ stock_short03_raw.wav');
}

/* ========================= 4. STOCK EP 4 + SHORT 4 ========================= */
function buildStockEp04() {
  const b = makeBufs(165.0);
  // Ch1-2 (0-62): USB-C + Dexed Librarian overview -> receiving 32-voice .syx cartridge
  for (let i = 0; i < 6; i++) {
    renderChord(b.L, b.R, 1.0 + i * 4.5, [[60, 64, 67, 71], [65, 69, 72, 76], [62, 65, 69, 72]][i % 3], 3.8, 'epiano', { vol: 0.21, spread: 0.4 });
  }
  applyStereoWetWindow(b.L, b.R, 0, 28, { chorus: 0.5, reverbMix: 0.48 });

  // Bank A/B/C/D loading chimes + classic DX7 patch showcase (28-120s)
  // Bank A: DX7 E.Piano 1
  for (let i = 0; i < 6; i++) renderChord(b.L, b.R, 30.0 + i * 3.5, [60, 64, 67, 71], 3.0, 'epiano', { vol: 0.23, spread: 0.45, strum: 0.03 });
  // Bank B: Classic 80s Solid Bass + Synth Brass
  for (let k = 0; k < 24; k++) {
    const n = [33, 33, 45, 33, 36, 38, 40, 38][k % 8];
    renderFmNote(b.L, b.R, 52.0 + k * 0.36, n, 0.28, 'solid_bass', { vol: 0.26 });
    if (k % 8 === 0) renderChord(b.L, b.R, 52.0 + k * 0.36, [57, 60, 64, 69], 2.4, 'brass', { vol: 0.19, spread: 0.35 });
  }
  // Bank C: Tubular Bells & Warm Pad Strings
  [72, 79, 83, 86, 84, 79, 76, 72].forEach((n, i) => renderFmNote(b.L, b.R, 64.0 + i * 2.2, n, 2.8, 'glass_bell', { vol: 0.20, pan: (i % 2 ? 0.35 : -0.35) }));
  renderChord(b.L, b.R, 64.0, [57, 60, 64, 69], 16.0, 'pad_warm', { vol: 0.16, spread: 0.6 });
  // Bank D: Wooden FM Marimba + Jazz Organ
  for (let i = 0; i < 32; i++) {
    const m = [60, 64, 67, 72, 76, 72, 67, 64][i % 8];
    renderFmNote(b.L, b.R, 84.0 + i * 0.48, m, 0.35, 'marimba', { vol: 0.24, pan: (i % 4 - 1.5) * 0.25 });
  }
  renderChord(b.L, b.R, 102.0, [60, 64, 67, 70], 12.0, 'organ', { vol: 0.20, spread: 0.35 });
  applyStereoWetWindow(b.L, b.R, 29.0, 120.0, { chorus: 0.52, delayBpm: 118, delayMix: 0.26, reverbMix: 0.54 });

  // Ch4 (120-165): Full 1980s DX7 Anthology Progression across Banks A-D
  const seq = [[57, 60, 64, 69], [53, 57, 60, 64], [55, 59, 62, 67], [60, 64, 67, 71]];
  for (let st = 0; st < 160; st++) {
    const t = 121.0 + st * 0.265;
    if (st % 4 === 0) addFmDrum(b.L, b.R, t, 'kick', 0.34);
    if (st % 8 === 4) addFmDrum(b.L, b.R, t, 'snare', 0.26);
    if (st % 2 === 1) addFmDrum(b.L, b.R, t, 'hat', 0.14, 0.20);
    if (st % 4 === 0) renderFmNote(b.L, b.R, t, seq[(st >> 4) % 4][0] - 24, 0.55, 'solid_bass', { vol: 0.24 });
    if (st % 16 === 0) {
      const c = seq[(st >> 4) % 4];
      renderChord(b.L, b.R, t, c, 3.8, 'epiano', { vol: 0.18, spread: 0.45 });
      renderChord(b.L, b.R, t, c, 3.8, 'brass', { vol: 0.15, spread: 0.40 });
    }
    if (st % 4 === 2) renderFmNote(b.L, b.R, t, seq[(st >> 4) % 4][2] + 12, 0.45, 'glass_bell', { vol: 0.15, pan: (st % 8 === 2 ? -0.35 : 0.35) });
  }
  applyStereoWetWindow(b.L, b.R, 120.8, 164.5, { chorus: 0.62, delayBpm: 113, delayMix: 0.32, reverbMix: 0.56 });
  writeWav24(path.join(AUDIO_DIR, 'stock04_raw.wav'), b.L, b.R);
  console.log('✓ stock04_raw.wav');

  const s = makeBufs(36.0);
  renderChord(s.L, s.R, 0.3, [60, 64, 67, 71], 3.5, 'epiano', { vol: 0.24, spread: 0.45, strum: 0.03 });
  for (let k = 0; k < 12; k++) renderFmNote(s.L, s.R, 4.5 + k * 0.35, [36, 48, 39, 43][k % 4], 0.28, 'solid_bass', { vol: 0.26 });
  renderChord(s.L, s.R, 9.2, [57, 60, 64, 69], 3.8, 'brass', { vol: 0.22, spread: 0.45 });
  for (let st = 0; st < 80; st++) {
    const t = 14.0 + st * 0.265;
    if (st % 4 === 0) addFmDrum(s.L, s.R, t, 'kick', 0.35);
    if (st % 8 === 4) addFmDrum(s.L, s.R, t, 'snare', 0.26);
    if (st % 16 === 0) {
      const c = seq[(st >> 4) % 4];
      renderChord(s.L, s.R, t, c, 3.6, 'epiano', { vol: 0.19, spread: 0.45 });
      renderChord(s.L, s.R, t, c, 3.6, 'brass', { vol: 0.15, spread: 0.4 });
    }
    if (st % 4 === 0) renderFmNote(s.L, s.R, t, seq[(st >> 4) % 4][0] - 24, 0.55, 'solid_bass', { vol: 0.24 });
  }
  applyStereoWetWindow(s.L, s.R, 0, 35.6, { chorus: 0.58, reverbMix: 0.52 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short04_raw.wav'), s.L, s.R);
  console.log('✓ stock_short04_raw.wav');
}

/* ========================= 5. STOCK EP 5 + SHORT 5 ========================= */
function buildStockEp05() {
  const b = makeBufs(205.0);
  // Sequential 8-Voice V16 Groovebox layering: V1..V8 added step-by-step on a 122 BPM grid
  const step = 60 / 122 / 4; // 0.12295s
  const totalSteps = Math.floor(202.0 / step);
  const bassNotes = [36, 36, 48, 36, 43, 43, 41, 39];
  const chords = [[60, 64, 67, 71], [58, 62, 65, 70], [56, 60, 63, 67], [55, 59, 62, 67]];
  const leadNotes = [72, 74, 75, 79, 77, 75, 74, 72];

  for (let st = 0; st < totalSteps; st++) {
    const t = st * step;
    const chIdx = (st >> 5) % 4;
    // V1: FM Kick (from t=0)
    if (st % 4 === 0) addFmDrum(b.L, b.R, t, 'kick', 0.35);
    // V2: FM Snare & Hats (added t >= 22s)
    if (t >= 22.0) {
      if (st % 8 === 4) addFmDrum(b.L, b.R, t, 'snare', 0.26);
      if (st % 2 === 1) addFmDrum(b.L, b.R, t, 'hat', 0.14, 0.22);
    }
    // V3: Solid Bass (added t >= 42s; expands into 64-step fills at t >= 120s)
    if (t >= 42.0 && st % 2 === 0) {
      const idx = t >= 120.0 ? (st >> 1) % 8 : (st >> 2) % 4;
      const bn = bassNotes[idx] + (t >= 120.0 && st % 64 === 62 ? 12 : 0);
      renderFmNote(b.L, b.R, t, bn, step * 1.6, 'solid_bass', { vol: 0.23 });
    }
    // V4: E.Piano Hard-Left -12 cents (added t >= 64s)
    if (t >= 64.0 && st % 16 === 0) {
      renderChord(b.L, b.R, t, chords[chIdx], step * 14, 'epiano', { vol: 0.16, pan: -0.45, detuneCents: -12 });
    }
    // V5: Warm Pad Hard-Right +12 cents (added t >= 82s — stereo micro-detuned stack!)
    if (t >= 82.0 && st % 16 === 0) {
      renderChord(b.L, b.R, t, chords[chIdx], step * 15, 'pad_warm', { vol: 0.14, pan: 0.45, detuneCents: 12 });
    }
    // V6: FM Marimba / Arp 16th groove (added t >= 102s)
    if (t >= 102.0 && st % 2 === 0) {
      const an = chords[chIdx][(st >> 1) % 4] + 12;
      renderFmNote(b.L, b.R, t, an, step * 1.3, 'marimba', { vol: 0.15, pan: Math.sin(st * 0.4) * 0.5 });
    }
    // V7: Portamento / Glide Sync Lead (added t >= 140s)
    if (t >= 140.0 && st % 8 === 0) {
      const li = (st >> 3) % leadNotes.length;
      const prevN = leadNotes[(li + leadNotes.length - 1) % leadNotes.length];
      renderFmNote(b.L, b.R, t, leadNotes[li], step * 6.5, 'lead_sync', {
        vol: 0.17,
        pan: 0.18,
        glideFromMidi: prevN,
        glideTimeSec: 0.10,
      });
    }
    // V8: Glass Bell High Accents (added t >= 160s)
    if (t >= 160.0 && st % 16 === 8) {
      renderFmNote(b.L, b.R, t, chords[chIdx][3] + 12, step * 10, 'glass_bell', { vol: 0.15, pan: -0.35 });
    }
  }
  applyStereoWetWindow(b.L, b.R, 63.0, 204.0, { chorus: 0.52, delayBpm: 122, delayMix: 0.28, reverbMix: 0.50 });
  writeWav24(path.join(AUDIO_DIR, 'stock05_raw.wav'), b.L, b.R);
  console.log('✓ stock05_raw.wav');

  // Short 05 (38s): Fast V16 8-Voice buildup
  const s = makeBufs(38.0);
  const sSteps = Math.floor(37.2 / step);
  for (let st = 0; st < sSteps; st++) {
    const t = st * step;
    const chIdx = (st >> 4) % 4;
    if (st % 4 === 0) addFmDrum(s.L, s.R, t, 'kick', 0.36);
    if (t >= 4.0 && st % 8 === 4) addFmDrum(s.L, s.R, t, 'snare', 0.27);
    if (t >= 4.0 && st % 2 === 1) addFmDrum(s.L, s.R, t, 'hat', 0.14, 0.25);
    if (t >= 8.0 && st % 2 === 0) renderFmNote(s.L, s.R, t, bassNotes[(st >> 1) % 8], step * 1.5, 'solid_bass', { vol: 0.23 });
    if (t >= 12.0 && st % 16 === 0) {
      renderChord(s.L, s.R, t, chords[chIdx], step * 14, 'epiano', { vol: 0.17, pan: -0.45, detuneCents: -12 });
      renderChord(s.L, s.R, t, chords[chIdx], step * 14, 'pad_warm', { vol: 0.15, pan: 0.45, detuneCents: 12 });
    }
    if (t >= 18.0 && st % 2 === 0) renderFmNote(s.L, s.R, t, chords[chIdx][(st >> 1) % 4] + 12, step * 1.3, 'glass_bell', { vol: 0.14, pan: (st % 4 - 1.5) * 0.25 });
    if (t >= 24.0 && st % 8 === 0) renderFmNote(s.L, s.R, t, leadNotes[(st >> 3) % leadNotes.length], step * 6.0, 'lead_sync', { vol: 0.18, glideFromMidi: 72, glideTimeSec: 0.09 });
  }
  applyStereoWetWindow(s.L, s.R, 11.8, 37.5, { chorus: 0.56, delayBpm: 122, delayMix: 0.30, reverbMix: 0.50 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short05_raw.wav'), s.L, s.R);
  console.log('✓ stock_short05_raw.wav');
}

/* ========================= 6. STOCK EP 6 + SHORT 6 ========================= */
function buildStockEp06() {
  const b = makeBufs(180.0);
  // Ch1 (0-42): Triple Simultaneous MIDI Rig (USB-C chords + BLE lead + TRS bass)
  for (let i = 0; i < 10; i++) {
    const t = 1.0 + i * 4.0;
    renderChord(b.L, b.R, t, [[60, 64, 67, 71], [57, 60, 64, 69], [53, 57, 60, 64], [55, 59, 62, 67]][i % 4], 3.5, 'epiano', { vol: 0.20, pan: -0.25 });
    renderFmNote(b.L, b.R, t + 1.0, [76, 79, 83, 79][i % 4], 1.8, 'lead_sync', { vol: 0.18, pan: 0.35 });
    renderFmNote(b.L, b.R, t, [36, 33, 29, 31][i % 4] + 12, 3.2, 'solid_bass', { vol: 0.22 });
  }
  applyStereoWetWindow(b.L, b.R, 0, 42, { chorus: 0.50, reverbMix: 0.48 });

  // Ch2 (42-92): Effect MIDI Channel CC 70-93 Automation (Filter + Reverb + Ping-Pong Delay)
  for (let i = 0; i < 12; i++) {
    const t = 43.0 + i * 4.0;
    renderChord(b.L, b.R, t, [[58, 62, 65, 70], [55, 58, 62, 65]][i % 2], 3.4, 'brass', { vol: 0.22, spread: 0.4 });
    renderFmNote(b.L, b.R, t + 1.5, [70, 74, 77, 82][i % 4], 0.45, 'glass_bell', { vol: 0.18, pan: (i % 2 ? 0.4 : -0.4) });
  }
  applyWindowFilter(b.L, b.R, 42.5, 91.5, (u) => 380 + 9000 * (0.5 - 0.5 * Math.cos(u * Math.PI * 3)), 'lpf', 0.62);
  applyStereoWetWindow(b.L, b.R, 64.0, 91.8, { chorus: 0.55, delayBpm: 120, delayMix: 0.46, reverbMix: 0.56 });

  // Ch3 (92-135): CC 11 Expression / Breath Controller EWI Swells
  [62, 64, 67, 69, 74, 72, 69, 67].forEach((n, idx) => {
    renderFmNote(b.L, b.R, 93.0 + idx * 5.0, n, 4.4, 'brass', {
      vol: 0.26,
      atkOverride: 0.15,
      breathFn: (u) => Math.sin(u * Math.PI) * 0.85 + 0.15,
      lfo: { wave: 'sine', speedHz: 5.0, pmdCents: 28, amdDepth: 0.08, delaySec: 1.2 },
    });
    renderChord(b.L, b.R, 93.0 + idx * 5.0, [50, 57, 62], 4.4, 'pad_warm', { vol: 0.12, spread: 0.55 });
  });
  applyStereoWetWindow(b.L, b.R, 92.5, 135.0, { chorus: 0.50, reverbMix: 0.60 });

  // Ch4 (135-180): Full Live/DAW Rig Stack Trace Community Outro Jam
  const step = 60 / 118 / 4;
  for (let st = 0; st < 340; st++) {
    const t = 135.5 + st * step;
    const ch = [[60, 64, 67, 71], [62, 65, 69, 72], [65, 69, 72, 76], [67, 71, 74, 79]][(st >> 4) % 4];
    if (st % 4 === 0) addFmDrum(b.L, b.R, t, 'kick', 0.34);
    if (st % 8 === 4) addFmDrum(b.L, b.R, t, 'snare', 0.26);
    if (st % 2 === 1) addFmDrum(b.L, b.R, t, 'hat', 0.14, 0.25);
    if (st % 4 === 0) renderFmNote(b.L, b.R, t, ch[0] - 24, step * 3.0, 'solid_bass', { vol: 0.23 });
    if (st % 16 === 0) {
      renderChord(b.L, b.R, t, ch, step * 14, 'epiano', { vol: 0.18, spread: 0.45 });
      renderChord(b.L, b.R, t, ch, step * 15, 'pad_warm', { vol: 0.13, spread: 0.6 });
    }
    if (st % 8 === 0) renderFmNote(b.L, b.R, t, ch[3] + 12, step * 6.0, 'glass_bell', { vol: 0.15, pan: (st % 16 === 0 ? -0.35 : 0.35) });
  }
  applyStereoWetWindow(b.L, b.R, 135.0, 179.5, { chorus: 0.62, delayBpm: 118, delayMix: 0.32, reverbMix: 0.56 });
  writeWav24(path.join(AUDIO_DIR, 'stock06_raw.wav'), b.L, b.R);
  console.log('✓ stock06_raw.wav');

  // Short 06 (38s): Triple MIDI + CC 11 Breath Swell + CC 70-93 FX Finale
  const s = makeBufs(38.0);
  renderChord(s.L, s.R, 0.3, [60, 64, 67, 71], 7.0, 'brass', { vol: 0.24, spread: 0.4 });
  applyWindowFilter(s.L, s.R, 0.2, 8.0, (u) => 350 + u * 9200, 'lpf', 0.62);
  renderFmNote(s.L, s.R, 8.5, 67, 5.2, 'brass', {
    vol: 0.26,
    breathFn: (u) => Math.sin(u * Math.PI) * 0.85 + 0.15,
    lfo: { wave: 'sine', speedHz: 5.2, pmdCents: 30, delaySec: 0.8 },
  });
  for (let st = 0; st < 96; st++) {
    const t = 14.5 + st * 0.23;
    if (st % 4 === 0) addFmDrum(s.L, s.R, t, 'kick', 0.35);
    if (st % 8 === 4) addFmDrum(s.L, s.R, t, 'snare', 0.26);
    if (st % 16 === 0) {
      const c = [[60, 64, 67, 71], [67, 71, 74, 79]][(st >> 4) % 2];
      renderChord(s.L, s.R, t, c, 3.3, 'epiano', { vol: 0.19, spread: 0.45 });
      renderChord(s.L, s.R, t, c, 3.3, 'pad_warm', { vol: 0.14, spread: 0.6 });
    }
    if (st % 4 === 0) renderFmNote(s.L, s.R, t, [36, 43][(st >> 4) % 2], 0.5, 'solid_bass', { vol: 0.24 });
  }
  applyStereoWetWindow(s.L, s.R, 8.2, 37.6, { chorus: 0.60, delayBpm: 120, delayMix: 0.34, reverbMix: 0.56 });
  writeWav24(path.join(AUDIO_DIR, 'stock_short06_raw.wav'), s.L, s.R);
  console.log('✓ stock_short06_raw.wav');
}

function main() {
  console.log('Building 12 pure 6-Operator Stock M-VAVE FM-1 audio masters...');
  buildStockEp01();
  buildStockEp02();
  buildStockEp03();
  buildStockEp04();
  buildStockEp05();
  buildStockEp06();
  console.log('\nAll 12 raw Stock M-VAVE FM-1 WAVs written to ' + AUDIO_DIR);
}

if (require.main === module) main();
