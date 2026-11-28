#!/usr/bin/env python3
"""
Broadcast-Grade 60 fps YouTube Compositor & Packaging Generator (Arcade Rat v2.0):
  1. /home/jon/projects/fm1-pacman/youtube_release/01_arcade_rat_fm1_youtube_walkthrough_1080p60.mp4
     - 1920x1080 @ 60 fps, 345.00s (5:45), 10 chapters
     - Dense high-visibility timed captions (74 beats), transitions (slide/wipe/flash/glitch),
       animated chapter bumpers, UI spotlight reticles, Ken Burns drift, VHS Rewind FX,
       RGB chromatic Glitch FX, DRY->WET studio laser wipe, peak-hold FFT & glow oscilloscope.
  2. /home/jon/projects/fm1-pacman/youtube_release/02_arcade_rat_fm1_youtube_short_1080x1920_60fps.mp4
     - 1080x1920 @ 60 fps, 44.00s @ 142 BPM, Safe-Zone verified
     - Word-highlighted kinetic stroke captions, beat-locked punch transitions, scene FX.
  3. /home/jon/projects/fm1-pacman/youtube_release/03_youtube_thumbnail_1280x720.png (+ squint test)
  4. /home/jon/projects/fm1-pacman/youtube_release/YOUTUBE_METADATA.md
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

TMP_DIR = Path("/tmp/fm1_yt_build")
CAP_DIR = TMP_DIR / "capture"
PARTS_DIR = TMP_DIR / "parts"
QA_DIR = TMP_DIR / "qa_frames"
OUT_DIR = Path("/home/jon/projects/fm1-pacman/youtube_release")

FFMPEG = "/home/jon/.local/bin/ffmpeg" if os.path.exists("/home/jon/.local/bin/ffmpeg") else "/usr/bin/ffmpeg"
FFPROBE = "/usr/bin/ffprobe"

FONT_SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SANS_COND = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
FONT_SANS_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

FPS = 60
TRANS_DUR = 0.45

# High-contrast broadcast palette
BG_DARK = (8, 11, 19)
PANEL_BG = (15, 20, 32)
CYAN = (0, 229, 255)
AMBER = (255, 184, 28)
GREEN = (46, 224, 122)
MAGENTA = (243, 104, 224)
RED = (255, 82, 82)
WHITE = (255, 255, 255)
TEXT_PRI = (248, 251, 255)
TEXT_BRIGHT_SUB = (214, 232, 252)
TEXT_MUT = (152, 174, 198)

WALKTHROUGH_CHAPTERS = [
    (0.0, 8.0, "00:00", "Cold Open: A Pocket Synth Running Bare-Metal Z80"),
    (8.0, 32.0, "00:08", "What's Inside Arcade Rat v2.0"),
    (32.0, 85.0, "00:32", "Golden Age Arcade Engines (Pac-Man, Galaga, DK, Frogger)"),
    (85.0, 125.0, "01:25", "Vector & Twin-Stick Engines (Asteroids, Tempest, Gyruss, Climber)"),
    (125.0, 165.0, "02:05", "Rewind Time Machine & Live RAM Circuit-Bending"),
    (165.0, 215.0, "02:45", "5-Chip Live Synth & 16-Step Chiptune Tracker (Raw Audio)"),
    (215.0, 265.0, "03:35", "14-Song Multi-Section Jukebox & Silicon Overture Dry->Wet A/B"),
    (265.0, 290.0, "04:25", "4-Bank Arcade Soundboard (108 Hardware SFX Pads)"),
    (290.0, 330.0, "04:50", "Browser Firmware Configurator & Dual-Hardware Flash"),
    (330.0, 345.0, "05:30", "Try It Live in Your Browser (Free & Open Source)"),
]

SHORT_CH_TITLES = [
    "Cold Open: Z80 Pocket Synth",
    "Arcade Rat v2.0 Overview",
    "Golden Age Arcade Cores",
    "Vector & Twin-Stick Cores",
    "Rewind & Z80 RAM Glitch",
    "5-Chip Synth & Tracker",
    "14-Song MIDI Jukebox",
    "4-Bank 108-Pad Soundboard",
    "Configurator & Dual-Flash",
    "Open-Source Live Demo",
]

# Seg tuple:
# (t0, t1, ui_name, crt_clip, layout_mode, engine_badge, ch_idx, zoom_label, transition, callout, fx_mode)
# callout = (x1440, y900, w1440, h900, label_txt) or None
WT_SEGMENTS = [
    (0.0, 4.0, "ui_splash", "boot", "split_crt", "BOOT + 6-OP FM CHORUS", 0, "COLD BOOT BIOS",
     "flash_pop", (505, 190, 260, 260, "240x240 RGB565 IPS"), "boot"),
    (4.0, 8.0, "ui_arcade_pacman", "pacman", "split_crt", "WET 6-OP FM CHORUS", 0, "Z80 PAC-MAN LIVE",
     "flash_pop", (505, 255, 260, 260, "REAL Z80 CPU CORE"), None),

    (8.0, 18.0, "ui_landing", None, "full_ui", "FM-1 SUITE OVERVIEW", 1, "PROJECT HUB v2.0",
     "crossfade", (280, 510, 880, 150, "WEB SIM + .FWSC + CONFIGURATOR"), "ken_burns_in"),
    (18.0, 25.0, "ui_juke_chorus", "juke_overture", "split_crt", "SILICON OVERTURE · 142 BPM", 1, "MULTI-SECTION JUKEBOX",
     "wipe_diag", (225, 195, 960, 72, "10-SECTION ARRANGEMENT"), None),
    (25.0, 32.0, "ui_configurator_1", None, "full_ui", "FIRMWARE CONFIGURATOR", 1, "BROWSER CONFIGURATOR",
     "slide_left", (120, 260, 1180, 310, "8 CUSTOMIZABLE ROM SLOTS"), "ken_burns_pan"),

    (32.0, 45.0, "ui_arcade_pacman", "pacman", "split_crt", "AY-3-8910 + NAMCO WSG SFX", 2, "PAC-MAN · NAMCO WSG",
     "crossfade", (505, 255, 260, 260, "4-BIT WAVETABLE WSG"), None),
    (45.0, 58.0, "ui_arcade_galaga", "galaga", "split_crt", "AY-3-8910 + TWIN LASER SFX", 2, "GALAGA · TWIN LASER",
     "slide_left", (225, 128, 976, 52, "GAME SELECTOR BAR (8 CORES)"), None),
    (58.0, 71.0, "ui_arcade_dkong", "dkong", "split_crt", "AY-3-8910 + JUMP SWEEP SFX", 2, "DONKEY KONG · 8035",
     "wipe_diag", (225, 836, 976, 54, "FOCUS-SAFE SPACE JUMP DECK"), None),
    (71.0, 85.0, "ui_arcade_frogger", "frogger", "split_crt", "AY-3-8910 + HOP CHIRPS", 2, "FROGGER · GRID HOP",
     "slide_left", (505, 255, 260, 260, "DUAL AY-3-8910 PSG"), None),

    (85.0, 95.0, "ui_arcade_asteroids", "asteroids", "split_crt", "POKEY / AY VECTOR + PEW SFX", 3, "ASTEROIDS · VECTOR",
     "crossfade", (505, 255, 260, 260, "360-DEG VECTOR INERTIA"), None),
    (95.0, 105.0, "ui_arcade_tempest", "tempest", "split_crt", "ATARI POKEY VECTOR LASER", 3, "TEMPEST · POKEY",
     "wipe_diag", (280, 270, 200, 115, "ENCODER SPINNER CONTROL"), None),
    (105.0, 115.0, "ui_arcade_gyruss", "gyruss", "split_crt", "5x AY-3-8910 SYMPHONY", 3, "GYRUSS · 5x AY",
     "slide_left", (505, 255, 260, 260, "15-VOICE BAROQUE PSG"), None),
    (115.0, 125.0, "ui_arcade_cclimber", "cclimber", "split_crt", "DUAL-STICK FM-1 CLIMB", 3, "TWIN-STICK CLIMBER",
     "wipe_diag", (255, 565, 910, 215, "W/S LEFT + ARROWS RIGHT"), None),

    (125.0, 141.0, "ui_rewind", "rewind", "split_crt", "LIVE TAPE REWIND BUFFER", 4, "REWIND TIME MACHINE",
     "glitch_cut", (1076, 405, 84, 68, "HOLD [REC / REWIND]"), "rewind"),
    (141.0, 155.0, "ui_glitch", "glitch", "split_crt", "Z80 RAM CIRCUIT BENDER", 4, "RAM GLITCH BENDER",
     "glitch_cut", (1014, 336, 84, 68, "TAP [EDIT / GLITCH]"), "glitch"),
    (155.0, 165.0, "ui_zoom_pacman", "pacman", "split_crt", "SLAM BACK ON THE BEAT", 4, "2X CRT ZOOM (Z/ESC)",
     "flash_pop", (390, 124, 646, 650, "PIXEL-CRISP 2X ZOOM"), None),

    (165.0, 173.5, "ui_synth_0", "synth_0", "split_crt", "RAW CHIP: NAMCO WSG", 5, "NAMCO WSG · RAW",
     "crossfade", (255, 625, 910, 215, "27 VELOCITY-SENSITIVE KEYS"), None),
    (173.5, 182.0, "ui_synth_1", "synth_1", "split_crt", "RAW CHIP: AY-3-8910 x5", 5, "AY-3-8910 · RAW",
     "slide_left", (760, 326, 402, 126, "4 ROTARY DSP ENCODERS"), None),
    (182.0, 190.5, "ui_synth_2", "synth_2", "split_crt", "RAW CHIP: ATARI POKEY", 5, "ATARI POKEY · RAW",
     "wipe_diag", (505, 324, 260, 245, "LIVE OSCILLOSCOPE CRT"), None),
    (190.5, 199.0, "ui_synth_3", "synth_3", "split_crt", "RAW CHIP: NINTENDO 2A03", 5, "2A03 DAC · RAW",
     "slide_left", (505, 324, 260, 245, "PULSE + TRIANGLE BASS"), None),
    (199.0, 207.5, "ui_synth_4", "synth_4", "split_crt", "RAW CHIP: M-VAVE 6-OP FM", 5, "6-OP FM · RAW",
     "wipe_diag", (760, 326, 402, 126, "LPF CUTOFF + TAPE DELAY"), None),
    (207.5, 215.0, "ui_tracker", "tracker", "split_crt", "16-STEP HARDWARE TRACKER", 5, "16-STEP TRACKER",
     "slide_left", (225, 12, 976, 265, "16-STEP MULTI-CHIP GRID"), None),

    (215.0, 228.0, "ui_juke_intro", "juke_overture", "split_crt", "DRY LIVE SMF SEQUENCER", 6, "INTRO · 14-SONG JUKEBOX",
     "crossfade", (225, 35, 976, 120, "14 TRACKS + FULL .MID EXPORT"), None),
    (228.0, 242.0, "ui_juke_bridge", "juke_overture", "split_crt", "DRY BRIDGE (PRE-FX A/B)", 6, "SECTION JUMP -> BRIDGE",
     "wipe_diag", (225, 188, 976, 68, "10 INSTANT SECTION PILLS"), None),
    (242.0, 265.0, "ui_juke_final", "juke_overture", "split_crt", "WET STUDIO MASTER (-14 LUFS)", 6, "FINAL CHORUS · WET MASTER",
     "flash_pop", (225, 250, 480, 42, "320K WET MASTER STREAMING"), "wet_switch"),

    (265.0, 278.0, "ui_sfx_bank1", "sfx", "split_crt", "BANKS 1-2 · GOLDEN + NES", 7, "SFX BANKS 1-2 · GOLDEN/NES",
     "crossfade", (225, 10, 976, 275, "4 BANKS x 27 HARDWARE PADS"), None),
    (278.0, 290.0, "ui_sfx_bank3", "sfx_bank3", "split_crt", "BANKS 3-4 · VECTOR + FM", 7, "SFX BANKS 3-4 · VECTOR/FM",
     "slide_left", (225, 12, 976, 60, "BANK 3: ATARI VECTOR & SCI-FI"), None),

    (290.0, 310.0, "ui_configurator_1", None, "full_ui", "SLOT + MAPPING CONFIGURATOR", 8, "8 VERIFIED SLOTS",
     "crossfade", (110, 140, 740, 320, "DRAG-FREE SLOT CUSTOMIZER"), "ken_burns_in"),
    (310.0, 330.0, "ui_configurator_2", None, "full_ui", "DUAL-FLASH + CRC32 NVRAM", 8, ".FWSC FIRMWARE EXPORT",
     "wipe_diag", (920, 465, 360, 78, "REV1 PUYA + REV2 UCUN .FWSC"), "ken_burns_pan"),

    (330.0, 345.0, "ui_tour", "tour", "split_crt", "SILICON OVERTURE OUTRO", 9, "FREE WEB DEMO + FIRMWARE",
     "flash_pop", (505, 190, 260, 260, "ATTRACT TOUR · ALL 8 CORES"), None),
]

# Dense high-visibility captions (~74 beats across 345.0s, 3.5-5.5s each)
# Tuple: (t0, t1, tag_badge, headline, detail, accent_color)
WT_CAPTIONS = [
    (0.0, 4.0, "COLD BOOT", "8 ARCADE CORES ON ONE POCKET FM SYNTH",
     "Bare-metal Z80 emulation + authentic chiptune synthesis running on M-VAVE FM-1 silicon", CYAN),
    (4.0, 8.0, "6-OP FM DROP", "NO EMULATOR PLUGINS. REAL Z80 OPCODES IN C.",
     "240x240 RGB565 IPS band renderer + 60Hz WebAudio workbench synced with real firmware", AMBER),

    (8.0, 13.0, "SUITE HUB", "ONE OPEN WORKSPACE: PLAY, COMPOSE & FLASH",
     "Portal links directly to Live Simulator (60fps), Firmware Configurator & .FWSC binary", CYAN),
    (13.0, 18.0, "ZERO INSTALL", "RUNS IN ANY BROWSER — AND FLASHES VIA USB-C",
     "WebUSB / m-flasher ready image · verified on both Rev 1 Puya & Rev 2 UCUN flash chips", GREEN),
    (18.0, 25.0, "NEW IN V2.0", "ARCADE · SYNTH · TRACKER · 14-SONG JUKEBOX · 108 SFX",
     "Note-for-note SMF-1 MIDI sequencer paired with studio-mastered -14 LUFS wet MP3 tracks", AMBER),
    (25.0, 32.0, "CONFIGURATOR", "CUSTOMIZE ALL 8 ARCADE SLOTS IN SECONDS",
     "Up next: Golden Age classics, Vector cores, Tape Rewind, RAM Glitch & A/B Dry->Wet test", CYAN),

    (32.0, 38.5, "1 / 8 · PAC-MAN", "NAMCO 1980 — AUTHENTIC Z80 + NAMCO 3-VOICE WSG",
     "Original ghost scattering AI, 4-bit PROM wavetable siren & live pellet dot tracking", AMBER),
    (38.5, 45.0, "CRT & SOUND", "TOGGLE 2X CRT ZOOM (Z) + REAL WAKA-WAKA CHIPS",
     "All 3 Namco wavetable channels mix cleanly at 44.1kHz with zero frame drops", CYAN),
    (45.0, 51.5, "2 / 8 · GALAGA", "NAMCO 1981 — CHALLENGING STAGES & TWIN FIGHTERS",
     "Scrolling hardware starfield, capture tractor beams & dual-laser polyphonic bursts", CYAN),
    (51.5, 58.0, "DUAL-BUS DSP", "DYNAMIC SPRITE EXPLOSIONS + ALIEN DIVE SWEEPS",
     "Mortal mechanics verified: single-hit life decrement + clean invulnerability frames", GREEN),
    (58.0, 64.5, "3 / 8 · DONKEY KONG", "NINTENDO 1981 — 25M GIRDERS & LADDER CLIMB",
     "8035 sound sweeps, barrel rolling trajectories & Pauline Stage Clear progression", AMBER),
    (64.5, 71.0, "FOCUS-SAFE", "SPACEBAR & ENTER STAY LOCKED TO GAMEPLAY ONLY",
     "Zero UI card re-trigger bugs when jumping or hammering across the 6 steel girders", GREEN),
    (71.0, 78.0, "4 / 8 · FROGGER", "KONAMI 1981 — 5-LANE TRAFFIC & MOVING RIVER LOGS",
     "Dual AY-3-8910 chiptune polyphony + pixel-accurate lane hopping & alligator hazards", GREEN),
    (78.0, 85.0, "5 HOME BAYS", "60-SECOND ROUND TIMER + LADY FROG BONUS PICKUP",
     "All 5 home bays award round-clear bonus chimes and step straight into Level 2 speed", CYAN),

    (85.0, 90.0, "5 / 8 · ASTEROIDS", "ATARI VECTOR — 360-DEGREE NEWTONIAN INERTIA DRIFT",
     "Large-to-small rock splitting, flying saucer ambush & discrete dual-tone heartbeat", CYAN),
    (90.0, 95.0, "VECTOR THRUST", "CONTINUOUS AUTO-FIRE + POKEY EXPLOSION NOISE",
     "Smooth vector line glow inside the 240x240 RGB565 CRT viewport at locked 60 fps", AMBER),
    (95.0, 100.0, "6 / 8 · TEMPEST", "ATARI VECTOR TUBE SHOOTER WITH ENCODER SPINNER",
     "Map FM-1 rotary knob directly to lane movement for arcade spinner accuracy", MAGENTA),
    (100.0, 105.0, "SUPERZAPPER", "ATARI POKEY FREQUENCY SWEEPS & TUBE WARP",
     "Clearing all tube enemies triggers high-voltage zapper sweep and warps to next level", CYAN),
    (105.0, 110.0, "7 / 8 · GYRUSS", "KONAMI 1983 — 5x AY-3-8910 BAROQUE COUNTERPOINT",
     "15-voice chiptune arrangement of Bach's Toccata driving 360-degree polar flight", AMBER),
    (110.0, 115.0, "POLAR ARENA", "WARP COUNTDOWN + PLASMA BOSS FORMATION WAVES",
     "Track your progress through every planet warp sector down to Earth orbit", GREEN),
    (115.0, 120.0, "8 / 8 · CLIMBER", "CRAZY CLIMBER — TRUE TWIN-STICK LEFT/RIGHT ARMS",
     "W / S controls Left Arm · Up / Down controls Right Arm · or tap physical key pairs", AMBER),
    (120.0, 125.0, "FLOOR 50 RESCUE", "DODGE FALLING FLOWERPOTS & CLIMB TO HELICOPTER",
     "Dedicated twin-stick mapping works in both browser simulator and compiled FM-1 firmware", CYAN),

    (125.0, 133.0, "TIME MACHINE", "HOLD [REC / REWIND] TO SCRUB BACK THROUGH HISTORY",
     "Zero-allocation circular ring buffer captures full Z80 + game state frames continuously", MAGENTA),
    (133.0, 141.0, "TAPE SLOMO", "INSTANT DEATH RECOVERY WITHOUT RESTARTING CREDITS",
     "Release the button at any moment to resume live gameplay right before a fatal collision", CYAN),
    (141.0, 148.0, "CIRCUIT BEND", "TAP [EDIT / GLITCH] FOR REAL-TIME Z80 RAM BENDING",
     "Injects controlled register bit-flips & palette corruption like a hardware bend switch", RED),
    (148.0, 155.0, "SAFE RECOVERY", "ZERO CRASHES — ONE TAP RESTORES CLEAN EXECUTION",
     "Experiment with live visual & sonic memory faults while preserving stack safety", GREEN),
    (155.0, 160.0, "2X CRT ZOOM", "PRESS [Z] ANYTIME FOR PIXEL-CRISP FULLSCREEN CRT",
     "Inspect individual Z80 tile sprites and scanline curvature, then press Esc to exit", CYAN),
    (160.0, 165.0, "ON THE BEAT", "NEXT: 100% UNPROCESSED RAW AUDIO FROM ALL 5 CHIPS",
     "No reverb, no delay, no mastering EQ — hear every native oscillator directly", AMBER),

    (165.0, 173.5, "RAW · CHIP 1/5", "NAMCO 3-VOICE WSG — 4-BIT PROM WAVETABLE SYNTH",
     "Dry hardware waveforms with punchy triangle sub-bass and crisp stepped LPF sweeps", AMBER),
    (173.5, 182.0, "RAW · CHIP 2/5", "GI AY-3-8910 x5 — 60HZ CHIPTUNE CHORD ARPEGGIOS",
     "Classic dual-square chiptune vibrato & fast baroque minor-key chord cycling", CYAN),
    (182.0, 190.5, "RAW · CHIP 3/5", "ATARI POKEY — POLYNOMIAL GRITTY SAW + NOISE",
     "Distinctive 1980s vector buzz leads paired with high-pass filtered white-noise percussion", RED),
    (190.5, 199.0, "RAW · CHIP 4/5", "NINTENDO 2A03 APU — SQUARE PULSE + TRIANGLE DAC",
     "NES 25%/50% duty-cycle leads locked to warm pseudo-triangle basslines", GREEN),
    (199.0, 207.5, "RAW · CHIP 5/5", "M-VAVE 6-OPERATOR FM — DX BELLS & SLAP BASS",
     "Real-time FM carrier/modulator transients + 4 rotary encoders (Cutoff, Delay, Feedback, Wave)", MAGENTA),
    (207.5, 215.0, "16-STEP TRACKER", "BUILTIN 4-CHANNEL HARDWARE PATTERN SEQUENCER",
     "8 factory patterns, instant BPM lock, live mute/solo & paused single-step audition", CYAN),

    (215.0, 221.5, "14-SONG JUKEBOX", "5 CLASSIC SHOWCASES + 9 FULL MIDI ARRANGEMENTS",
     "Custom SMF-1 parser drives note-for-note drums, FM bass, arps & leads inside the browser", AMBER),
    (221.5, 228.0, "MULTI-SECTION", "CLICK ANY SONG SECTION PILL FOR ZERO-GAP JUMPS",
     "43 to 191 bars per song · plus instant 1-click .MID download of every arrangement", CYAN),
    (228.0, 235.0, "FLAGSHIP TRACK", "SILICON OVERTURE · 80 BARS · 10 SECTIONS · 3,443 NOTES",
     "Listen to the RAW DRY MIDI arrangement right now before Studio Wet FX engage at 4:02...", AMBER),
    (235.0, 242.0, "DRY PRE-FX A/B", "SAME NOTES · ZERO REVERB OR STEREO CHORUS YET",
     "Stand by for the 04:02 beat drop — switching straight into the -14 LUFS Wet Master!", RED),
    (242.0, 249.0, "WET STUDIO FX!", "STUDIO A/B ENGAGED — CHORUS + DUB DELAY + FREEVERB",
     "Sample-accurate WebAudio engine + 48kHz 320k MP3 streaming match note for note", GREEN),
    (249.0, 257.0, "6-OP + TR-808", "KICK-DUCKED STEREO PADS + FULL-BODY 808/909 DRUMS",
     "Every bass drum transient opens headroom while shimmer chorus widens the 6-Op leads", CYAN),
    (257.0, 265.0, "100% MATCHED", "LIVE SMF SEQUENCER MATCHES WET MP3 NOTE FOR NOTE",
     "Including hi-hats, rides, crashes, fills, and multi-track FM voicings across all 9 tracks", GREEN),

    (265.0, 271.5, "108 SFX PADS", "BANK 1: GOLDEN AGE — PAC-MAN, GALAGA & INVADERS",
     "27 unique synthesized sound formulas mapped directly across the silicone keyboard", AMBER),
    (271.5, 278.0, "BANK 2 · NINTENDO", "BANK 2: NES 2A03 & DONKEY KONG HARDWARE SFX",
     "Zero external voice samples — 100% pure WebAudio oscillators, envelopes & noise filters", CYAN),
    (278.0, 284.0, "BANK 3 · VECTOR", "BANK 3: ATARI VECTOR & SCI-FI POKEY SYNTH BURSTS",
     "Laser zaps, asteroid explosions, saucer warbles & polygon tube discharges on command", MAGENTA),
    (284.0, 290.0, "BANK 4 · KONAMI FM", "BANK 4: KONAMI DUAL AY-3-8910 & SEGA YM2151 FM",
     "Tap physical keys 1-27 or QWERTY pads live during any track for instant arcade accents", GREEN),

    (290.0, 300.0, "WEB CONFIGURATOR", "NO COMPILER NEEDED FOR SLOT & CONTROL TUNING",
     "Arrange all 8 verified ROM slots inside 1,024 KB Flash with live headroom telemetry", CYAN),
    (300.0, 310.0, "CUSTOM MAPPING", "ASSIGN SPINNER KNOB, TWIN-STICK KEYS & SCANLINES",
     "Configure D-Pad octaves, Tempest rotary gain & dub delay send per hardware unit", AMBER),
    (310.0, 320.0, "DUAL-FLASH SAFE", "VERIFIED ON OLD REV 1 (PUYA) & NEW REV 2 (UCUN)",
     "Auto-clears UC25HQ80 factory block-protect bits (BP0..BP4) so NVRAM saves never fail", GREEN),
    (320.0, 330.0, ".FWSC EXPORT", "ATOMIC DUAL-SLOT CRC32 NVRAM + 1-CLICK .FWSC",
     "Download compiled arcade_rat_fm1.fwsc (479 KB) or export C headers for PI32v2 builds", CYAN),

    (330.0, 337.5, "FREE & OPEN SOURCE", "8 GAMES, 5 CHIPS & 14 SONGS IN YOUR BROWSER",
     "Zero signup, zero bloat — works offline from one HTML file or live on GitHub Pages", GREEN),
    (337.5, 345.0, "ARCADE RAT V2.0", "GITHUB REPO, .FWSC BINARY & 9 MIDI TRACKS BELOW",
     "Thank you for watching — subscribe for more bare-metal synth firmware & chiptunes!", AMBER),
]

# Beat-locked YouTube Short storyboard (44.00s @ 142 BPM = 0.4225s/beat)
SHORT_SEGMENTS = [
    (0.0, 3.38, "ui_splash", "boot", "chassis", "142 BPM · HOOK BUILD", "THIS POCKET FM SYNTH", "RUNS BARE-METAL PAC-MAN"),
    (3.38, 4.70, "ui_arcade_pacman", "pacman", "crt_hero", "CHORUS DROP · GAME 1/8", "1. PAC-MAN (Z80)", "Authentic 4-bit Namco WSG audio"),
    (4.70, 6.02, "ui_arcade_galaga", "galaga", "crt_hero", "GAME 2/8 · TWIN LASER", "2. GALAGA", "Challenging stage starfield"),
    (6.02, 7.34, "ui_arcade_dkong", "dkong", "crt_hero", "GAME 3/8 · SPRING JUMP", "3. DONKEY KONG", "Space jump + barrel physics"),
    (7.34, 8.66, "ui_arcade_frogger", "frogger", "crt_hero", "GAME 4/8 · KONAMI GRID", "4. FROGGER", "Zero-lag lane hopping"),
    (8.66, 9.98, "ui_arcade_cclimber", "cclimber", "crt_hero", "GAME 5/8 · TWIN-STICK", "5. CRAZY CLIMBER", "Left/Right dual-arm controls"),
    (9.98, 11.30, "ui_arcade_asteroids", "asteroids", "crt_hero", "GAME 6/8 · VECTOR PHYSICS", "6. ASTEROIDS", "360° Newtonian vector thrust"),
    (11.30, 12.62, "ui_arcade_tempest", "tempest", "crt_hero", "GAME 7/8 · POKEY LASER", "7. TEMPEST", "Encoder spinner vector lanes"),
    (12.62, 14.00, "ui_arcade_gyruss", "gyruss", "crt_hero", "GAME 8/8 · 15-CH AY", "8. GYRUSS", "5x AY-3-8910 stereo warp"),
    (14.00, 17.40, "ui_rewind", "rewind", "crt_hero", "TAPE REWIND BUFFER", "HOLD REC TO REWIND TIME", "Instant live frame-buffer scrub"),
    (17.40, 21.10, "ui_glitch", "glitch", "crt_hero", "Z80 RAM BENDER", "OR CIRCUIT-BEND Z80 RAM", "Live fault injection + recovery"),
    (21.10, 26.20, "ui_synth_4", "synth_4", "chassis", "BEAT SWITCH · BRIDGE", "5 VINTAGE SOUND CHIPS", "WSG · AY · POKEY · 2A03 · 6-Op FM"),
    (26.20, 31.20, "ui_juke_bridge", "juke_overture", "chassis", "10-SECTION SEQUENCER", "14-SONG MIDI JUKEBOX", "Silicon Overture · 1,280 steps"),
    (31.20, 33.60, "ui_juke_chorus", "juke_overture", "crt_hero", "RAW DRY CHIPS", "RAW CHIP SOUND FIRST...", "...now engage studio FX chain!"),
    (33.60, 39.80, "ui_configurator_2", "juke_overture", "config_pop", "WET 6-OP FM MASTER", "STUDIO WET FX + 1-CLICK .FWSC", "Dual-Flash Safe · Rev 1 & Rev 2"),
    (39.80, 44.00, "ui_tour", "tour", "chassis", "OPEN SOURCE V2.0", "PLAY FREE IN YOUR BROWSER", "Full 5:45 walkthrough linked below"),
]

# Kinetic word-highlighted Short captions (inside safe y=1320..1520 box)
SHORT_CAPTIONS = [
    (0.00, 1.69, "YES — THIS POCKET SYNTH", CYAN),
    (1.69, 3.38, "RUNS REAL BARE-METAL Z80!", AMBER),
    (3.38, 4.70, "1. PAC-MAN ON NAMCO WSG", AMBER),
    (4.70, 6.02, "2. GALAGA DUAL-FIGHTER CORE", CYAN),
    (6.02, 7.34, "3. DONKEY KONG 8035 ARCADE", AMBER),
    (7.34, 8.66, "4. FROGGER DUAL AY-3-8910", GREEN),
    (8.66, 9.98, "5. TWIN-STICK CRAZY CLIMBER", AMBER),
    (9.98, 11.30, "6. 360 VECTOR ASTEROIDS", CYAN),
    (11.30, 12.62, "7. SPINNER KNOB TEMPEST", MAGENTA),
    (12.62, 14.00, "8. GYRUSS 15-VOICE CHIPS", AMBER),
    (14.00, 17.40, "HOLD REC TO REWIND TIME!", MAGENTA),
    (17.40, 21.10, "OR BEND LIVE Z80 RAM!", RED),
    (21.10, 23.65, "PLUS 5 LIVE SOUND CHIPS", CYAN),
    (23.65, 26.20, "16-STEP TRACKER + 108 SFX", AMBER),
    (26.20, 28.70, "14-SONG MULTI-SECTION JUKEBOX", CYAN),
    (28.70, 31.20, "FULL 80-BAR MIDI + .MID EXPORT", GREEN),
    (31.20, 33.60, "HEAR THE DRY RAW CHIPS...", AMBER),
    (33.60, 36.70, "NOW BOOM — WET STUDIO FX!", GREEN),
    (36.70, 39.80, "FLASH REV 1 & REV 2 VIA USB!", CYAN),
    (39.80, 44.00, "ARCADE RAT V2.0 · PLAY FREE!", AMBER),
]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def ease_out_cubic(u: float) -> float:
    u = clamp(u)
    inv = 1.0 - u
    return 1.0 - inv * inv * inv


def ease_in_out_sine(u: float) -> float:
    u = clamp(u)
    return 0.5 * (1.0 - math.cos(math.pi * u))


def lerp_col(c1: tuple[int, int, int], c2: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = clamp(u)
    return (
        int(c1[0] + (c2[0] - c1[0]) * u),
        int(c1[1] + (c2[1] - c1[1]) * u),
        int(c1[2] + (c2[2] - c1[2]) * u),
    )


def scale_col(c: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(c[0] * k))),
        max(0, min(255, int(c[1] * k))),
        max(0, min(255, int(c[2] * k))),
    )


def find_segment(t: float, segs: list[tuple]) -> tuple[int, tuple]:
    for idx, s in enumerate(segs):
        if s[0] <= t < s[1]:
            return idx, s
    return len(segs) - 1, segs[-1]


def find_caption(t: float, caps: list[tuple]) -> tuple | None:
    for c in caps:
        if c[0] <= t < c[1]:
            return c
    return caps[-1] if caps else None


class AssetCache:
    def __init__(self) -> None:
        self.rects = json.loads((CAP_DIR / "rects.json").read_text(encoding="utf-8"))
        self.ui: dict[str, Image.Image] = {}
        self.crt: dict[str, list[Image.Image]] = {}
        self.crt_scanlines_mask: Image.Image = self._make_scanlines(480, 480)
        self.peak_caps = [0.0] * 32
        self.vu_peaks = [0.0, 0.0]

        # Walkthrough fonts (large, high-visibility broadcast scale)
        self.f_cap_title = ImageFont.truetype(FONT_SANS_COND, 40)
        self.f_cap_sub = ImageFont.truetype(FONT_SANS_BOLD, 24)
        self.f_cap_tag = ImageFont.truetype(FONT_MONO_BOLD, 19)
        self.f_ch_num = ImageFont.truetype(FONT_MONO_BOLD, 23)
        self.f_hdr = ImageFont.truetype(FONT_MONO_BOLD, 18)
        self.f_small = ImageFont.truetype(FONT_MONO_BOLD, 15)
        self.f_bumper_num = ImageFont.truetype(FONT_SANS_COND, 84)
        self.f_bumper_title = ImageFont.truetype(FONT_SANS_COND, 34)
        self.f_bumper_sub = ImageFont.truetype(FONT_MONO_BOLD, 20)
        self.f_impact = ImageFont.truetype(FONT_SANS_COND, 36)

        # Short fonts
        self.f_short_h = ImageFont.truetype(FONT_SANS_COND, 54)
        self.f_short_h_med = ImageFont.truetype(FONT_SANS_COND, 44)
        self.f_short_cap = ImageFont.truetype(FONT_SANS_COND, 48)
        self.f_short_sub = ImageFont.truetype(FONT_SANS_BOLD, 26)
        self.f_short_tag = ImageFont.truetype(FONT_MONO_BOLD, 20)

    @staticmethod
    def _make_scanlines(w: int, h: int) -> Image.Image:
        img = Image.new("RGB", (w, h), (255, 255, 255))
        d = ImageDraw.Draw(img)
        for y in range(1, h, 4):
            d.line((0, y, w, y), fill=(218, 218, 218), width=1)
        return img

    def get_ui(self, name: str) -> Image.Image:
        if name not in self.ui:
            p = CAP_DIR / f"{name}.png"
            if not p.exists():
                p = CAP_DIR / "ui_arcade_pacman.png"
            self.ui[name] = Image.open(p).convert("RGB")
        return self.ui[name]

    def get_crt(self, clip: str | None, local_frame: int) -> Image.Image | None:
        if not clip:
            return None
        if clip not in self.crt:
            d = CAP_DIR / f"crt_{clip}"
            files = sorted(d.glob("f_*.png"))
            self.crt[clip] = [Image.open(f).convert("RGB") for f in files]
        arr = self.crt[clip]
        if not arr:
            return None
        return arr[local_frame % len(arr)]


_WORKER_CACHE: AssetCache | None = None
_WT_TEL: list | None = None


def init_worker(tel_path_str: str) -> None:
    global _WORKER_CACHE, _WT_TEL
    _WORKER_CACHE = AssetCache()
    _WT_TEL = json.loads(Path(tel_path_str).read_text(encoding="utf-8"))["data"]


def draw_cyber_grid(draw: ImageDraw.ImageDraw, w: int, h: int) -> None:
    """Subtle studio horizon perspective grid behind floating UI panels."""
    draw.ellipse((180, 40, 1460, 790), fill=(12, 20, 36))
    draw.ellipse((1160, 80, 1900, 760), fill=(10, 26, 44))
    horizon_y = 610
    for i in range(-8, 9):
        x0 = w // 2 + i * 110
        x1 = w // 2 + i * 280
        draw.line((x0, horizon_y, x1, h), fill=(18, 28, 46), width=1)
    for k in range(5):
        yg = horizon_y + int((k / 4.0) ** 1.7 * (h - horizon_y))
        draw.line((0, yg, w, yg), fill=(18, 28, 46), width=1)


def build_stage_backdrop(
    cache: AssetCache,
    ui_name: str,
    layout_mode: str,
    zoom_label: str,
    full_ui_crop: tuple[int, int, int, int] | None = None,
) -> tuple[Image.Image, tuple[int, int, int, int] | None, tuple[int, int, int, int], tuple[float, float]]:
    """Build 1920x808 stage canvas, mapped CRT rect, UI box (ox, oy, uw, uh), and scale factors."""
    stage = Image.new("RGB", (1920, 808), BG_DARK)
    draw = ImageDraw.Draw(stage)
    draw_cyber_grid(draw, 1920, 808)

    raw_ui = cache.get_ui(ui_name)
    rect_info = cache.rects.get(ui_name, {})
    canvas_rect = rect_info.get("canvas")

    if layout_mode == "full_ui" or not canvas_rect:
        uw, uh = 1360, 776
        ox, oy = (1920 - uw) // 2, 16
        src_img = raw_ui
        if full_ui_crop is not None:
            cx0, cy0, cw0, ch0 = full_ui_crop
            src_img = raw_ui.crop((cx0, cy0, cx0 + cw0, cy0 + ch0))
            sx = uw / float(cw0)
            sy = uh / float(ch0)
        else:
            sx = uw / 1440.0
            sy = uh / 900.0
        filt = Image.Resampling.BILINEAR if full_ui_crop is not None else Image.Resampling.LANCZOS
        resized = src_img.resize((uw, uh), filt)
        draw.rounded_rectangle((ox - 5, oy - 5, ox + uw + 5, oy + uh + 5), radius=14, fill=(22, 32, 50), outline=CYAN, width=2)
        stage.paste(resized, (ox, oy))
        return stage, None, (ox, oy, uw, uh), (sx, sy)

    # Split mode: 1276x776 simulator UI on left + 564x776 2X CRT Monitor deck on right
    uw, uh = 1276, 776
    ox, oy = 26, 16
    resized = raw_ui.resize((uw, uh), Image.Resampling.LANCZOS)
    draw.rounded_rectangle((ox - 4, oy - 4, ox + uw + 4, oy + uh + 4), radius=12, fill=(22, 32, 50), outline=(56, 82, 120), width=2)
    stage.paste(resized, (ox, oy))

    mx, my, mw = 1330, 16, 564
    draw.rounded_rectangle((mx, my, mx + mw, my + 776), radius=14, fill=PANEL_BG, outline=(52, 78, 114), width=2)
    draw.text((mx + 22, my + 16), "2X CRT MONITOR", fill=CYAN, font=cache.f_hdr)
    # Placeholder CRT housing
    draw.rounded_rectangle((mx + 42, my + 48, mx + 522, my + 528), radius=10, fill=(4, 6, 10), outline=CYAN, width=3)

    # Hardware specs card below CRT monitor
    draw.rounded_rectangle((mx + 22, my + 546, mx + 542, my + 758), radius=10, fill=(11, 16, 26), outline=(42, 60, 88), width=2)
    draw.rectangle((mx + 22, my + 546, mx + 30, my + 758), fill=AMBER)
    draw.text((mx + 44, my + 560), zoom_label, fill=AMBER, font=cache.f_hdr)
    draw.text((mx + 44, my + 596), "VIDEO : 240x240 RGB565 BAND RENDER", fill=TEXT_PRI, font=cache.f_small)
    draw.text((mx + 44, my + 624), "SYNTH : WSG · AY-3 · POKEY · 2A03 · 6-OP", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((mx + 44, my + 652), "FLASH : DUAL REV1 PUYA + REV2 UCUN", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((mx + 44, my + 680), "NVRAM : ATOMIC CRC32 PING-PONG SAVE", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((mx + 44, my + 718), "AUDIO : 48 kHz STEREO · -14.0 LUFS", fill=GREEN, font=cache.f_small)

    sx = uw / 1440.0
    sy = uh / 900.0
    mapped_crt = (
        ox + int(round(canvas_rect["x"] * sx)),
        oy + int(round(canvas_rect["y"] * sy)),
        max(16, int(round(canvas_rect["w"] * sx))),
        max(16, int(round(canvas_rect["h"] * sy))),
    )
    return stage, mapped_crt, (ox, oy, uw, uh), (sx, sy)


def apply_callout_spotlight(
    draw: ImageDraw.ImageDraw,
    seg: tuple,
    ui_box: tuple[int, int, int, int],
    scale_xy: tuple[float, float],
    local_t: float,
    accent: tuple[int, int, int],
    font_tag: ImageFont.FreeTypeFont,
    crop_offset: tuple[int, int] = (0, 0),
) -> None:
    """Draw animated corner-bracket spotlight reticle + animated leader line + label pill."""
    callout = seg[9]
    if not callout:
        return
    rx1440, ry900, rw1440, rh900, label_txt = callout
    ox, oy, uw, uh = ui_box
    sx, sy = scale_xy
    cx_off, cy_off = crop_offset

    x0 = ox + int(round((rx1440 - cx_off) * sx))
    y0 = oy + int(round((ry900 - cy_off) * sy))
    x1 = x0 + int(round(rw1440 * sx))
    y1 = y0 + int(round(rh900 * sy))

    # Clamp inside UI box
    x0 = max(ox + 4, min(ox + uw - 24, x0))
    y0 = max(oy + 4, min(oy + uh - 24, y0))
    x1 = max(x0 + 20, min(ox + uw - 4, x1))
    y1 = max(y0 + 20, min(oy + uh - 4, y1))

    # Entry spring & subtle pulse
    entry = ease_out_cubic(min(1.0, local_t / 0.45))
    pulse = 0.55 + 0.45 * math.sin(local_t * 5.2)
    col = lerp_col(accent, WHITE, 0.25 * pulse)
    pad = int(round((1.0 - entry) * 18))
    bx0, by0, bx1, by1 = max(ox, x0 - pad), max(oy, y0 - pad), min(ox + uw, x1 + pad), min(oy + uh, y1 + pad)

    # Outer faint box
    draw.rectangle((bx0, by0, bx1, by1), outline=scale_col(accent, 0.45 + 0.35 * pulse), width=2)

    # Bold corner brackets
    blen = max(14, min(28, (bx1 - bx0) // 4, (by1 - by0) // 4))
    w = 4
    draw.line((bx0, by0, bx0 + blen, by0), fill=col, width=w)
    draw.line((bx0, by0, bx0, by0 + blen), fill=col, width=w)
    draw.line((bx1, by0, bx1 - blen, by0), fill=col, width=w)
    draw.line((bx1, by0, bx1, by0 + blen), fill=col, width=w)
    draw.line((bx0, by1, bx0 + blen, by1), fill=col, width=w)
    draw.line((bx0, by1, bx0, by1 - blen), fill=col, width=w)
    draw.line((bx1, by1, bx1 - blen, by1), fill=col, width=w)
    draw.line((bx1, by1, bx1, by1 - blen), fill=col, width=w)

    # Floating callout pill anchored neatly above or below reticle (always inside stage bounds)
    tb = draw.textbbox((0, 0), label_txt, font=font_tag)
    pw = (tb[2] - tb[0]) + 24
    ph = 32
    px = max(ox + 8, min(ox + uw - pw - 8, (bx0 + bx1) // 2 - pw // 2))
    if by0 - ph - 16 >= oy + 6:
        py = by0 - ph - 14
        anc_y = by0
        pill_edge_y = py + ph
    else:
        py = min(oy + uh - ph - 6, by1 + 14)
        anc_y = by1
        pill_edge_y = py

    # Animated leader line
    mid_x = (bx0 + bx1) // 2
    cur_x = int(mid_x + ((px + pw // 2) - mid_x) * entry)
    cur_y = int(anc_y + (pill_edge_y - anc_y) * entry)
    draw.line((mid_x, anc_y, cur_x, cur_y), fill=col, width=3)
    draw.ellipse((mid_x - 5, anc_y - 5, mid_x + 5, anc_y + 5), fill=AMBER, outline=WHITE, width=1)

    if entry > 0.25:
        draw.rounded_rectangle((px + 2, py + 2, px + pw + 2, py + ph + 2), radius=7, fill=(4, 6, 10))
        draw.rounded_rectangle((px, py, px + pw, py + ph), radius=7, fill=(10, 16, 28), outline=col, width=2)
        draw.text((px + 12, py + 6), label_txt, fill=WHITE, font=font_tag)


def render_stage_frame(
    cache: AssetCache,
    seg: tuple,
    abs_t: float,
    tel: list,
    base_tuple: tuple,
) -> Image.Image:
    """Render 1920x808 top stage image for one walkthrough segment (supports CRT, effects & spotlight)."""
    stage_base, mapped_crt, ui_box, scale_xy = base_tuple
    layout_mode = seg[4]
    fx_mode = seg[10]
    local_t = max(0.0, abs_t - seg[0])
    seg_dur = max(0.1, seg[1] - seg[0])

    # Handle dynamic Ken Burns crop on full_ui slides
    crop_offset = (0, 0)
    if layout_mode == "full_ui" and fx_mode in ("ken_burns_in", "ken_burns_pan"):
        u = ease_in_out_sine(local_t / seg_dur)
        zoom = 1.0 + 0.045 * u
        cw = int(round(1440.0 / zoom))
        ch = int(round(900.0 / zoom))
        if fx_mode == "ken_burns_pan":
            cx0 = int(round((1440 - cw) * (0.25 + 0.65 * u)))
            cy0 = int(round((900 - ch) * (0.30 + 0.45 * u)))
        else:
            cx0 = (1440 - cw) // 2
            cy0 = (900 - ch) // 2
        crop_offset = (cx0, cy0)
        stage_img, _, ui_box, scale_xy = build_stage_backdrop(cache, seg[2], "full_ui", seg[7], (cx0, cy0, cw, ch))
    else:
        stage_img = stage_base.copy()

    draw = ImageDraw.Draw(stage_img)

    # Composite live 60 fps CRT inside simulator bezel + right-hand 2X Monitor
    local_f = int(round(local_t * FPS))
    crt_img = cache.get_crt(seg[3], local_f)
    if crt_img is not None and mapped_crt is not None:
        cx, cy, cw, ch = mapped_crt
        crt_big = crt_img.resize((480, 480), Image.Resampling.NEAREST)

        # Scene FX 1: Rewind VHS tape tracking bars & bottom-left OSD (never colliding with top CRT text)
        if fx_mode == "rewind":
            rd = ImageDraw.Draw(crt_big)
            bar_y = int(((local_t * 3.1) % 1.0) * 440)
            by2 = (bar_y + 220) % 455
            rd.rectangle((0, bar_y, 480, bar_y + 14), fill=(255, 255, 255))
            rd.rectangle((0, by2, 480, by2 + 6), fill=(243, 104, 224))
            rd.rounded_rectangle((14, 424, 248, 464), radius=6, fill=(24, 8, 32), outline=MAGENTA, width=2)
            rd.text((26, 434), f"<< REW 2.0X · -{int(local_f):04d}", fill=WHITE, font=cache.f_hdr)

        # Scene FX 2: RAM Glitch chromatic RGB channel split on peaks
        elif fx_mode == "glitch":
            bass_e = sum(tel[4][:6]) / (6.0 * 255.0)
            if bass_e > 0.35 or (local_f % 24 < 6):
                shift = 4 + int(bass_e * 8)
                r, g, b = crt_big.split()
                r = ImageChops.offset(r, shift, 0)
                b = ImageChops.offset(b, -shift, 0)
                crt_big = Image.merge("RGB", (r, g, b))
            gd = ImageDraw.Draw(crt_big)
            gd.rounded_rectangle((14, 424, 304, 464), radius=6, fill=(40, 8, 12), outline=RED, width=2)
            hex_addr = 0x4E00 + ((local_f * 7) & 0xFF)
            gd.text((26, 434), f"Z80 BUS: 0x{hex_addr:04X} BEND!", fill=WHITE, font=cache.f_hdr)

        # Scene FX 3: Cold boot beam flare
        elif fx_mode == "boot" and local_t < 0.45:
            enh = ImageEnhance.Brightness(crt_big)
            crt_big = enh.enhance(1.0 + (0.45 - local_t) * 1.1)

        # Fast RGB multiply aperture scanlines on 2X monitor
        crt_big = ImageChops.multiply(crt_big, cache.crt_scanlines_mask)

        # Small hardware CRT
        crt_small = crt_img.resize((cw, ch), Image.Resampling.NEAREST)
        stage_img.paste(crt_small, (cx, cy))

        # Beat-reactive bass glow frame around right-side 480x480 2X Monitor
        bass_energy = sum(tel[4][:5]) / (5.0 * 255.0)
        mx = 1330
        my = 16
        pulse_col = lerp_col(CYAN, GREEN if fx_mode == "wet_switch" else AMBER, clamp(bass_energy * 1.4))
        bw = 3 + int(round(bass_energy * 4))
        draw.rounded_rectangle((mx + 42 - bw, my + 48 - bw, mx + 522 + bw, my + 528 + bw), radius=12, outline=pulse_col, width=bw)
        stage_img.paste(crt_big, (mx + 42, my + 48))

        # Blinking LIVE 60HZ pill in top-right of 2X monitor header
        dot_on = (local_f % 36) < 22
        draw.rounded_rectangle((mx + 392, my + 12, mx + 542, my + 38), radius=6, fill=(10, 20, 30), outline=(48, 86, 118))
        draw.ellipse((mx + 404, my + 19, mx + 416, my + 31), fill=GREEN if dot_on else (30, 80, 50))
        draw.text((mx + 424, my + 16), "LIVE 60HZ", fill=TEXT_PRI, font=cache.f_small)

    # Automated UI Spotlight Reticle + Callout Tag
    accent = CYAN
    for cap in WT_CAPTIONS:
        if cap[0] <= abs_t < cap[1]:
            accent = cap[5]
            break
    apply_callout_spotlight(draw, seg, ui_box, scale_xy, local_t, accent, cache.f_small, crop_offset)

    # Scene FX 4: Dramatic DRY -> WET Studio Switch Laser Sweep + Impact Banner (242.0..244.6s)
    if fx_mode == "wet_switch" and local_t < 2.6:
        if local_t < 0.45:
            lx = int(ease_out_cubic(local_t / 0.45) * 1920)
            draw.rectangle((max(0, lx - 28), 0, min(1920, lx + 8), 808), fill=(120, 255, 190))
            draw.line((lx, 0, lx, 808), fill=WHITE, width=5)
        alpha = 1.0 if local_t < 1.8 else max(0.0, 1.0 - (local_t - 1.8) / 0.8)
        if alpha > 0.05:
            impact_txt = "STUDIO WET FX ENGAGED · CHORUS + DUB DELAY + FREEVERB"
            tb = draw.textbbox((0, 0), impact_txt, font=cache.f_impact)
            bw = (tb[2] - tb[0]) + 60
            bh = 72
            bx = (1920 - bw) // 2
            by = 38 - int(round((1.0 - alpha) * 18))
            draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=12, fill=(8, 32, 22), outline=GREEN, width=3)
            draw.text((bx + 30, by + 16), impact_txt, fill=WHITE, font=cache.f_impact)

    return stage_img


def composite_transition(prev_img: Image.Image, cur_img: Image.Image, kind: str, u: float) -> Image.Image:
    """Apply smooth 60fps transition across the 1920x808 top stage."""
    e = ease_out_cubic(u)
    w, h = 1920, 808

    if kind == "slide_left":
        dx = int(round((1.0 - e) * w))
        out = ImageEnhance.Brightness(prev_img).enhance(1.0 - 0.35 * e)
        out.paste(cur_img.crop((0, 0, w - dx, h)), (dx, 0))
        if 4 < dx < w - 4:
            d = ImageDraw.Draw(out)
            d.line((dx, 0, dx, h), fill=CYAN, width=5)
        return out

    if kind == "wipe_diag":
        cut_x = int(round(e * (w + 220))) - 110
        mask = Image.new("L", (w, h), 0)
        md = ImageDraw.Draw(mask)
        md.polygon([(0, 0), (cut_x + 110, 0), (cut_x - 110, h), (0, h)], fill=255)
        out = Image.composite(cur_img, prev_img, mask)
        d = ImageDraw.Draw(out)
        d.line((cut_x + 110, 0, cut_x - 110, h), fill=AMBER, width=6)
        return out

    if kind == "flash_pop":
        blended = Image.blend(prev_img, cur_img, e)
        flash = math.sin(min(1.0, u / 0.7) * math.pi) * 0.45
        if flash > 0.02:
            white = Image.new("RGB", (w, h), (210, 245, 255))
            blended = Image.blend(blended, white, flash)
        return blended

    if kind == "glitch_cut":
        out = Image.blend(prev_img, cur_img, e)
        strip_h = 28
        for idx, ys in enumerate(range(0, h, strip_h)):
            ye = min(h, ys + strip_h)
            if ((idx + int(u * 30)) % 4 == 0) and u < 0.8:
                off = int((1.0 - e) * (70 if idx % 2 == 0 else -70))
                src = cur_img if idx % 2 == 0 else prev_img
                band = src.crop((0, ys, w, ye))
                out.paste(ImageChops.offset(band, off, 0), (0, ys))
        return out

    return Image.blend(prev_img, cur_img, e)


def overlay_chapter_bumper(frame: Image.Image, ch_idx: int, ch_t_rel: float, cache: AssetCache, accent: tuple[int, int, int]) -> Image.Image:
    """Animated translucent glass chapter title bumper over start of chapters 2..10."""
    dur = 1.45
    if ch_idx == 0 or ch_t_rel >= dur:
        return frame
    in_u = ease_out_cubic(min(1.0, ch_t_rel / 0.28))
    out_u = 1.0 if ch_t_rel < dur - 0.30 else max(0.0, (dur - ch_t_rel) / 0.30)
    alpha = in_u * out_u
    if alpha <= 0.02:
        return frame

    overlay = Image.new("RGBA", (1920, 808), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    slide_y = int(round((1.0 - in_u) * 24))
    bx0, by0, bx1, by1 = 150, 296 + slide_y, 1770, 474 + slide_y
    a_bg = int(226 * alpha)
    a_br = int(250 * alpha)

    od.rounded_rectangle((bx0 + 6, by0 + 8, bx1 + 6, by1 + 8), radius=16, fill=(0, 0, 0, int(130 * alpha)))
    od.rounded_rectangle((bx0, by0, bx1, by1), radius=16, fill=(8, 12, 22, a_bg), outline=(accent[0], accent[1], accent[2], a_br), width=3)
    od.rectangle((bx0, by0 + 18, bx0 + 12, by1 - 18), fill=(AMBER[0], AMBER[1], AMBER[2], a_br))

    num_txt = f"{ch_idx + 1:02d}"
    od.text((bx0 + 38, by0 + 36), num_txt, fill=(accent[0], accent[1], accent[2], a_br), font=cache.f_bumper_num)
    od.line((bx0 + 178, by0 + 26, bx0 + 178, by1 - 26), fill=(60, 84, 118, a_br), width=2)

    title_txt = WALKTHROUGH_CHAPTERS[ch_idx][3].upper()
    od.text((bx0 + 210, by0 + 26), f"CHAPTER {ch_idx + 1:02d} / 10 · {WALKTHROUGH_CHAPTERS[ch_idx][2]}", fill=(AMBER[0], AMBER[1], AMBER[2], a_br), font=cache.f_bumper_sub)
    od.text((bx0 + 210, by0 + 68), title_txt, fill=(255, 255, 255, a_br), font=cache.f_bumper_title)

    # Expanding neon rule under title
    line_w = int(round(1350 * in_u))
    od.rectangle((bx0 + 210, by0 + 128, bx0 + 210 + line_w, by0 + 133), fill=(accent[0], accent[1], accent[2], a_br))

    stage_rgba = frame.crop((0, 0, 1920, 808)).convert("RGBA")
    stage_rgba.alpha_composite(overlay)
    frame.paste(stage_rgba.convert("RGB"), (0, 0))
    return frame


def draw_high_vis_caption_bar(
    draw: ImageDraw.ImageDraw,
    abs_t: float,
    ch_idx: int,
    ch_prog: float,
    cache: AssetCache,
) -> None:
    """High-visibility caption card (y=814..982) with pop-in tag pill, shadow & progress underline."""
    cap = find_caption(abs_t, WT_CAPTIONS)
    if cap is None:
        return
    c_t0, c_t1, tag, headline, subline, accent = cap
    c_loc = max(0.0, abs_t - c_t0)
    c_dur = max(0.1, c_t1 - c_t0)
    entry = ease_out_cubic(min(1.0, c_loc / 0.22))
    y_slide = int(round((1.0 - entry) * 14))

    bx0, by0, bx1, by1 = 26, 814, 1894, 982
    # Outer glow & obsidian box
    draw.rounded_rectangle((bx0 + 3, by0 + 4, bx1 + 3, by1 + 4), radius=14, fill=(3, 5, 10))
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(10, 15, 26), outline=accent, width=3)
    draw.rectangle((bx0 + 12, by0 + 16, bx0 + 22, by1 - 16), fill=accent)

    # Tag pill + slide-in headline
    tb = draw.textbbox((0, 0), tag, font=cache.f_cap_tag)
    pw = (tb[2] - tb[0]) + 28
    px = bx0 + 38
    py = by0 + 16 + y_slide // 2
    draw.rounded_rectangle((px, py, px + pw, py + 34), radius=7, fill=accent)
    draw.text((px + 14, py + 6), tag, fill=(8, 12, 20), font=cache.f_cap_tag)

    # Main headline (white with crisp drop shadow)
    hx = px + pw + 22
    hy = by0 + 12 + y_slide
    # Clamp max chars slightly only if extraordinarily long so it never collides with right HUD (x<1490)
    h_txt = headline
    draw.text((hx + 2, hy + 2), h_txt, fill=(0, 0, 0), font=cache.f_cap_title)
    draw.text((hx, hy), h_txt, fill=WHITE, font=cache.f_cap_title)

    # Bright secondary explanation line
    sx = bx0 + 38
    sy = by0 + 68 + y_slide // 2
    draw.text((sx + 2, sy + 2), subline, fill=(0, 0, 0), font=cache.f_cap_sub)
    draw.text((sx, sy), subline, fill=TEXT_BRIGHT_SUB, font=cache.f_cap_sub)

    # Right-side Chapter HUD (x=1520..1874)
    rx0 = 1522
    draw.line((rx0 - 20, by0 + 18, rx0 - 20, by1 - 18), fill=(36, 52, 78), width=2)
    draw.rounded_rectangle((rx0, by0 + 16, rx0 + 150, by0 + 50), radius=7, fill=(22, 30, 48), outline=AMBER, width=2)
    draw.text((rx0 + 14, by0 + 21), f"CH {ch_idx + 1:02d}/10", fill=AMBER, font=cache.f_ch_num)
    draw.text((rx0, by0 + 62), SHORT_CH_TITLES[ch_idx], fill=CYAN, font=cache.f_hdr)
    # Chapter progress bar
    draw.rounded_rectangle((rx0, by0 + 96, 1872, by0 + 108), radius=4, fill=(24, 34, 52))
    cpw = max(8, int(clamp(ch_prog) * (1872 - rx0)))
    draw.rounded_rectangle((rx0, by0 + 96, rx0 + cpw, by0 + 108), radius=4, fill=AMBER)

    # Bottom caption progress line inside box
    draw.rectangle((bx0 + 14, by1 - 8, bx1 - 14, by1 - 4), fill=(22, 30, 48))
    cur_pw = max(6, int(clamp(c_loc / c_dur) * (bx1 - bx0 - 28)))
    draw.rectangle((bx0 + 14, by1 - 8, bx0 + 14 + cur_pw, by1 - 4), fill=accent)


def draw_reactive_rail(
    draw: ImageDraw.ImageDraw,
    cache: AssetCache,
    frame_tel: list,
    w: int,
    y0: int,
    progress: float,
    badge: str,
    time_txt: str,
) -> None:
    rms_l, rms_r, _peak, osc, bands = frame_tel
    draw.rectangle((0, y0, w, 1080), fill=(9, 13, 22))
    draw.line((0, y0, w, y0), fill=(44, 64, 96), width=2)

    # 32-band FFT Spectrum with smooth falling peak-hold caps
    sx0, sw = 28, 448
    bw = sw // 32
    for b in range(32):
        val = bands[b] / 255.0
        if val >= cache.peak_caps[b]:
            cache.peak_caps[b] = val
        else:
            cache.peak_caps[b] = max(val, cache.peak_caps[b] - 0.014)
        bh = max(3, int(val * 62))
        cap_y = y0 + 78 - max(3, int(cache.peak_caps[b] * 62))
        bx = sx0 + b * bw
        col = CYAN if b < 14 else AMBER if b < 25 else GREEN
        draw.rectangle((bx + 1, y0 + 78 - bh, bx + bw - 2, y0 + 78), fill=col)
        draw.rectangle((bx + 1, cap_y - 2, bx + bw - 2, cap_y), fill=WHITE)
    draw.text((sx0, y0 + 4), "48kHz FFT SPECTRUM", fill=TEXT_BRIGHT_SUB, font=cache.f_small)

    # Dual-layer glowing Oscilloscope
    ox0, ow = 496, 404
    draw.rounded_rectangle((ox0, y0 + 8, ox0 + ow, y0 + 80), radius=6, fill=(11, 17, 29), outline=(44, 64, 96), width=2)
    mid_y = y0 + 44
    pts = []
    for i in range(48):
        px = ox0 + 8 + int((i / 47.0) * (ow - 16))
        py = mid_y + int((osc[i] / 127.0) * 30)
        pts.append((px, py))
    draw.line(pts, fill=(0, 150, 210), width=4)
    draw.line(pts, fill=WHITE, width=2)
    draw.text((ox0 + 10, y0 + 10), "SCOPE", fill=TEXT_BRIGHT_SUB, font=cache.f_small)

    # 20-Segment Stereo Peak VU + falling peak holds + Beat LED
    vx0 = 922
    draw.text((vx0, y0 + 10), "L", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((vx0, y0 + 46), "R", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    for ch_idx, amp in enumerate((rms_l, rms_r)):
        v = amp / 255.0
        if v >= cache.vu_peaks[ch_idx]:
            cache.vu_peaks[ch_idx] = v
        else:
            cache.vu_peaks[ch_idx] = max(v, cache.vu_peaks[ch_idx] - 0.015)
        vy = y0 + 12 + ch_idx * 36
        lit = int(v * 18)
        pk_seg = min(17, int(cache.vu_peaks[ch_idx] * 18))
        for seg_i in range(18):
            bx = vx0 + 22 + seg_i * 15
            active = seg_i < lit or seg_i == pk_seg
            col = (GREEN if seg_i < 11 else AMBER if seg_i < 15 else RED) if active else (24, 32, 48)
            draw.rectangle((bx, vy, bx + 11, vy + 20), fill=col)

    # Engine Status Pill + Global Timeline Scrubber
    tx0 = 1234
    is_dry = "RAW" in badge or "DRY" in badge
    b_col = AMBER if is_dry else GREEN if "WET" in badge else CYAN
    draw.rounded_rectangle((tx0, y0 + 10, tx0 + 340, y0 + 42), radius=7, fill=(18, 26, 42), outline=b_col, width=2)
    draw.text((tx0 + 12, y0 + 16), badge[:29], fill=b_col, font=cache.f_small)

    kick = sum(bands[:4]) / (4.0 * 255.0)
    draw.ellipse((tx0 + 356, y0 + 18, tx0 + 372, y0 + 34), fill=GREEN if kick > 0.35 else (28, 56, 40), outline=WHITE)
    draw.text((tx0 + 382, y0 + 16), "BEAT", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((tx0 + 478, y0 + 15), time_txt, fill=WHITE, font=cache.f_hdr)

    px0, pw = tx0, 658
    draw.rounded_rectangle((px0, y0 + 54, px0 + pw, y0 + 72), radius=5, fill=(24, 34, 52))
    fw = max(8, int(clamp(progress) * pw))
    draw.rounded_rectangle((px0, y0 + 54, px0 + fw, y0 + 72), radius=5, fill=CYAN)
    draw.ellipse((px0 + fw - 7, y0 + 52, px0 + fw + 7, y0 + 74), fill=WHITE, outline=CYAN, width=2)


def render_walkthrough_chapter(ch_idx: int) -> str:
    assert _WORKER_CACHE is not None and _WT_TEL is not None
    cache = _WORKER_CACHE
    ch_t0, ch_t1, _ts, _ch_title = WALKTHROUGH_CHAPTERS[ch_idx]
    f_start = int(round(ch_t0 * FPS))
    f_end = int(round(ch_t1 * FPS))
    part_path = PARTS_DIR / f"wt_ch{ch_idx:02d}.mp4"

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-g", "120", str(part_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    base_cache: dict[tuple, tuple] = {}

    def get_base(seg: tuple) -> tuple:
        key = (seg[2], seg[4], seg[7])
        if key not in base_cache:
            base_cache[key] = build_stage_backdrop(cache, seg[2], seg[4], seg[7])
        return base_cache[key]

    qa_targets = {
        int(1.0 * FPS): "wt_ch00_boot.png",
        int(8.7 * FPS): "wt_ch01_bumper.png",
        int(36.0 * FPS): "wt_ch02_pacman.png",
        int(129.0 * FPS): "wt_ch04_rewind_fx.png",
        int(145.0 * FPS): "wt_ch04_glitch_fx.png",
        int(203.0 * FPS): "wt_ch05_fm_callout.png",
        int(242.25 * FPS): "wt_ch06_wet_wipe.png",
        int(246.0 * FPS): "wt_ch06_wet_caption.png",
        int(280.0 * FPS): "wt_ch07_sfx_bank3.png",
        int(314.0 * FPS): "wt_ch08_configurator.png",
    }

    for abs_f in range(f_start, f_end):
        t = abs_f / float(FPS)
        seg_idx, seg = find_segment(t, WT_SEGMENTS)
        tel = _WT_TEL[min(len(_WT_TEL) - 1, abs_f)]

        cur_stage = render_stage_frame(cache, seg, t, tel, get_base(seg))
        local_t = t - seg[0]
        trans_kind = seg[8]
        if seg_idx > 0 and local_t < TRANS_DUR:
            prev_seg = WT_SEGMENTS[seg_idx - 1]
            prev_stage = render_stage_frame(cache, prev_seg, t, tel, get_base(prev_seg))
            cur_stage = composite_transition(prev_stage, cur_stage, trans_kind, local_t / TRANS_DUR)

        # Animated chapter bumper card over start of chapter
        cap = find_caption(t, WT_CAPTIONS)
        ch_accent = cap[5] if cap else CYAN
        cur_stage = overlay_chapter_bumper(cur_stage, ch_idx, t - ch_t0, cache, ch_accent)

        frame = Image.new("RGB", (1920, 1080), BG_DARK)
        frame.paste(cur_stage, (0, 0))
        draw = ImageDraw.Draw(frame)

        ch_prog = (t - ch_t0) / max(0.1, ch_t1 - ch_t0)
        draw_high_vis_caption_bar(draw, t, ch_idx, ch_prog, cache)
        draw_reactive_rail(draw, cache, tel, 1920, 988, abs_f / (345.0 * FPS), seg[5], f"{int(t//60)}:{int(t%60):02d} / 5:45")

        if abs_f in qa_targets:
            frame.save(QA_DIR / qa_targets[abs_f])

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed on walkthrough chapter {ch_idx}")
    return str(part_path)


def draw_kinetic_short_caption(
    draw: ImageDraw.ImageDraw,
    abs_t: float,
    cache: AssetCache,
) -> None:
    """Word-by-word kinetic bold outlined Short caption inside verified safe box (x=56..930, y=1326..1516)."""
    cap = find_caption(abs_t, SHORT_CAPTIONS)
    if cap is None:
        return
    c_t0, c_t1, text_str, hi_col = cap
    u = clamp((abs_t - c_t0) / max(0.1, c_t1 - c_t0))
    entry = ease_out_cubic(min(1.0, (abs_t - c_t0) / 0.16))
    y_bump = int(round((1.0 - entry) * 14))

    # Crisp dark backing card inside safe zone
    draw.rounded_rectangle((58, 1344, 932, 1516), radius=14, fill=(8, 12, 22), outline=hi_col, width=3)

    words = text_str.split()
    active_w = min(len(words) - 1, int(u * len(words)))
    total_w = 0
    word_boxes = []
    space_w = 13
    for w in words:
        bb = draw.textbbox((0, 0), w, font=cache.f_short_cap)
        ww = bb[2] - bb[0]
        word_boxes.append((w, ww))
        total_w += ww
    total_w += space_w * max(0, len(words) - 1)

    cur_x = 58 + max(18, (874 - total_w) // 2)
    cy = 1364 + y_bump
    for idx, (w, ww) in enumerate(word_boxes):
        is_hi = idx == active_w
        fill_c = hi_col if is_hi else WHITE
        wy = cy - (5 if is_hi else 0)
        draw.text((cur_x, wy), w, fill=fill_c, font=cache.f_short_cap, stroke_width=4, stroke_fill=(0, 0, 0))
        cur_x += ww + space_w

    # Crisp sub-credit row below active word line
    seg_idx, seg = find_segment(abs_t, SHORT_SEGMENTS)
    draw.text((80, 1440), seg[7], fill=TEXT_BRIGHT_SUB, font=cache.f_short_sub, stroke_width=2, stroke_fill=(0, 0, 0))
    draw.text((80, 1478), "ARCADE RAT V2.0 · Z80 + 6-OP FM + 14-SONG JUKEBOX", fill=TEXT_MUT, font=cache.f_short_tag)


def render_short_video() -> Path:
    cache = AssetCache()
    tel_data = json.loads((TMP_DIR / "short_telemetry.json").read_text(encoding="utf-8"))["data"]
    out_raw = PARTS_DIR / "short_video_raw.mp4"
    total_frames = int(44.0 * FPS)

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-g", "120", str(out_raw),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    base_cache: dict[tuple, tuple] = {}

    def get_short_base(ui_name: str, style: str):
        key = (ui_name, style)
        if key in base_cache:
            return base_cache[key]
        bg = Image.new("RGB", (1080, 1920), (8, 11, 18))
        d = ImageDraw.Draw(bg)
        d.ellipse((80, 420, 910, 1320), fill=(14, 24, 42))

        raw_ui = cache.get_ui(ui_name)
        rect_info = cache.rects.get(ui_name, {})
        dev = rect_info.get("device")
        canv = rect_info.get("canvas")
        mapped = None

        if style == "chassis" and dev and canv:
            crop = raw_ui.crop((max(0, dev["x"] - 8), max(0, dev["y"] - 8), min(1440, dev["x"] + dev["w"] + 8), min(900, dev["y"] + dev["h"] + 8)))
            tw = 856
            th = min(550, int(round(crop.height * (tw / crop.width))))
            px, py = 62, 578
            resized = crop.resize((tw, th), Image.Resampling.LANCZOS)
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th + 4), radius=14, fill=(24, 34, 52), outline=CYAN, width=3)
            bg.paste(resized, (px, py))
            sx = tw / crop.width
            sy = th / crop.height
            rel_cx = canv["x"] - max(0, dev["x"] - 8)
            rel_cy = canv["y"] - max(0, dev["y"] - 8)
            mapped = (
                px + int(round(rel_cx * sx)),
                py + int(round(rel_cy * sy)),
                max(12, int(round(canv["w"] * sx))),
                max(12, int(round(canv["h"] * sy))),
            )
        elif style == "config_pop":
            crop = raw_ui.crop((40, 40, 1400, 860))
            tw, th = 856, 515
            px, py = 62, 580
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th + 4), radius=14, fill=(24, 34, 52), outline=AMBER, width=3)
            bg.paste(crop.resize((tw, th), Image.Resampling.LANCZOS), (px, py))
        else:
            d.rounded_rectangle((150, 536, 838, 1224), radius=16, fill=(4, 7, 12), outline=CYAN, width=4)
            mapped = (154, 540, 680, 680)

        base_cache[key] = (bg, mapped)
        return bg, mapped

    safe_check_saved = False
    for f in range(total_frames):
        t = f / float(FPS)
        seg_idx, seg = find_segment(t, SHORT_SEGMENTS)
        base_bg, mapped = get_short_base(seg[2], seg[4])
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame)

        local_t = t - seg[0]
        local_f = int(round(local_t * FPS))
        rms_l, rms_r, _pk, osc, bands = tel_data[min(len(tel_data) - 1, f)]
        bass_e = sum(bands[:5]) / (5.0 * 255.0)

        crt_img = cache.get_crt(seg[3], local_f)
        if crt_img is not None and mapped is not None:
            cx, cy, cw, ch = mapped
            crt_out = crt_img.resize((cw, ch), Image.Resampling.NEAREST)
            if seg[3] == "rewind":
                rd = ImageDraw.Draw(crt_out)
                by = int(((local_t * 3.0) % 1.0) * (ch - 20))
                rd.rectangle((0, by, cw, by + 14), fill=WHITE)
                rd.rounded_rectangle((16, ch - 62, 260, ch - 18), radius=8, fill=(24, 8, 32), outline=MAGENTA, width=2)
                rd.text((28, ch - 54), "<< REW 2.0X", fill=WHITE, font=cache.f_short_sub)
            elif seg[3] == "glitch" and (bass_e > 0.35 or local_f % 20 < 5):
                r, g, b = crt_out.split()
                crt_out = Image.merge("RGB", (ImageChops.offset(r, 6, 0), g, ImageChops.offset(b, -6, 0)))

            # Beat-reactive halo on hero CRT
            if seg[4] == "crt_hero":
                bw = 4 + int(round(bass_e * 5))
                halo_c = lerp_col(CYAN, AMBER, clamp(bass_e * 1.3))
                d.rounded_rectangle((cx - bw, cy - bw, cx + cw + bw, cy + ch + bw), radius=14, outline=halo_c, width=bw)
            frame.paste(crt_out, (cx, cy))

        # Beat-locked cut flash on beat boundaries (<0.18s)
        if seg_idx > 0 and local_t < 0.18:
            fl = (1.0 - local_t / 0.18) * 0.32
            frame = Image.blend(frame, Image.new("RGB", (1080, 1920), (190, 240, 255)), fl)
            d = ImageDraw.Draw(frame)

        # Safe-zone Top Headline Box (x=58..932, y=388..524)
        d.rounded_rectangle((58, 388, 356, 422), radius=7, fill=AMBER)
        d.text((70, 394), seg[5][:24], fill=(10, 12, 20), font=cache.f_short_tag)
        h_font = cache.f_short_h_med if len(seg[6]) > 20 else cache.f_short_h
        d.text((62, 434), seg[6], fill=WHITE, font=h_font, stroke_width=4, stroke_fill=(0, 0, 0))

        # Safe-zone Reactive Spectrum (y=1244..1330, x=64..928)
        for b in range(28):
            bh = max(4, int((bands[b] / 255.0) * 82))
            bx = 64 + b * 31
            col = CYAN if b < 12 else AMBER if b < 22 else GREEN
            d.rectangle((bx, 1326 - bh, bx + 23, 1326), fill=col)

        draw_kinetic_short_caption(d, t, cache)

        if not safe_check_saved and abs(t - 33.8) < 0.03:
            safe_check_saved = True
            ov = frame.convert("RGBA")
            mask = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            md = ImageDraw.Draw(mask)
            md.rectangle((0, 0, 1080, 380), fill=(255, 40, 40, 85))
            md.rectangle((0, 1540, 1080, 1920), fill=(255, 40, 40, 85))
            md.rectangle((960, 380, 1080, 1540), fill=(255, 40, 40, 85))
            md.rectangle((56, 380, 948, 1540), outline=(46, 204, 113, 220), width=4)
            Image.alpha_composite(ov, mask).convert("RGB").save(TMP_DIR / "short_safezone_check.png")

        if f in (int(2.0 * FPS), int(15.5 * FPS), int(35.0 * FPS)):
            frame.save(QA_DIR / f"short_f{f:04d}.png")

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg failed on YouTube Short render")

    final_short = OUT_DIR / "02_arcade_rat_fm1_youtube_short_1080x1920_60fps.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(out_raw), "-i", str(TMP_DIR / "short_master.wav"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(final_short),
    ], check=True)
    return final_short


def render_thumbnail() -> Path:
    cache = AssetCache()
    thumb = Image.new("RGB", (1280, 720), (9, 12, 22))
    d = ImageDraw.Draw(thumb)

    d.ellipse((500, -40, 1290, 740), fill=(16, 44, 68))
    d.ellipse((620, 60, 1180, 620), fill=(22, 62, 92))
    d.rectangle((0, 0, 14, 720), fill=CYAN)

    ui = cache.get_ui("ui_arcade_pacman")
    dev = cache.rects["ui_arcade_pacman"]["device"]
    crop = ui.crop((dev["x"], dev["y"], dev["x"] + dev["w"], dev["y"] + dev["h"]))
    hw = crop.resize((690, 395), Image.Resampling.LANCZOS)
    hx, hy = 550, 210
    d.rounded_rectangle((hx - 6, hy - 6, hx + 696, hy + 401), radius=18, fill=(22, 34, 52), outline=CYAN, width=5)
    thumb.paste(hw, (hx, hy))

    crt = cache.get_crt("pacman", 45).resize((280, 280), Image.Resampling.NEAREST)
    px, py = 930, 42
    d.rounded_rectangle((px - 6, py - 6, px + 286, py + 286), radius=16, fill=(4, 6, 10), outline=AMBER, width=6)
    thumb.paste(crt, (px, py))

    f_huge = ImageFont.truetype(FONT_SANS_COND, 102)
    f_badge = ImageFont.truetype(FONT_SANS_BOLD, 46)
    f_sub = ImageFont.truetype(FONT_MONO_BOLD, 28)

    d.text((52, 88), "8 ARCADE", fill=WHITE, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((52, 198), "GAMES", fill=CYAN, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))
    d.rounded_rectangle((52, 336, 488, 416), radius=14, fill=AMBER)
    d.text((76, 350), "ON 1 FM SYNTH", fill=(10, 12, 18), font=f_badge)
    d.text((54, 462), "Z80 · 6-OP FM · WEB DEMO", fill=WHITE, font=f_sub)
    d.text((54, 510), "FREE OPEN FIRMWARE v2.0", fill=GREEN, font=f_sub)

    out_thumb = OUT_DIR / "03_youtube_thumbnail_1280x720.png"
    thumb.save(out_thumb)
    thumb.resize((140, 79), Image.Resampling.LANCZOS).save(TMP_DIR / "thumb_squint_140px.png")
    print(f"✓ Saved Thumbnail: {out_thumb} (+ thumb_squint_140px.png)")
    return out_thumb


def write_ffmetadata_and_mux(parts: list[str]) -> Path:
    concat_txt = PARTS_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p}'" for p in parts) + "\n", encoding="utf-8")

    meta_lines = [";FFMETADATA1", "title=I Turned a Pocket FM Synth into an 8-Game Arcade Workstation (Arcade Rat v2.0)", "artist=Stack Trace"]
    for t0, t1, _ts, title in WALKTHROUGH_CHAPTERS:
        meta_lines.extend([
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={int(round(t0 * 1000))}",
            f"END={int(round(t1 * 1000))}",
            f"title={title}",
        ])
    meta_path = PARTS_DIR / "chapters.ffmetadata"
    meta_path.write_text("\n".join(meta_lines) + "\n", encoding="utf-8")

    final_wt = OUT_DIR / "01_arcade_rat_fm1_youtube_walkthrough_1080p60.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(TMP_DIR / "walkthrough_master.wav"),
        "-i", str(meta_path),
        "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "2",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(final_wt),
    ], check=True)
    return final_wt


def write_metadata_markdown() -> None:
    md = """# Stack Trace: Arcade Rat v2.0 (FM-1) — YouTube Upload Package

## 1. Main Walkthrough Video (`01_arcade_rat_fm1_youtube_walkthrough_1080p60.mp4`)
- **Format:** `1920x1080` @ `60 fps`, H.264 High / 48 kHz 256k AAC, `-14.0 LUFS`
- **Recommended Title:**
  `I Turned a Pocket FM Synth into an 8-Game Arcade Workstation (Arcade Rat v2.0 · Free Web Demo + Open Firmware)`
- **Chapters (Copy/Paste into Description):**
```text
00:00 Cold Open: A Pocket Synth Running Bare-Metal Z80
00:08 What's Inside Arcade Rat v2.0
00:32 Golden Age Arcade Engines (Pac-Man, Galaga, DK, Frogger)
01:25 Vector & Twin-Stick Engines (Asteroids, Tempest, Gyruss, Climber)
02:05 Rewind Time Machine & Live RAM Circuit-Bending
02:45 5-Chip Live Synth & 16-Step Chiptune Tracker (Raw Audio)
03:35 14-Song Multi-Section Jukebox & Silicon Overture Dry->Wet A/B
04:25 4-Bank Arcade Soundboard (108 Hardware SFX Pads)
04:50 Browser Firmware Configurator & Dual-Hardware Flash
05:30 Try It Live in Your Browser (Free & Open Source)
```
- **Soundtrack Credits (100% Synthesized from Project Engines):**
  - *Silicon Overture* (`09_silicon_overture`, 142 BPM FM-1 6-Op + Arcade)
  - *Error 404* (`01_error_404`, AY-3-8910 x5), *Arcade Rat* (`06_arcade_rat`, AY-3-8910 x5), *Refactoring* (`04_refactoring`, 6-Op FM)
  - Raw live WebAudio chip demonstrations (Namco WSG, AY-3-8910, Atari POKEY, Nintendo 2A03 DAC, M-VAVE 6-Op FM) + 108-pad SFX banks.

## 2. YouTube Short (`02_arcade_rat_fm1_youtube_short_1080x1920_60fps.mp4`)
- **Format:** `1080x1920` @ `60 fps`, `44.0s` seamless beat-locked loop @ `142 BPM` (`Silicon Overture`)
- **Recommended Title:**
  `This Pocket FM Synth Runs Bare-Metal Pac-Man + 7 More Arcade Games (Arcade Rat v2.0) #synth #chiptune #retro`
- **Safe-Zone Verified:** Top `380px`, bottom `380px`, and right `120px` kept completely clear for YouTube Shorts UI chrome.

## 3. High-CTR Thumbnail (`03_youtube_thumbnail_1280x720.png`)
- `1280x720` PNG with `8 ARCADE GAMES / ON 1 FM SYNTH`, `FREE OPEN FIRMWARE v2.0`, oversized Pac-Man CRT focal point, and clean bottom-right corner for YouTube timestamp.
"""
    (OUT_DIR / "YOUTUBE_METADATA.md").write_text(md, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 Rendering High-CTR Thumbnail & YouTube Metadata...")
    render_thumbnail()
    write_metadata_markdown()

    print("2/4 Rendering 44s 1080x1920 @ 60fps YouTube Short (kinetic captions + FX)...")
    final_short = render_short_video()
    print(f"✓ Rendered Short: {final_short}")

    print("3/4 Rendering 10 Walkthrough Chapters in parallel (1920x1080 @ 60fps)...")
    tel_wt = str(TMP_DIR / "walkthrough_telemetry.json")
    parts_map: dict[int, str] = {}
    with ProcessPoolExecutor(max_workers=6, initializer=init_worker, initargs=(tel_wt,)) as ex:
        futs = {ex.submit(render_walkthrough_chapter, idx): idx for idx in range(len(WALKTHROUGH_CHAPTERS))}
        for fut in as_completed(futs):
            idx = futs[fut]
            parts_map[idx] = fut.result()
            print(f"  ✓ Chapter {idx + 1:02d}/10 encoded ({WALKTHROUGH_CHAPTERS[idx][3]})")

    ordered_parts = [parts_map[i] for i in range(len(WALKTHROUGH_CHAPTERS))]
    print("4/4 Concatenating Walkthrough, embedding 10 chapters & muxing -14 LUFS master...")
    final_wt = write_ffmetadata_and_mux(ordered_parts)
    print(f"\n>>> ALL YOUTUBE V2.0 DELIVERABLES BUILT IN {OUT_DIR}:")
    print(f"  - {final_wt}")
    print(f"  - {final_short}")


if __name__ == "__main__":
    main()
