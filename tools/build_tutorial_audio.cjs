#!/usr/bin/env node
/**
 * Generate 48 kHz / 24-bit Stereo Audio Tracks for the 6-Episode Arcade Rat v2.0
 * Tutorial Series + 6 Paired YouTube Shorts:
 *   tut01 (150s) + short01 (36s): Quick Start & Dual-Hardware Setup
 *   tut02 (195s) + short02 (38s): 5-Chip Sound Design & Real-Time DSP (Raw -> Sweeps -> A/B)
 *   tut03 (185s) + short03 (38s): DAW Integration, WebMIDI CC Lanes & .MID Stems Breakdown
 *   tut04 (185s) + short04 (38s): 16-Step Multi-Chip Tracker & Beatmaking Grooves
 *   tut05 (165s) + short05 (36s): 108-Pad SFX Soundboard & Dub Riser Ear Candy
 *   tut06 (205s) + short06 (40s): Live Performance Sets, Rewind/Glitch Drops & Stage FX
 *
 * Output directory: /tmp/fm1_tut_build/audio/*_raw.wav
 */
'use strict';

const fs = require('fs');
const path = require('path');
const dsp = require('./render_midi_wet_demos.cjs');
const yt = require('./build_youtube_audio.cjs');

const { SR, m2f, clamp, panG, applyPingPongDelay, writeWav24 } = dsp;
const {
  renderMidiToStems,
  mixStemWindow,
  addOscSweep,
  addNoiseBurst,
  addArcadeSfx,
  addRewindAndGlitch,
  addRawChipAudition,
} = yt;

const ROOT = path.resolve(__dirname, '..');
const MIDI_DIR = path.join(ROOT, 'web', 'audio', 'midi');
const OUT_DIR = '/tmp/fm1_tut_build/audio';
fs.mkdirSync(OUT_DIR, { recursive: true });

function makeBuf(sec) {
  const n = Math.ceil(sec * SR);
  return [new Float32Array(n), new Float32Array(n)];
}

/** Audible 2-pole resonant LPF sweep over polyphonic saw+sub synth chord progression (CC 74 demo). */
function addLpfSweepDemo(dstL, dstR, startSec, durSec) {
  const n = Math.floor(durSec * SR);
  const i0 = Math.floor(startSec * SR);
  const chords = [
    [50, 57, 62, 65, 69],
    [48, 55, 60, 64, 67],
    [46, 53, 58, 62, 65],
    [45, 52, 57, 61, 64],
  ];
  let lpL1 = 0, lpL2 = 0, lpR1 = 0, lpR2 = 0;
  const phases = chords[0].map(() => 0);

  for (let j = 0; j < n && i0 + j < dstL.length; j++) {
    const t = j / SR;
    const u = j / n;
    const ch = chords[Math.floor((t / durSec) * 4) % 4];
    let rawL = 0, rawR = 0;
    for (let k = 0; k < ch.length; k++) {
      const f = m2f(ch[k]);
      phases[k] = (phases[k] + f / SR) % 1;
      const saw = (2 * phases[k] - 1) * (k === 0 ? 0.34 : 0.16);
      const pan = (k - 2) * 0.22;
      const [pL, pR] = panG(pan);
      rawL += saw * pL;
      rawR += saw * pR;
    }
    // Sweep cutoff smoothly: 9.5 kHz -> 380 Hz -> 11 kHz
    const sweepU = 0.5 + 0.5 * Math.cos(u * Math.PI * 2.0);
    const fc = 360 + Math.pow(sweepU, 1.8) * 10200;
    const g = clamp((2 * Math.PI * fc) / SR, 0.01, 0.72);
    lpL1 += g * (rawL - lpL1);
    lpL2 += g * (lpL1 - lpL2);
    lpR1 += g * (rawR - lpR1);
    lpR2 += g * (lpR1 - lpR2);
    const env = Math.sin(Math.min(1, j / (0.15 * SR)) * Math.PI * 0.5) *
                Math.sin(Math.min(1, (n - j) / (0.25 * SR)) * Math.PI * 0.5);
    dstL[i0 + j] += Math.tanh(lpL2 * 1.45) * 0.62 * env;
    dstR[i0 + j] += Math.tanh(lpR2 * 1.45) * 0.62 * env;
  }
}

/** Audible 4-bit quantized Namco WSG morph 0 -> 7 demonstration (CC 19 / Knob 4). */
function addWsgWaveMorphDemo(dstL, dstR, startSec, durSec) {
  const n = Math.floor(durSec * SR);
  const i0 = Math.floor(startSec * SR);
  const notes = [62, 65, 69, 72, 74, 72, 69, 65];
  let ph = 0;
  for (let j = 0; j < n && i0 + j < dstL.length; j++) {
    const t = j / SR;
    const u = j / n;
    const waveIdx = Math.min(7, Math.floor(u * 8));
    const note = notes[Math.floor(t / 0.35) % notes.length];
    ph = (ph + m2f(note) / SR) % 1;
    let s = 0;
    if (waveIdx <= 1) s = Math.sin(2 * Math.PI * ph);
    else if (waveIdx <= 3) s = Math.sin(2 * Math.PI * ph) * 0.6 + Math.sin(4 * Math.PI * ph) * 0.4;
    else if (waveIdx <= 5) s = (ph < 0.35 ? 1 : -1) * 0.7 + Math.sin(6 * Math.PI * ph) * 0.25;
    else s = (2 * ph - 1) * 0.65 + (ph < 0.25 ? 0.35 : -0.35);
    const q = Math.round(s * 7.5) / 7.5; // true 4-bit quantization!
    const env = Math.sin(Math.min(1, (t % 0.35) / 0.02) * Math.PI * 0.5) * 0.42;
    dstL[i0 + j] += q * env * 0.92;
    dstR[i0 + j] += q * env * 0.92;
  }
}

/** Crisp audible Ping-Pong Dub Delay throw demo (CC 91 + CC 71). */
function addDubDelayThrowDemo(dstL, dstR, startSec, durSec) {
  const len = Math.ceil(durSec * SR);
  const inL = new Float32Array(len);
  const inR = new Float32Array(len);
  const stabs = [0.25, 1.50, 3.10, 5.20, 7.60];
  const chords = [[62, 65, 69], [64, 67, 72], [65, 69, 74], [62, 69, 76], [69, 74, 77]];
  stabs.forEach((st, idx) => {
    chords[idx].forEach((m) =>
      addOscSweep(inL, inR, st, 0.16, m2f(m), m2f(m) * 1.003, 'square', 0.26, idx % 2 ? -0.3 : 0.3)
    );
  });
  const [dL, dR] = applyPingPongDelay(inL, inR, 142);
  const i0 = Math.floor(startSec * SR);
  for (let j = 0; j < len && i0 + j < dstL.length; j++) {
    const u = j / len;
    const wetGain = 0.25 + 0.95 * Math.sin(u * Math.PI);
    dstL[i0 + j] += inL[j] * 0.72 + dL[j] * wetGain;
    dstR[i0 + j] += inR[j] * 0.72 + dR[j] * wetGain;
  }
}

/** Sparse punchy 808 drum beat helper for Beatmaking SFX & Tracker slices. */
function addMinimalDrumBed(dstL, dstR, startSec, durSec, bpm = 142) {
  const step = 60 / (bpm * 4);
  const nSteps = Math.floor(durSec / step);
  for (let s = 0; s < nSteps; s++) {
    const t = startSec + s * step;
    if (s % 4 === 0) addOscSweep(dstL, dstR, t, 0.16, 155, 45, 'sine', 0.48, 0, 0.002);
    if (s % 8 === 4) {
      addOscSweep(dstL, dstR, t, 0.09, 210, 120, 'triangle', 0.32, 0);
      addNoiseBurst(dstL, dstR, t, 0.14, 1800, 'hp', 0.30, 0);
    }
    if (s % 2 === 1) addNoiseBurst(dstL, dstR, t, 0.045, 7200, 'hp', 0.14, s % 4 === 1 ? -0.18 : 0.18);
  }
}

/** Add filter-build sweep onto a mix buffer for live drop FX. */
function applyLiveFilterDrop(bufL, bufR, startSec, durSec) {
  const i0 = Math.floor(startSec * SR);
  const n = Math.floor(durSec * SR);
  let lpL = 0, lpR = 0;
  for (let j = 0; j < n && i0 + j < bufL.length; j++) {
    const u = j / n;
    // Narrow down from 9kHz to 320Hz smoothly before snapping wide open
    const fc = 9000 * Math.pow(0.038, u);
    const g = clamp((2 * Math.PI * fc) / SR, 0.015, 0.75);
    lpL += g * (bufL[i0 + j] - lpL);
    lpR += g * (bufR[i0 + j] - lpR);
    bufL[i0 + j] = lpL;
    bufR[i0 + j] = lpR;
  }
}

function saveTrack(name, [L, R]) {
  const outPath = path.join(OUT_DIR, `${name}_raw.wav`);
  writeWav24(outPath, L, R);
  console.log(`✓ Wrote ${outPath} (${(L.length / SR).toFixed(2)}s)`);
}

function main() {
  console.log('1/2 Rendering shared multi-track MIDI stems for 6 Tutorial Episodes + 6 Shorts...');
  const overture = renderMidiToStems(path.join(MIDI_DIR, '09_silicon_overture.mid'), 'FM-1 6-Op + Arcade', 136);
  const error404 = renderMidiToStems(path.join(MIDI_DIR, '01_error_404.mid'), 'AY-3-8910 x5', 175);
  const arcadeRat = renderMidiToStems(path.join(MIDI_DIR, '06_arcade_rat.mid'), 'AY-3-8910 x5', 353);
  const refactoring = renderMidiToStems(path.join(MIDI_DIR, '04_refactoring.mid'), '6-op FM (6 voices)', 197);
  const atari = renderMidiToStems(path.join(MIDI_DIR, '07_atari.mid'), 'Atari POKEY', 160);

  // =========================================================================
  // EP 1: Quick Start & Dual-Hardware Setup (150s) + Short 01 (36s)
  // =========================================================================
  {
    const [L, R] = makeBuf(150.0);
    mixStemWindow(overture, 0.0, L, R, 0.0, 20.0, { melG: 0.65, fadeInSec: 0.05, fadeOutSec: 0.4 });
    addArcadeSfx(L, R, 'boot', 0.15, 0.45);
    mixStemWindow(refactoring, 12.0, L, R, 20.0, 40.0, { melG: 0.55, padG: 0.85, fadeInSec: 0.3, fadeOutSec: 0.4 });
    addArcadeSfx(L, R, 'confirm', 34.0, 0.42);
    addArcadeSfx(L, R, 'confirm', 52.0, 0.42);
    // Highlight (60..105s): Dual-Hardware Rev1/Rev2 Auto-Unprotect + REC+MUTE Toggle + Pac-Man Boot!
    mixStemWindow(arcadeRat, 22.0, L, R, 60.0, 45.0, { melG: 0.62, fadeInSec: 0.3, fadeOutSec: 0.4 });
    addArcadeSfx(L, R, 'boot', 66.0, 0.46);
    addArcadeSfx(L, R, 'waka', 82.0, 0.46);
    addArcadeSfx(L, R, 'confirm', 96.0, 0.44);
    // Outro (105..150s): Configurator -> Live Ready
    mixStemWindow(overture, 40.56, L, R, 105.0, 45.0, { melG: 0.68, fadeInSec: 0.3, fadeOutSec: 1.1 });
    saveTrack('tut01', [L, R]);

    const [sL, sR] = makeBuf(36.0);
    mixStemWindow(overture, 40.56, sL, sR, 0.0, 36.0, { fadeInSec: 0.04, fadeOutSec: 0.35, masterGain: 1.03 });
    addArcadeSfx(sL, sR, 'boot', 0.1, 0.44);
    addArcadeSfx(sL, sR, 'confirm', 14.0, 0.45);
    addArcadeSfx(sL, sR, 'waka', 24.0, 0.45);
    saveTrack('short01', [sL, sR]);
  }

  // =========================================================================
  // EP 2: Studio Sound Design & Real-Time DSP (195s) + Short 02 (38s)
  // =========================================================================
  {
    const [L, R] = makeBuf(195.0);
    // 0..22s: Warm FM intro bed
    mixStemWindow(overture, 13.52, L, R, 0.0, 22.0, { melG: 0.56, fadeInSec: 0.08, fadeOutSec: 0.35 });
    // 22..72s: 100% Unprocessed Raw 5-Chip Demonstration (0% BGM!)
    addRawChipAudition(L, R, 22.0);
    // 72..92s: Audible Knob 4 WSG Wave Morph (0->7) + Envelopes
    addWsgWaveMorphDemo(L, R, 72.0, 19.5);
    // 92..118s: Audible Knob 1 LPF Filter Sweep (10kHz -> 360Hz -> 11kHz)
    addLpfSweepDemo(L, R, 92.0, 14.0);
    addMinimalDrumBed(L, R, 106.0, 12.0, 136);
    addDubDelayThrowDemo(L, R, 106.5, 11.2);
    // 118..150s: DRY Silicon Overture pre-FX
    mixStemWindow(overture, 81.13, L, R, 118.0, 32.0, {
      drumG: 0.72, bassG: 0.92, melG: 0.85, padG: 0.25, wetG: 0.0, delG: 0.0, useChorusPad: false,
      fadeInSec: 0.15, fadeOutSec: 0.03,
    });
    // 150..195s: Hard WET Switch Finale (-14 LUFS full Chorus + Ping-Pong Delay + Freeverb)
    mixStemWindow(overture, 108.17, L, R, 150.0, 45.0, {
      drumG: 0.86, bassG: 1.04, melG: 0.80, padG: 1.05, wetG: 0.96, delG: 0.48,
      fadeInSec: 0.02, fadeOutSec: 1.1, masterGain: 1.04,
    });
    saveTrack('tut02', [L, R]);

    const [sL, sR] = makeBuf(38.0);
    addWsgWaveMorphDemo(sL, sR, 0.0, 8.0);
    addLpfSweepDemo(sL, sR, 8.0, 10.0);
    mixStemWindow(overture, 98.0, sL, sR, 18.0, 6.0, { wetG: 0.0, delG: 0.0, useChorusPad: false, fadeOutSec: 0.02 });
    mixStemWindow(overture, 108.17, sL, sR, 24.0, 14.0, { wetG: 0.96, delG: 0.48, fadeInSec: 0.02, fadeOutSec: 0.4, masterGain: 1.04 });
    saveTrack('short02', [sL, sR]);
  }

  // =========================================================================
  // EP 3: DAW Integration, WebMIDI CCs & .MID Stem Export (185s) + Short 03 (38s)
  // =========================================================================
  {
    const [L, R] = makeBuf(185.0);
    // 0..25s: Crisp FM chordal intro
    mixStemWindow(refactoring, 0.0, L, R, 0.0, 25.0, { melG: 0.62, fadeInSec: 0.08, fadeOutSec: 0.35 });
    // 25..75s: WebMIDI Note 48-74 + CC 74 Filter & CC 91 Delay Live Automation sweeps
    mixStemWindow(error404, 15.0, L, R, 25.0, 22.0, { melG: 0.68, fadeInSec: 0.2, fadeOutSec: 0.3 });
    applyLiveFilterDrop(L, R, 37.0, 10.0);
    addLpfSweepDemo(L, R, 47.0, 13.5);
    addDubDelayThrowDemo(L, R, 61.0, 13.5);
    // 75..140s: DAW Multi-Stem Layering Showcase (Drums -> +Bass -> +Pads -> +FM Lead Full Mix!)
    mixStemWindow(overture, 40.56, L, R, 75.0, 12.0, { drumG: 0.95, bassG: 0.0, melG: 0.0, padG: 0.0, wetG: 0.35, delG: 0.0 });
    mixStemWindow(overture, 52.56, L, R, 87.0, 12.0, { drumG: 0.90, bassG: 1.05, melG: 0.0, padG: 0.0, wetG: 0.40, delG: 0.0 });
    mixStemWindow(overture, 64.56, L, R, 99.0, 14.0, { drumG: 0.85, bassG: 1.00, melG: 0.0, padG: 1.05, wetG: 0.85, delG: 0.30 });
    mixStemWindow(overture, 108.17, L, R, 113.0, 27.0, { drumG: 0.85, bassG: 1.02, melG: 0.82, padG: 1.02, wetG: 0.95, delG: 0.48 });
    // 140..185s: 9 MIDI Arrangements Remix Outro
    mixStemWindow(atari, 18.0, L, R, 140.0, 45.0, { melG: 0.72, fadeInSec: 0.25, fadeOutSec: 1.1 });
    saveTrack('tut03', [L, R]);

    const [sL, sR] = makeBuf(38.0);
    mixStemWindow(overture, 40.56, sL, sR, 0.0, 7.0, { drumG: 0.95, bassG: 0.0, melG: 0.0, padG: 0.0, wetG: 0.35, delG: 0.0 });
    mixStemWindow(overture, 47.56, sL, sR, 7.0, 7.0, { drumG: 0.90, bassG: 1.05, melG: 0.0, padG: 0.0, wetG: 0.40, delG: 0.0 });
    mixStemWindow(overture, 54.56, sL, sR, 14.0, 8.0, { drumG: 0.85, bassG: 1.00, melG: 0.0, padG: 1.05, wetG: 0.85, delG: 0.35 });
    mixStemWindow(overture, 108.17, sL, sR, 22.0, 16.0, { drumG: 0.85, bassG: 1.02, melG: 0.82, padG: 1.02, wetG: 0.96, delG: 0.48, fadeOutSec: 0.4 });
    saveTrack('short03', [sL, sR]);
  }

  // =========================================================================
  // EP 4: Beatmaking I: 16-Step Multi-Chip Tracker (185s) + Short 04 (38s)
  // =========================================================================
  {
    const [L, R] = makeBuf(185.0);
    // 0..30s: 132 BPM Kick-off groove + boot chime
    mixStemWindow(arcadeRat, 44.0, L, R, 0.0, 30.0, { melG: 0.70, fadeInSec: 0.06, fadeOutSec: 0.3 });
    // 30..80s: Raw Tracker Step-Programming Build (Drums -> Step clicks -> Full 4-Ch Chip Pattern!)
    addMinimalDrumBed(L, R, 30.0, 20.0, 124);
    for (let k = 0; k < 8; k++) addArcadeSfx(L, R, 'confirm', 34.0 + k * 0.484, 0.32);
    // Raw 136 BPM Tracker arp loop
    addRawChipAudition(L, R, 50.0);
    // 80..135s: Pattern tempo switching showcase (124 -> 144 -> 148 BPM) + Dub Throws
    mixStemWindow(error404, 28.0, L, R, 80.0, 26.0, { melG: 0.72, fadeInSec: 0.2, fadeOutSec: 0.3 });
    addDubDelayThrowDemo(L, R, 106.5, 11.0);
    mixStemWindow(atari, 30.0, L, R, 118.0, 17.0, { melG: 0.76, fadeInSec: 0.2, fadeOutSec: 0.3 });
    // 135..185s: Full Arranged Beat + Drop Finale
    mixStemWindow(overture, 40.56, L, R, 135.0, 50.0, { melG: 0.78, fadeInSec: 0.2, fadeOutSec: 1.1, masterGain: 1.03 });
    saveTrack('tut04', [L, R]);

    const [sL, sR] = makeBuf(38.0);
    addMinimalDrumBed(sL, sR, 0.0, 12.0, 136);
    for (let k = 0; k < 6; k++) addArcadeSfx(sL, sR, 'confirm', 4.0 + k * 0.44, 0.36);
    mixStemWindow(arcadeRat, 44.0, sL, sR, 12.0, 14.0, { melG: 0.76, fadeInSec: 0.1, fadeOutSec: 0.15 });
    mixStemWindow(overture, 108.17, sL, sR, 26.0, 12.0, { melG: 0.80, fadeInSec: 0.05, fadeOutSec: 0.4, masterGain: 1.04 });
    saveTrack('short04', [sL, sR]);
  }

  // =========================================================================
  // EP 5: Beatmaking II: 108-Pad Arcade SFX Soundboard & Risers (165s) + Short 05 (36s)
  // =========================================================================
  {
    const [L, R] = makeBuf(165.0);
    // Tight drum/bass pocket across whole beatmaking episode with Bank 1..4 fills & delay throws!
    mixStemWindow(refactoring, 20.0, L, R, 0.0, 25.0, { drumG: 0.85, bassG: 0.75, melG: 0.25, padG: 0.25 });
    const pocket = (start, dur) =>
      mixStemWindow(refactoring, 36.0, L, R, start, dur, {
        drumG: 0.86, bassG: 0.45, melG: 0.14, padG: 0.18, wetG: 0.25, delG: 0.12, fadeInSec: 0.1, fadeOutSec: 0.2,
      });
    pocket(25.0, 32.0);
    ['boot', 'waka', 'galaga', 'boot', 'waka', 'galaga', 'confirm'].forEach((k, i) =>
      addArcadeSfx(L, R, k, 28.0 + i * 3.2, 0.52, i % 2 ? -0.25 : 0.25)
    );
    pocket(57.0, 32.0);
    ['dk_jump', 'frogger', 'confirm', 'dk_jump', 'frogger', 'climber'].forEach((k, i) =>
      addArcadeSfx(L, R, k, 60.0 + i * 4.0, 0.52, i % 2 ? 0.25 : -0.25)
    );
    pocket(89.0, 36.0);
    ['asteroids', 'tempest', 'gyruss', 'asteroids', 'tempest', 'gyruss', 'climber'].forEach((k, i) =>
      addArcadeSfx(L, R, k, 91.5 + i * 3.8, 0.54, i % 2 ? -0.3 : 0.3)
    );
    // Risers & Delay throws highlight (125..165s)
    addDubDelayThrowDemo(L, R, 125.0, 12.0);
    mixStemWindow(overture, 40.56, L, R, 137.0, 28.0, { fadeInSec: 0.1, fadeOutSec: 1.0, masterGain: 1.03 });
    ['asteroids', 'tempest', 'confirm'].forEach((k, i) => addArcadeSfx(L, R, k, 142.0 + i * 6.0, 0.48));
    saveTrack('tut05', [L, R]);

    const [sL, sR] = makeBuf(36.0);
    mixStemWindow(refactoring, 36.0, sL, sR, 0.0, 24.0, { drumG: 0.88, bassG: 0.50, melG: 0.16, padG: 0.20, wetG: 0.28 });
    ['boot', 'waka', 'galaga', 'dk_jump', 'frogger', 'asteroids', 'tempest', 'gyruss', 'climber'].forEach((k, i) =>
      addArcadeSfx(sL, sR, k, 2.0 + i * 2.2, 0.54, i % 2 ? -0.25 : 0.25)
    );
    mixStemWindow(overture, 108.17, sL, sR, 24.0, 12.0, { fadeInSec: 0.05, fadeOutSec: 0.4, masterGain: 1.04 });
    saveTrack('short05', [sL, sR]);
  }

  // =========================================================================
  // EP 6: Live Performance Sets, Rewind/Glitch Drops & Stage FX (205s) + Short 06 (40s)
  // =========================================================================
  {
    const [L, R] = makeBuf(205.0);
    // 0..35s: Stage set warm-up + REC+MUTE toggle demo
    mixStemWindow(arcadeRat, 44.0, L, R, 0.0, 35.0, { melG: 0.70, fadeInSec: 0.05, fadeOutSec: 0.3 });
    addArcadeSfx(L, R, 'confirm', 16.0, 0.44);
    // 35..85s: Jukebox Live Section Jumping over Silicon Overture (Intro -> Chorus -> Bridge)
    mixStemWindow(overture, 13.52, L, R, 35.0, 25.0, { melG: 0.72, fadeInSec: 0.2, fadeOutSec: 0.2 });
    mixStemWindow(overture, 94.65, L, R, 60.0, 25.0, { melG: 0.74, fadeInSec: 0.15, fadeOutSec: 0.2 });
    // 85..135s: Signature Performance FX: Filter Buildup -> Drop + Tape Rewind + Z80 RAM Glitch
    mixStemWindow(overture, 27.04, L, R, 85.0, 12.0, { fadeInSec: 0.15, fadeOutSec: 0.15 });
    applyLiveFilterDrop(L, R, 87.0, 10.0);
    mixStemWindow(overture, 40.56, L, R, 97.0, 10.0, { fadeInSec: 0.02, fadeOutSec: 0.2, masterGain: 1.04 });
    addRewindAndGlitch(L, R, 107.2, 9.5, 121.0, 9.5);
    // 135..205s: Full Live Closing Encore + Stage Visuals Showcase
    mixStemWindow(overture, 108.17, L, R, 135.0, 70.0, { fadeInSec: 0.15, fadeOutSec: 1.4, masterGain: 1.03 });
    ['gyruss', 'asteroids', 'confirm'].forEach((k, i) => addArcadeSfx(L, R, k, 150.0 + i * 16.0, 0.45));
    saveTrack('tut06', [L, R]);

    const [sL, sR] = makeBuf(40.0);
    mixStemWindow(overture, 27.04, sL, sR, 0.0, 10.0, { fadeInSec: 0.04, fadeOutSec: 0.1 });
    applyLiveFilterDrop(sL, sR, 2.0, 7.8);
    mixStemWindow(overture, 40.56, sL, sR, 10.0, 9.0, { fadeInSec: 0.02, fadeOutSec: 0.15, masterGain: 1.04 });
    addRewindAndGlitch(sL, sR, 19.1, 4.2, 24.0, 4.5);
    mixStemWindow(overture, 108.17, sL, sR, 29.0, 11.0, { fadeInSec: 0.08, fadeOutSec: 0.4, masterGain: 1.04 });
    saveTrack('short06', [sL, sR]);
  }

  console.log('\n2/2 All 12 tutorial raw WAVs written to ' + OUT_DIR);
}

if (require.main === module) {
  main();
}
