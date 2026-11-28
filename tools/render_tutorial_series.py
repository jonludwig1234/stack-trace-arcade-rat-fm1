#!/usr/bin/env python3
"""
Render Complete 6-Episode ARCADE RAT v2.0 Tutorial Series + 6 Paired YouTube Shorts
+ 6 Custom 1280x720 Thumbnails + Upload Metadata (1920x1080 / 1080x1920 @ 60 fps,
H.264 High CRF 16, 48 kHz 256k AAC, -14.0 LUFS — Zero Quality Compromise).

Outputs in: /home/jon/projects/fm1-pacman/youtube_tutorials/
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import render_youtube_suite as ys  # reuse palette, easing, cyber-grid, transitions, reactive rail helpers

TMP_DIR = Path("/tmp/fm1_tut_build")
CAP_DIR = TMP_DIR / "capture"
AUDIO_DIR = TMP_DIR / "audio"
PARTS_DIR = TMP_DIR / "parts"
QA_DIR = TMP_DIR / "qa_frames"
OUT_DIR = Path("/home/jon/projects/fm1-pacman/youtube_tutorials")

ys.CAP_DIR = CAP_DIR
ys.TMP_DIR = TMP_DIR
ys.PARTS_DIR = PARTS_DIR
ys.QA_DIR = QA_DIR

FFMPEG = ys.FFMPEG
FPS = ys.FPS
TRANS_DUR = 0.45

# Reuse palette
BG_DARK = ys.BG_DARK
PANEL_BG = ys.PANEL_BG
CYAN = ys.CYAN
AMBER = ys.AMBER
GREEN = ys.GREEN
MAGENTA = ys.MAGENTA
RED = ys.RED
WHITE = ys.WHITE
TEXT_PRI = ys.TEXT_PRI
TEXT_BRIGHT_SUB = ys.TEXT_BRIGHT_SUB
TEXT_MUT = ys.TEXT_MUT

# Episode Definitions
# segment tuple:
# (t0, t1, ui_name, crt_clip, layout_mode, engine_badge, ch_idx, zoom_label, transition, callout, fx_mode, is_spotlight)
# caption tuple:
# (t0, t1, tag_badge, headline, detail, accent_color)
EPISODES = [
    {
        "num": 1,
        "slug": "01_tutorial_quickstart_dual_hardware_setup",
        "short_slug": "01_short_rev1_rev2_dual_flash_setup",
        "dur": 150.0,
        "short_dur": 36.0,
        "title": "Ep 1: Quick Start & Dual-Hardware Setup (Arcade Rat v2.0)",
        "yt_title": "M-VAVE FM-1 Tutorial #1: Safe Firmware Flash (Rev 1 & Rev 2) + Quick Start (Arcade Rat v2.0)",
        "short_title": "Don't Brick Your New FM-1! Rev 1 & Rev 2 Dual-Flash Safety (v2.0) #synth #firmware",
        "thumb_kicker": "TUTORIAL #1 · SETUP",
        "thumb_h1": "SAFE FLASH +",
        "thumb_h2": "QUICK START",
        "thumb_pill": "REV 1 & REV 2 SAFE",
        "thumb_sub": "WEB SIM · CONFIGURATOR · USB-C",
        "thumb_ui": "ui_configurator_2",
        "thumb_crt": "boot",
        "accent": CYAN,
        "chapters": [
            (0.0, 22.0, "00:00", "Zero-Install Portal & Cold Boot Overview"),
            (22.0, 60.0, "00:22", "8-Slot Browser Configurator & Mapping"),
            (60.0, 105.0, "01:00", "★ Spotlight: Dual-Flash Unprotect & REC+MUTE"),
            (105.0, 150.0, "01:45", "Verified Pac-Man + Live Soundcheck Ready"),
        ],
        "segments": [
            (0.0, 11.0, "ui_splash", "boot", "split_crt", "EP 01 · QUICK START", 0, "COLD BOOT BIOS",
             "flash_pop", (505, 190, 260, 260, "ARCADE RAT v2.0 BOOT"), "boot", False),
            (11.0, 22.0, "ui_landing", None, "full_ui", "BROWSER PORTAL HUB", 0, "PORTAL HUB",
             "crossfade", (280, 510, 880, 150, "WEB SIM + .FWSC DOWNLOAD"), "ken_burns_in", False),
            (22.0, 42.0, "ui_configurator_1", None, "full_ui", "8-SLOT CONFIGURATOR", 1, "8 VERIFIED SLOTS",
             "slide_left", (110, 130, 740, 340, "1,024 KB FLASH BUDGET"), "ken_burns_in", False),
            (42.0, 60.0, "ui_configurator_2", None, "full_ui", "KEYMAP + ECHO + SCANLINES", 1, "CONTROL MAPPING",
             "wipe_diag", (840, 60, 440, 330, "KNOB + TWIN-STICK MAP"), "ken_burns_pan", False),
            (60.0, 86.0, "ui_configurator_2", None, "full_ui", "★ REV1 PUYA + REV2 UCUN", 2, "DUAL-FLASH SAFE",
             "flash_pop", (920, 465, 360, 78, "1-CLICK .FWSC (479 KB)"), "ken_burns_pan", True),
            (86.0, 105.0, "ui_arcade_pacman", "pacman", "split_crt", "★ REC + MUTE INSTANT FLIP", 2, "REC+MUTE HARDWARE FLIP",
             "slide_left", (760, 405, 400, 145, "REC + MUTE <-> GROOVEBOX"), None, True),
            (105.0, 128.0, "ui_synth_0", "synth_0", "split_crt", "NAMCO WSG SYNTH MODE", 3, "SYNTH SOUNDCHECK",
             "wipe_diag", (505, 324, 260, 245, "PRESS MUTE FOR WSG SYNTH"), None, False),
            (128.0, 150.0, "ui_tour", "tour", "split_crt", "ALL 8 CORES READY", 3, "READY TO PRODUCE",
             "crossfade", (225, 190, 960, 240, "FOLLOW EP 2 FOR SOUND DESIGN"), None, False),
        ],
        "captions": [
            (0.0, 11.0, "EP 01 · SETUP", "ARCADE RAT V2.0 — FROM BROWSER TO POCKET SILICON",
             "Run every engine free in Chrome/Firefox or flash directly to M-VAVE FM-1 via USB-C", CYAN),
            (11.0, 22.0, "PORTAL HUB", "STEP 1: TEST EVERYTHING FIRST IN THE WEB WORKBENCH",
             "Zero install required: preview 8 arcade cores, 5 sound chips, 14 songs & 108 SFX pads", GREEN),
            (22.0, 42.0, "CONFIGURATOR", "STEP 2: CUSTOMIZE ALL 8 SLOTS INSIDE 1,024 KB FLASH",
             "Balanced headroom telemetry tracks ROM size across all 8 verified arcade cores", AMBER),
            (42.0, 60.0, "KEY MAPPING", "MAP TEMPEST SPINNER KNOB, D-PAD & TWIN-STICK KEYS",
             "Set default CRT scanlines (50% mask) and Tape Dub Delay before exporting your build", CYAN),
            (60.0, 74.0, "★ SPOTLIGHT", "REV 1 (PUYA) & REV 2 (UCUN) AUTO-UNPROTECT IN C",
             "Clears UC25HQ80 factory lock bits (BP0..BP4) so NVRAM saves never wipe on reboot", AMBER),
            (74.0, 86.0, "1-CLICK FLASH", "FLASH .FWSC IMAGE WITH M-FLASHER OR M-UPGRADE",
             "Hold Knob 1 while plugging USB-C, flash 479 KB image, and reboot straight into C Z80", GREEN),
            (86.0, 105.0, "★ REC + MUTE", "NEVER LOSE STOCK SYNTH: REC + MUTE FLIPS MODES",
             "Keep stock FM-1 Groovebox intact on the same unit alongside Arcade Rat v2.0", CYAN),
            (105.0, 128.0, "MUTE -> SYNTH", "TAP MUTE FOR 3-VOICE NAMCO WSG + OSCILLOSCOPE",
             "Switch instantly between live Pac-Man Z80 gameplay and playable wavetable synthesis", AMBER),
            (128.0, 150.0, "NEXT EPISODE", "NEXT UP: EP 2 — 5-CHIP SOUND DESIGN & LIVE DSP",
             "Deep dive into all 5 synthesis engines, 4 rotary FX knobs & Dry->Wet mixing!", GREEN),
        ],
        "short_segments": [
            (0.0, 4.0, "ui_splash", "boot", "chassis", "EP 01 · FM-1 SETUP TIPS", "DON'T BRICK NEW FM-1 UNITS!", "Why Rev 2 UCUN chips fail saves"),
            (4.0, 14.0, "ui_configurator_2", None, "config_pop", "★ SIGNATURE FIX", "AUTO JDEC + WRSR UNPROTECT", "Clears Rev 1 Puya & Rev 2 UCUN"),
            (14.0, 26.0, "ui_arcade_pacman", "pacman", "crt_hero", "ONE KEY COMBO", "REC + MUTE = DUAL FIRMWARE!", "Flip Arcade <-> Stock Groovebox"),
            (26.0, 36.0, "ui_synth_0", "synth_0", "chassis", "FULL EPISODE 1 LINKED", "ZERO INSTALL OR USB FLASH", "Try free in browser + Full Ep 1!"),
        ],
        "short_captions": [
            (0.0, 4.0, "OWN AN M-VAVE FM-1 SYNTH?", CYAN),
            (4.0, 9.0, "NEW REV 2 UNITS LOCK FLASH!", RED),
            (9.0, 14.0, "V2.0 AUTO-UNLOCKS IT IN C!", GREEN),
            (14.0, 20.0, "PLUS: REC + MUTE FLIPS MODES!", AMBER),
            (20.0, 26.0, "ARCADE CORE OR GROOVEBOX!", CYAN),
            (26.0, 36.0, "WATCH FULL SETUP EP 1 NOW!", GREEN),
        ],
    },
    {
        "num": 2,
        "slug": "02_tutorial_studio_5chip_sound_design_dsp",
        "short_slug": "02_short_5chip_sound_design_ab_switch",
        "dur": 195.0,
        "short_dur": 38.0,
        "title": "Ep 2: Studio Sound Design & Real-Time DSP (5 Soundchips)",
        "yt_title": "M-VAVE FM-1 Tutorial #2: 5 Vintage Sound Chips, Filter Sweeps & Dry→Wet Studio A/B",
        "short_title": "5 Vintage Sound Chips on One Pocket Synth (Raw vs Studio Wet A/B) #sounddesign #synth",
        "thumb_kicker": "TUTORIAL #2 · SOUND DESIGN",
        "thumb_h1": "5 VINTAGE",
        "thumb_h2": "SOUND CHIPS",
        "thumb_pill": "RAW DRY -> STUDIO WET",
        "thumb_sub": "WSG · AY · POKEY · 2A03 · 6-OP FM",
        "thumb_ui": "ui_synth_4",
        "thumb_crt": "synth_4",
        "accent": AMBER,
        "chapters": [
            (0.0, 22.0, "00:00", "5-Chip Synth Architecture & Oscilloscope"),
            (22.0, 72.0, "00:22", "Unprocessed Raw Auditions (All 5 Chips)"),
            (72.0, 118.0, "01:12", "Envelopes, WSG Morph & LPF/Dub DSP Sweeps"),
            (118.0, 195.0, "01:58", "★ Spotlight: Silicon Overture Dry->Wet A/B"),
        ],
        "segments": [
            (0.0, 22.0, "ui_synth_0", "synth_0", "split_crt", "EP 02 · SOUND DESIGN", 0, "SYNTH STUDIO CRT",
             "crossfade", (225, 10, 976, 265, "5 SOUNDCHIPS + 4 ENVELOPES"), None, False),
            (22.0, 32.0, "ui_synth_0", "synth_0", "split_crt", "RAW · 1/5 NAMCO WSG", 1, "NAMCO WSG (RAW DRY)",
             "wipe_diag", (505, 324, 260, 245, "3-VOICE 4-BIT WAVETABLE"), None, False),
            (32.0, 42.0, "ui_synth_1", "synth_1", "split_crt", "RAW · 2/5 AY-3-8910", 1, "AY-3-8910 (RAW DRY)",
             "slide_left", (505, 324, 260, 245, "60HZ BAROQUE SQUARE ARPS"), None, False),
            (42.0, 52.0, "ui_synth_2", "synth_2", "split_crt", "RAW · 3/5 ATARI POKEY", 1, "ATARI POKEY (RAW DRY)",
             "wipe_diag", (505, 324, 260, 245, "POLYNOMIAL GRITTY LEAD"), None, False),
            (52.0, 62.0, "ui_synth_3", "synth_3", "split_crt", "RAW · 4/5 NES 2A03", 1, "NES 2A03 DAC (RAW)",
             "slide_left", (505, 324, 260, 245, "PULSE + TRIANGLE SUB-BASS"), None, False),
            (62.0, 72.0, "ui_synth_4", "synth_4", "split_crt", "RAW · 5/5 6-OP FM", 1, "M-VAVE 6-OP FM (RAW)",
             "wipe_diag", (505, 324, 260, 245, "DX CARRIER BELLS + BASS"), None, False),
            (72.0, 92.0, "ui_synth_0", "synth_0", "split_crt", "KNOB 4 · WSG WAVE 0-7", 2, "WSG WAVE MORPH (0-7)",
             "crossfade", (1055, 326, 108, 126, "KNOB 4: WAVE MORPH 0..7"), None, False),
            (92.0, 106.0, "ui_synth_arp_lfo", "synth_arp_lfo", "split_crt", "KNOB 1 · RESONANT LPF", 2, "LPF CUTOFF SWEEP",
             "slide_left", (760, 326, 108, 126, "KNOB 1: 400HZ -> 12KHZ LPF"), None, False),
            (106.0, 118.0, "ui_synth_arp_lfo", "synth_arp_lfo", "split_crt", "KNOB 2+3 · DUB DELAY", 2, "PING-PONG DUB DELAY",
             "wipe_diag", (860, 326, 200, 126, "DELAY TIME + FEEDBACK 80%"), None, False),
            (118.0, 150.0, "ui_juke_bridge", "juke_overture", "split_crt", "DRY PRE-FX REFERENCE", 3, "DRY ARRANGEMENT FIRST",
             "crossfade", (225, 188, 976, 68, "HEAR RAW NOTES PRE-FX..."), None, False),
            (150.0, 195.0, "ui_juke_final", "juke_overture", "split_crt", "★ STUDIO WET (-14 LUFS)", 3, "WET STUDIO MASTER",
             "flash_pop", (225, 250, 480, 42, "★ CHORUS + DUB + FREEVERB"), "wet_switch", True),
        ],
        "captions": [
            (0.0, 22.0, "EP 02 · SOUND DESIGN", "5 AUTHENTIC SOUND CHIPS WIRED TO A LIVE DSP RACK",
             "Toggle engines with SCL, shape transients with ENV, and visualize waveforms in 60Hz", AMBER),
            (22.0, 32.0, "RAW 1 / 5 · WSG", "NAMCO 3-VOICE WSG: SMOOTH 4-BIT PROM WAVETABLES",
             "Unprocessed raw audio: warm rounded mid-range bass & singing retro leads", AMBER),
            (32.0, 42.0, "RAW 2 / 5 · PSG", "GI AY-3-8910: CLASSIC 60HZ CHIPTUNE CHORD ARPEGGIOS",
             "Fast minor/major triads cut straight through dense synthwave & electro drums", CYAN),
            (42.0, 52.0, "RAW 3 / 5 · POKEY", "ATARI POKEY: GRITTY POLYNOMIAL DISTORTION & SAW",
             "Gritty industrial bite for acid basslines, cyberpunk leads & vector textures", RED),
            (52.0, 62.0, "RAW 4 / 5 · 2A03", "NINTENDO 2A03 APU: CRISP PULSE DUTY + TRIANGLE SUB",
             "Pair clean NES triangle bass with 25% pulse leads — zero mud in the low-mids", GREEN),
            (62.0, 72.0, "RAW 5 / 5 · 6-OP", "M-VAVE 6-OPERATOR FM: DX GLASS BELLS & SLAP BASS",
             "Classic 1980s FM bell transients that bloom into huge stereo pads with chorus", MAGENTA),
            (72.0, 92.0, "KNOB 4 · MORPH", "WSG WAVEFORM MORPHING LIVE ACROSS SLOTS 0 -> 7",
             "Stepped 4-bit harmonic shifts let you automate synth timbres across every bar", AMBER),
            (92.0, 106.0, "KNOB 1 · LPF", "TAME CHIP HIGHS WITH THE 24DB/OCT LADDER FILTER",
             "Hear Cutoff sweep cleanly from 10 kHz down to warm 360 Hz sub-pad territory", CYAN),
            (106.0, 118.0, "KNOB 2+3 · DUB", "DIAL 340 MS PING-PONG DELAY + 80% FEEDBACK",
             "Turn dry mono chip stabs into wide atmospheric stereo dub tails immediately", GREEN),
            (118.0, 150.0, "DRY REFERENCE", "LISTEN DRY FIRST: RAW MULTI-CHIP MIX (0% FX)",
             "Keep pads dry during verses/bridges so your chorus drop hits twice as hard...", AMBER),
            (150.0, 173.0, "★ WET A/B DROP", "BOOM — ENGAGE CHORUS + PING-PONG DUB + REVERB!",
             "Kick-ducked stereo pads open headroom automatically around punchy 808/909 drums", GREEN),
            (173.0, 195.0, "MIX TAKEAWAY", "PAIR RAW POCKET CHIPS WITH STEREO WET BUSSES",
             "Next up: Ep 3 shows how to automate all 4 knobs straight from your DAW via MIDI!", CYAN),
        ],
        "short_segments": [
            (0.0, 8.0, "ui_synth_0", "synth_0", "crt_hero", "KNOB 4: WAVE 0 -> 7", "MORPHER: NAMCO 4-BIT WSG!", "Stepped wavetable timbre sweep"),
            (8.0, 18.0, "ui_synth_arp_lfo", "synth_arp_lfo", "chassis", "KNOB 1 LPF · 10K -> 360HZ", "CLEAN 24DB LADDER FILTER", "Dial harsh square grit smooth"),
            (18.0, 24.0, "ui_juke_bridge", "juke_overture", "crt_hero", "0% FX RAW CHIPS", "HEAR DRY ARRANGEMENT FIRST...", "Hold breath for beat drop..."),
            (24.0, 38.0, "ui_juke_final", "juke_overture", "chassis", "★ -14 LUFS STUDIO FX", "BOOM: FULL WET CHORUS + REVERB!", "5 Chips + DSP · Watch Ep 2!"),
        ],
        "short_captions": [
            (0.0, 8.0, "4-BIT WSG WAVE MORPHING!", AMBER),
            (8.0, 18.0, "SWEEP THE 24DB LPF FILTER!", CYAN),
            (18.0, 24.0, "FIRST, RAW DRY CHIPS...", AMBER),
            (24.0, 38.0, "BOOM — FULL STUDIO WET FX!", GREEN),
        ],
    },
    {
        "num": 3,
        "slug": "03_tutorial_studio_daw_webmidi_export",
        "short_slug": "03_short_webmidi_cc_and_stems",
        "dur": 185.0,
        "short_dur": 38.0,
        "title": "Ep 3: DAW Integration, WebMIDI Automation & .MID Export",
        "yt_title": "M-VAVE FM-1 Tutorial #3: Full WebMIDI CC Automation & DAW Multi-Stem Export (v2.0)",
        "short_title": "Control 5 Retro Sound Chips Straight from Ableton/FL Studio via WebMIDI! #midi #daw",
        "thumb_kicker": "TUTORIAL #3 · DAW & MIDI",
        "thumb_h1": "WEBMIDI CCs",
        "thumb_h2": "+ DAW STEMS",
        "thumb_pill": "NOTE-FOR-NOTE SMF-1",
        "thumb_sub": "CC 74/91/71/19 · NOTES 36-74 · .MID",
        "thumb_ui": "ui_juke_final",
        "thumb_crt": "juke_overture",
        "accent": CYAN,
        "chapters": [
            (0.0, 25.0, "00:00", "WebMIDI Hardware & DAW Setup"),
            (25.0, 75.0, "00:25", "Complete CC & Note 36-74 Automation Lanes"),
            (75.0, 140.0, "01:15", "★ Spotlight: Soloed Multi-Stem DAW Layering"),
            (140.0, 185.0, "02:20", "1-Click .MID Export & 9 Arrangement Templates"),
        ],
        "segments": [
            (0.0, 25.0, "ui_synth_4", "synth_4", "split_crt", "EP 03 · DAW + WEBMIDI", 0, "WEBMIDI READY",
             "crossfade", (255, 625, 910, 215, "NOTES 48-74 = C3 TO D5"), None, False),
            (25.0, 47.0, "ui_synth_arp_lfo", "synth_arp_lfo", "split_crt", "CC 7 / 74 · FILTER LANE", 1, "CC 74 LPF AUTOMATION",
             "slide_left", (760, 326, 108, 126, "CC 74 / 16 = LPF CUTOFF"), None, False),
            (47.0, 75.0, "ui_synth_arp_lfo", "synth_arp_lfo", "split_crt", "CC 91 / 71 / 19 · FX", 1, "DELAY + WAVE CC LANES",
             "wipe_diag", (860, 326, 305, 126, "CC 91 DELAY · CC 71 FB · CC 19 WAVE"), None, False),
            (75.0, 99.0, "ui_juke_intro", "juke_overture", "split_crt", "★ STEM 1+2: DRUMS & BASS", 2, "STEMS: DRUMS + FM BASS",
             "flash_pop", (505, 344, 245, 245, "★ TRACK 1038 DRUMS + BASS"), None, True),
            (99.0, 140.0, "ui_juke_final", "juke_overture", "split_crt", "★ STEM 3+4: FULL 6-OP MIX", 2, "FULL MULTI-STEM LOCK",
             "flash_pop", (225, 58, 976, 100, "★ 100% NOTE-FOR-NOTE SMF-1"), None, True),
            (140.0, 185.0, "ui_juke_bridge", "juke_overture", "split_crt", "9 .MID TEMPLATES EXPORT", 3, "DOWNLOAD .MID STEMS",
             "wipe_diag", (685, 250, 130, 42, "1-CLICK DOWNLOAD .MID"), None, False),
        ],
        "captions": [
            (0.0, 25.0, "EP 03 · WEBMIDI", "NOTES 48-74 MAP 1:1 FROM ANY DAW OR USB KEYBOARD",
             "Use Chrome WebMIDI to sequence Arcade Rat live from Ableton, FL Studio, Logic or Reaper", CYAN),
            (25.0, 47.0, "CC 74 / CC 16", "AUTOMATE KNOB 1 (LPF) SMOOTHLY OVER 400 HZ – 12 KHZ",
             "Draw DAW CC 74 filter curves to automate buildups and vocal-space subtractive dips", AMBER),
            (47.0, 75.0, "CC 91 · 71 · 19", "CC 91 DELAY TIME · CC 71 FEEDBACK · CC 19 WAVE",
             "Plus CC 7 = Master Gain, and Notes 36-43 trigger arcade Fire/Jump/Coin actions", GREEN),
            (75.0, 87.0, "★ STEM LAYER 1", "PRINT STEMS CLEAN: START WITH SOLO 808/909 DRUMS",
             "Silicon Overture packs 1,038 percussion hits cleanly separated from tonal busses", CYAN),
            (87.0, 99.0, "★ STEM LAYER 2", "ADD SUB-TRIANGLE & 6-OP SLAP BASS — ZERO PHASE MUD",
             "Sidechain bass -28% under kick transients for instant punchy mix translation", AMBER),
            (99.0, 113.0, "★ STEM LAYER 3", "ADD STEREO CHORUS PADS TO FILL OUT THE WIDENESS",
             "Detuned stereo chorus opens up the sides while keeping the center clean for bass", MAGENTA),
            (113.0, 140.0, "★ FULL MIX LOCK", "DROP LEAD FM MELODIES — 3,443 NOTES IN PARITY!",
             "Browser SMF-1 engine matches the offline 320k studio master down to every hi-hat", GREEN),
            (140.0, 165.0, "1-CLICK .MID", "EXPORT ANY OF THE 9 MULTI-SECTION .MID ARRANGEMENTS",
             "Click Download .MID (43 to 191 bars) and drag straight onto your DAW timeline", AMBER),
            (165.0, 185.0, "NEXT EPISODE", "NEXT UP: EP 4 — 16-STEP TRACKER BEATMAKING",
             "Turn to Episode 4 to program 16-step polyrhythmic grooves and 808 beats directly!", CYAN),
        ],
        "short_segments": [
            (0.0, 7.0, "ui_juke_intro", "juke_overture", "crt_hero", "STEM 1: 808/909 DRUMS", "HOW TO RECORD CHIP STEMS!", "Start clean with solo drums"),
            (7.0, 14.0, "ui_juke_bridge", "juke_overture", "crt_hero", "STEM 2: + SUB & FM BASS", "LAYER BASS WITH ZERO MUD", "28% kick ducking built in"),
            (14.0, 22.0, "ui_synth_arp_lfo", "synth_arp_lfo", "chassis", "STEM 3: + CHORUS PADS", "AUTOMATE CC 74 / 91 / 19", "DAW MIDI lanes control hardware"),
            (22.0, 38.0, "ui_juke_final", "juke_overture", "chassis", "★ 3,443-NOTE SMF-1 ENGINE", "ALL STEMS + 1-CLICK .MID!", "Download .MID stems · Watch Ep 3!"),
        ],
        "short_captions": [
            (0.0, 7.0, "STEP 1: SOLO 808 DRUM STEM", CYAN),
            (7.0, 14.0, "STEP 2: LAYER FM + SUB BASS", AMBER),
            (14.0, 22.0, "STEP 3: STEREO CHORUS PADS", MAGENTA),
            (22.0, 38.0, "STEP 4: DROP FULL 3,443 NOTES!", GREEN),
        ],
    },
    {
        "num": 4,
        "slug": "04_tutorial_beatmaking_16step_tracker",
        "short_slug": "04_short_16step_tracker_beatmaking",
        "dur": 185.0,
        "short_dur": 38.0,
        "title": "Ep 4: Beatmaking I — 16-Step Multi-Chip Tracker Grooves",
        "yt_title": "M-VAVE FM-1 Tutorial #4: 16-Step Chiptune Tracker, 808 Drums & Beatmaking Tricks",
        "short_title": "Build Punchy 16-Step Chiptune & 808 Beats on a Pocket FM Synth! #beatmaking #tracker",
        "thumb_kicker": "TUTORIAL #4 · BEATMAKING",
        "thumb_h1": "16-STEP",
        "thumb_h2": "BEAT TRACKER",
        "thumb_pill": "4 CHANNELS + 808 DRUMS",
        "thumb_sub": "124-148 BPM · STEP AUDIT · DUB",
        "thumb_ui": "ui_tracker_p0",
        "thumb_crt": "tracker",
        "accent": GREEN,
        "chapters": [
            (0.0, 30.0, "00:00", "4-Channel Multi-Chip Tracker Overview"),
            (30.0, 80.0, "00:30", "Step Toggling & Paused [STEP] Audition"),
            (80.0, 135.0, "01:20", "★ Spotlight: 8 Factory Patterns & Dub Throws"),
            (135.0, 185.0, "02:15", "Full Beat Arrangement & Chorus Drop"),
        ],
        "segments": [
            (0.0, 30.0, "ui_tracker_p0", "tracker", "split_crt", "EP 04 · 16-STEP TRACKER", 0, "16-STEP TRACKER GRID",
             "crossfade", (225, 130, 976, 155, "4 SIMULTANEOUS CHIP TRACKS"), None, False),
            (30.0, 50.0, "ui_tracker_p1", "tracker", "split_crt", "STEP EDIT · 124 BPM DUB", 1, "PAUSED SINGLE-STEP AUDIT",
             "slide_left", (355, 232, 420, 56, "STEP BUTTON AUDITIONS HITS"), None, False),
            (50.0, 80.0, "ui_tracker_p2", "tracker", "split_crt", "RAW 144 BPM ARPS + 808", 1, "SPEED RUN 144 BPM",
             "wipe_diag", (225, 165, 976, 80, "01-08 BPM LOCKED PATTERNS"), None, False),
            (80.0, 106.0, "ui_tracker_p7", "tracker", "split_crt", "★ TOCCATA + TEMPO SWITCH", 2, "LIVE PATTERN SWITCHING",
             "flash_pop", (225, 165, 976, 80, "★ INSTANT BPM LOCK ON CYCLE"), None, True),
            (106.0, 135.0, "ui_synth_arp_lfo", "tracker", "split_crt", "★ DUB DELAY ON SNARE HITS", 2, "KNOB 2+3 DUB TRACKER",
             "slide_left", (860, 326, 200, 126, "★ DUB THROW WHILE SEQUENCING"), None, True),
            (135.0, 185.0, "ui_juke_final", "juke_overture", "split_crt", "TRACKER -> FULL BEAT DROP", 3, "FULL BEAT ARRANGEMENT",
             "flash_pop", (505, 344, 245, 245, "808 + FM + CHIP COUNTERPOINT"), None, False),
        ],
        "captions": [
            (0.0, 30.0, "EP 04 · TRACKER", "4 SIMULTANEOUS CHIP TRACKS + TR-808/909 DRUMS",
             "Play Kick, Snare, Hi-Hat, Sub-Bass and Chiptune Arps locked to 16 steps", GREEN),
            (30.0, 50.0, "SINGLE STEP", "USE [STEP] WHILE PAUSED TO AUDITON SINGLE NOTES",
             "Lock down Pac-Mania Dub (124 BPM) bass & kick pocket before adding top arps", CYAN),
            (50.0, 80.0, "ALL 8 PATTERNS", "8 FACTORY PATTERNS SPANNING 124 TO 148 BPM",
             "Hear zero-processing chip arpeggios locked cleanly over modeled 808 punch", AMBER),
            (80.0, 106.0, "★ SPOTLIGHT", "SWITCH PATTERNS MID-GROOVE WITH ZERO DRIFT",
             "Instant tempo sync lets you flip from Arcade Rat (132) to Tempest (148 BPM) live", AMBER),
            (106.0, 135.0, "★ DUB THROW", "PRODUCER TRICK: RIDE KNOB 2 + 3 ON THE 16-STEP GROOVE",
             "Bump Feedback to 70% right before snare hits to create bouncing 3/16th dub echoes", GREEN),
            (135.0, 160.0, "FULL GROOVE", "PRESS SPACE/ENTER TO START & STOP ON BEAT 1",
             "Stack tracker grooves against external drum machines or DAW clips effortlessly", CYAN),
            (160.0, 185.0, "NEXT EPISODE", "NEXT UP: EP 5 — 108-PAD SFX SOUNDBOARD FOR DROPS",
             "Use all 4 arcade sound banks as explosive hip-hop & EDM transition ear candy!", AMBER),
        ],
        "short_segments": [
            (0.0, 12.0, "ui_tracker_p1", "tracker", "crt_hero", "STEP 1: 124 BPM 808 POCKET", "PROGRAM 16-STEP CHIP BEATS", "Audit single hits with [STEP]"),
            (12.0, 26.0, "ui_tracker_p2", "tracker", "chassis", "★ ZERO-DRIFT BPM SWITCH", "8 FACTORY PATTERNS (124-148)", "4 Chips + 808 running together"),
            (26.0, 38.0, "ui_juke_final", "juke_overture", "chassis", "SPACEBAR BEAT DROP!", "PLUS LIVE DUB DELAY THROWS!", "Build grooves · Watch Ep 4 now!"),
        ],
        "short_captions": [
            (0.0, 12.0, "PROGRAM 808 + CHIP STEPS", GREEN),
            (12.0, 26.0, "CYCLE 8 PATTERNS ZERO DRIFT!", AMBER),
            (26.0, 38.0, "DROP BEATS WITH DUB DELAY!", CYAN),
        ],
    },
    {
        "num": 5,
        "slug": "05_tutorial_beatmaking_108sfx_soundboard",
        "short_slug": "05_short_108sfx_ear_candy_risers",
        "dur": 165.0,
        "short_dur": 36.0,
        "title": "Ep 5: Beatmaking II — 108-Pad SFX Soundboard & Risers",
        "yt_title": "M-VAVE FM-1 Tutorial #5: 108 Pure-Synth Arcade SFX Pads for Drops & Risers (v2.0)",
        "short_title": "108 Pure-Synth Arcade SFX Pads Inside a Pocket FM Synth! (Zero Samples) #sfx #beats",
        "thumb_kicker": "TUTORIAL #5 · EAR CANDY",
        "thumb_h1": "108 ARCADE",
        "thumb_h2": "SFX PADS",
        "thumb_pill": "4 BANKS · ZERO SAMPLES",
        "thumb_sub": "PADS · MIDI TRIGGER · DUB RISERS",
        "thumb_ui": "ui_sfx_bank3",
        "thumb_crt": "sfx_bank3",
        "accent": MAGENTA,
        "chapters": [
            (0.0, 25.0, "00:00", "Zero-Sample Pure Oscillator Soundboard"),
            (25.0, 89.0, "00:25", "Banks 1 & 2: Golden Age & Nintendo Ear Candy"),
            (89.0, 125.0, "01:29", "★ Spotlight: Banks 3 & 4 Vector Booms & FM Stabs"),
            (125.0, 165.0, "02:05", "Turnarounds, Delay Risers & Full Drop"),
        ],
        "segments": [
            (0.0, 25.0, "ui_sfx_bank1", "sfx_bank1", "split_crt", "EP 05 · 108 SFX PADS", 0, "4-BANK SFX ARCHITECTURE",
             "crossfade", (225, 10, 976, 270, "27 SILICONE KEYS x 4 BANKS"), None, False),
            (25.0, 57.0, "ui_sfx_bank1", "sfx_bank1", "split_crt", "BANK 1 · GOLDEN AGE PADS", 1, "BANK 1 · GOLDEN AGE",
             "slide_left", (225, 100, 976, 175, "WAKA · GALAGA · PAC-BOOT FILLS"), None, False),
            (57.0, 89.0, "ui_sfx_bank2", "sfx_bank2", "split_crt", "BANK 2 · NINTENDO 8-BIT", 1, "BANK 2 · NINTENDO 2A03",
             "wipe_diag", (225, 12, 976, 55, "BANK 2: 2A03 CHIRPS & JUMPS"), None, False),
            (89.0, 125.0, "ui_sfx_bank3", "sfx_bank3", "split_crt", "★ BANK 3+4 · VECTOR & FM", 2, "VECTOR BOOMS & FM STABS",
             "flash_pop", (225, 65, 976, 215, "★ ZERO EXTERNAL SAMPLES IN V2.0"), None, True),
            (125.0, 145.0, "ui_sfx_bank4", "sfx_bank4", "split_crt", "★ DSP DUB RISER THROWS", 3, "DUB RISER TURNAROUNDS",
             "glitch_cut", (860, 344, 200, 118, "★ FEED PADS INTO DUB DELAY"), None, True),
            (145.0, 165.0, "ui_juke_final", "sfx_bank4", "split_crt", "BEAT + SFX ACCENTS LOCKED", 3, "FULL DROP EAR CANDY",
             "flash_pop", (255, 645, 910, 215, "PLAY LIVE ON 27 KEYS OR MIDI"), None, False),
        ],
        "captions": [
            (0.0, 25.0, "EP 05 · 108 SFX", "108 PURE SYNTHESIZED SFX PADS — ZERO SAMPLES",
             "v2.0 removed all external voice ROMs: every laser, boom, coin & stab runs pure DSP", MAGENTA),
            (25.0, 57.0, "BANK 1 · FILLS", "BANK 1: TURN WAKA & BOOT CHIMES INTO SNARE FILLS",
             "Punch pads on beat 4 before a drop using QWERTY, touch, or MIDI Notes 48-74", AMBER),
            (57.0, 89.0, "BANK 2 · NES", "BANK 2 NINTENDO: CRISP JUMP CHIRPS & SPARKLES",
             "Layer bright 2A03 transients cleanly on top of hi-hat off-beats without clutter", CYAN),
            (89.0, 125.0, "★ BANK 3 & 4", "★ ASTEROIDS POKEY SUB-BOOMS & YM2151 FM REVS",
             "Deep sub explosions replace 808 impact drops; FM tire skids & laser sweeps act as risers", MAGENTA),
            (125.0, 145.0, "★ DUB RISERS", "ROUTE SFX HITS INTO LPF + HIGH DUB FEEDBACK",
             "One Tempest zap into 80% feedback ping-pong delay creates an instant transition sweep", GREEN),
            (145.0, 165.0, "NEXT EPISODE", "NEXT UP: EP 6 — FULL LIVE PERFORMANCE & FX",
             "Put everything together on stage with Tape Rewind, RAM Bender & 2x CRT visuals!", AMBER),
        ],
        "short_segments": [
            (0.0, 12.0, "ui_sfx_bank1", "sfx_bank1", "chassis", "4 BANKS x 27 PADS", "108 PURE SYNTHESIZED SFX!", "Zero samples · Pure oscillators"),
            (12.0, 24.0, "ui_sfx_bank3", "sfx_bank3", "crt_hero", "★ BANK 3/4 VECTOR + FM", "POKEY BOOMS + YM2151 STABS!", "Trigger live on beat 4 fills"),
            (24.0, 36.0, "ui_sfx_bank4", "sfx_bank4", "chassis", "DSP DUB DELAY RISERS!", "TURN LASERS INTO DUB DROPS!", "Route into LPF + Ep 5 live now!"),
        ],
        "short_captions": [
            (0.0, 12.0, "108 ZERO-SAMPLE ARCADE SFX!", MAGENTA),
            (12.0, 24.0, "POKEY BOOMS + FM CAR REVS!", AMBER),
            (24.0, 36.0, "TURN ZAPS INTO DUB RISERS!", GREEN),
        ],
    },
    {
        "num": 6,
        "slug": "06_tutorial_live_performance_stage_fx",
        "short_slug": "06_short_live_performance_rewind_glitch",
        "dur": 205.0,
        "short_dur": 40.0,
        "title": "Ep 6: Live Performance — Section Drops, Rewind & Glitch FX",
        "yt_title": "M-VAVE FM-1 Tutorial #6: Live Performance Sets, Tape Rewind & Z80 Glitch Drops (v2.0)",
        "short_title": "Performing Live with Tape Rewind & Z80 RAM Glitch Drops on FM-1! #liveperformance #synth",
        "thumb_kicker": "TUTORIAL #6 · LIVE STAGE",
        "thumb_h1": "LIVE SETS +",
        "thumb_h2": "REWIND/GLITCH",
        "thumb_pill": "PRO STAGE FX RIG",
        "thumb_sub": "SECTION JUMPS · REW · BEND · 2X CRT",
        "thumb_ui": "ui_glitch",
        "thumb_crt": "glitch",
        "accent": RED,
        "chapters": [
            (0.0, 35.0, "00:00", "Stage Hygiene: REC+MUTE & Panic Safety"),
            (35.0, 85.0, "00:35", "Live Set Section Jumps (Silicon Overture)"),
            (85.0, 135.0, "01:25", "★ Spotlight: Filter Drop + Tape Rewind + Glitch"),
            (135.0, 205.0, "02:15", "Closing Encore + 2x CRT / XY Scope Visuals"),
        ],
        "segments": [
            (0.0, 35.0, "ui_arcade_pacman", "pacman", "split_crt", "EP 06 · LIVE STAGE", 0, "STAGE HYGIENE & SETUP",
             "crossfade", (780, 378, 375, 118, "REC+MUTE · MASTER · AUDIO SAFE"), None, False),
            (35.0, 60.0, "ui_juke_intro", "juke_overture", "split_crt", "LIVE SECTION JUMPING", 1, "VERSE -> CHORUS JUMPS",
             "slide_left", (225, 196, 976, 56, "10 CLICKABLE SECTION PILLS"), None, False),
            (60.0, 85.0, "ui_juke_bridge", "juke_overture", "split_crt", "BRIDGE SOLO IMPROVISATION", 1, "BRIDGE BREAKDOWN",
             "wipe_diag", (255, 645, 910, 215, "PLAY LIVE LEADS OVER BACKING"), None, False),
            (85.0, 107.0, "ui_juke_final", "juke_overture", "split_crt", "★ LPF BUILD -> CHORUS SNAP", 2, "FILTER BUILDUP + DROP",
             "flash_pop", (760, 344, 402, 118, "★ SWEEP CUTOFF THEN SNAP OPEN"), "wet_switch", True),
            (107.0, 121.0, "ui_rewind", "rewind", "split_crt", "★ LIVE TAPE REWIND DROP", 2, "TAPE REWIND SCRUB",
             "glitch_cut", (1076, 376, 78, 56, "★ HOLD [REC / REWIND] LIVE"), "rewind", True),
            (121.0, 135.0, "ui_glitch", "glitch", "split_crt", "★ Z80 RAM CIRCUIT BEND", 2, "Z80 RAM GLITCH BENDER",
             "glitch_cut", (1016, 316, 68, 54, "★ TAP [EDIT / GLITCH] + RECOVER"), "glitch", True),
            (135.0, 165.0, "ui_vector_osc", "vector_osc", "split_crt", "XY LISSAJOUS VECTOR SCOPE", 3, "PROJECTOR XY VECTOR",
             "flash_pop", (505, 324, 260, 245, "REAL-TIME STAGE VISUALIZER"), None, False),
            (165.0, 205.0, "ui_zoom_pacman", "pacman", "split_crt", "2X CRT ZOOM ENCORE FINALE", 3, "2X CRT STAGE ENCORE",
             "crossfade", (390, 124, 646, 650, "PRESS Z / K FOR PROJECTOR MODE"), None, False),
        ],
        "captions": [
            (0.0, 35.0, "EP 06 · LIVE STAGE", "PERFORM LIVE SAFELY — REC+MUTE & PANIC GUARD",
             "Keep REC+MUTE mapped for instant groovebox fallback; window blur releases notes safely", AMBER),
            (35.0, 60.0, "SECTION JUMPS", "USE JUKEBOX SECTION PILLS LIKE SCENE LAUNCHERS",
             "Jump seamlessly between Intro, Chorus, and Bridge to stretch your live arrangement", CYAN),
            (60.0, 85.0, "IMPROVISATION", "PLAY CHROMATIC 6-OP FM OR POKEY LEADS LIVE",
             "27 velocity keys + Octave buttons (-2..+2) stay live while tracks back you up", GREEN),
            (85.0, 107.0, "★ FILTER BUILD", "★ PULL LPF KNOB 1 DOWN -> SNAP OPEN ON BEAT 1!",
             "Raise Dub Feedback alongside filter narrowing, then release right into Final Chorus", GREEN),
            (107.0, 121.0, "★ TAPE REWIND", "★ HOLD [REC / REWIND] FOR A LIVE BACKSPIN BREAK",
             "Reverse-scrubs frames and pitch like a turntable spinback — release to snap back in", MAGENTA),
            (121.0, 135.0, "★ RAM BENDER", "★ TAP [EDIT / GLITCH] FOR Z80 BUS CORRUPTION!",
             "Stutter audio/visual sprites cleanly with 100% crash-free single-tap clean recovery", RED),
            (135.0, 165.0, "XY VISUALS", "FEED PROJECTORS VIA X-Y SCOPE & 2X CRT ZOOM (Z)",
             "Toggle authentic 50% CRT scanlines (K) for crisp retro concert backdrops at 60 fps", CYAN),
            (165.0, 205.0, "SERIES COMPLETE", "FULL 6-EPISODE WORKBENCH + .FWSC LIVE ON WEB",
             "Thanks for watching the Arcade Rat v2.0 Masterclass — links & .MID stems below!", AMBER),
        ],
        "short_segments": [
            (0.0, 10.0, "ui_juke_bridge", "juke_overture", "crt_hero", "4-BAR LPF SWEEP", "3 INSANE LIVE STAGE FX!", "Pull Cutoff Knob 1 down..."),
            (10.0, 19.0, "ui_juke_final", "juke_overture", "chassis", "SNAP DROP ON BEAT 1!", "FULL WET STUDIO EXPLOSION!", "Instant Chorus Scene Launch"),
            (19.0, 29.0, "ui_glitch", "glitch", "crt_hero", "★ REWIND + Z80 RAM BEND", "REVERSE SCRUB + RAM GLITCH!", "Live stutters zero crashes"),
            (29.0, 40.0, "ui_vector_osc", "vector_osc", "chassis", "2X CRT + XY PROJECTOR", "PLUS XY VECTOR VISUALIZER!", "Full Live Performance Ep 6!"),
        ],
        "short_captions": [
            (0.0, 10.0, "TRICK 1: 4-BAR LPF DROP BUILD...", CYAN),
            (10.0, 19.0, "SNAP OPEN INTO FULL WET MIX!", GREEN),
            (19.0, 29.0, "TRICK 2: REWIND + Z80 GLITCH!", RED),
            (29.0, 40.0, "TRICK 3: 2X CRT STAGE VISUALS!", AMBER),
        ],
    },
]


def _make_cache() -> ys.AssetCache:
    c = ys.AssetCache()
    c.f_ep_pill = ImageFont.truetype(ys.FONT_MONO_BOLD, 20)
    return c


def draw_spotlight_badge(draw: ImageDraw.ImageDraw, font_tag: ImageFont.FreeTypeFont, local_t: float) -> None:
    pulse = 0.5 + 0.5 * math.sin(local_t * 6.0)
    col = ys.lerp_col(AMBER, WHITE, 0.25 * pulse)
    txt = "★ SIGNATURE FIRMWARE FEATURE"
    tb = draw.textbbox((0, 0), txt, font=font_tag)
    pw = (tb[2] - tb[0]) + 32
    px = 1920 - pw - 26
    py = 22
    draw.rounded_rectangle((px + 2, py + 2, px + pw + 2, py + 38), radius=8, fill=(0, 0, 0))
    draw.rounded_rectangle((px, py, px + pw, py + 36), radius=8, fill=(44, 28, 6), outline=col, width=2)
    draw.text((px + 16, py + 7), txt, fill=WHITE, font=font_tag)


def render_episode_stage(cache: ys.AssetCache, ep: dict, seg: tuple, abs_t: float, tel: list, base_tuple: tuple) -> Image.Image:
    stage_base, mapped_crt, ui_box, scale_xy = base_tuple
    layout_mode = seg[4]
    fx_mode = seg[10]
    is_spot = seg[11]
    local_t = max(0.0, abs_t - seg[0])
    seg_dur = max(0.1, seg[1] - seg[0])

    crop_offset = (0, 0)
    if layout_mode == "full_ui" and fx_mode in ("ken_burns_in", "ken_burns_pan"):
        u = ys.ease_in_out_sine(local_t / seg_dur)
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
        stage_img, _, ui_box, scale_xy = ys.build_stage_backdrop(cache, seg[2], "full_ui", seg[7], (cx0, cy0, cw, ch))
    else:
        stage_img = stage_base.copy()

    draw = ImageDraw.Draw(stage_img)

    local_f = int(round(local_t * FPS))
    crt_img = cache.get_crt(seg[3], local_f)
    if crt_img is not None and mapped_crt is not None:
        cx, cy, cw, ch = mapped_crt
        crt_big = crt_img.resize((480, 480), Image.Resampling.NEAREST)

        if fx_mode == "rewind":
            rd = ImageDraw.Draw(crt_big)
            bar_y = int(((local_t * 3.1) % 1.0) * 440)
            by2 = (bar_y + 220) % 455
            rd.rectangle((0, bar_y, 480, bar_y + 14), fill=(255, 255, 255))
            rd.rectangle((0, by2, 480, by2 + 6), fill=(243, 104, 224))
            rd.rounded_rectangle((14, 424, 248, 464), radius=6, fill=(24, 8, 32), outline=MAGENTA, width=2)
            rd.text((26, 434), f"<< REW 2.0X · -{int(local_f):04d}", fill=WHITE, font=cache.f_hdr)

        elif fx_mode == "glitch":
            bass_e = sum(tel[4][:6]) / (6.0 * 255.0)
            if bass_e > 0.35 or (local_f % 24 < 6):
                shift = 4 + int(bass_e * 8)
                r, g, b = crt_big.split()
                crt_big = Image.merge("RGB", (ImageChops.offset(r, shift, 0), g, ImageChops.offset(b, -shift, 0)))
            gd = ImageDraw.Draw(crt_big)
            gd.rounded_rectangle((14, 424, 304, 464), radius=6, fill=(40, 8, 12), outline=RED, width=2)
            hex_addr = 0x4E00 + ((local_f * 7) & 0xFF)
            gd.text((26, 434), f"Z80 BUS: 0x{hex_addr:04X} BEND!", fill=WHITE, font=cache.f_hdr)

        elif fx_mode == "boot" and local_t < 0.45:
            crt_big = ImageEnhance.Brightness(crt_big).enhance(1.0 + (0.45 - local_t) * 1.1)

        crt_big = ImageChops.multiply(crt_big, cache.crt_scanlines_mask)
        stage_img.paste(crt_img.resize((cw, ch), Image.Resampling.NEAREST), (cx, cy))

        bass_energy = sum(tel[4][:5]) / (5.0 * 255.0)
        mx, my = 1330, 16
        pulse_col = ys.lerp_col(AMBER if is_spot else CYAN, GREEN if fx_mode == "wet_switch" else AMBER, ys.clamp(bass_energy * 1.4))
        bw = 3 + int(round(bass_energy * 4))
        draw.rounded_rectangle((mx + 42 - bw, my + 48 - bw, mx + 522 + bw, my + 528 + bw), radius=12, outline=pulse_col, width=bw)
        stage_img.paste(crt_big, (mx + 42, my + 48))

        dot_on = (local_f % 36) < 22
        draw.rounded_rectangle((mx + 392, my + 12, mx + 542, my + 38), radius=6, fill=(10, 20, 30), outline=(48, 86, 118))
        draw.ellipse((mx + 404, my + 19, mx + 416, my + 31), fill=GREEN if dot_on else (30, 80, 50))
        draw.text((mx + 424, my + 16), "LIVE 60HZ", fill=TEXT_PRI, font=cache.f_small)

    # Active accent color from timed caption
    cap = ys.find_caption(abs_t, ep["captions"])
    accent = cap[5] if cap else ep["accent"]
    ys.apply_callout_spotlight(draw, seg, ui_box, scale_xy, local_t, accent, cache.f_small, crop_offset)

    # Wet switch laser wave
    if fx_mode == "wet_switch" and local_t < 2.6:
        if local_t < 0.45:
            lx = int(ys.ease_out_cubic(local_t / 0.45) * 1920)
            draw.rectangle((max(0, lx - 28), 0, min(1920, lx + 8), 808), fill=(120, 255, 190))
            draw.line((lx, 0, lx, 808), fill=WHITE, width=5)
        alpha = 1.0 if local_t < 1.8 else max(0.0, 1.0 - (local_t - 1.8) / 0.8)
        if alpha > 0.05:
            impact_txt = "STUDIO WET FX ENGAGED · CHORUS + DUB DELAY + FREEVERB"
            tb = draw.textbbox((0, 0), impact_txt, font=cache.f_impact)
            bw = (tb[2] - tb[0]) + 60
            bx = (1920 - bw) // 2
            by = 38 - int(round((1.0 - alpha) * 18))
            draw.rounded_rectangle((bx, by, bx + bw, by + 72), radius=12, fill=(8, 32, 22), outline=GREEN, width=3)
            draw.text((bx + 30, by + 16), impact_txt, fill=WHITE, font=cache.f_impact)

    if is_spot and layout_mode == "full_ui":
        draw_spotlight_badge(draw, cache.f_small, local_t)
    elif is_spot:
        # Place Spotlight pill cleanly inside top-left HUD bar area (over dark margin or bottom of right monitor header)
        draw_spotlight_badge(draw, cache.f_small, local_t) if mapped_crt is None else None
        if mapped_crt is not None:
            pulse = 0.5 + 0.5 * math.sin(local_t * 6.0)
            sc = ys.lerp_col(AMBER, WHITE, 0.25 * pulse)
            draw.rounded_rectangle((1330, 16, 1894, 792), radius=14, outline=sc, width=4)
            txt = "★ SIGNATURE FEATURE"
            tb = draw.textbbox((0, 0), txt, font=cache.f_small)
            pw = (tb[2] - tb[0]) + 24
            draw.rounded_rectangle((1500, 14, 1500 + pw, 40), radius=6, fill=(56, 36, 6), outline=sc, width=2)
            draw.text((1512, 18), txt, fill=WHITE, font=cache.f_small)

    return stage_img


def overlay_ep_bumper(frame: Image.Image, ep: dict, ch_idx: int, ch_t_rel: float, cache: ys.AssetCache, accent: tuple[int, int, int]) -> Image.Image:
    dur = 1.65 if ch_idx == 0 else 1.40
    if ch_t_rel >= dur:
        return frame
    in_u = ys.ease_out_cubic(min(1.0, ch_t_rel / 0.28))
    out_u = 1.0 if ch_t_rel < dur - 0.30 else max(0.0, (dur - ch_t_rel) / 0.30)
    alpha = in_u * out_u
    if alpha <= 0.02:
        return frame

    overlay = Image.new("RGBA", (1920, 808), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    slide_y = int(round((1.0 - in_u) * 24))
    bx0, by0, bx1, by1 = 150, 296 + slide_y, 1770, 474 + slide_y
    a_bg, a_br = int(228 * alpha), int(250 * alpha)

    od.rounded_rectangle((bx0 + 6, by0 + 8, bx1 + 6, by1 + 8), radius=16, fill=(0, 0, 0, int(130 * alpha)))
    od.rounded_rectangle((bx0, by0, bx1, by1), radius=16, fill=(8, 12, 22, a_bg), outline=(accent[0], accent[1], accent[2], a_br), width=3)
    od.rectangle((bx0, by0 + 18, bx0 + 12, by1 - 18), fill=(AMBER[0], AMBER[1], AMBER[2], a_br))

    if ch_idx == 0:
        num_txt = f"E{ep['num']}"
        kicker = f"ARCADE RAT V2.0 MASTERCLASS · EPISODE {ep['num']:02d} OF 06"
        title_txt = ep["title"].upper()
    else:
        num_txt = f"{ch_idx + 1:02d}"
        kicker = f"LESSON PART {ch_idx + 1:02d}/{len(ep['chapters']):02d} · {ep['chapters'][ch_idx][2]}"
        title_txt = ep["chapters"][ch_idx][3].upper()

    od.text((bx0 + 38, by0 + 36), num_txt, fill=(accent[0], accent[1], accent[2], a_br), font=cache.f_bumper_num)
    od.line((bx0 + 178, by0 + 26, bx0 + 178, by1 - 26), fill=(60, 84, 118, a_br), width=2)
    od.text((bx0 + 210, by0 + 26), kicker, fill=(AMBER[0], AMBER[1], AMBER[2], a_br), font=cache.f_bumper_sub)
    od.text((bx0 + 210, by0 + 68), title_txt, fill=(255, 255, 255, a_br), font=cache.f_bumper_title)

    line_w = int(round(1350 * in_u))
    od.rectangle((bx0 + 210, by0 + 128, bx0 + 210 + line_w, by0 + 133), fill=(accent[0], accent[1], accent[2], a_br))

    stage_rgba = frame.crop((0, 0, 1920, 808)).convert("RGBA")
    stage_rgba.alpha_composite(overlay)
    frame.paste(stage_rgba.convert("RGB"), (0, 0))
    return frame


def draw_ep_caption_bar(draw: ImageDraw.ImageDraw, ep: dict, abs_t: float, ch_idx: int, ch_prog: float, cache: ys.AssetCache) -> None:
    cap = ys.find_caption(abs_t, ep["captions"])
    if cap is None:
        return
    c_t0, c_t1, tag, headline, subline, accent = cap
    c_loc = max(0.0, abs_t - c_t0)
    c_dur = max(0.1, c_t1 - c_t0)
    entry = ys.ease_out_cubic(min(1.0, c_loc / 0.22))
    y_slide = int(round((1.0 - entry) * 14))

    bx0, by0, bx1, by1 = 26, 814, 1894, 982
    draw.rounded_rectangle((bx0 + 3, by0 + 4, bx1 + 3, by1 + 4), radius=14, fill=(3, 5, 10))
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(10, 15, 26), outline=accent, width=3)
    draw.rectangle((bx0 + 12, by0 + 16, bx0 + 22, by1 - 16), fill=accent)

    tb = draw.textbbox((0, 0), tag, font=cache.f_cap_tag)
    pw = (tb[2] - tb[0]) + 28
    px = bx0 + 38
    py = by0 + 16 + y_slide // 2
    draw.rounded_rectangle((px, py, px + pw, py + 34), radius=7, fill=accent)
    draw.text((px + 14, py + 6), tag, fill=(8, 12, 20), font=cache.f_cap_tag)

    hx = px + pw + 22
    hy = by0 + 12 + y_slide
    draw.text((hx + 2, hy + 2), headline, fill=(0, 0, 0), font=cache.f_cap_title)
    draw.text((hx, hy), headline, fill=WHITE, font=cache.f_cap_title)

    sx = bx0 + 38
    sy = by0 + 68 + y_slide // 2
    draw.text((sx + 2, sy + 2), subline, fill=(0, 0, 0), font=cache.f_cap_sub)
    draw.text((sx, sy), subline, fill=TEXT_BRIGHT_SUB, font=cache.f_cap_sub)

    rx0 = 1522
    draw.line((rx0 - 20, by0 + 18, rx0 - 20, by1 - 18), fill=(36, 52, 78), width=2)
    n_ch = len(ep["chapters"])
    draw.rounded_rectangle((rx0, by0 + 16, rx0 + 185, by0 + 50), radius=7, fill=(22, 30, 48), outline=AMBER, width=2)
    draw.text((rx0 + 12, by0 + 21), f"EP {ep['num']:02d} · {ch_idx + 1}/{n_ch}", fill=AMBER, font=cache.f_ch_num)
    ch_short = ep["chapters"][ch_idx][3].replace("★ Spotlight: ", "★ ")[:29]
    draw.text((rx0, by0 + 62), ch_short, fill=CYAN, font=cache.f_hdr)
    draw.rounded_rectangle((rx0, by0 + 96, 1872, by0 + 108), radius=4, fill=(24, 34, 52))
    cpw = max(8, int(ys.clamp(ch_prog) * (1872 - rx0)))
    draw.rounded_rectangle((rx0, by0 + 96, rx0 + cpw, by0 + 108), radius=4, fill=AMBER)

    draw.rectangle((bx0 + 14, by1 - 8, bx1 - 14, by1 - 4), fill=(22, 30, 48))
    cur_pw = max(6, int(ys.clamp(c_loc / c_dur) * (bx1 - bx0 - 28)))
    draw.rectangle((bx0 + 14, by1 - 8, bx0 + 14 + cur_pw, by1 - 4), fill=accent)


def verify_all_geometry() -> None:
    img = Image.new("RGB", (1920, 1080))
    d = ImageDraw.Draw(img)
    c = _make_cache()
    errs = []
    for ep in EPISODES:
        for cap in ep["captions"]:
            t0, t1, tag, head, sub, _col = cap
            tb = d.textbbox((0, 0), tag, font=c.f_cap_tag)
            hx = 26 + 38 + (tb[2] - tb[0]) + 28 + 22
            hb = d.textbbox((hx, 0), head, font=c.f_cap_title)
            sb = d.textbbox((64, 0), sub, font=c.f_cap_sub)
            if hb[2] > 1498 or sb[2] > 1498:
                errs.append(f"Ep {ep['num']} caption@{t0}: head={hb[2]} ({head}) sub={sb[2]}")
        for idx, ch in enumerate(ep["chapters"]):
            bb = d.textbbox((360, 0), ch[3].upper(), font=c.f_bumper_title)
            if bb[2] > 1755:
                errs.append(f"Ep {ep['num']} bumper ch{idx}: {bb[2]} ({ch[3]})")
            ch_short = ch[3].replace("★ Spotlight: ", "★ ")[:29]
            sb = d.textbbox((1522, 0), ch_short, font=c.f_hdr)
            if sb[2] > 1872:
                errs.append(f"Ep {ep['num']} HUD ch{idx}: {sb[2]} ({ch_short})")
        eb = d.textbbox((360, 0), ep["title"].upper(), font=c.f_bumper_title)
        if eb[2] > 1755:
            errs.append(f"Ep {ep['num']} title bumper: {eb[2]} ({ep['title']})")
        for sc in ep["short_captions"]:
            words = sc[2].split()
            tw = sum(d.textbbox((0, 0), w, font=c.f_short_cap)[2] - d.textbbox((0, 0), w, font=c.f_short_cap)[0] for w in words) + 13 * max(0, len(words) - 1)
            if tw > 840:
                errs.append(f"Short {ep['num']}@{sc[0]} cap={tw} ({sc[2]})")
        for seg in ep["short_segments"]:
            hf = c.f_short_h_med if len(seg[6]) > 20 else c.f_short_h
            hb = d.textbbox((62, 0), seg[6], font=hf)
            sb = d.textbbox((80, 0), seg[7], font=c.f_short_sub)
            if hb[2] > 930 or sb[2] > 930:
                errs.append(f"Short {ep['num']}@{seg[0]} seg: h={hb[2]} s={sb[2]}")
    if errs:
        raise RuntimeError("Geometry overflow errors:\n" + "\n".join(errs))
    print(f"✓ Pre-render geometry verified across all 6 Tutorials + 6 Shorts (0 overflows).")


def render_episode(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    ep_num = ep["num"]
    cache = _make_cache()
    tel_data = json.loads((AUDIO_DIR / f"tut0{ep_num}_tel.json").read_text(encoding="utf-8"))["data"]
    dur = ep["dur"]
    total_frames = int(round(dur * FPS))
    raw_mp4 = PARTS_DIR / f"tut0{ep_num}_raw.mp4"

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-g", "120", str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    base_cache: dict[tuple, tuple] = {}

    def get_base(seg: tuple) -> tuple:
        k = (seg[2], seg[4], seg[7])
        if k not in base_cache:
            base_cache[k] = ys.build_stage_backdrop(cache, seg[2], seg[4], seg[7])
        return base_cache[k]

    # Pick signature spotlight QA timestamp
    spot_seg = next((s for s in ep["segments"] if s[11]), ep["segments"][len(ep["segments"]) // 2])
    qa_f = int(round((spot_seg[0] + 2.0) * FPS))
    bump_f = int(round((ep["chapters"][2][0] + 0.65) * FPS))
    dur_str = f"{int(dur // 60)}:{int(dur % 60):02d}"

    try:
        for f in range(total_frames):
            t = f / float(FPS)
            seg_idx, seg = ys.find_segment(t, ep["segments"])
            tel = tel_data[min(len(tel_data) - 1, f)]

            cur_stage = render_episode_stage(cache, ep, seg, t, tel, get_base(seg))
            local_t = t - seg[0]
            if seg_idx > 0 and local_t < TRANS_DUR:
                pseg = ep["segments"][seg_idx - 1]
                cur_stage = ys.composite_transition(
                    render_episode_stage(cache, ep, pseg, t, tel, get_base(pseg)),
                    cur_stage, seg[8], local_t / TRANS_DUR,
                )

            ch_idx, ch = ys.find_segment(t, ep["chapters"])
            cap = ys.find_caption(t, ep["captions"])
            ch_accent = cap[5] if cap else ep["accent"]
            cur_stage = overlay_ep_bumper(cur_stage, ep, ch_idx, t - ch[0], cache, ch_accent)

            frame = Image.new("RGB", (1920, 1080), BG_DARK)
            frame.paste(cur_stage, (0, 0))
            draw = ImageDraw.Draw(frame)

            ch_prog = (t - ch[0]) / max(0.1, ch[1] - ch[0])
            draw_ep_caption_bar(draw, ep, t, ch_idx, ch_prog, cache)
            ys.draw_reactive_rail(draw, cache, tel, 1920, 988, f / float(total_frames), seg[5], f"{int(t // 60)}:{int(t % 60):02d} / {dur_str}")

            if f == qa_f:
                frame.save(QA_DIR / f"qa_ep0{ep_num}_spotlight.png")
            elif f == bump_f:
                frame.save(QA_DIR / f"qa_ep0{ep_num}_bumper.png")

            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed on tut0{ep_num}")

    meta_lines = [";FFMETADATA1", f"title={ep['yt_title']}", "artist=Stack Trace"]
    for t0, t1, _ts, title in ep["chapters"]:
        meta_lines.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(round(t0 * 1000))}", f"END={int(round(t1 * 1000))}", f"title={title}"])
    meta_path = PARTS_DIR / f"tut0{ep_num}.ffmetadata"
    meta_path.write_text("\n".join(meta_lines) + "\n", encoding="utf-8")

    out_mp4 = OUT_DIR / f"{ep['slug']}_1080p60.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(AUDIO_DIR / f"tut0{ep_num}_master.wav"), "-i", str(meta_path),
        "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "2",
        "-c:v", "copy", "-af", "alimiter=limit=-2.6dB:attack=1:release=40:level=false",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], check=True)
    return out_mp4


def render_short_episode(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    ep_num = ep["num"]
    cache = _make_cache()
    tel_data = json.loads((AUDIO_DIR / f"short0{ep_num}_tel.json").read_text(encoding="utf-8"))["data"]
    dur = ep["short_dur"]
    total_frames = int(round(dur * FPS))
    out_raw = PARTS_DIR / f"short0{ep_num}_raw.mp4"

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
        k = (ui_name, style)
        if k in base_cache:
            return base_cache[k]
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
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th + 4), radius=14, fill=(24, 34, 52), outline=ep["accent"], width=3)
            bg.paste(crop.resize((tw, th), Image.Resampling.LANCZOS), (px, py))
            sx, sy = tw / crop.width, th / crop.height
            rel_cx = canv["x"] - max(0, dev["x"] - 8)
            rel_cy = canv["y"] - max(0, dev["y"] - 8)
            mapped = (px + int(round(rel_cx * sx)), py + int(round(rel_cy * sy)), max(12, int(round(canv["w"] * sx))), max(12, int(round(canv["h"] * sy))))
        elif style == "config_pop":
            crop = raw_ui.crop((40, 40, 1400, 860))
            tw, th, px, py = 856, 515, 62, 580
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th + 4), radius=14, fill=(24, 34, 52), outline=AMBER, width=3)
            bg.paste(crop.resize((tw, th), Image.Resampling.LANCZOS), (px, py))
        else:
            d.rounded_rectangle((150, 536, 838, 1224), radius=16, fill=(4, 7, 12), outline=ep["accent"], width=4)
            mapped = (154, 540, 680, 680)
        base_cache[k] = (bg, mapped)
        return bg, mapped

    try:
        for f in range(total_frames):
            t = f / float(FPS)
            seg_idx, seg = ys.find_segment(t, ep["short_segments"])
            base_bg, mapped = get_short_base(seg[2], seg[4])
            frame = base_bg.copy()
            d = ImageDraw.Draw(frame)

            local_t = t - seg[0]
            local_f = int(round(local_t * FPS))
            _rl, _rr, _pk, _osc, bands = tel_data[min(len(tel_data) - 1, f)]
            bass_e = sum(bands[:5]) / (5.0 * 255.0)

            crt_img = cache.get_crt(seg[3], local_f)
            if crt_img is not None and mapped is not None:
                cx, cy, cw, ch = mapped
                crt_out = crt_img.resize((cw, ch), Image.Resampling.NEAREST)
                if seg[3] == "glitch" and (bass_e > 0.35 or local_f % 20 < 5):
                    r, g, b = crt_out.split()
                    crt_out = Image.merge("RGB", (ImageChops.offset(r, 6, 0), g, ImageChops.offset(b, -6, 0)))
                if seg[4] == "crt_hero":
                    bw = 4 + int(round(bass_e * 5))
                    halo_c = ys.lerp_col(ep["accent"], AMBER, ys.clamp(bass_e * 1.3))
                    d.rounded_rectangle((cx - bw, cy - bw, cx + cw + bw, cy + ch + bw), radius=14, outline=halo_c, width=bw)
                frame.paste(crt_out, (cx, cy))

            if seg_idx > 0 and local_t < 0.18:
                fl = (1.0 - local_t / 0.18) * 0.30
                frame = Image.blend(frame, Image.new("RGB", (1080, 1920), (190, 240, 255)), fl)
                d = ImageDraw.Draw(frame)

            d.rounded_rectangle((58, 388, 390, 422), radius=7, fill=AMBER)
            d.text((70, 394), seg[5][:26], fill=(10, 12, 20), font=cache.f_short_tag)
            hf = cache.f_short_h_med if len(seg[6]) > 20 else cache.f_short_h
            d.text((62, 434), seg[6], fill=WHITE, font=hf, stroke_width=4, stroke_fill=(0, 0, 0))

            for b in range(28):
                bh = max(4, int((bands[b] / 255.0) * 82))
                bx = 64 + b * 31
                col = CYAN if b < 12 else AMBER if b < 22 else GREEN
                d.rectangle((bx, 1326 - bh, bx + 23, 1326), fill=col)

            # Kinetic word-highlighted Short caption in safe box
            scap = ys.find_caption(t, ep["short_captions"])
            if scap is not None:
                c_t0, c_t1, text_str, hi_col = scap
                u = ys.clamp((t - c_t0) / max(0.1, c_t1 - c_t0))
                entry = ys.ease_out_cubic(min(1.0, (t - c_t0) / 0.16))
                y_bump = int(round((1.0 - entry) * 14))
                d.rounded_rectangle((58, 1344, 932, 1516), radius=14, fill=(8, 12, 22), outline=hi_col, width=3)
                words = text_str.split()
                active_w = min(len(words) - 1, int(u * len(words)))
                word_boxes = []
                total_w = 0
                for w in words:
                    bb = d.textbbox((0, 0), w, font=cache.f_short_cap)
                    ww = bb[2] - bb[0]
                    word_boxes.append((w, ww))
                    total_w += ww
                total_w += 13 * max(0, len(words) - 1)
                cur_x = 58 + max(18, (874 - total_w) // 2)
                cy = 1364 + y_bump
                for idx, (w, ww) in enumerate(word_boxes):
                    is_hi = idx == active_w
                    d.text((cur_x, cy - (5 if is_hi else 0)), w, fill=hi_col if is_hi else WHITE, font=cache.f_short_cap, stroke_width=4, stroke_fill=(0, 0, 0))
                    cur_x += ww + 13
                d.text((80, 1440), seg[7], fill=TEXT_BRIGHT_SUB, font=cache.f_short_sub, stroke_width=2, stroke_fill=(0, 0, 0))
                d.text((80, 1478), f"EP {ep_num:02d}/06 · ARCADE RAT V2.0 TUTORIAL", fill=TEXT_MUT, font=cache.f_short_tag)

            if f == int(round((dur * 0.55) * FPS)):
                frame.save(QA_DIR / f"qa_short0{ep_num}.png")
                if ep_num == 1:
                    ov = frame.convert("RGBA")
                    mask = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
                    md = ImageDraw.Draw(mask)
                    md.rectangle((0, 0, 1080, 380), fill=(255, 40, 40, 85))
                    md.rectangle((0, 1540, 1080, 1920), fill=(255, 40, 40, 85))
                    md.rectangle((960, 380, 1080, 1540), fill=(255, 40, 40, 85))
                    md.rectangle((56, 380, 948, 1540), outline=(46, 204, 113, 220), width=4)
                    Image.alpha_composite(ov, mask).convert("RGB").save(QA_DIR / "qa_short_safezone.png")

            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed on short0{ep_num}")

    out_short = OUT_DIR / f"{ep['short_slug']}_1080x1920_60fps.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(out_raw), "-i", str(AUDIO_DIR / f"short0{ep_num}_master.wav"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-af", "alimiter=limit=-2.6dB:attack=1:release=40:level=false",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(out_short),
    ], check=True)
    return out_short


def render_ep_thumbnail(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    cache = _make_cache()
    accent = ep["accent"]
    thumb = Image.new("RGB", (1280, 720), (9, 12, 22))
    d = ImageDraw.Draw(thumb)
    d.ellipse((520, -40, 1290, 740), fill=(16, 40, 66))
    d.rectangle((0, 0, 14, 720), fill=accent)

    ui = cache.get_ui(ep["thumb_ui"])
    hw = ui.resize((650, 406), Image.Resampling.LANCZOS)
    hx, hy = 594, 212
    d.rounded_rectangle((hx - 5, hy - 5, hx + 655, hy + 411), radius=16, fill=(22, 34, 52), outline=accent, width=4)
    thumb.paste(hw, (hx, hy))

    crt = cache.get_crt(ep["thumb_crt"], 30)
    if crt is not None:
        px, py = 970, 30
        d.rounded_rectangle((px - 5, py - 5, px + 255, py + 255), radius=14, fill=(4, 6, 10), outline=AMBER, width=5)
        thumb.paste(crt.resize((250, 250), Image.Resampling.NEAREST), (px, py))

    f_kicker = ImageFont.truetype(ys.FONT_MONO_BOLD, 27)
    # Fit headline lines strictly left of UI box (max_x = 562 -> max width 510px)
    h_size = 80
    while h_size > 54:
        f_huge_test = ImageFont.truetype(ys.FONT_SANS_COND, h_size)
        w1 = d.textbbox((0, 0), ep["thumb_h1"], font=f_huge_test)[2]
        w2 = d.textbbox((0, 0), ep["thumb_h2"], font=f_huge_test)[2]
        if max(w1, w2) <= 506:
            break
        h_size -= 4
    f_huge = ImageFont.truetype(ys.FONT_SANS_COND, h_size)

    p_size = 32
    while p_size > 22:
        f_pill_test = ImageFont.truetype(ys.FONT_SANS_BOLD, p_size)
        pw_txt = d.textbbox((0, 0), ep["thumb_pill"], font=f_pill_test)[2]
        if pw_txt <= 466:
            break
        p_size -= 2
    f_pill = ImageFont.truetype(ys.FONT_SANS_BOLD, p_size)
    f_sub = ImageFont.truetype(ys.FONT_MONO_BOLD, 23)

    d.text((52, 68), ep["thumb_kicker"], fill=AMBER, font=f_kicker)
    d.text((52, 118), ep["thumb_h1"], fill=WHITE, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((52, 118 + h_size + 14), ep["thumb_h2"], fill=accent, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))

    ptb = d.textbbox((0, 0), ep["thumb_pill"], font=f_pill)
    pill_w = (ptb[2] - ptb[0]) + 48
    pill_y0 = 338
    d.rounded_rectangle((52, pill_y0, 52 + pill_w, pill_y0 + 70), radius=12, fill=AMBER)
    d.text((76, pill_y0 + (70 - (ptb[3] - ptb[1])) // 2 - 2), ep["thumb_pill"], fill=(10, 12, 18), font=f_pill)
    d.text((54, 452), ep["thumb_sub"], fill=WHITE, font=f_sub)
    d.text((54, 496), "M-VAVE FM-1 · ARCADE RAT v2.0", fill=GREEN, font=f_sub)

    out_path = OUT_DIR / f"ep0{ep['num']}_thumbnail_1280x720.png"
    thumb.save(out_path)
    return out_path


def write_tutorial_metadata() -> None:
    lines = [
        "# Stack Trace: Arcade Rat v2.0 — 6-Episode Tutorial Series & Paired Shorts Package",
        "",
        "- **Format:** Full Tutorials (`1920x1080 @ 60 fps`, H.264 High CRF 16, `-14.0 LUFS`) + Paired Shorts (`1080x1920 @ 60 fps`, Safe-Zone verified)",
        "- **Links for Every Description:**",
        "  - Full 5:45 v2.0 Walkthrough: https://youtu.be/3WmxpW_otCM",
        "  - Live Web Simulator (zero install): https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/web/fm1_pacman_preview.html",
        "  - Configurator: https://jonludwig1234.github.io/stack-trace-arcade-rat-fm1/web/configurator.html",
        "  - GitHub Release v2.0.0: https://github.com/jonludwig1234/stack-trace-arcade-rat-fm1/releases/tag/v2.0.0",
        "",
    ]
    for ep in EPISODES:
        lines.extend([
            f"## Episode {ep['num']:02d}: `{ep['slug']}_1080p60.mp4`",
            f"- **YouTube Title:** `{ep['yt_title']}`",
            f"- **Thumbnail:** `ep0{ep['num']}_thumbnail_1280x720.png`",
            "- **Chapters:**",
            "```text",
            *[f"{ts} {title}" for _t0, _t1, ts, title in ep["chapters"]],
            "```",
            f"- **Paired Short (`{ep['short_slug']}_1080x1920_60fps.mp4`):** `{ep['short_title']}`",
            "",
        ])
    (OUT_DIR / "TUTORIAL_SERIES_METADATA.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    verify_all_geometry()
    print("1/4 Generating 6 custom 1280x720 Thumbnails & Metadata...")
    for i in range(len(EPISODES)):
        p = render_ep_thumbnail(i)
        print(f"  ✓ Thumbnail: {p.name}")
    write_tutorial_metadata()

    print("2/4 Rendering 6 Paired 60fps YouTube Shorts (1080x1920)...")
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(render_short_episode, i): i for i in range(len(EPISODES))}
        for fut in as_completed(futs):
            print(f"  ✓ Short {futs[fut] + 1:02d}/06: {fut.result().name}")

    print("3/4 Rendering 6 Full 1080p60 Tutorial Episodes in parallel...")
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(render_episode, i): i for i in range(len(EPISODES))}
        for fut in as_completed(futs):
            print(f"  ✓ Tutorial {futs[fut] + 1:02d}/06: {fut.result().name}")

    print("\n4/4 COMPLETE! All 12 Tutorial & Short MP4s + 6 Thumbnails written to", OUT_DIR)


if __name__ == "__main__":
    main()
