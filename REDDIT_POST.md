# Reddit Post: r/MVaveFM1

**URL:** https://www.reddit.com/r/MVaveFM1/comments/1xrsqhw/custom_firmware_release_arcade_rat_v10_8_classic/

---

### Post Title:
[Release v2.0] ARCADE RAT v2.0 — 8 Bare-Metal Arcade Cores, 5-Chip Synth, 14-Song MIDI Jukebox & New 60fps Walkthrough (M-VAVE FM-1)

---

### Post Body / Content:

Hey everyone on r/MVaveFM1!

I've just released **ARCADE RAT v2.0**, an open-source bare-metal custom firmware and retro sound workstation for the M-VAVE FM-1 pocket FM synth — now with a new **5:45 60fps Walkthrough**, **44s YouTube Short**, **14-song multi-section MIDI Jukebox**, **108 pure synthesized SFX pads**, and **25/25 automated QA verification**:

* **🎬 Watch the v2.0 Showcase Videos:**
  * **Full 5:45 1080p60 Walkthrough (with Raw 5-Chip Audio & Dry-to-Wet Studio A/B):** https://youtu.be/3WmxpW_otCM
  * **44s YouTube Short:** https://youtube.com/shorts/_WybvUvVwuI
* **Precompiled `.fwsc` Firmware (`FM-1_8000014`, 479,796 bytes):**
  * **GitHub Release v2.0.0 Download:** https://github.com/jonludwig1234/stack-trace-arcade-rat-fm1/releases/download/v2.0.0/arcade_rat_fm1.fwsc
  * **GitHub Pages Direct Download:** https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/arcade_rat_fm1.fwsc
  * **SHA-256 Checksum (`a503dd43d03738fd4b57197233799ade7d7beae349cb2011f2ce13c256e9fa6b`):** https://github.com/jonludwig1234/stack-trace-arcade-rat-fm1/releases/download/v2.0.0/SHA256SUMS.txt
* **Live in Your Browser (GitHub Pages):**
  * **Landing Page & Downloads:** https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/
  * **Live Web Simulator (Playable in Browser):** https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/web/fm1_pacman_preview.html
  * **WebMIDI Configurator & 8-Slot Builder:** https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/web/configurator.html
* **GitHub Repository & Release v2.0.0:**
  * **Repository:** https://github.com/jonludwig1234/stack-trace-arcade-rat-fm1
  * **Release v2.0.0:** https://github.com/jonludwig1234/stack-trace-arcade-rat-fm1/releases/tag/v2.0.0

---

### 🛡️ Dual-Hardware Compatibility (Old & New FM-1 Units):
* **Verified on Old Units (Rev 1 / Batch 1):** Puya P25Q80H (`0x856014`, 1 MiB).
* **Verified on New Units (Rev 2 / Autumn 2026 Batch with logo):** UCUN UC25HQ80 (`0xB36014`, 1 MiB).
* **Fixes the Dreaded Save Bug:** If you've tried other custom firmwares on a newer FM-1 and ran into failed saves or wiped patches, it was due to locked status register bits (`BP0..BP4`) and hardcoded chip IDs. Arcade Rat includes dynamic JEDEC probing and automatic status register unprotect (`WRSR 0x00 0x00`) so NVRAM high-scores and presets persist reliably across power cycles on both revisions!

---

### What's Inside:

1. **8 Playable Classic Arcade Engines (Bare-Metal Z80 / Sound Hardware Emulation):**
   - **Pac-Man (1980 Namco):** Z80 CPU + Namco 3-voice custom wavetable WSG.
   - **Crazy Climber (1980 Nichibutsu):** Dual AY-3-8910 PSG sound generator.
   - **Galaga (1981 Namco):** Dual Z80 + 3-voice WSG + discrete explosion noise.
   - **Donkey Kong (1981 Nintendo):** Intel 8035 microcontroller + 7-bit DAC.
   - **Frogger (1981 Konami):** Dual AY-3-8910 PSG + 10-channel polyphony.
   - **Asteroids (1979 Atari):** Vector state engine + discrete POKEY thrust & explosions.
   - **Tempest (1981 Atari):** Color vector engine + dual POKEY frequency sweeps.
   - **Gyruss (1983 Konami):** 5x AY-3-8910 stereo PSG baroque counterpoint engine.

2. **5-Engine Hardware Synth Studio:**
   - **Namco 3-Voice WSG:** 32-step 4-bit PROM wavetable synthesis with sub-oscillator.
   - **GI AY-3-8910 PSG:** Detuned dual-square waveforms with 60Hz chiptune chord arpeggios.
   - **Atari POKEY:** Polynomial noise & FM distortion counter leads.
   - **Nintendo 2A03 APU / DAC:** Sub-octave triangle & 7-bit pulse leads.
   - **M-VAVE 6-Operator FM:** 32-algorithm DX7-compatible FM synthesis with shimmer chorus.
   - **Real-Time DSP Rack:** 24dB/oct resonant ladder low-pass filter, 340ms tape delay, and harmonic feedback control.

3. **16-Step Multi-Chip Tracker:**
   - 4-channel pattern sequencer running across all sound chips simultaneously.
   - 8 factory patterns including *Arcade Rat Theme*, *Pac-Mania Dub*, *Gyruss Speed Run*, *Cyber Labyrinth*, and Bach's *Toccata in D Minor*.

4. **108-Key Arcade SFX Soundboard:**
   - 4 master banks with 27 silicone keys each (Golden Age, Nintendo 8-Bit, Atari Vector/Williams, Konami/Sega FM).

5. **14-Song Multi-Section MIDI Jukebox:**
   - 5 classic chip showcases plus 9 full multi-section MIDI arrangements led by *Silicon Overture* (`142` BPM, 10 sections).
   - Note-for-note live WebAudio SMF-1 playback paired with 320k wet studio MP3 renders.

6. **Live Web Simulator, Configurator & Build Tooling:**
   - Preview everything immediately via the hosted **Web Simulator** or customize ROM slots with the **WebMIDI Configurator**.
   - Full local/CI verification via root `Makefile` (`make clean && make all`), AC791N CRC16-preserving `tools/rom_patcher.py`, and **25/25 Master Firmware QA** batteries.

---

### How to Flash & Hardware Controls:
Compatible with **M-Flasher**, the official `M-UPGRADE` tool, and our hosted **WebMIDI Configurator** (`arcade_rat_fm1.fwsc`, identity `FM-1_8000014`):
1. Hold the first rotary encoder while plugging in USB-C to enter download mode.
2. Flash `arcade_rat_fm1.fwsc` using `m-flasher flash arcade_rat_fm1.fwsc` or `M-UPGRADE`.
3. **On-Device Mode Toggle:** Hold **REC + MUTE** (`0x09`) simultaneously on the FM-1 hardware to switch between **Arcade / 5-Chip Synth Mode** and stock **FM-1 Groovebox Mode**.

Feedback, feature suggestions, and bug reports are welcome on GitHub!
