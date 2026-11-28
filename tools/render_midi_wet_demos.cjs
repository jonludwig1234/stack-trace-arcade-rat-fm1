#!/usr/bin/env node
/**
 * Render all 8 Arcade Rat MIDI demo projects (.mid) through Arcade Rat target chip
 * & 6-op FM synthesis engines with full stereo mixing, kick-triggered sidechain ducking,
 * analog chorus, tempo-synced ping-pong dub delay, and 8-comb Freeverb plate reverb.
 *
 * Output: 48 kHz / 24-bit stereo pre-master WAVs in /tmp/fm1_midi_raw/<id>_raw.wav
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const MIDI_DIR = path.join(ROOT, 'web', 'audio', 'midi');
const OUT_DIR = '/tmp/fm1_midi_raw';
fs.mkdirSync(OUT_DIR, { recursive: true });

const SR = 48000;
const m2f = (m) => 440 * Math.pow(2, (m - 69) / 12);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const panG = (p) => [Math.cos(((p + 1) * Math.PI) / 4), Math.sin(((p + 1) * Math.PI) / 4)];

// Deterministic PRNG for noise drums & slight analog shimmer
let rng = 0x51a7beef;
const rand = () => {
  rng = (rng * 1664525 + 1013904223) >>> 0;
  return rng / 4294967296;
};

// ---------------- Full Standard MIDI File (SMF Type-1) Parser ----------------
function parseMidi(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.toString('ascii', 0, 4) !== 'MThd') throw new Error(`Invalid MIDI header: ${filePath}`);
  const headerLen = buf.readUInt32BE(4);
  const format = buf.readUInt16BE(8);
  const numTracks = buf.readUInt16BE(10);
  const tpq = buf.readUInt16BE(12);
  let pos = 8 + headerLen;

  const tempoEvents = [];
  const rawTracks = [];

  function readVlq(end) {
    let v = 0;
    while (pos < end) {
      const b = buf[pos++];
      v = (v << 7) | (b & 0x7f);
      if ((b & 0x80) === 0) break;
    }
    return v;
  }

  for (let t = 0; t < numTracks && pos < buf.length; t++) {
    if (buf.toString('ascii', pos, pos + 4) !== 'MTrk') throw new Error(`Missing MTrk chunk at ${pos}`);
    const trkLen = buf.readUInt32BE(pos + 4);
    pos += 8;
    const trkEnd = pos + trkLen;

    let tick = 0;
    let runningStatus = 0;
    let trackName = `Track ${t}`;
    const ccState = {};
    const program = new Uint8Array(16);
    const bank = new Uint8Array(16);
    const activeNotes = new Map();
    const notes = [];

    while (pos < trkEnd) {
      tick += readVlq(trkEnd);
      if (pos >= trkEnd) break;
      let status = buf[pos];
      if (status < 0x80) {
        status = runningStatus;
      } else {
        pos++;
        if (status < 0xf0) runningStatus = status;
      }

      if (status === 0xff) {
        const metaType = buf[pos++];
        const len = readVlq(trkEnd);
        const mStart = pos;
        pos += len;
        if (metaType === 0x03 && len > 0) {
          trackName = buf.toString('utf8', mStart, Math.min(trkEnd, mStart + len)).trim();
        } else if (metaType === 0x51 && len === 3) {
          const usPerBeat = (buf[mStart] << 16) | (buf[mStart + 1] << 8) | buf[mStart + 2];
          tempoEvents.push({ tick, usPerBeat });
        } else if (metaType === 0x2f) {
          break;
        }
      } else if (status === 0xf0 || status === 0xf7) {
        const len = readVlq(trkEnd);
        pos += len;
      } else {
        const evType = status & 0xf0;
        const ch = status & 0x0f;
        const d1 = buf[pos++];
        const d2 = (evType === 0xc0 || evType === 0xd0) ? 0 : buf[pos++];

        if (evType === 0xb0) {
          ccState[`${ch}:${d1}`] = d2;
          if (d1 === 0) bank[ch] = d2;
        } else if (evType === 0xc0) {
          program[ch] = d1;
        } else if (evType === 0x90 && d2 > 0) {
          const key = `${ch}:${d1}`;
          if (!activeNotes.has(key)) activeNotes.set(key, []);
          activeNotes.get(key).push({ tick, vel: d2, ch, note: d1, program: program[ch], bank: bank[ch] });
        } else if (evType === 0x80 || (evType === 0x90 && d2 === 0)) {
          const key = `${ch}:${d1}`;
          const stack = activeNotes.get(key);
          if (stack && stack.length > 0) {
            const on = stack.shift();
            notes.push({
              startTick: on.tick,
              endTick: Math.max(on.tick + 1, tick),
              note: on.note,
              vel: on.vel,
              ch: on.ch,
              program: on.program,
              bank: on.bank,
            });
          }
        }
      }
      pos = Math.min(pos, trkEnd);
    }

    // Close any dangling notes cleanly
    for (const stack of activeNotes.values()) {
      for (const on of stack) {
        notes.push({
          startTick: on.tick,
          endTick: on.tick + tpq / 2,
          note: on.note,
          vel: on.vel,
          ch: on.ch,
          program: on.program,
          bank: on.bank,
        });
      }
    }
    pos = trkEnd;
    if (notes.length > 0) rawTracks.push({ trackName, notes });
  }

  tempoEvents.sort((a, b) => a.tick - b.tick);
  if (tempoEvents.length === 0 || tempoEvents[0].tick > 0) {
    tempoEvents.unshift({ tick: 0, usPerBeat: 500000 });
  }
  // Build cumulative seconds map at each tempo segment
  const segments = [];
  let accSec = 0;
  let lastTick = 0;
  let curUs = tempoEvents[0].usPerBeat;
  for (const te of tempoEvents) {
    accSec += ((te.tick - lastTick) / tpq) * (curUs / 1e6);
    segments.push({ tick: te.tick, sec: accSec, usPerBeat: te.usPerBeat });
    lastTick = te.tick;
    curUs = te.usPerBeat;
  }

  function tickToSec(tk) {
    let lo = 0, hi = segments.length - 1, idx = 0;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      if (segments[mid].tick <= tk) { idx = mid; lo = mid + 1; }
      else hi = mid - 1;
    }
    const seg = segments[idx];
    return seg.sec + ((tk - seg.tick) / tpq) * (seg.usPerBeat / 1e6);
  }

  let maxEndSec = 0;
  const tracks = rawTracks.map((rt) => {
    const mapped = rt.notes.map((n) => {
      const s = tickToSec(n.startTick);
      const e = tickToSec(n.endTick);
      if (e > maxEndSec) maxEndSec = e;
      return { ...n, startSec: s, durSec: Math.max(0.03, e - s) };
    });
    return { trackName: rt.trackName, notes: mapped };
  });

  const bpm = Math.round(60000000 / segments[0].usPerBeat);
  return { format, tpq, bpm, maxEndSec, tracks };
}

// ---------------- Target Chip, FM & Drum Voices ----------------
// PolyBLEP antialiasing correction for crisp hardware pulse/saw waves at 48 kHz
function polyBlep(t, dt) {
  if (t < dt) {
    const u = t / dt;
    return u + u - u * u - 1;
  }
  if (t > 1 - dt) {
    const u = (t - 1) / dt;
    return u * u + u + u + 1;
  }
  return 0;
}

function addTonalVoice(busL, busR, sendDelL, sendDelR, sendRevL, sendRevR, n, chip, role, pan, volScale, delAmt, revAmt, chorusSend = 0) {
  const i0 = Math.floor(n.startSec * SR);
  const relSec = role === 'pad' ? 0.35 : role === 'bass' ? 0.05 : 0.14;
  const totalDur = n.durSec + relSec;
  const len = Math.floor(totalDur * SR);
  if (i0 >= busL.length || len <= 0) return;

  const freq = m2f(n.note);
  const gain = (n.vel / 127) * volScale;
  const [pL, pR] = panG(pan);
  const [dpL, dpR] = panG(-pan * 0.65);

  const atkSamples = Math.max(1, Math.floor((role === 'pad' ? 0.065 : role === 'bass' ? 0.004 : 0.006) * SR));
  const holdEnd = Math.floor(n.durSec * SR);
  const relSamples = Math.max(1, len - holdEnd);

  let ph1 = rand();
  let ph2 = rand();
  let phMod = rand();
  let lpf = 0;
  const dt = freq / SR;
  const dt2 = (freq * (role === 'pad' ? 1.0045 : 1.0018)) / SR;

  const isZap = role === 'zap';
  const isAcid = role === 'acid';
  const isBass = role === 'bass';
  const isPad = role === 'pad';
  const isArp = role === 'arp' || role === 'bellArp' || role === 'arpHigh';
  const duty = isArp ? 0.18 : role === 'lead' || role === 'hook' || role === 'solo' ? 0.28 : 0.5;

  // Low-pass coefficient for chip smoothness / acid sweep
  const baseCutoff = isBass ? 0.16 : isPad ? 0.22 : isArp ? 0.55 : 0.48;

  for (let j = 0; j < len && i0 + j < busL.length; j++) {
    const t = j / SR;
    let env = j < atkSamples ? j / atkSamples : 1.0;
    if (j >= holdEnd) {
      const rPos = (j - holdEnd) / relSamples;
      env *= Math.max(0, Math.pow(1 - rPos, isPad ? 1.4 : 2.0));
    }
    if (env <= 0.0002) continue;

    // Slight natural pluck decay for staccato/FM/bell lines
    if (role === 'chordStab' || role === 'bellArp') {
      env *= 0.35 + 0.65 * Math.exp(-t * 5.2);
    }

    const curFreq = isZap ? freq * (1.0 + 1.4 * Math.exp(-t * 16)) : freq;
    const cDt = curFreq / SR;
    ph1 = (ph1 + cDt) % 1;
    ph2 = (ph2 + dt2) % 1;

    let s = 0;
    if (chip === 'fm') {
      // 6-op FM approximation with dual modulator envelope
      const modRatio = isBass ? 1.0 : role === 'chordStab' || role === 'bridge' ? 2.0 : isArp ? 3.0 : 2.0;
      const modIdx = (isBass ? 2.4 : isPad ? 1.1 : 2.8) * Math.exp(-t * (isPad ? 1.2 : 4.2)) + 0.35;
      phMod = (phMod + (curFreq * modRatio) / SR) % 1;
      const mod = modIdx * Math.sin(2 * Math.PI * phMod);
      const car1 = Math.sin(2 * Math.PI * ph1 + mod);
      const car2 = isPad ? Math.sin(2 * Math.PI * ph2 + mod * 0.7) : 0;
      s = isPad ? (car1 + car2) * 0.52 : car1 * 0.85;
      if (isBass) s += 0.35 * Math.sin(2 * Math.PI * ((ph1 * 0.5) % 1));
    } else if (chip === 'pokey') {
      // Gritty POKEY saw + square hybrid with optional resonant acid filter envelope
      let saw = 2 * ph1 - 1 - polyBlep(ph1, cDt);
      let pulse = (ph1 < duty ? 1 : -1) + polyBlep(ph1, cDt) - polyBlep((ph1 - duty + 1) % 1, cDt);
      const raw = saw * 0.65 + pulse * 0.35;
      const filtAmt = isAcid ? clamp(0.08 + 0.42 * Math.exp(-t * 9), 0.05, 0.7) : baseCutoff;
      lpf += filtAmt * (raw - lpf);
      s = lpf + (isAcid ? (raw - lpf) * 0.25 : 0);
    } else {
      // AY-3-8910 / chip pulse with subtle vibrato on sustained leads & sub weight on bass
      const vib = (!isBass && t > 0.14) ? Math.sin(2 * Math.PI * 5.4 * t) * 0.003 : 0;
      const pDt = cDt * (1 + vib);
      let p1 = (ph1 < duty ? 1 : -1) + polyBlep(ph1, pDt) - polyBlep((ph1 - duty + 1) % 1, pDt);
      if (isPad || role === 'hook' || role === 'solo' || role === 'lead' || role === 'chorus') {
        const d2 = 0.5;
        let p2 = (ph2 < d2 ? 1 : -1) + polyBlep(ph2, dt2) - polyBlep((ph2 - d2 + 1) % 1, dt2);
        s = p1 * 0.62 + p2 * 0.38;
      } else if (isBass) {
        s = p1 * 0.65 + 0.45 * Math.sin(2 * Math.PI * ph1);
      } else {
        s = p1;
      }
      lpf += baseCutoff * (s - lpf);
      s = isBass ? lpf * 0.9 : (s * 0.55 + lpf * 0.45);
    }

    const sample = s * gain * env;
    const idx = i0 + j;
    busL[idx] += sample * pL;
    busR[idx] += sample * pR;
    if (delAmt > 0) {
      sendDelL[idx] += sample * delAmt * dpL;
      sendDelR[idx] += sample * delAmt * dpR;
    }
    if (revAmt > 0 || chorusSend > 0) {
      const rGain = revAmt + chorusSend * 0.35;
      sendRevL[idx] += sample * rGain * pL;
      sendRevR[idx] += sample * rGain * pR;
    }
  }
}

function addDrumHit(drumL, drumR, revL, revR, delL, delR, kickEnvBus, n) {
  const i0 = Math.floor(n.startSec * SR);
  if (i0 >= drumL.length) return;
  const note = n.note;
  const velGain = (n.vel / 127);

  if (note === 35 || note === 36) {
    // 808/909 Punchy Kick + mark sidechain envelope impulse
    const len = Math.floor(0.36 * SR);
    let ph = 0;
    const g = velGain * 0.92;
    if (i0 < kickEnvBus.length) kickEnvBus[i0] = Math.max(kickEnvBus[i0], velGain);
    for (let j = 0; j < len && i0 + j < drumL.length; j++) {
      const t = j / SR;
      const f = 49 + 145 * Math.exp(-t * 34);
      ph += (2 * Math.PI * f) / SR;
      const body = Math.sin(ph) * Math.exp(-t * 9.5);
      const click = (rand() * 2 - 1) * Math.exp(-t * 140) * 0.32;
      const s = Math.tanh((body + click) * 1.15) * g;
      drumL[i0 + j] += s;
      drumR[i0 + j] += s;
    }
  } else if (note === 38 || note === 40 || note === 37) {
    // Studio Snare / Ghost / Rim
    const isRim = note === 37;
    const isGhost = velGain < 0.6;
    const len = Math.floor((isRim ? 0.08 : isGhost ? 0.12 : 0.22) * SR);
    const g = velGain * (isRim ? 0.45 : isGhost ? 0.36 : 0.62);
    let phA = 0, phB = 0, hp = 0, lp = 0, prevNz = 0;
    const pan = isRim ? -0.18 : 0.04;
    const [pL, pR] = panG(pan);
    for (let j = 0; j < len && i0 + j < drumL.length; j++) {
      const t = j / SR;
      phA += (2 * Math.PI * (isRim ? 460 : 185)) / SR;
      phB += (2 * Math.PI * (isRim ? 720 : 320)) / SR;
      const tone = (Math.sin(phA) + 0.45 * Math.sin(phB)) * Math.exp(-t * (isRim ? 42 : 24));
      const nz = rand() * 2 - 1;
      hp = 0.86 * (hp + nz - prevNz);
      prevNz = nz;
      lp += 0.45 * (hp - lp);
      const wire = isRim ? 0 : lp * Math.exp(-t * (isGhost ? 22 : 14));
      const s = (tone * 0.45 + wire * 0.85) * g;
      const idx = i0 + j;
      drumL[idx] += s * pL;
      drumR[idx] += s * pR;
      if (!isGhost) {
        revL[idx] += s * 0.22 * pL;
        revR[idx] += s * 0.22 * pR;
        delL[idx] += s * 0.06 * pR;
        delR[idx] += s * 0.06 * pL;
      }
    }
  } else {
    // Metallic 6-ratio 808 Closed/Open Hat & Perc
    const isOpen = note === 46 || note === 49 || note === 57;
    const len = Math.floor((isOpen ? 0.34 : 0.065) * SR);
    const g = velGain * (isOpen ? 0.26 : 0.20);
    const ratios = [263, 400, 421, 474, 587, 845];
    const phases = new Float64Array(6);
    let hp = 0, prev = 0;
    const pan = note === 42 ? 0.22 : isOpen ? -0.25 : 0.14;
    const [pL, pR] = panG(pan);
    for (let j = 0; j < len && i0 + j < drumL.length; j++) {
      const t = j / SR;
      let metal = 0;
      for (let k = 0; k < 6; k++) {
        phases[k] = (phases[k] + ratios[k] / SR) % 1;
        metal += phases[k] < 0.5 ? 1 : -1;
      }
      metal = (metal / 6) * 0.65 + (rand() * 2 - 1) * 0.35;
      hp = 0.82 * (hp + metal - prev);
      prev = metal;
      const s = hp * Math.exp(-t * (isOpen ? 9.5 : 52)) * g;
      const idx = i0 + j;
      drumL[idx] += s * pL;
      drumR[idx] += s * pR;
      if (isOpen) {
        revL[idx] += s * 0.18;
        revR[idx] += s * 0.18;
      }
    }
  }
}

// ---------------- Stereo Wet FX Processing (Chorus, Ping-Pong Dub Delay, Freeverb) ----------------
function applyStereoChorus(L, R, rateHz = 0.44, mix = 0.28) {
  const maxDelay = Math.floor(0.03 * SR);
  const outL = new Float32Array(L.length);
  const outR = new Float32Array(R.length);
  const base = Math.floor(0.011 * SR);
  const depth = Math.floor(0.005 * SR);
  for (let i = 0; i < L.length; i++) {
    const t = i / SR;
    const dL = base + depth * Math.sin(2 * Math.PI * rateHz * t);
    const dR = base + depth * Math.sin(2 * Math.PI * (rateHz * 1.13) * t + 1.9);
    const idxL = i - dL;
    const idxR = i - dR;
    const wL = idxL >= 1 && idxL < L.length - 1 ? L[Math.floor(idxL)] : 0;
    const wR = idxR >= 1 && idxR < R.length - 1 ? R[Math.floor(idxR)] : 0;
    outL[i] = L[i] * (1 - mix * 0.4) + wR * mix;
    outR[i] = R[i] * (1 - mix * 0.4) + wL * mix;
  }
  return [outL, outR];
}

function applyPingPongDelay(inL, inR, bpm) {
  const beatSamples = Math.floor((60 / Math.max(60, bpm)) * SR);
  const delSamplesL = Math.max(100, Math.floor(beatSamples * 0.75)); // dotted 8th
  const delSamplesR = Math.max(100, beatSamples); // quarter note
  const bufL = new Float64Array(delSamplesL);
  const bufR = new Float64Array(delSamplesR);
  const outL = new Float32Array(inL.length);
  const outR = new Float32Array(inR.length);
  let pL = 0, pR = 0;
  let lpfL = 0, lpfR = 0, hpfL = 0, hpfR = 0, prevL = 0, prevR = 0;
  const fb = 0.27;
  for (let i = 0; i < inL.length; i++) {
    const tapL = bufL[pL];
    const tapR = bufR[pR];
    // Warm analog dub filter in feedback loop
    lpfL += 0.35 * (tapL - lpfL);
    lpfR += 0.35 * (tapR - lpfR);
    hpfL = 0.97 * (hpfL + lpfL - prevL); prevL = lpfL;
    hpfR = 0.97 * (hpfR + lpfR - prevR); prevR = lpfR;

    bufL[pL] = inL[i] + hpfR * fb;
    bufR[pR] = inR[i] + hpfL * fb;
    pL = (pL + 1) % delSamplesL;
    pR = (pR + 1) % delSamplesR;
    outL[i] = tapL;
    outR[i] = tapR;
  }
  return [outL, outR];
}

function applyFreeverb(inL, inR, roomSize = 0.78, damp = 0.38) {
  const N = inL.length;
  const combLens = [1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617].map((x) => Math.round((x * SR) / 44100));
  const apLens = [556, 441, 341, 225].map((x) => Math.round((x * SR) / 44100));
  const spread = 23;
  const preDelay = Math.floor(0.018 * SR);

  const combsL = combLens.map((len) => ({ buf: new Float64Array(len), len, idx: 0, store: 0 }));
  const combsR = combLens.map((len) => ({ buf: new Float64Array(len + spread), len: len + spread, idx: 0, store: 0 }));
  const apsL = apLens.map((len) => ({ buf: new Float64Array(len), len, idx: 0 }));
  const apsR = apLens.map((len) => ({ buf: new Float64Array(len + spread), len: len + spread, idx: 0 }));

  const outL = new Float32Array(N);
  const outR = new Float32Array(N);
  let hpL = 0, hpR = 0, prevL = 0, prevR = 0;

  for (let i = 0; i < N; i++) {
    const srcIdx = i - preDelay;
    const x = srcIdx >= 0 ? (inL[srcIdx] + inR[srcIdx]) * 0.5 : 0;

    let sumL = 0, sumR = 0;
    for (let c = 0; c < combsL.length; c++) {
      const cbL = combsL[c];
      const oL = cbL.buf[cbL.idx];
      cbL.store = oL * (1 - damp) + cbL.store * damp;
      cbL.buf[cbL.idx] = x + cbL.store * roomSize;
      cbL.idx = (cbL.idx + 1) % cbL.len;
      sumL += oL;

      const cbR = combsR[c];
      const oR = cbR.buf[cbR.idx];
      cbR.store = oR * (1 - damp) + cbR.store * damp;
      cbR.buf[cbR.idx] = x + cbR.store * roomSize;
      cbR.idx = (cbR.idx + 1) % cbR.len;
      sumR += oR;
    }

    for (let a = 0; a < apsL.length; a++) {
      const apL = apsL[a];
      const bL = apL.buf[apL.idx];
      const yL = -sumL + bL;
      apL.buf[apL.idx] = sumL + bL * 0.5;
      apL.idx = (apL.idx + 1) % apL.len;
      sumL = yL;

      const apR = apsR[a];
      const bR = apR.buf[apR.idx];
      const yR = -sumR + bR;
      apR.buf[apR.idx] = sumR + bR * 0.5;
      apR.idx = (apR.idx + 1) % apR.len;
      sumR = yR;
    }

    // 240 Hz HPF on reverb return so low end remains punchy
    hpL = 0.969 * (hpL + sumL - prevL); prevL = sumL;
    hpR = 0.969 * (hpR + sumR - prevR); prevR = sumR;
    outL[i] = hpL * 0.055;
    outR[i] = hpR * 0.055;
  }
  return [outL, outR];
}

function writeWav24(filePath, L, R) {
  const n = L.length;
  const dataBytes = n * 6; // 2 channels * 3 bytes (24-bit PCM)
  const buf = Buffer.alloc(44 + dataBytes);
  buf.write('RIFF', 0);
  buf.writeUInt32LE(36 + dataBytes, 4);
  buf.write('WAVE', 8);
  buf.write('fmt ', 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(2, 22);
  buf.writeUInt32LE(SR, 24);
  buf.writeUInt32LE(SR * 6, 28);
  buf.writeUInt16LE(6, 32);
  buf.writeUInt16LE(24, 34);
  buf.write('data', 36);
  buf.writeUInt32LE(dataBytes, 40);

  let off = 44;
  for (let i = 0; i < n; i++) {
    const l = Math.round(clamp(L[i], -0.999999, 0.999999) * 8388607);
    const r = Math.round(clamp(R[i], -0.999999, 0.999999) * 8388607);
    const lv = l < 0 ? l + 0x1000000 : l;
    const rv = r < 0 ? r + 0x1000000 : r;
    buf[off++] = lv & 0xff; buf[off++] = (lv >> 8) & 0xff; buf[off++] = (lv >> 16) & 0xff;
    buf[off++] = rv & 0xff; buf[off++] = (rv >> 8) & 0xff; buf[off++] = (rv >> 16) & 0xff;
  }
  fs.writeFileSync(filePath, buf);
}

// Track mixing table matching Arcade Rat voices
function classifyTrack(name, trkNotes) {
  const low = name.toLowerCase();
  const isDrum = trkNotes.some((x) => x.ch === 9 || x.bank === 127) ||
    /(kick|snare|hat|perc|ghost|open|drum|rim)/.test(low);
  if (isDrum) return { bus: 'drums', role: 'drum', pan: 0, vol: 1.0, del: 0, rev: 0, chorus: 0 };

  if (/bassIntro|acid/.test(name)) return { bus: 'bass', role: 'acid', pan: 0, vol: 0.34, del: 0.08, rev: 0.04, chorus: 0 };
  if (/bass/.test(low)) return { bus: 'bass', role: 'bass', pan: 0, vol: 0.36, del: 0, rev: 0.03, chorus: 0 };
  if (/pad|drone/.test(low)) return { bus: 'pads', role: 'pad', pan: 0.08, vol: 0.16, del: 0.12, rev: 0.55, chorus: 0.65 };
  if (/bellarp/i.test(low)) return { bus: 'melodic', role: 'bellArp', pan: -0.34, vol: 0.18, del: 0.40, rev: 0.42, chorus: 0.45 };
  if (/arphigh/i.test(low)) return { bus: 'melodic', role: 'arpHigh', pan: 0.36, vol: 0.15, del: 0.38, rev: 0.36, chorus: 0.25 };
  if (/arp/.test(low)) return { bus: 'melodic', role: 'arp', pan: -0.26, vol: 0.17, del: 0.32, rev: 0.30, chorus: 0.2 };
  if (/zap/.test(low)) return { bus: 'melodic', role: 'zap', pan: 0.30, vol: 0.19, del: 0.45, rev: 0.35, chorus: 0 };
  if (/chordstab|bridge/.test(low)) return { bus: 'melodic', role: 'chordStab', pan: -0.18, vol: 0.22, del: 0.26, rev: 0.38, chorus: 0.3 };
  if (/highhook/.test(low)) return { bus: 'melodic', role: 'hook', pan: 0.24, vol: 0.20, del: 0.35, rev: 0.38, chorus: 0.2 };
  if (/solo|lead|hook|riff|block|reed|updown/.test(low)) {
    return { bus: 'melodic', role: 'hook', pan: 0.10, vol: 0.24, del: 0.28, rev: 0.34, chorus: 0.15 };
  }
  if (/turn|chorus/.test(low)) {
    return { bus: 'melodic', role: 'chorus', pan: -0.14, vol: 0.20, del: 0.30, rev: 0.36, chorus: 0.25 };
  }
  return { bus: 'melodic', role: 'hook', pan: 0.05, vol: 0.20, del: 0.24, rev: 0.30, chorus: 0 };
}

function main() {
  const manifest = JSON.parse(fs.readFileSync(path.join(MIDI_DIR, 'MANIFEST.json'), 'utf8'));
  const targetIds = process.argv.slice(2);
  const projects = manifest.projects
    .filter((p) => targetIds.length === 0 || targetIds.includes(p.id))
    .sort((a, b) => a.id.localeCompare(b.id));

  for (const proj of projects) {
    const t0 = Date.now();
    const midPath = path.join(MIDI_DIR, proj.midi);
    const chip = /POKEY/i.test(proj.synth) ? 'pokey' : /FM/i.test(proj.synth) ? 'fm' : 'ay8910';
    const midi = parseMidi(midPath);
    const totalSamples = Math.ceil((Math.max(proj.duration || 0, midi.maxEndSec) + 2.8) * SR);

    const drumL = new Float32Array(totalSamples), drumR = new Float32Array(totalSamples);
    const bassL = new Float32Array(totalSamples), bassR = new Float32Array(totalSamples);
    const melL = new Float32Array(totalSamples), melR = new Float32Array(totalSamples);
    const padL = new Float32Array(totalSamples), padR = new Float32Array(totalSamples);
    const delInL = new Float32Array(totalSamples), delInR = new Float32Array(totalSamples);
    const revInL = new Float32Array(totalSamples), revInR = new Float32Array(totalSamples);
    const kickImp = new Float32Array(totalSamples);

    let noteTotal = 0;
    for (const trk of midi.tracks) {
      const cfg = classifyTrack(trk.trackName, trk.notes);
      noteTotal += trk.notes.length;
      if (cfg.bus === 'drums') {
        for (const n of trk.notes) {
          addDrumHit(drumL, drumR, revInL, revInR, delInL, delInR, kickImp, n);
        }
      } else {
        const bL = cfg.bus === 'bass' ? bassL : cfg.bus === 'pads' ? padL : melL;
        const bR = cfg.bus === 'bass' ? bassR : cfg.bus === 'pads' ? padR : melR;
        for (const n of trk.notes) {
          addTonalVoice(bL, bR, delInL, delInR, revInL, revInR, n, chip, cfg.role, cfg.pan, cfg.vol, cfg.del, cfg.rev, cfg.chorus);
        }
      }
    }

    // Chorus on pad bus + wet sends
    const [chPadL, chPadR] = applyStereoChorus(padL, padR, 0.44, 0.36);
    const [delOutL, delOutR] = applyPingPongDelay(delInL, delInR, midi.bpm || proj.bpm);
    const [revOutL, revOutR] = applyFreeverb(revInL, revInR, 0.79, 0.38);

    // Mix bus with kick-triggered sidechain ducking on bass & pads + warm soft glue
    const mixL = new Float32Array(totalSamples);
    const mixR = new Float32Array(totalSamples);
    let duckEnv = 0;
    const scRel = Math.exp(-1 / (0.115 * SR));
    for (let i = 0; i < totalSamples; i++) {
      if (kickImp[i] > duckEnv) duckEnv = kickImp[i];
      else duckEnv *= scRel;
      const scGainBass = 1 - duckEnv * 0.28;
      const scGainPad = 1 - duckEnv * 0.32;

      const sL = drumL[i] * 0.78 + bassL[i] * scGainBass + melL[i] * 0.74 + chPadL[i] * scGainPad + delOutL[i] * 0.42 + revOutL[i] * 0.85;
      const sR = drumR[i] * 0.78 + bassR[i] * scGainBass + melR[i] * 0.74 + chPadR[i] * scGainPad + delOutR[i] * 0.42 + revOutR[i] * 0.85;
      mixL[i] = Math.tanh(sL * 0.72) * 0.72;
      mixR[i] = Math.tanh(sR * 0.72) * 0.72;
    }

    const outWav = path.join(OUT_DIR, `${proj.id}_raw.wav`);
    writeWav24(outWav, mixL, mixR);
    console.log(
      `✓ Rendered ${proj.id}_raw.wav | engine=${chip} | bpm=${midi.bpm} | notes=${noteTotal} | dur=${(totalSamples / SR).toFixed(2)}s (${Date.now() - t0}ms)`
    );
  }
}

if (require.main === module) {
  main();
} else {
  module.exports = {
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
  };
}
