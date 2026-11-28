#!/usr/bin/env python3
"""
Render Complete 6-Episode Stock M-VAVE FM-1 Firmware Tutorial Series
+ 6 Paired 1080x1920 @ 60 fps YouTube Shorts + 6 Custom 1280x720 Thumbnails
+ STOCK_FM1_TUTORIAL_METADATA.md

Features procedural Stock M-VAVE FM-1 hardware panel + animated 240x240
"ILLUSTRATED TFT DIAGRAM" overlays covering baseline controls & V16 updates,
clean Stack Trace logo/credit (zero album or custom-arcade promo), H.264 High
CRF 16 @ 60fps video, and -14.0 LUFS (-2.6 dB pre-AAC limiter) stereo audio.

Outputs in: /home/jon/projects/fm1-pacman/youtube_stock_fm1_tutorials/
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

TOOLS_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))
import render_youtube_suite as ys

TMP_DIR = Path("/tmp/fm1_stock_build")
AUDIO_DIR = TMP_DIR / "audio"
PARTS_DIR = TMP_DIR / "parts"
QA_DIR = TMP_DIR / "qa_frames"
OUT_DIR = Path("/home/jon/projects/fm1-pacman/youtube_stock_fm1_tutorials")
LOGO_PATH = ROOT_DIR / "web" / "images" / "stack_trace_avatar_160.png"

FFMPEG = ys.FFMPEG
FPS = ys.FPS
TRANS_DUR = 0.45

BG_DARK = ys.BG_DARK
CYAN = ys.CYAN
AMBER = ys.AMBER
GREEN = ys.GREEN
MAGENTA = ys.MAGENTA
RED = ys.RED
WHITE = ys.WHITE
TEXT_PRI = ys.TEXT_PRI
TEXT_BRIGHT_SUB = ys.TEXT_BRIGHT_SUB
TEXT_MUT = ys.TEXT_MUT

# Hardware panel geometry inside a 1260x776 stage panel
CHASSIS_X, CHASSIS_Y, CHASSIS_W, CHASSIS_H = 54, 72, 1152, 668
TFT_X, TFT_Y, TFT_SIZE = 446, 174, 240

# Known physical control bounding boxes (in 1260x776 left-stage space) for spotlights & highlights
CTRL_BOXES: dict[str, tuple[int, int, int, int]] = {
    "k_master": (128, 162, 108, 108),
    "k_select": (262, 162, 108, 108),
    "k_presets": (128, 286, 108, 108),
    "k_algo": (262, 286, 108, 108),
    "btn_oct": (118, 412, 260, 62),
    "tft": (TFT_X - 10, TFT_Y - 10, TFT_SIZE + 20, TFT_SIZE + 20),
    "knobs_1_4": (716, 152, 464, 118),
    "knob_1": (720, 152, 110, 116),
    "btn_fx": (726, 286, 70, 56),
    "btn_scl": (800, 286, 70, 56),
    "btn_env": (874, 286, 70, 56),
    "btn_lfo": (948, 286, 70, 56),
    "btn_edit": (1022, 286, 70, 56),
    "btn_glo": (1096, 286, 70, 56),
    "btn_home": (726, 354, 70, 56),
    "btn_save": (800, 354, 70, 56),
    "btn_arp": (874, 354, 70, 56),
    "btn_seq": (948, 354, 70, 56),
    "btn_play_rec": (1022, 354, 144, 56),
    "btns_fx_mod": (722, 282, 300, 132),
    "keys_top": (122, 496, 1016, 104),
    "keys_all": (108, 492, 1044, 212),
    "midi_led": (104, 106, 240, 36),
}

# Episode Definitions
# segment tuple:
# (t0, t1, tft_mode, badge, ch_idx, transition, focus_ctrl, focus_label, hi_btns, knob_roles, spec_mode, is_spot)
EPISODES = [
    {
        "num": 1,
        "slug": "01_stock_fm1_hardware_tour_v16_upgrade",
        "short_slug": "01_short_stock_fm1_v16_upgrade_unlocks",
        "dur": 165.0,
        "short_dur": 36.0,
        "title": "Ep 1: Stock M-VAVE FM-1 Tour & Firmware V16 Upgrade",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #1: Hardware Tour, Hidden Combos & V16 Upgrade",
        "short_title": "M-VAVE FM-1 Firmware V16 Unlocks 20 Voices & 8 Tracks! #fm1 #synth",
        "thumb_kicker": "STOCK FM-1 GUIDE #1",
        "thumb_h1": "HARDWARE TOUR",
        "thumb_h2": "+ V16 UPGRADE",
        "thumb_pill": "20 VOICES · 8 TRACKS · 64 STEPS",
        "thumb_sub": "CONTROLS · COMBOS · M-UPGRADE",
        "thumb_tft": "upgrade",
        "accent": CYAN,
        "chapters": [
            (0.0, 32.0, "00:00", "Panel Overview, Battery & 240x240 TFT"),
            (32.0, 75.0, "00:32", "Banks A-D, Algorithm Dial & OCT Combos"),
            (75.0, 120.0, "01:15", "Safe M-UPGRADE to Firmware V16 (20 Voices)"),
            (120.0, 165.0, "02:00", "HOME Views, GLO Setup & Soundcheck"),
        ],
        "segments": [
            (0.0, 32.0, "home", "EP 01 · STOCK HARDWARE", 0, "flash_pop", "tft",
             "240x240 IPS TFT + 2000MAH BATTERY", ("HOME",), ("VOL", "TIMBRE", "BRIGHT", "VERB"), "01: E.PIANO 1 (ALG 05)", False),
            (32.0, 54.0, "home", "BANKS A-D · 128 PRESETS", 1, "slide_left", "k_presets",
             "PRESETS 001-128 (A/B/C/D) · ALG 01-32", ("HOME",), ("ATK", "REL", "CHOR", "VERB"), "PRESET A01 -> C04 BRASS", False),
            (54.0, 75.0, "home", "OCTAVE + TRANSPOSE COMBO", 1, "wipe_diag", "btn_oct",
             "HOLD OCT + TURN ALG = TRANSPOSE (-12..+12)", ("HOME",), ("OCT", "TRNS", "VOL", "PAN"), "OCT + ALG = TRANSPOSE", False),
            (75.0, 120.0, "upgrade", "FIRMWARE V16 OVER USB-C", 2, "flash_pop", "knobs_1_4",
             "BACK UP .SYX -> FLASH V16 IN M-UPGRADE", ("GLO",), ("VOICES", "PARTS", "STEPS", "MIDI"), "V15 -> V16 UPGRADE", True),
            (120.0, 165.0, "v16_mixer", "20 VOICES · 8 PARTS READY", 3, "crossfade", "btn_glo",
             "TAP HOME CYCLES VIEWS · HOLD FOR SYSTEM", ("HOME", "GLO"), ("LVL", "PAN", "CH", "TUNE"), "V16 LIVE SOUNDCHECK", False),
        ],
        "captions": [
            (0.0, 32.0, "EP 01 · OVERVIEW", "MEET THE STOCK M-VAVE FM-1: 6-OP FM IN YOUR POCKET",
             "27 silicone keys, built-in speaker, 12-hr rechargeable battery & USB-C/BLE/TRS MIDI", CYAN),
            (32.0, 54.0, "PRESETS & ALG", "TURN PRESETS (001-128) OR SELECT PAGES IN ANY MENU",
             "Left encoders handle Master Volume, Presets, Menu Page (Select) & Algorithms 01-32", AMBER),
            (54.0, 75.0, "HIDDEN COMBO", "HOLD OCT- / OCT+ + TURN ALGORITHM = TRANSPOSE (+/-12)",
             "Pro Tip: Press OCT- and OCT+ together at any time to snap octave/transpose to 0!", GREEN),
            (75.0, 100.0, "FIRMWARE V16", "UPDATE VIA M-UPGRADE: BACK UP .SYX PATCHES FIRST",
             "Connect direct USB-C data cable and run M-UPGRADE on macOS/Windows to install V16", AMBER),
            (100.0, 120.0, "V16 UNLOCKED", "V16 EXPANDS POLYPHONY (12->20), 8 PARTS & 64 STEPS!",
             "Turns the pocket synth from a single-part keyboard into an 8-track multitimbral rig", GREEN),
            (120.0, 165.0, "NEXT EPISODE", "TAP HOME FOR VIEWS · HOLD HOME/GLO FOR AUDIO SETUP",
             "Next in Ep 2: Demystifying 6-Operator FM Algorithms 01-32 & deep EDIT sculpting", CYAN),
        ],
        "short_segments": [
            (0.0, 9.0, "home", "EP 01 · FM-1 BASICS", "128 PRESETS + SECRET COMBO", "Hold OCT + Turn ALG = Transpose", ("HOME",), "A01 E.PIANO"),
            (9.0, 16.0, "upgrade", "USB-C M-UPGRADE", "UPDATE STOCK FM-1 TO V16!", "Back up .syx patches before flash", ("GLO",), "V15 -> V16"),
            (16.0, 36.0, "v16_mixer", "V16 MASSIVE UPGRADE", "20 VOICES · 8 PARTS · 64 STEPS", "Turned a $70 synth into a groovebox", ("HOME", "SEQ"), "V16 LIVE MIX"),
        ],
        "short_captions": [
            (0.0, 9.0, "HOLD OCT+ALG TO TRANSPOSE!", CYAN),
            (9.0, 16.0, "FREE V16 UPDATE CHANGES ALL!", AMBER),
            (16.0, 26.0, "20 VOICES · 8 TRACKS · 64 STEPS!", GREEN),
            (26.0, 36.0, "WATCH FULL STOCK GUIDE EP 1!", WHITE),
        ],
    },
    {
        "num": 2,
        "slug": "02_stock_fm1_algorithms_op_edit_sound_design",
        "short_slug": "02_short_stock_fm1_6op_fm_visualized",
        "dur": 205.0,
        "short_dur": 38.0,
        "title": "Ep 2: 6-Op FM Made Visual — Algorithms 01-32 & EDIT Mode",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #2: 6-Operator FM Algorithms & EDIT Mode Tutorial",
        "short_title": "6-Operator FM Synthesis Made Simple on the M-VAVE FM-1! #fmsynthesis #sounddesign",
        "thumb_kicker": "STOCK FM-1 GUIDE #2",
        "thumb_h1": "6-OP FM EDIT",
        "thumb_h2": "& ALGORITHMS",
        "thumb_pill": "CARRIERS · MODULATORS · FB",
        "thumb_sub": "ALG 01-32 · RATIOS · KEY SHORTCUTS",
        "thumb_tft": "algo",
        "accent": AMBER,
        "chapters": [
            (0.0, 38.0, "00:00", "Carriers vs Modulators & Algorithms 01-32"),
            (38.0, 92.0, "00:38", "Naked Sine -> Mod Index & Harmonic Ratios"),
            (92.0, 145.0, "01:32", "EDIT Shortcuts (OP1-6), Feedback & 3 Recipes"),
            (145.0, 205.0, "02:25", "Polishing, SAVE Presets & 6-Op Showcase"),
        ],
        "segments": [
            (0.0, 38.0, "algo", "EP 02 · 6-OP FM THEORY", 0, "flash_pop", "k_algo",
             "BOTTOM = CARRIERS · ABOVE = MODULATORS", ("EDIT",), ("ALG", "FB", "CARR", "MOD"), "ALGORITHMS 01 / 05 / 16 / 32", False),
            (38.0, 61.5, "op_edit", "MODULATOR INDEX 0 -> 99", 1, "slide_left", "knobs_1_4",
             "RAW SINE + MODULATOR = INSTANT HARMONICS", ("EDIT",), ("RATIO", "LEVEL", "DETUNE", "FB"), "SINE -> FM MODULATION", True),
            (61.5, 92.0, "op_edit", "RATIOS 1:1 / 2:1 / 3:1 / 14:1", 1, "wipe_diag", "tft",
             "INTEGER RATIOS = BRASS · NON-INT = BELLS", ("EDIT",), ("RATIO", "LEVEL", "VEL", "KEY"), "HARMONIC RATIO LADDER", False),
            (92.0, 120.5, "op_edit", "OPERATOR FEEDBACK (0-7)", 2, "glitch_cut", "keys_top",
             "PRESS EDIT + SILICONE KEYBOARD FOR OP1-6", ("EDIT",), ("FB", "ATK", "DEC", "LVL"), "FEEDBACK 0 -> 7 GRIT", False),
            (120.5, 145.0, "algo", "3 LIVE PATCH RECIPES", 2, "slide_left", "keys_top",
             "KEYS: OP1-6 · PITCH · GLOBAL · MONO/POLY", ("EDIT",), ("OP1", "OP2", "FB", "ALG"), "E.PIANO / SLAP BASS / BELL", True),
            (145.0, 205.0, "home", "SAVE CUSTOM USER PATCHES", 3, "flash_pop", "btn_save",
             "PRESS SAVE -> CHOOSE SLOT -> CONFIRM", ("SAVE", "HOME"), ("CHOR", "VERB", "LVL", "PAN"), "FULL 6-OP STUDIO DEMO", False),
        ],
        "captions": [
            (0.0, 38.0, "EP 02 · ALGORITHMS", "BOTTOM OPS = CARRIERS · TOP OPS = MODULATORS",
             "Algorithm 01 stacks 4 deep for solo leads; Alg 05 runs 3 pairs; Alg 32 is additive", AMBER),
            (38.0, 61.5, "★ MOD INDEX", "HEAR A PURE SINE GAIN HARMONICS VIA MOD LEVEL",
             "Turning up Modulator OP2 amplitude creates warm brass, reeds & biting digital grit", CYAN),
            (61.5, 92.0, "OP RATIOS", "RATIO 1:1 SAW · 2:1 WOOD · 14:1 E.PIANO TINE",
             "Half-ratios (0.5x) add deep sub-octaves; non-integers (3.5x) craft metallic FM bells", GREEN),
            (92.0, 120.5, "FEEDBACK 0-7", "FEEDBACK LOOPS AN OP INTO ITSELF FOR SAW GRIT",
             "Levels 0-3 warm up analog brass/bass; levels 6-7 push classic crunchy FM noise edge", RED),
            (120.5, 145.0, "★ KEY SHORTCUTS", "IN EDIT MODE, TOP KEYS OPEN OP1-OP6 & POLY",
             "Built-in recipes: Alg 05 (E.Piano Tine), Alg 16 (Solid Bass), Ratio 3.5 (Glass Bell)", AMBER),
            (145.0, 205.0, "SAVE WORKFLOW", "PRESS SAVE TO STORE · TURN SELECT TO FLIP PAGES",
             "Next in Ep 3: Fast global sculpting using ENV, LFO, SCL, ARP & the 6-block FX chain", CYAN),
        ],
        "short_segments": [
            (0.0, 6.2, "op_edit", "1 OP = PURE SINE", "ONE NAKED FM OPERATOR", "Boring pure sine tone on OP1", ("EDIT",), "MOD = 0%"),
            (6.2, 14.5, "algo", "ADD MODULATOR + RATIO", "RAISE OP2 MODULATOR LEVEL!", "Instantly blooms into brass harmonics", ("EDIT",), "MOD 0 -> 99"),
            (14.5, 22.8, "op_edit", "RATIOS: 1x -> 3x -> 14x", "NEW RATIO -> NEW SOUND!", "14:1 creates iconic DX7 tine shimmer", ("EDIT",), "RATIO 14:1"),
            (22.8, 38.0, "home", "SAVE AS DX E.PIANO", "TWIN STACKS = DX E.PIANO!", "Full 6-Op breakdown in Ep 2!", ("SAVE", "HOME"), "ALG 05 · SAVE"),
        ],
        "short_captions": [
            (0.0, 6.2, "START WITH ONE SINE WAVE...", CYAN),
            (6.2, 14.5, "ADD A MODULATOR OSCILLATOR!", AMBER),
            (14.5, 22.8, "CHANGE RATIO TO 14:1 TINE!", GREEN),
            (22.8, 38.0, "INSTANT CLASSIC FM E.PIANO!", WHITE),
        ],
    },
    {
        "num": 3,
        "slug": "03_stock_fm1_env_lfo_scl_arp_fx",
        "short_slug": "03_short_stock_fm1_lfo_arp_fx_chain",
        "dur": 195.0,
        "short_dur": 38.0,
        "title": "Ep 3: ENV, LFO, SCL Scale Lock, 7-Mode ARP & 6-Block FX",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #3: ENV, LFO Pages, Scale Lock, Arpeggiator & FX",
        "short_title": "How to Warm Up Pocket FM Synths Fast (ENV, LFO & 6-FX Chain) #fm1 #synth",
        "thumb_kicker": "STOCK FM-1 GUIDE #3",
        "thumb_h1": "ENV · LFO · ARP",
        "thumb_h2": "& 6-BLOCK FX",
        "thumb_pill": "ADSR · VIBRATO · CHORUS · REVERB",
        "thumb_sub": "SCL SCALE · 7 ARP MODES · KNOBS 1-4",
        "thumb_tft": "fx",
        "accent": GREEN,
        "chapters": [
            (0.0, 42.0, "00:00", "ENV Mode: Global ADSR (0-8) Morphing"),
            (42.0, 88.0, "00:42", "LFO Pages 1 & 2: Vibrato, Tremolo & S&H"),
            (88.0, 135.0, "01:28", "SCL Scale Quantize & 7-Mode Arpeggiator"),
            (135.0, 195.0, "02:15", "Stock 6-Block FX Chain (Filter -> Reverb)"),
        ],
        "segments": [
            (0.0, 42.0, "env", "EP 03 · GLOBAL ADSR (0-8)", 0, "crossfade", "btn_env",
             "KNOBS 1-4: ATK · DEC · SUS · REL (0-8)", ("ENV",), ("ATK 0-8", "DEC 0-8", "SUS 0-8", "REL 0-8"), "PLUCK -> ORGAN -> PAD", False),
            (42.0, 88.0, "lfo", "LFO PAGES 1 & 2 (SELECT)", 1, "slide_left", "btn_lfo",
             "WAVE (6) · SPEED · PMD (PITCH) · AMD (AMP)", ("LFO",), ("WAVE", "SPEED", "PMD", "AMD"), "SINE/TRI/SQ/S&H LFO", True),
            (88.0, 135.0, "arp_scl", "SCL SCALE + 7 ARP MODES", 2, "wipe_diag", "btn_arp",
             "SCL LOCKS SCALE · 7 ARP DIRECTIONS", ("SCL", "ARP"), ("MODE 1-7", "RATE", "OCT", "GATE"), "C MIN PENTATONIC ARP", False),
            (135.0, 170.0, "fx", "FILTER · DISTORTION · PHASER", 3, "glitch_cut", "btn_fx",
             "USE SELECT TO CHOOSE & REORDER 6 FX BLOCKS", ("FX",), ("CUTOFF", "RESO", "DRIVE", "RATE"), "LPF + OVERDRIVE + PHASER", False),
            (170.0, 195.0, "fx", "CHORUS + DELAY + HALL REVERB", 3, "flash_pop", "btns_fx_mod",
             "STACK CHORUS + DELAY + REVERB FOR WIDE PADS", ("FX", "HOME"), ("CHORUS", "DELAY", "FB", "REVERB"), "WET 6-FX STUDIO MIX", True),
        ],
        "captions": [
            (0.0, 42.0, "EP 03 · ENV MODE", "PRESS ENV FOR GLOBAL ADSR (KNOBS 1-4: 0-8)",
             "Dial Attack 0 for snappy marimba plucks or raise Attack/Release to 7 for slow pads", GREEN),
            (42.0, 88.0, "★ LFO PAGE 1 & 2", "6 WAVES · SPEED, PMD VIBRATO & AMD TREMOLO",
             "Turn SELECT for Page 2: add LFO Delay so vibrato blooms naturally on held lead notes", AMBER),
            (88.0, 135.0, "SCL + 7 ARP", "SCL SCALE LOCK · 7 ARP MODES (UP/DN/RAND/ORDER)",
             "Turn KNOB 1-4 in ARP mode to set Pattern, Clock Division, Octave Span & Gate Length", CYAN),
            (135.0, 159.0, "FX: FILTER + DIST", "FILTER (LPF/HPF/BPF) + DISTORTION WARM FM",
             "Rolling LPF down tames brittle highs; gentle overdrive thickens classic FM bass", RED),
            (159.0, 170.0, "FX: PHASER", "ENABLE 4-STAGE PHASER FOR 1980s SWEEP MOTION",
             "Turn SELECT inside FX menu to jump cleanly across all 6 independent effect slots", MAGENTA),
            (170.0, 195.0, "★ CHORUS + VERB", "STEREO CHORUS + DELAY + HALL REVERB WIDE FX",
             "Next in Ep 4: Load thousands of classic Yamaha DX7 .syx patches free via Dexed!", GREEN),
        ],
        "short_segments": [
            (0.0, 9.0, "fx", "LPF TAMES COLD FM", "WARM UP FM IN 3 STEPS!", "Step 1: Roll Filter Cutoff smooth", ("FX",), "FX: LPF FILTER"),
            (9.0, 18.0, "lfo", "LFO PMD + AMD SWIRL", "STEP 2: SUBTLE LFO MOVEMENT", "Delay vibrato + warm tremolo pulse", ("LFO",), "LFO: PMD + AMD"),
            (18.0, 38.0, "arp_scl", "7-MODE ARP + CHORUS/VERB", "STEP 3: ARP + CHORUS + VERB", "Watch Ep 3 for every menu page!", ("ARP", "FX"), "WET CHORUS + VERB"),
        ],
        "short_captions": [
            (0.0, 9.0, "1: TAME HIGHS WITH FILTER FX!", CYAN),
            (9.0, 18.0, "2: ADD NATURAL LFO VIBRATO!", AMBER),
            (18.0, 28.0, "3: ENGAGE CHORUS + REVERB!", GREEN),
            (28.0, 38.0, "FULL WALKTHROUGH IN EP 3!", WHITE),
        ],
    },
    {
        "num": 4,
        "slug": "04_stock_fm1_dx7_sysex_dexed_import",
        "short_slug": "04_short_stock_fm1_free_dx7_sysex_banks",
        "dur": 165.0,
        "short_dur": 36.0,
        "title": "Ep 4: Free Classic DX7 .SYX Patch Import via Dexed (Banks A-D)",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #4: Load Free DX7 .SYX Banks via Dexed (128 Slots)",
        "short_title": "Load Thousands of Free 1980s DX7 Patches onto Your M-VAVE FM-1! #dx7 #sysex",
        "thumb_kicker": "STOCK FM-1 GUIDE #4",
        "thumb_h1": "FREE DX7 .SYX",
        "thumb_h2": "BANKS (A - D)",
        "thumb_pill": "128 USER SLOTS VIA DEXED",
        "thumb_sub": "USB-C BULK DUMP · CLASSIC 80S PATCHES",
        "thumb_tft": "sysex",
        "accent": MAGENTA,
        "chapters": [
            (0.0, 30.0, "00:00", "Why Direct USB-C + Standalone Dexed Works Best"),
            (30.0, 75.0, "00:30", "Bulk-Sending 32-Patch Cartridges to Banks A-D"),
            (75.0, 120.0, "01:15", "Classic DX7 Audition (Bass, Strings, Bells)"),
            (120.0, 165.0, "02:00", "Organizing Your Custom 128-Patch Gig Bank"),
        ],
        "segments": [
            (0.0, 30.0, "sysex", "EP 04 · DX7 .SYX IMPORT", 0, "crossfade", "midi_led",
             "USE DIRECT USB-C (CLOSE DAWS TO FREE MIDI PORT)", ("HOME",), ("USB-C", "DEXED", "PORT", "SYNC"), "DEXED STANDALONE SETUP", False),
            (30.0, 75.0, "sysex", "★ 32-VOICE .SYX CARTRIDGES", 1, "flash_pop", "tft",
             "BANK A 1-32 · B 33-64 · C 65-96 · D 97-128", ("SAVE",), ("BANK A", "BANK B", "BANK C", "BANK D"), "BULK DUMP: BANKS A - D", True),
            (75.0, 120.0, "home", "80s STAPLES AUDITION", 2, "slide_left", "k_presets",
             "E.PIANO 1 · SOLID BASS · BRASS · MARIMBA", ("HOME", "FX"), ("PRESET", "CHOR", "DEL", "VERB"), "CLASSIC DX7 ARCHIVES", False),
            (120.0, 165.0, "sysex", "CUSTOM 128-SLOT STAGE BANK", 3, "wipe_diag", "btn_save",
             "COMBINE HARDWARE CHORUS + HALL VERB ON .SYX", ("FX", "SAVE"), ("CHOR", "VERB", "BANK", "SLOT"), "80s FM ANTHOLOGY JAM", False),
        ],
        "captions": [
            (0.0, 30.0, "EP 04 · SYSEX", "USE DIRECT USB-C — CLOSE DAWS TO FREE MIDI PORT",
             "Close Chrome tabs or DAWs locking FM-1 MIDI, then pick FM-1 as DX7 Out in Dexed", MAGENTA),
            (30.0, 52.0, "★ BULK DUMP", "SEND ANY 32-VOICE DX7 .SYX BANK FROM DEXED",
             "Hardware receives all 32 patches automatically and prompts you for target bank", AMBER),
            (52.0, 75.0, "BANKS A / B / C / D", "BANK A=1-32 · B=33-64 · C=65-96 · D=97-128 (4 x 32)",
             "Keep Bank A for your gig favorites & use Banks B-D to swap vintage DX7 cartridges", CYAN),
            (75.0, 120.0, "80S STAPLES", "SOLID BASS, BRASS, TUBULAR BELLS & MARIMBA",
             "Because FM-1 uses 6-op phase modulation, classic 1983 patches translate cleanly", GREEN),
            (120.0, 165.0, "NEXT EPISODE", "PAIR .SYX PATCHES WITH CHORUS & HALL REVERB",
             "Next in Ep 5: Unlock V16's 8-part multitimbral mixer & 64-step arrangement matrix!", AMBER),
        ],
        "short_segments": [
            (0.0, 9.2, "sysex", "FREE DX7 LIBRARY", "LOAD FREE 80S DX7 PATCHES!", "Connect USB-C + open free Dexed app", ("HOME",), "DEXED -> USB-C"),
            (9.2, 20.0, "sysex", "BANKS A/B/C/D = 128", "PICK BANK A, B, C OR D ON FM-1", "Writes 32 vintage patches in seconds", ("SAVE",), "32-VOICE .SYX"),
            (20.0, 36.0, "home", "80s FM CLASSICS LIVE", "E.PIANO, SOLID BASS & BRASS!", "Watch Ep 4 for exact step-by-step!", ("FX", "HOME"), "BANK A-D ANTHOLOGY"),
        ],
        "short_captions": [
            (0.0, 9.2, "DON'T PAY FOR FM SOUND PACKS!", MAGENTA),
            (9.2, 20.0, "SEND FREE DX7 .SYX VIA DEXED!", AMBER),
            (20.0, 36.0, "128 SLOTS · BANKS A - D!", GREEN),
        ],
    },
    {
        "num": 5,
        "slug": "05_stock_fm1_v16_multitimbral_64step_matrix",
        "short_slug": "05_short_stock_fm1_v16_8part_groovebox",
        "dur": 205.0,
        "short_dur": 38.0,
        "title": "Ep 5: V16 Multitimbral — 8 Voices, 64 Steps & 8x8 Matrix",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #5: Firmware V16 8-Voice Multitimbral & 64-Step Matrix",
        "short_title": "M-VAVE FM-1 Firmware V16: 8-Track Multitimbral FM Groovebox! #groovebox #v16",
        "thumb_kicker": "STOCK FM-1 GUIDE #5",
        "thumb_h1": "V16 8-PART",
        "thumb_h2": "64-STEP MATRIX",
        "thumb_pill": "8 VOICES · FINE TUNE · PAN",
        "thumb_sub": "20 SHARED VOICES · 16 PATTERNS · 8x8",
        "thumb_tft": "v16_seq",
        "accent": GREEN,
        "chapters": [
            (0.0, 42.0, "00:00", "V16 8 Independent Voices & 20-Voice Pool"),
            (42.0, 102.0, "00:42", "Layering + Pan + Fine-Tune (-100..+100c)"),
            (102.0, 148.0, "01:42", "64-Step Patterns, REC Punch-In & LED States"),
            (148.0, 205.0, "02:28", "8x8 Multitrack Matrix Full Song Performance"),
        ],
        "segments": [
            (0.0, 42.0, "v16_mixer", "EP 05 · V16 8 VOICES", 0, "flash_pop", "btn_home",
             "8 INDEPENDENT PARTS SHARE 20 POLY VOICES", ("HOME",), ("VOICE", "CH", "VOL", "PAN"), "V1 KICK + V2 SNARE/HATS", False),
            (42.0, 102.0, "v16_mixer", "★ DETUNED L/R SUPER-LAYER", 1, "slide_left", "knobs_1_4",
             "MAP V4 LEFT (-12C) + V5 RIGHT (+12C) SAME CH", ("HOME", "EDIT"), ("PRESET", "PAN L/R", "TUNE -/+", "PB/GLIDE"), "LAYERS: BASS + L/R STACK", True),
            (102.0, 148.0, "v16_seq", "★ 64 STEPS + LED FEEDBACK", 2, "wipe_diag", "keys_all",
             "LIT=NOTE · DARK=EMPTY · FLASH=PLAYHEAD", ("SEQ", "PLAY", "REC"), ("STEP 1-64", "PAT 1-16", "GATE", "BPM"), "64-STEP EXPANSION", True),
            (148.0, 205.0, "v16_seq", "8x8 ARRANGEMENT MATRIX", 3, "flash_pop", "btn_play_rec",
             "8 TRACKS x 8 COLUMNS RUN FULL ARRANGEMENTS", ("SEQ", "PLAY"), ("COL 1-8", "TRK 1-8", "MUTE", "LOOP"), "ALL 8 VOICES LIVE", False),
        ],
        "captions": [
            (0.0, 42.0, "EP 05 · V16", "V16 ADDS 8 VOICES SHARING 20 TOTAL POLY VOICES",
             "Each part stores its own Preset, On/Off toggle, MIDI Channel, Volume, Pan & Glide", GREEN),
            (42.0, 64.0, "MULTITIMBRAL", "MAP VOICES 1-3 TO DRUMS & BASS BY MIDI CH",
             "Dial Pitch-Bend Range & Glide individually per Voice for expressive bass slides", CYAN),
            (64.0, 102.0, "★ DETUNE STACK", "MAP V4 (-12C LEFT) & V5 (+12C RIGHT) SAME CH!",
             "Micro-detuning +/-12 cents + opposite stereo panning turns 6-op FM into huge widescreen", AMBER),
            (102.0, 148.0, "★ 64-STEP SEQ", "16 PATTERNS EXTEND TO 64 STEPS · REC PUNCH-IN",
             "Silicone key LEDs show pattern data: Solid = Note stored, Dark = Empty, Flash = Playhead", GREEN),
            (148.0, 205.0, "8x8 MATRIX", "V16 USES AN 8-TRACK x 8-COLUMN SONG GRID",
             "Next in Ep 6: Connect USB-C, BLE & TRS MIDI simultaneously with CC 70-93 & Breath!", CYAN),
        ],
        "short_segments": [
            (0.0, 12.0, "v16_mixer", "8 PARTS · 20 VOICES", "V16: AN 8-PART FM ENGINE!", "Each part gets Vol, Pan & Fine Tune", ("HOME",), "V1..V4 STACKED"),
            (12.0, 24.0, "v16_seq", "L/R MICRO-DETUNE", "PAN VOICES +/-12C WIDE!", "Instant lush stereo FM super-stacks", ("SEQ", "PLAY"), "64-STEP MATRIX"),
            (24.0, 38.0, "v16_seq", "ALL 8 TRACKS RUNNING", "64 STEPS + 8x8 SONG MATRIX!", "Full V16 groovebox guide in Ep 5!", ("SEQ", "PLAY"), "8-PART GROOVEBOX"),
        ],
        "short_captions": [
            (0.0, 12.0, "8 PARTS SHARE 20 POLY VOICES!", GREEN),
            (12.0, 24.0, "PAN & DETUNE L/R STACKS LIVE!", AMBER),
            (24.0, 38.0, "64-STEP 8x8 SONG MATRIX!", CYAN),
        ],
    },
    {
        "num": 6,
        "slug": "06_stock_fm1_triple_midi_cc_breath_rig",
        "short_slug": "06_short_stock_fm1_triple_midi_breath_cc",
        "dur": 180.0,
        "short_dur": 38.0,
        "title": "Ep 6: Triple MIDI, Effect CC 70-93 & CC 11 Breath Rig",
        "yt_title": "M-VAVE FM-1 Stock Firmware Guide #6: USB-C + BLE + TRS MIDI, CC 70-93 & Breath Control",
        "short_title": "Simultaneous USB-C + Bluetooth + TRS MIDI & Breath Control on FM-1! #midi #ewi",
        "thumb_kicker": "STOCK FM-1 GUIDE #6",
        "thumb_h1": "TRIPLE MIDI +",
        "thumb_h2": "CC70-93 / EWI",
        "thumb_pill": "USB-C + BLE + 3.5MM TRS IN",
        "thumb_sub": "CC 11 BREATH · FX CH · VEL=0 NOTE-OFF",
        "thumb_tft": "midi_rig",
        "accent": CYAN,
        "chapters": [
            (0.0, 42.0, "00:00", "Triple Simultaneous MIDI (USB-C + BLE + TRS)"),
            (42.0, 92.0, "00:42", "Effect MIDI Channel CC 70-93 DAW Automation"),
            (92.0, 135.0, "01:32", "Native CC 11 Breath / Expression (EWI Setup)"),
            (135.0, 180.0, "02:15", "Hybrid Studio Rig & Stack Trace Thank You"),
        ],
        "segments": [
            (0.0, 42.0, "midi_rig", "EP 06 · TRIPLE MIDI RIG", 0, "crossfade", "midi_led",
             "USB-C + BLUETOOTH BLE + 3.5MM TRS ACTIVE AT ONCE", ("GLO",), ("USB CH", "BLE MIDI", "TRS IN", "CLOCK"), "3 SIMULTANEOUS MIDI BUSES", False),
            (42.0, 92.0, "fx", "★ FX CHANNEL CC 70-93", 1, "slide_left", "btn_fx",
             "SEND DAW CCs 70-93 OVER DESIGNATED FX CH", ("FX", "GLO"), ("CC 74 LPF", "CC 71 RES", "CC 91 REV", "CC 93 CHO"), "DAW CC 70-93 AUTOMATION", True),
            (92.0, 135.0, "midi_rig", "★ CC 11 BREATH / EWI CONTROL", 2, "flash_pop", "btn_glo",
             "EWI WIND CONTROLLERS EXPRESS DYNAMICS LIVE", ("GLO", "LFO"), ("CC 11 EXP", "MOD IDX", "PMD VIB", "GLIDE"), "CC 11 WIND EXPRESSIVITY", True),
            (135.0, 180.0, "v16_mixer", "THANK YOU TO THE FM-1 COMMUNITY!", 3, "crossfade", "tft",
             "STACK TRACE STUDIO · SUBSCRIBE FOR MORE GUIDES", ("HOME", "FX"), ("ALL 8 CH", "20 VOICES", "CHORUS", "REVERB"), "STACK TRACE OUTRO JAM", False),
        ],
        "captions": [
            (0.0, 42.0, "EP 06 · 3x MIDI", "USB-C, BLE & 3.5MM TRS MIDI RUN SIMULTANEOUSLY",
             "Play chords from a DAW over USB-C while a pad/controller drives Voices via BLE & TRS", CYAN),
            (42.0, 68.0, "★ CC 70-93", "MAP DAW LANES TO CC 70-93 ON GLOBAL FX CH",
             "Automate Filter sweeps, Distortion drive, Chorus & Reverb tail cleanly in real time", AMBER),
            (68.0, 92.0, "VEL=0 FIX", "V16 ADDS VEL=0 NOTE-OFF & CLEAN CC MAPPING",
             "No stuck notes with older hardware sequencers; check GLO menu for Local Off in DAWs", GREEN),
            (92.0, 135.0, "★ CC 11 EWI", "NATIVE CC 11 BREATH FOR EXPRESSIVE WIND PLAY",
             "Breath dynamically swells brass brightness & vibrato — zero external converters needed", MAGENTA),
            (135.0, 180.0, "STACK TRACE", "MADE WITH APPRECIATION FOR FM-1 SYNTH PLAYERS",
             "All 6 Stock M-VAVE FM-1 tutorials are free — happy patching and music making!", WHITE),
        ],
        "short_segments": [
            (0.0, 8.5, "midi_rig", "CC 70-93 AUTOMATION", "3 MIDI INPUTS AT THE SAME TIME!", "USB-C + Bluetooth BLE + 3.5mm TRS", ("GLO",), "TRIPLE MIDI BUS"),
            (8.5, 16.0, "midi_rig", "★ CC 11 EXPRESSION", "PLUG IN A BREATH / EWI PEDAL!", "Swings brass brightness organically", ("LFO",), "CC 11 BREATH SWELL"),
            (16.0, 38.0, "v16_mixer", "POCKET FM WORKHORSE", "20 VOICES · 8 TRACKS · FULL MIDI!", "Thanks from Stack Trace · Watch Ep 6!", ("HOME", "FX"), "STACK TRACE OUTRO"),
        ],
        "short_captions": [
            (0.0, 8.5, "USB + BLE + TRS RUN AT ONCE!", CYAN),
            (8.5, 16.0, "CC 11 BREATH SWELLS FM BRASS!", MAGENTA),
            (16.0, 27.0, "PLUS DAW CC 70-93 FX SWEEPS!", AMBER),
            (27.0, 38.0, "WATCH ALL 6 STOCK EPISODES!", GREEN),
        ],
    },
]


class StockCache:
    def __init__(self) -> None:
        self.peak_caps = [0.0] * 32
        self.vu_peaks = [0.0, 0.0]
        self.crt_scanlines_mask = self._make_scanlines(480, 480)
        self.logo_36 = self._load_circle_logo(36)
        self.logo_56 = self._load_circle_logo(56)
        self.logo_72 = self._load_circle_logo(72)

        self.f_cap_title = ImageFont.truetype(ys.FONT_SANS_COND, 40)
        self.f_cap_sub = ImageFont.truetype(ys.FONT_SANS_BOLD, 24)
        self.f_cap_tag = ImageFont.truetype(ys.FONT_MONO_BOLD, 19)
        self.f_ch_num = ImageFont.truetype(ys.FONT_MONO_BOLD, 23)
        self.f_hdr = ImageFont.truetype(ys.FONT_MONO_BOLD, 18)
        self.f_small = ImageFont.truetype(ys.FONT_MONO_BOLD, 15)
        self.f_tiny = ImageFont.truetype(ys.FONT_MONO_BOLD, 12)
        self.f_bumper_num = ImageFont.truetype(ys.FONT_SANS_COND, 84)
        self.f_bumper_title = ImageFont.truetype(ys.FONT_SANS_COND, 34)
        self.f_bumper_sub = ImageFont.truetype(ys.FONT_MONO_BOLD, 20)
        self.f_tft_lg = ImageFont.truetype(ys.FONT_SANS_COND, 20)
        self.f_tft_md = ImageFont.truetype(ys.FONT_MONO_BOLD, 13)
        self.f_tft_sm = ImageFont.truetype(ys.FONT_MONO_BOLD, 11)

        self.f_short_h = ImageFont.truetype(ys.FONT_SANS_COND, 54)
        self.f_short_h_med = ImageFont.truetype(ys.FONT_SANS_COND, 44)
        self.f_short_cap = ImageFont.truetype(ys.FONT_SANS_COND, 48)
        self.f_short_sub = ImageFont.truetype(ys.FONT_SANS_BOLD, 26)
        self.f_short_tag = ImageFont.truetype(ys.FONT_MONO_BOLD, 20)

    @staticmethod
    def _make_scanlines(w: int, h: int) -> Image.Image:
        img = Image.new("RGB", (w, h), (255, 255, 255))
        d = ImageDraw.Draw(img)
        for y in range(1, h, 4):
            d.line((0, y, w, y), fill=(230, 235, 240), width=1)
        return img

    @staticmethod
    def _load_circle_logo(size: int) -> Image.Image:
        src = Image.open(LOGO_PATH).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(src, (0, 0), mask)
        return out


def _draw_rotary_knob(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, ang: float, label: str, sub: str, f_lbl, f_sub, ring_col=None) -> None:
    if ring_col:
        draw.ellipse((cx - r - 5, cy - r - 5, cx + r + 5, cy + r + 5), outline=ring_col, width=3)
    draw.ellipse((cx - r, cy - r + 4, cx + r, cy + r + 4), fill=(12, 16, 22))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(64, 76, 88), outline=(92, 108, 122), width=2)
    draw.ellipse((cx - r + 5, cy - r + 5, cx + r - 5, cy + r - 5), fill=(46, 56, 66))
    nx = cx + int(round(math.cos(ang) * (r - 6)))
    ny = cy + int(round(math.sin(ang) * (r - 6)))
    draw.line((cx, cy, nx, ny), fill=WHITE, width=3)
    tb = draw.textbbox((0, 0), label, font=f_lbl)
    draw.text((cx - (tb[2] - tb[0]) // 2, cy - r - 18), label, fill=(210, 222, 234), font=f_lbl)
    if sub:
        sb = draw.textbbox((0, 0), sub, font=f_sub)
        draw.text((cx - (sb[2] - sb[0]) // 2, cy + r + 5), sub, fill=CYAN, font=f_sub)


def build_base_chassis(cache: StockCache) -> Image.Image:
    """Create cached 1260x776 left-stage background with Stack Trace badge + Stock M-VAVE FM-1 shell."""
    panel = Image.new("RGB", (1260, 776), BG_DARK)
    d = ImageDraw.Draw(panel)
    # Subtle studio glow behind chassis
    d.ellipse((120, 40, 1140, 740), fill=(12, 22, 38))
    d.rounded_rectangle((0, 0, 1259, 775), radius=14, outline=(36, 56, 86), width=2)

    # Top Presenter Strip: Stack Trace Logo + Stock Guide Title (ZERO album promo)
    panel.paste(cache.logo_36, (24, 16), cache.logo_36)
    d.text((70, 20), "STACK TRACE", fill=GREEN, font=cache.f_hdr)
    d.text((208, 22), "·  M-VAVE FM-1 STOCK FIRMWARE COMMUNITY GUIDE (V15 & V16)", fill=TEXT_PRI, font=cache.f_small)
    d.rounded_rectangle((962, 16, 1236, 48), radius=7, fill=(14, 24, 38), outline=(56, 88, 128), width=2)
    d.text((976, 24), "PURE STOCK ENGINE · NO MODS", fill=CYAN, font=cache.f_tiny)

    # Aluminum Enclosure Body
    x0, y0, x1, y1 = CHASSIS_X, CHASSIS_Y, CHASSIS_X + CHASSIS_W, CHASSIS_Y + CHASSIS_H
    d.rounded_rectangle((x0 + 6, y0 + 10, x1 + 6, y1 + 10), radius=24, fill=(4, 7, 12))
    d.rounded_rectangle((x0, y0, x1, y1), radius=24, fill=(38, 46, 54), outline=(74, 90, 106), width=3)
    d.rounded_rectangle((x0 + 12, y0 + 12, x1 - 12, y1 - 12), radius=18, outline=(52, 64, 76), width=2)

    # Corner screws
    for sx, sy in [(x0 + 26, y0 + 26), (x1 - 26, y0 + 26), (x0 + 26, y1 - 26), (x1 - 26, y1 - 26)]:
        d.ellipse((sx - 6, sy - 6, sx + 6, sy + 6), fill=(24, 30, 36), outline=(80, 92, 104))

    # Silkscreen Header
    d.text((x0 + 48, y0 + 24), "FM-1", fill=WHITE, font=cache.f_ch_num)
    d.text((x0 + 126, y0 + 28), "M-VAVE  ·  6-OPERATOR FM SYNTHESIZER  ·  FIRMWARE V16", fill=(180, 198, 214), font=cache.f_tiny)
    d.text((x0 + 890, y0 + 28), "240x240 TFT  ·  20 VOICES", fill=(150, 174, 196), font=cache.f_tiny)

    # TFT Bezel Frame
    d.rounded_rectangle((TFT_X - 10, TFT_Y - 10, TFT_X + TFT_SIZE + 10, TFT_Y + TFT_SIZE + 10),
                        radius=10, fill=(10, 14, 18), outline=(70, 88, 108), width=3)
    d.text((TFT_X + 20, TFT_Y + TFT_SIZE + 16), "STOCK TFT HARDWARE MENU DIAGRAM", fill=(150, 172, 194), font=cache.f_tiny)

    # Silicone Keybed Frame
    kx0, ky0, kx1, ky1 = x0 + 52, y0 + 422, x1 - 52, y1 - 36
    d.rounded_rectangle((kx0, ky0, kx1, ky1), radius=14, fill=(24, 30, 36), outline=(58, 70, 84), width=2)
    return panel


def draw_dynamic_controls(
    panel: Image.Image,
    cache: StockCache,
    seg: tuple,
    abs_t: float,
    tel: list,
    midi_pulse: float = 0.0,
) -> None:
    """Draw live knobs, buttons, MIDI LEDs, and 27 silicone keys onto chassis copy."""
    d = ImageDraw.Draw(panel)
    _t0, _t1, tft_mode, _badge, _ch, _tr, _fc, _fl, hi_btns, knob_roles, _spec, _spot = seg
    osc = tel[3]
    bands = tel[4]
    energy = sum(bands[:8]) / (8.0 * 255.0)

    # Status LEDs
    for idx, (lbl, active, col) in enumerate([
        ("PWR", True, GREEN),
        ("BLE MIDI", tft_mode in ("midi_rig", "upgrade"), CYAN),
        ("USB/TRS", tft_mode in ("sysex", "midi_rig", "upgrade") or midi_pulse > 0.2, AMBER),
    ]):
        lx = 104 + idx * 78
        ly = 122
        d.ellipse((lx, ly, lx + 8, ly + 8), fill=col if active else (36, 46, 52))
        d.text((lx + 13, ly - 2), lbl, fill=(176, 194, 210), font=cache.f_tiny)

    # Left 4 Dials (Master, Select, Presets, Algorithm)
    ang_base = -math.pi * 0.75
    _draw_rotary_knob(d, 182, 222, 26, -0.35, "MASTER", "", cache.f_tiny, cache.f_tiny)
    _draw_rotary_knob(d, 316, 222, 26, ang_base + (abs_t * 0.45) % 4.0, "SELECT", "PAGE", cache.f_tiny, cache.f_tiny)
    _draw_rotary_knob(d, 182, 344, 26, ang_base + (abs_t * 0.3) % 4.2, "PRESETS", "001-128", cache.f_tiny, cache.f_tiny)
    _draw_rotary_knob(d, 316, 344, 26, ang_base + (int(abs_t * 0.5) % 8) * 0.52, "ALGORITHM", "01-32", cache.f_tiny, cache.f_tiny)

    # OCT- / OCT+ Buttons
    for bx, lbl in [(126, "OCT -"), (258, "OCT +")]:
        act = (seg[6] == "btn_oct") and int(abs_t * 2) % 2 == (0 if "-" in lbl else 1)
        d.rounded_rectangle((bx, 420, bx + 114, 468), radius=9,
                            fill=(46, 92, 118) if act else (62, 74, 86),
                            outline=CYAN if act else (90, 104, 118), width=2)
        tb = d.textbbox((0, 0), lbl, font=cache.f_small)
        d.text((bx + 57 - (tb[2] - tb[0]) // 2, 435), lbl, fill=WHITE, font=cache.f_small)

    # 4 Right Parameter Knobs (Knobs 1-4)
    for k in range(4):
        kx = 774 + k * 116
        ky = 216
        ang = -2.35 + (0.5 + 0.5 * math.sin(abs_t * (1.2 + k * 0.35) + energy)) * 4.4
        role = knob_roles[k] if k < len(knob_roles) else f"K{k + 1}"
        ring = CYAN if seg[6] in ("knobs_1_4", "knob_1") and (seg[6] != "knob_1" or k == 0) else None
        _draw_rotary_knob(d, kx, ky, 26, ang, f"KNOB {k + 1}", role, cache.f_tiny, cache.f_tiny, ring_col=ring)

    # 12 Tactile Function Buttons (exact stock FM-1 matrix)
    rows = [
        [("FX", "CHAIN"), ("SCL", "SCALE"), ("ENV", "ADSR"), ("LFO", "MOD"), ("EDIT", "OPS"), ("GLO", "SYS")],
        [("HOME", "VIEW"), ("SAVE", "WRITE"), ("ARP", "MODES"), ("SEQ", "64-STP"), ("PLAY", "STOP"), ("REC", "LIVE")],
    ]
    for r_idx, row in enumerate(rows):
        for c_idx, (main_l, sub_l) in enumerate(row):
            bx = 730 + c_idx * 74
            by = 288 + r_idx * 68
            is_hi = main_l in hi_btns
            is_play = main_l == "PLAY"
            is_rec = main_l == "REC"
            bg = (30, 110, 74) if is_play and is_hi else (130, 42, 42) if is_rec and is_hi else (38, 102, 136) if is_hi else (54, 64, 74)
            out = WHITE if is_hi else (86, 100, 114)
            d.rounded_rectangle((bx, by, bx + 64, by + 52), radius=8, fill=bg, outline=out, width=2 if is_hi else 1)
            d.text((bx + 8, by + 10), main_l, fill=WHITE, font=cache.f_small)
            d.text((bx + 8, by + 30), sub_l, fill=(210, 232, 245) if is_hi else (150, 166, 182), font=cache.f_tiny)

    # 27 Silicone Keys (10 upper EDIT shortcut keys + 17 lower keys)
    upper_slots = [1, 2, 4, 5, 6, 8, 9, 11, 12, 14]
    upper_tags = ["OP1", "OP2", "OP3", "OP4", "OP5", "OP6", "PIT", "GLO", "MON", "PLY"]
    lower_x0 = 132
    spacing = 58
    active_step = int(abs_t * 8.13) % 16 if tft_mode == "v16_seq" else -1
    chord_idxs = [0, 4, 7, 11] if int(abs_t) % 2 == 0 else [2, 5, 9, 12]
    for i, slot in enumerate(upper_slots):
        kx = lower_x0 + slot * spacing - 14
        ky = 508
        hi_edit = (tft_mode in ("op_edit", "algo")) and (i == int(abs_t * 2) % 6)
        d.rounded_rectangle((kx, ky, kx + 34, ky + 76), radius=12,
                            fill=(40, 124, 158) if hi_edit else (48, 58, 68),
                            outline=CYAN if hi_edit else (76, 90, 102), width=2)
        d.line((kx + 17, ky + 14, kx + 17, ky + 48), fill=CYAN if hi_edit else (94, 126, 118), width=3)
        d.text((kx + 5, ky + 56), upper_tags[i], fill=AMBER if hi_edit else (164, 184, 198), font=cache.f_tiny)

    note_names = ["C", "D", "E", "F", "G", "A", "B", "C", "D", "E", "F", "G", "A", "B", "C", "D", "E"]
    for i in range(17):
        kx = lower_x0 + i * spacing
        ky = 600
        step_lit = (active_step == i) or (tft_mode == "v16_seq" and i in (0, 4, 8, 12))
        chord_lit = (tft_mode != "v16_seq") and (i in chord_idxs) and energy > 0.25
        lit = step_lit or chord_lit
        fill_c = (44, 130, 92) if active_step == i else (38, 104, 128) if lit else (56, 68, 78)
        d.rounded_rectangle((kx, ky, kx + 38, ky + 88), radius=14, fill=fill_c, outline=GREEN if lit else (84, 98, 112), width=2)
        d.line((kx + 19, ky + 14, kx + 19, ky + 54), fill=WHITE if lit else (112, 152, 136), width=3)
        lbl = f"{i + 1:02d}" if tft_mode == "v16_seq" else note_names[i]
        d.text((kx + 11 if len(lbl) == 2 else kx + 15, ky + 64), lbl, fill=WHITE if lit else (170, 188, 200), font=cache.f_tiny)


def render_stock_tft(cache: StockCache, seg: tuple, abs_t: float, local_t: float, tel: list) -> Image.Image:
    """Render an authentic, high-contrast 240x240 Stock M-VAVE FM-1 instructional menu diagram."""
    img = Image.new("RGB", (240, 240), (7, 11, 18))
    d = ImageDraw.Draw(img)
    mode = seg[2]
    osc = tel[3]
    bands = tel[4]
    energy = sum(bands[:8]) / (8.0 * 255.0)

    # Top title bar on 240x240 TFT
    d.rectangle((0, 0, 240, 26), fill=(16, 26, 42))
    d.line((0, 26, 240, 26), fill=CYAN, width=1)
    d.text((8, 6), "FM-1 V16  ·  6-OP ENGINE", fill=CYAN, font=cache.f_tft_sm)
    d.text((178, 6), "20 VOICES", fill=GREEN, font=cache.f_tft_sm)

    if mode == "home":
        presets = ["A01 DX E.PIANO 1", "B04 80s BRASS", "C08 SOLID BASS", "D12 GLASS BELL"]
        p_idx = int(abs_t / 6.0) % len(presets)
        d.rounded_rectangle((8, 34, 232, 68), radius=6, fill=(14, 24, 38), outline=AMBER, width=1)
        d.text((16, 42), presets[p_idx], fill=WHITE, font=cache.f_tft_md)
        # Mini Alg 05 operator graph (left) + live oscilloscope (right)
        d.rounded_rectangle((8, 76, 114, 198), radius=6, fill=(11, 18, 28), outline=(44, 68, 96))
        d.text((16, 82), "ALG 05 (3x2)", fill=AMBER, font=cache.f_tft_sm)
        for col_i, (op_m, op_c) in enumerate([(2, 1), (4, 3), (6, 5)]):
            bx = 16 + col_i * 32
            d.rectangle((bx, 104, bx + 24, 126), fill=(22, 54, 82), outline=CYAN)
            d.text((bx + 9, 109), str(op_m), fill=WHITE, font=cache.f_tft_sm)
            d.line((bx + 12, 126, bx + 12, 146), fill=AMBER, width=2)
            d.rectangle((bx, 146, bx + 24, 168), fill=(18, 68, 44), outline=GREEN)
            d.text((bx + 9, 151), str(op_c), fill=WHITE, font=cache.f_tft_sm)
        d.text((14, 178), "GRN=CARR", fill=GREEN, font=cache.f_tft_sm)

        d.rounded_rectangle((122, 76, 232, 198), radius=6, fill=(11, 18, 28), outline=(44, 68, 96))
        d.text((130, 82), "SCOPE 6-OP", fill=CYAN, font=cache.f_tft_sm)
        pts = [(128 + int((i / 47.0) * 98), 140 + int((osc[i] / 127.0) * 42)) for i in range(48)]
        d.line(pts, fill=CYAN, width=2)
        d.text((130, 178), "TRNS:0 OCT:0", fill=TEXT_PRI, font=cache.f_tft_sm)

    elif mode == "upgrade":
        d.text((12, 34), "M-UPGRADE: V15 -> V16", fill=AMBER, font=cache.f_tft_md)
        prog = (local_t * 0.22) % 1.0
        d.rounded_rectangle((12, 56, 228, 74), radius=4, fill=(20, 30, 44), outline=CYAN)
        d.rounded_rectangle((14, 58, 14 + int(212 * prog), 72), radius=3, fill=GREEN)
        rows = [
            ("POLYPHONY", "12 -> 20 VOICES", CYAN),
            ("TIMBRAL", "1 -> 8 PARTS", GREEN),
            ("SEQUENCER", "16 -> 64 STEPS", AMBER),
            ("SONG GRID", "8x8 MATRIX", MAGENTA),
            ("MIDI NOTE0", "FIXED + CC70-93", WHITE),
        ]
        for idx, (k, v, c) in enumerate(rows):
            ry = 86 + idx * 22
            d.text((14, ry), k, fill=TEXT_BRIGHT_SUB, font=cache.f_tft_sm)
            d.text((98, ry), v, fill=c, font=cache.f_tft_sm)

    elif mode in ("algo", "op_edit"):
        if mode == "algo":
            alg_num = [1, 5, 16, 32][int(abs_t / 6.0) % 4]
            d.text((12, 34), f"ALGORITHM {alg_num:02d} / 32", fill=AMBER, font=cache.f_tft_md)
            d.rounded_rectangle((10, 56, 230, 202), radius=6, fill=(11, 18, 28), outline=(44, 68, 96))
            if alg_num == 1:
                for idx, op in enumerate([6, 5, 4, 3]):
                    by = 64 + idx * 32
                    is_c = op == 3
                    d.rectangle((40, by, 100, by + 22), fill=(18, 68, 44) if is_c else (22, 54, 82), outline=GREEN if is_c else CYAN)
                    d.text((54, by + 5), f"OP{op}", fill=WHITE, font=cache.f_tft_sm)
                    if not is_c:
                        d.line((70, by + 22, 70, by + 32), fill=AMBER, width=2)
                for idx, op in enumerate([2, 1]):
                    by = 128 + idx * 32
                    is_c = op == 1
                    d.rectangle((140, by, 200, by + 22), fill=(18, 68, 44) if is_c else (22, 54, 82), outline=GREEN if is_c else CYAN)
                    d.text((154, by + 5), f"OP{op}", fill=WHITE, font=cache.f_tft_sm)
                d.line((170, 150, 170, 160), fill=AMBER, width=2)
                d.text((112, 70), "<- FB LOOP", fill=RED, font=cache.f_tft_sm)
            else:
                for op in range(1, 7):
                    bx = 16 + ((op - 1) % 3) * 70
                    by = 74 if op % 2 == 0 else 136
                    is_c = (alg_num == 32) or (op % 2 == 1)
                    d.rectangle((bx, by, bx + 56, by + 26), fill=(18, 68, 44) if is_c else (22, 54, 82), outline=GREEN if is_c else CYAN)
                    d.text((bx + 14, by + 7), f"OP{op}", fill=WHITE, font=cache.f_tft_sm)
            d.text((18, 182), "MODULATORS SHADE TIMBRE", fill=CYAN, font=cache.f_tft_sm)
        else:
            d.text((12, 34), "EDIT: OP2 MOD & RATIO", fill=AMBER, font=cache.f_tft_md)
            mod_v = int((0.5 + 0.5 * math.sin(local_t * 1.4)) * 99)
            ratios = ["1.00", "2.00", "3.00", "14.0"]
            rat = ratios[int(abs_t / 6.0) % 4]
            for idx, (lbl, val, col) in enumerate([
                ("RATIO", rat, CYAN),
                ("LEVEL", f"{mod_v:02d}/99", GREEN),
                ("DETUNE", "+3 CENTS", WHITE),
                ("FEEDBK", f"{int(abs_t) % 8}/7", RED),
            ]):
                ry = 60 + idx * 24
                d.text((14, ry), lbl, fill=TEXT_BRIGHT_SUB, font=cache.f_tft_sm)
                d.text((88, ry), val, fill=col, font=cache.f_tft_sm)
            # Live harmonic bars on bottom of TFT
            for b in range(16):
                bh = max(4, int((bands[b] / 255.0) * 44))
                bx = 14 + b * 13
                d.rectangle((bx, 200 - bh, bx + 9, 200), fill=AMBER if b > 6 else CYAN)

    elif mode == "env":
        d.text((12, 34), "ENV MODE · GLOBAL ADSR", fill=GREEN, font=cache.f_tft_md)
        phase = int(local_t / 9.0) % 3
        names = ["PLUCK (0/3/0/2)", "ORGAN (0/0/8/2)", "SLOW PAD (6/4/7/7)"]
        d.text((12, 54), names[phase], fill=AMBER, font=cache.f_tft_sm)
        ax = [30, 26, 95][phase]
        dx = [78, 52, 138][phase]
        sy = [176, 86, 108][phase]
        rx = [110, 150, 224][phase]
        d.rounded_rectangle((12, 74, 228, 194), radius=6, fill=(11, 18, 28), outline=(44, 68, 96))
        d.line([(20, 184), (ax, 86), (dx, sy), (176, sy), (rx, 184)], fill=GREEN, width=3)

    elif mode == "lfo":
        waves = ["SINE (PMD)", "TRIANGLE (AMD)", "SQUARE TRILL", "SAMPLE & HOLD"]
        wi = int(local_t / 10.0) % 4
        d.text((12, 34), f"LFO PAGE 1: {waves[wi]}", fill=AMBER, font=cache.f_tft_md)
        d.rounded_rectangle((12, 56, 228, 154), radius=6, fill=(11, 18, 28), outline=CYAN)
        pts = []
        for x in range(200):
            u = (x / 40.0) + local_t * 2.2
            f = u - math.floor(u)
            if wi == 0:
                yv = math.sin(2 * math.pi * f)
            elif wi == 1:
                yv = 1 - 4 * abs(f - 0.5)
            elif wi == 2:
                yv = 1.0 if f < 0.5 else -1.0
            else:
                yv = math.sin(math.floor(u) * 91.3)
            pts.append((20 + x, 105 - int(yv * 34)))
        d.line(pts, fill=CYAN, width=2)
        d.text((14, 164), "PG1: WAVE  SPD  PMD  AMD", fill=WHITE, font=cache.f_tft_sm)
        d.text((14, 182), "PG2: DELAY P.SENS LFO.SYNC", fill=GREEN, font=cache.f_tft_sm)

    elif mode == "arp_scl":
        modes = ["UP", "DOWN", "INCL", "EXCL", "BIDIR", "RAND", "ORDER"]
        mi = int(local_t * 0.45) % 7
        d.text((12, 34), f"SCL: C MIN  ·  ARP: {modes[mi]}", fill=CYAN, font=cache.f_tft_md)
        notes = ["C4", "Eb", "F4", "G4", "Bb", "C5", "Eb5"]
        lit = int(local_t * 6.0) % len(notes)
        for i, n in enumerate(notes):
            bx = 10 + i * 31
            act = i == lit
            d.rounded_rectangle((bx, 74, bx + 27, 134), radius=5, fill=AMBER if act else (22, 34, 52), outline=CYAN)
            d.text((bx + 4, 96), n, fill=(10, 12, 18) if act else WHITE, font=cache.f_tft_sm)
        d.text((14, 154), "7 ARP MODES: UP DN IN EX BI RD", fill=GREEN, font=cache.f_tft_sm)
        d.text((14, 174), "KNOB 2=RATE · KNOB 3=OCT", fill=TEXT_PRI, font=cache.f_tft_sm)

    elif mode == "fx":
        blocks = ["FILTER", "DISTORT", "PHASER", "CHORUS", "DELAY", "REVERB"]
        bi = int(local_t / 6.0) % 6
        d.text((12, 34), f"FX CHAIN ({blocks[bi]} ACTIVE)", fill=GREEN, font=cache.f_tft_md)
        for i, b in enumerate(blocks):
            bx = 14 + (i % 2) * 108
            by = 62 + (i // 2) * 44
            act = i == bi
            d.rounded_rectangle((bx, by, bx + 98, by + 34), radius=6, fill=(22, 72, 48) if act else (18, 28, 42), outline=AMBER if act else CYAN)
            d.text((bx + 12, by + 10), b, fill=WHITE, font=cache.f_tft_sm)

    elif mode == "sysex":
        d.text((12, 34), "DX7 .SYX USB-C RECEIVER", fill=MAGENTA, font=cache.f_tft_md)
        pct = (local_t * 0.25) % 1.0
        d.rounded_rectangle((12, 60, 228, 82), radius=5, fill=(18, 24, 38), outline=MAGENTA)
        d.rounded_rectangle((15, 63, 15 + int(210 * pct), 79), radius=3, fill=CYAN)
        d.text((14, 92), f"DEXED -> FM-1: {int(pct * 32):02d}/32 VOICES", fill=WHITE, font=cache.f_tft_sm)
        for idx, (bn, rng) in enumerate([("BANK A", "001-032"), ("BANK B", "033-064"), ("BANK C", "065-096"), ("BANK D", "097-128")]):
            by = 114 + idx * 22
            d.text((16, by), f"{bn} : SLOTS {rng}", fill=AMBER if idx == int(abs_t) % 4 else TEXT_PRI, font=cache.f_tft_sm)

    elif mode == "v16_mixer":
        d.text((12, 34), "V16: 8-VOICE MULTITIMBRAL", fill=GREEN, font=cache.f_tft_md)
        parts = [
            ("V1 KICK", "CH1", "C  0c"),
            ("V2 SN/HH", "CH2", "R +8c"),
            ("V3 BASS", "CH3", "C  0c"),
            ("V4 EP-L", "CH4", "L-12c"),
            ("V5 PAD-R", "CH4", "R+12c"),
            ("V6 ARP", "CH5", "L/R"),
            ("V7 LEAD", "CH6", "GLIDE"),
            ("V8 BELL", "CH7", "VERB"),
        ]
        for idx, (nm, ch, st) in enumerate(parts):
            ry = 58 + idx * 18
            bar = max(14, int((0.4 + 0.6 * (bands[(idx * 3) % 24] / 255.0)) * 68))
            d.text((10, ry), nm, fill=WHITE, font=cache.f_tft_sm)
            d.text((74, ry), ch, fill=CYAN, font=cache.f_tft_sm)
            d.rectangle((106, ry + 2, 106 + bar, ry + 11), fill=AMBER if idx in (3, 4) else GREEN)
            d.text((184, ry), st, fill=AMBER, font=cache.f_tft_sm)

    elif mode == "v16_seq":
        col = int(local_t * 2.0) % 8
        step_n = int(local_t * 8.1) % 64
        d.text((12, 34), f"V16 MATRIX · STEP {step_n + 1:02d}/64", fill=GREEN, font=cache.f_tft_md)
        for r in range(8):
            for c in range(8):
                bx = 16 + c * 26
                by = 60 + r * 17
                on = ((r + c) % 2 == 0) or r < 3
                cur = c == col
                fc = AMBER if (cur and on) else (28, 128, 86) if on else (22, 30, 42)
                d.rectangle((bx, by, bx + 20, by + 13), fill=fc, outline=WHITE if cur else (48, 64, 86))

    else:  # midi_rig
        d.text((12, 34), "TRIPLE MIDI + CC RIG", fill=CYAN, font=cache.f_tft_md)
        for idx, (src, st) in enumerate([("USB-C MIDI", "CH1-8 ACTIVE"), ("BT BLE MIDI", "PAIRED LIVE"), ("3.5MM TRS IN", "EXT SEQ")]):
            ry = 58 + idx * 24
            d.rounded_rectangle((12, ry, 228, ry + 20), radius=4, fill=(14, 26, 40), outline=GREEN)
            d.text((20, ry + 4), f"{src} : {st}", fill=WHITE, font=cache.f_tft_sm)
        br = int((0.5 + 0.5 * math.sin(local_t * 1.6)) * 180)
        d.text((14, 138), "CC 11 BREATH / EWI SWELL:", fill=MAGENTA, font=cache.f_tft_sm)
        d.rounded_rectangle((14, 154, 226, 170), radius=4, fill=(18, 26, 38), outline=MAGENTA)
        d.rounded_rectangle((16, 156, 16 + max(8, br), 168), radius=3, fill=AMBER)
        d.text((14, 180), "FX CH: CC 70-93 AUTOMATED", fill=CYAN, font=cache.f_tft_sm)

    # Bottom TFT soft-key bar matching Knobs 1-4
    d.rectangle((0, 208, 240, 240), fill=(12, 20, 32))
    d.line((0, 208, 240, 208), fill=(52, 76, 108), width=1)
    for k in range(4):
        lbl = seg[9][k] if k < len(seg[9]) else f"K{k + 1}"
        kx = 4 + k * 59
        d.rectangle((kx, 212, kx + 55, 236), fill=(20, 34, 52), outline=CYAN)
        d.text((kx + 4, 218), lbl[:7], fill=WHITE, font=cache.f_tft_sm)
    return img


def draw_focus_callout(draw: ImageDraw.ImageDraw, ctrl_id: str | None, label: str | None, local_t: float, accent: tuple[int, int, int], font_tag) -> None:
    if not ctrl_id or ctrl_id not in CTRL_BOXES or not label:
        return
    bx0, by0, bw, bh = CTRL_BOXES[ctrl_id]
    bx1, by1 = bx0 + bw, by0 + bh
    entry = ys.ease_out_cubic(min(1.0, local_t / 0.4))
    pulse = 0.55 + 0.45 * math.sin(local_t * 5.4)
    col = ys.lerp_col(accent, WHITE, 0.25 * pulse)
    pad = int(round((1.0 - entry) * 14))
    x0, y0, x1, y1 = max(20, bx0 - pad), max(60, by0 - pad), min(1240, bx1 + pad), min(760, by1 + pad)

    draw.rectangle((x0, y0, x1, y1), outline=accent, width=2)
    blen = max(12, min(26, (x1 - x0) // 4, (y1 - y0) // 4))
    for p0, p1 in [
        ((x0, y0), (x0 + blen, y0)), ((x0, y0), (x0, y0 + blen)),
        ((x1, y0), (x1 - blen, y0)), ((x1, y0), (x1, y0 + blen)),
        ((x0, y1), (x0 + blen, y1)), ((x0, y1), (x0, y1 - blen)),
        ((x1, y1), (x1 - blen, y1)), ((x1, y1), (x1, y1 - blen)),
    ]:
        draw.line((p0, p1), fill=col, width=4)

    tb = draw.textbbox((0, 0), label, font=font_tag)
    pw = (tb[2] - tb[0]) + 24
    px = max(24, min(1236 - pw, (x0 + x1) // 2 - pw // 2))
    py = y0 - 44 if y0 - 44 >= 58 else min(736, y1 + 12)
    draw.rounded_rectangle((px, py, px + pw, py + 32), radius=7, fill=(10, 16, 28), outline=col, width=2)
    draw.text((px + 12, py + 7), label, fill=WHITE, font=font_tag)


def render_episode_stage(cache: StockCache, ep: dict, seg: tuple, abs_t: float, tel: list, base_panel: Image.Image) -> Image.Image:
    stage = Image.new("RGB", (1920, 808), BG_DARK)
    draw = ImageDraw.Draw(stage)
    ys.draw_cyber_grid(draw, 1920, 808)

    local_t = max(0.0, abs_t - seg[0])
    tft_img = render_stock_tft(cache, seg, abs_t, local_t, tel)

    left = base_panel.copy()
    draw_dynamic_controls(left, cache, seg, abs_t, tel, midi_pulse=0.5 + 0.5 * math.sin(abs_t * 3.0))
    left.paste(tft_img, (TFT_X, TFT_Y))
    draw_focus_callout(ImageDraw.Draw(left), seg[6], seg[7], local_t, ep["accent"], cache.f_small)
    stage.paste(left, (24, 16))

    # Right 2X ILLUSTRATED TFT Monitor + Stack Trace Community Card
    mx, my, mx1, my1 = 1330, 16, 1894, 792
    draw.rounded_rectangle((mx + 4, my + 6, mx1 + 4, my1 + 6), radius=14, fill=(4, 7, 13))
    draw.rounded_rectangle((mx, my, mx1, my1), radius=14, fill=(10, 15, 25), outline=ep["accent"], width=3)
    draw.text((mx + 22, my + 16), "2X ILLUSTRATED TFT", fill=CYAN, font=cache.f_hdr)

    dot_on = (int(abs_t * FPS) % 36) < 22
    draw.rounded_rectangle((mx + 332, my + 12, mx + 544, my + 38), radius=6, fill=(10, 20, 30), outline=(48, 86, 118))
    d_col = AMBER if seg[11] else GREEN
    draw.ellipse((mx + 344, my + 19, mx + 356, my + 31), fill=d_col if dot_on else (30, 70, 50))
    draw.text((mx + 364, my + 16), "DIAGRAM + 6-OP AUDIO", fill=TEXT_PRI, font=cache.f_tiny)

    crt_big = ImageChops.multiply(tft_img.resize((480, 480), Image.Resampling.NEAREST), cache.crt_scanlines_mask)
    bass_energy = sum(tel[4][:5]) / (5.0 * 255.0)
    bw = 3 + int(round(bass_energy * 4))
    p_col = ys.lerp_col(ep["accent"], AMBER, ys.clamp(bass_energy * 1.4))
    draw.rounded_rectangle((mx + 42 - bw, my + 48 - bw, mx + 522 + bw, my + 528 + bw), radius=12, outline=p_col, width=bw)
    stage.paste(crt_big, (mx + 42, my + 48))

    # Bottom Specs + Stack Trace Credit on Right Card
    draw.rounded_rectangle((mx + 26, my + 544, mx1 - 26, my1 - 20), radius=10, fill=(14, 21, 35), outline=(44, 68, 96))
    draw.text((mx + 42, my + 558), seg[10], fill=AMBER, font=cache.f_hdr)
    draw.text((mx + 42, my + 590), "ENGINE: STOCK 6-OP FM · 32 ALGORITHMS", fill=TEXT_PRI, font=cache.f_small)
    draw.text((mx + 42, my + 616), "V16   : 20 VOICES · 8 PARTS · 64 STEPS", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    draw.text((mx + 42, my + 642), "MIDI  : USB-C + BLE + TRS · CC 11 & 70-93", fill=TEXT_BRIGHT_SUB, font=cache.f_small)
    stage.paste(cache.logo_56, (mx + 42, my + 686), cache.logo_56)
    draw.text((mx + 112, my + 694), "PRESENTED BY STACK TRACE", fill=GREEN, font=cache.f_hdr)
    draw.text((mx + 112, my + 720), "STOCK M-VAVE FM-1 SERIES · -14 LUFS", fill=TEXT_BRIGHT_SUB, font=cache.f_tiny)
    return stage


def overlay_stock_bumper(frame: Image.Image, ep: dict, ch_idx: int, ch_t_rel: float, cache: StockCache, accent: tuple[int, int, int]) -> Image.Image:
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
        kicker = f"STACK TRACE PRESENTS · STOCK M-VAVE FM-1 GUIDE ({ep['num']:02d}/06)"
        title_txt = ep["title"].upper()
    else:
        num_txt = f"{ch_idx + 1:02d}"
        kicker = f"PART {ch_idx + 1:02d}/{len(ep['chapters']):02d} · {ep['chapters'][ch_idx][2]}"
        title_txt = ep["chapters"][ch_idx][3].upper()

    od.text((bx0 + 38, by0 + 36), num_txt, fill=(accent[0], accent[1], accent[2], a_br), font=cache.f_bumper_num)
    od.line((bx0 + 178, by0 + 26, bx0 + 178, by1 - 26), fill=(60, 84, 118, a_br), width=2)
    od.text((bx0 + 210, by0 + 26), kicker, fill=(AMBER[0], AMBER[1], AMBER[2], a_br), font=cache.f_bumper_sub)
    od.text((bx0 + 210, by0 + 68), title_txt, fill=(255, 255, 255, a_br), font=cache.f_bumper_title)
    if ch_idx == 0:
        logo_rgba = cache.logo_72.copy()
        logo_rgba.putalpha(ImageEnhance.Brightness(logo_rgba.getchannel("A")).enhance(alpha))
        overlay.paste(logo_rgba, (bx1 - 108, by0 + 52), logo_rgba)

    line_w = int(round(1260 * in_u))
    od.rectangle((bx0 + 210, by0 + 128, bx0 + 210 + line_w, by0 + 133), fill=(accent[0], accent[1], accent[2], a_br))
    stage_rgba = frame.crop((0, 0, 1920, 808)).convert("RGBA")
    stage_rgba.alpha_composite(overlay)
    frame.paste(stage_rgba.convert("RGB"), (0, 0))
    return frame


def draw_stock_caption_bar(draw: ImageDraw.ImageDraw, ep: dict, abs_t: float, ch_idx: int, ch_prog: float, cache: StockCache) -> None:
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
    ch_short = ep["chapters"][ch_idx][3][:29]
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
    c = StockCache()
    errs = []
    for ep in EPISODES:
        for cap in ep["captions"]:
            t0, _t1, tag, head, sub, _col = cap
            tb = d.textbbox((0, 0), tag, font=c.f_cap_tag)
            hx = 26 + 38 + (tb[2] - tb[0]) + 28 + 22
            hb = d.textbbox((hx, 0), head, font=c.f_cap_title)
            sb = d.textbbox((64, 0), sub, font=c.f_cap_sub)
            if hb[2] > 1495 or sb[2] > 1495:
                errs.append(f"Ep {ep['num']} caption@{t0}: head={hb[2]} sub={sb[2]} ({head})")
        for idx, ch in enumerate(ep["chapters"]):
            bb = d.textbbox((360, 0), ch[3].upper(), font=c.f_bumper_title)
            if bb[2] > 1650:
                errs.append(f"Ep {ep['num']} bumper ch{idx}: {bb[2]} ({ch[3]})")
            sb = d.textbbox((1522, 0), ch[3][:29], font=c.f_hdr)
            if sb[2] > 1872:
                errs.append(f"Ep {ep['num']} HUD ch{idx}: {sb[2]}")
        eb = d.textbbox((360, 0), ep["title"].upper(), font=c.f_bumper_title)
        if eb[2] > 1650:
            errs.append(f"Ep {ep['num']} title bumper: {eb[2]} ({ep['title']})")
        for sc in ep["short_captions"]:
            words = sc[2].split()
            tw = sum(d.textbbox((0, 0), w, font=c.f_short_cap)[2] for w in words) + 13 * max(0, len(words) - 1)
            if tw > 835:
                errs.append(f"Short {ep['num']}@{sc[0]} cap={tw} ({sc[2]})")
        for sseg in ep["short_segments"]:
            if len(sseg[3]) > 26:
                errs.append(f"Short {ep['num']} tag>26: {sseg[3]}")
            hf = c.f_short_h_med if len(sseg[4]) > 20 else c.f_short_h
            hb = d.textbbox((62, 0), sseg[4], font=hf)
            sb = d.textbbox((80, 0), sseg[5], font=c.f_short_sub)
            if hb[2] > 930 or sb[2] > 930:
                errs.append(f"Short {ep['num']}@{sseg[0]} seg: h={hb[2]} s={sb[2]} ({sseg[4]})")
    if errs:
        raise RuntimeError("Geometry overflow errors:\n" + "\n".join(errs))
    print("✓ Pre-render geometry verified across all 6 Stock FM-1 Tutorials + 6 Shorts (0 overflows).")


def render_episode(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    ep_num = ep["num"]
    cache = StockCache()
    base_panel = build_base_chassis(cache)
    tel_data = json.loads((AUDIO_DIR / f"stock0{ep_num}_tel.json").read_text(encoding="utf-8"))["data"]
    dur = ep["dur"]
    total_frames = int(round(dur * FPS))
    raw_mp4 = PARTS_DIR / f"stock0{ep_num}_raw.mp4"

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-g", "120", str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    qa_f = int(round((ep["chapters"][2][0] + 6.0) * FPS))
    bump_f = int(round((ep["chapters"][0][0] + 0.65) * FPS))
    dur_str = f"{int(dur // 60)}:{int(dur % 60):02d}"

    try:
        for f in range(total_frames):
            t = f / float(FPS)
            seg_idx, seg = ys.find_segment(t, ep["segments"])
            tel = tel_data[min(len(tel_data) - 1, f)]

            cur_stage = render_episode_stage(cache, ep, seg, t, tel, base_panel)
            local_t = t - seg[0]
            if seg_idx > 0 and local_t < TRANS_DUR:
                pseg = ep["segments"][seg_idx - 1]
                cur_stage = ys.composite_transition(
                    render_episode_stage(cache, ep, pseg, t, tel, base_panel),
                    cur_stage, seg[5], local_t / TRANS_DUR,
                )

            ch_idx, ch = ys.find_segment(t, ep["chapters"])
            cap = ys.find_caption(t, ep["captions"])
            ch_accent = cap[5] if cap else ep["accent"]
            cur_stage = overlay_stock_bumper(cur_stage, ep, ch_idx, t - ch[0], cache, ch_accent)

            frame = Image.new("RGB", (1920, 1080), BG_DARK)
            frame.paste(cur_stage, (0, 0))
            draw = ImageDraw.Draw(frame)

            ch_prog = (t - ch[0]) / max(0.1, ch[1] - ch[0])
            draw_stock_caption_bar(draw, ep, t, ch_idx, ch_prog, cache)
            ys.draw_reactive_rail(draw, cache, tel, 1920, 988, f / float(total_frames), seg[3], f"{int(t // 60)}:{int(t % 60):02d} / {dur_str}")

            if f == qa_f:
                frame.save(QA_DIR / f"qa_stock0{ep_num}.png")
            elif ep_num in (1, 5) and f == bump_f:
                frame.save(QA_DIR / f"qa_stock0{ep_num}_bumper.png")

            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on stock0{ep_num}")

    meta_lines = [";FFMETADATA1", f"title={ep['yt_title']}", "artist=Stack Trace"]
    for t0, t1, _ts, title in ep["chapters"]:
        meta_lines.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(round(t0 * 1000))}", f"END={int(round(t1 * 1000))}", f"title={title}"])
    meta_path = PARTS_DIR / f"stock0{ep_num}.ffmetadata"
    meta_path.write_text("\n".join(meta_lines) + "\n", encoding="utf-8")

    out_mp4 = OUT_DIR / f"{ep['slug']}_1080p60.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(AUDIO_DIR / f"stock0{ep_num}_master.wav"), "-i", str(meta_path),
        "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "2",
        "-c:v", "copy", "-af", "alimiter=limit=-2.6dB:attack=1:release=40:level=false",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], check=True)
    return out_mp4


def render_short_episode(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    ep_num = ep["num"]
    cache = StockCache()
    base_panel = build_base_chassis(cache)
    tel_data = json.loads((AUDIO_DIR / f"stock_short0{ep_num}_tel.json").read_text(encoding="utf-8"))["data"]
    dur = ep["short_dur"]
    total_frames = int(round(dur * FPS))
    out_raw = PARTS_DIR / f"stock_short0{ep_num}_raw.mp4"

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-g", "120", str(out_raw),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f in range(total_frames):
            t = f / float(FPS)
            seg_idx, seg = ys.find_segment(t, ep["short_segments"])
            local_t = t - seg[0]
            _rl, _rr, _pk, _osc, bands = tel_data[min(len(tel_data) - 1, f)]
            bass_e = sum(bands[:5]) / (5.0 * 255.0)

            frame = Image.new("RGB", (1080, 1920), (8, 11, 18))
            d = ImageDraw.Draw(frame)
            d.ellipse((80, 420, 910, 1320), fill=(14, 24, 42))

            # Clean Stack Trace badge inside top of safe zone
            frame.paste(cache.logo_36, (58, 384), cache.logo_36)
            d.text((102, 392), "STACK TRACE · STOCK M-VAVE FM-1 GUIDE", fill=GREEN, font=cache.f_small)

            # Tag + Headline
            d.rounded_rectangle((58, 428, 398, 460), radius=7, fill=AMBER)
            d.text((70, 434), seg[3][:26], fill=(10, 12, 20), font=cache.f_short_tag)
            hf = cache.f_short_h_med if len(seg[4]) > 20 else cache.f_short_h
            d.text((62, 470), seg[4], fill=WHITE, font=hf, stroke_width=4, stroke_fill=(0, 0, 0))

            # Illustrated 240x240 TFT Diagram (640x640 crisp hero or chassis inset)
            synth_seg = (seg[0], seg[1], seg[2], seg[3], 0, "crossfade", None, None, seg[6], ("KNOB 1", "KNOB 2", "KNOB 3", "KNOB 4"), seg[7], False)
            tft_img = render_stock_tft(cache, synth_seg, t, local_t, tel_data[min(len(tel_data) - 1, f)])
            if seg_idx == 0:
                left = base_panel.crop((CHASSIS_X, CHASSIS_Y, CHASSIS_X + CHASSIS_W, CHASSIS_Y + CHASSIS_H))
                mini_seg = (0, 10, seg[2], "", 0, "", None, None, seg[6], ("VOL", "TIMBRE", "MOD", "VERB"), seg[7], False)
                left_full = base_panel.copy()
                draw_dynamic_controls(left_full, cache, mini_seg, t, tel_data[min(len(tel_data) - 1, f)])
                left_full.paste(tft_img, (TFT_X, TFT_Y))
                ch_crop = left_full.crop((CHASSIS_X, CHASSIS_Y, CHASSIS_X + CHASSIS_W, CHASSIS_Y + CHASSIS_H)).resize((856, 496), Image.Resampling.LANCZOS)
                d.rounded_rectangle((58, 566, 922, 1070), radius=14, fill=(24, 34, 52), outline=ep["accent"], width=3)
                frame.paste(ch_crop, (62, 570))
                d.text((76, 1084), "ILLUSTRATED STOCK HARDWARE + TFT DIAGRAM", fill=CYAN, font=cache.f_small)
            else:
                bw = 4 + int(round(bass_e * 5))
                halo = ys.lerp_col(ep["accent"], AMBER, ys.clamp(bass_e * 1.3))
                d.rounded_rectangle((176 - bw, 550 - bw, 816 + bw, 1190 + bw), radius=16, outline=halo, width=bw)
                frame.paste(tft_img.resize((640, 640), Image.Resampling.NEAREST), (176, 550))
                d.text((284, 1200), "ILLUSTRATED STOCK TFT DIAGRAM", fill=CYAN, font=cache.f_small)

            if seg_idx > 0 and local_t < 0.18:
                fl = (1.0 - local_t / 0.18) * 0.28
                frame = Image.blend(frame, Image.new("RGB", (1080, 1920), (190, 240, 255)), fl)
                d = ImageDraw.Draw(frame)

            for b in range(28):
                bh = max(4, int((bands[b] / 255.0) * 82))
                bx = 64 + b * 31
                col = CYAN if b < 12 else AMBER if b < 22 else GREEN
                d.rectangle((bx, 1326 - bh, bx + 23, 1326), fill=col)

            scap = ys.find_caption(t, ep["short_captions"])
            if scap is not None:
                c_t0, c_t1, text_str, hi_col = scap
                u = ys.clamp((t - c_t0) / max(0.1, c_t1 - c_t0))
                entry = ys.ease_out_cubic(min(1.0, (t - c_t0) / 0.16))
                y_bump = int(round((1.0 - entry) * 14))
                d.rounded_rectangle((58, 1344, 932, 1516), radius=14, fill=(8, 12, 22), outline=hi_col, width=3)
                words = text_str.split()
                active_w = min(len(words) - 1, int(u * len(words)))
                word_boxes = [(w, d.textbbox((0, 0), w, font=cache.f_short_cap)[2]) for w in words]
                total_w = sum(ww for _w, ww in word_boxes) + 13 * max(0, len(words) - 1)
                cur_x = 58 + max(18, (874 - total_w) // 2)
                cy = 1364 + y_bump
                for idx, (w, ww) in enumerate(word_boxes):
                    is_hi = idx == active_w
                    d.text((cur_x, cy - (5 if is_hi else 0)), w, fill=hi_col if is_hi else WHITE, font=cache.f_short_cap, stroke_width=4, stroke_fill=(0, 0, 0))
                    cur_x += ww + 13
                d.text((80, 1440), seg[5], fill=TEXT_BRIGHT_SUB, font=cache.f_short_sub, stroke_width=2, stroke_fill=(0, 0, 0))
                d.text((80, 1478), f"EP {ep_num:02d}/06 · STACK TRACE · STOCK M-VAVE FM-1", fill=TEXT_MUT, font=cache.f_short_tag)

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
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on stock_short0{ep_num}")

    out_short = OUT_DIR / f"{ep['short_slug']}_1080x1920_60fps.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(out_raw), "-i", str(AUDIO_DIR / f"stock_short0{ep_num}_master.wav"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-af", "alimiter=limit=-2.6dB:attack=1:release=40:level=false",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(out_short),
    ], check=True)
    return out_short


def render_ep_thumbnail(ep_idx: int) -> Path:
    ep = EPISODES[ep_idx]
    cache = StockCache()
    accent = ep["accent"]
    thumb = Image.new("RGB", (1280, 720), (9, 12, 22))
    d = ImageDraw.Draw(thumb)
    d.ellipse((520, -40, 1290, 740), fill=(16, 40, 66))
    d.rectangle((0, 0, 14, 720), fill=accent)

    # Stock FM-1 Chassis Preview Card (right half)
    base_panel = build_base_chassis(cache)
    synth_seg = (0, 10, ep["thumb_tft"], "", 0, "", None, None, ("HOME", "EDIT", "FX"), ("CUTOFF", "RESO", "CHORUS", "REVERB"), ep["thumb_pill"], False)
    draw_dynamic_controls(base_panel, cache, synth_seg, 2.5, [120, 120, 140, [0] * 48, [160] * 32])
    tft_img = render_stock_tft(cache, synth_seg, 2.5, 2.5, [120, 120, 140, [0] * 48, [160] * 32])
    base_panel.paste(tft_img, (TFT_X, TFT_Y))
    hw = base_panel.crop((CHASSIS_X, CHASSIS_Y, CHASSIS_X + CHASSIS_W, CHASSIS_Y + CHASSIS_H)).resize((650, 377), Image.Resampling.LANCZOS)
    hx, hy = 594, 240
    d.rounded_rectangle((hx - 5, hy - 5, hx + 655, hy + 382), radius=16, fill=(22, 34, 52), outline=accent, width=4)
    thumb.paste(hw, (hx, hy))

    # Zoomed TFT Inset top-right
    px, py = 970, 30
    d.rounded_rectangle((px - 5, py - 5, px + 255, py + 255), radius=14, fill=(4, 6, 10), outline=AMBER, width=5)
    thumb.paste(tft_img.resize((250, 250), Image.Resampling.NEAREST), (px, py))

    f_kicker = ImageFont.truetype(ys.FONT_MONO_BOLD, 27)
    h_size = 80
    while h_size > 54:
        f_huge_test = ImageFont.truetype(ys.FONT_SANS_COND, h_size)
        if max(d.textbbox((0, 0), ep["thumb_h1"], font=f_huge_test)[2], d.textbbox((0, 0), ep["thumb_h2"], font=f_huge_test)[2]) <= 506:
            break
        h_size -= 4
    f_huge = ImageFont.truetype(ys.FONT_SANS_COND, h_size)

    p_size = 32
    while p_size > 20:
        f_pill_test = ImageFont.truetype(ys.FONT_SANS_BOLD, p_size)
        if d.textbbox((0, 0), ep["thumb_pill"], font=f_pill_test)[2] <= 466:
            break
        p_size -= 2
    f_pill = ImageFont.truetype(ys.FONT_SANS_BOLD, p_size)
    f_sub = ImageFont.truetype(ys.FONT_MONO_BOLD, 22)

    d.text((52, 68), ep["thumb_kicker"], fill=AMBER, font=f_kicker)
    d.text((52, 118), ep["thumb_h1"], fill=WHITE, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((52, 118 + h_size + 14), ep["thumb_h2"], fill=accent, font=f_huge, stroke_width=4, stroke_fill=(0, 0, 0))

    ptb = d.textbbox((0, 0), ep["thumb_pill"], font=f_pill)
    pill_w = (ptb[2] - ptb[0]) + 48
    pill_y0 = 338
    d.rounded_rectangle((52, pill_y0, 52 + pill_w, pill_y0 + 70), radius=12, fill=AMBER)
    d.text((76, pill_y0 + (70 - (ptb[3] - ptb[1])) // 2 - 2), ep["thumb_pill"], fill=(10, 12, 18), font=f_pill)
    d.text((54, 452), ep["thumb_sub"], fill=WHITE, font=f_sub)

    # Bottom-left Stack Trace Logo & Community Credit (zero album art)
    thumb.paste(cache.logo_72, (52, 560), cache.logo_72)
    d.text((138, 572), "STACK TRACE", fill=GREEN, font=ImageFont.truetype(ys.FONT_SANS_COND, 32))
    d.text((138, 608), "STOCK M-VAVE FM-1 SERIES", fill=TEXT_BRIGHT_SUB, font=f_sub)

    out_path = OUT_DIR / f"ep0{ep['num']}_thumbnail_1280x720.png"
    thumb.save(out_path)
    return out_path


def write_metadata() -> None:
    lines = [
        "# Stack Trace — Stock M-VAVE FM-1 Firmware Tutorial Series (6 Episodes + 6 Shorts)",
        "",
        "Pure stock M-VAVE FM-1 hardware & firmware guide covering baseline controls, 6-operator FM algorithms,",
        "ENV/LFO/SCL/ARP/FX, free DX7 .syx bank loading via Dexed, Firmware V16 (20 voices / 8 parts / 64 steps),",
        "and Triple Simultaneous MIDI (USB-C + BLE + TRS) + CC 70-93 + CC 11 Breath Control.",
        "",
        "Presented as a thank-you to the synth community by Stack Trace (uses clear illustrated hardware & TFT diagrams).",
        "",
    ]
    for ep in EPISODES:
        lines.extend([
            f"---",
            f"## Episode {ep['num']}: {ep['yt_title']}",
            f"- **Full Video (`1920x1080 @ 60fps`):** `{ep['slug']}_1080p60.mp4`",
            f"- **Thumbnail (`1280x720`):** `ep0{ep['num']}_thumbnail_1280x720.png`",
            f"- **Paired Short (`1080x1920 @ 60fps`):** `{ep['short_slug']}_1080x1920_60fps.mp4`",
            f"- **Short Title:** `{ep['short_title']}`",
            "",
            "**Chapters:**",
        ])
        for ch in ep["chapters"]:
            lines.append(f"- `{ch[2]}` {ch[3]}")
        lines.append("")
    (OUT_DIR / "STOCK_FM1_TUTORIAL_METADATA.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    verify_all_geometry()

    print("1/4 Generating 6 custom 1280x720 Thumbnails & Metadata...")
    write_metadata()
    for i in range(6):
        p = render_ep_thumbnail(i)
        print(f"  ✓ Thumbnail: {p.name}")

    print("2/4 Rendering 6 Paired 60fps YouTube Shorts (1080x1920)...")
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(render_short_episode, i): i for i in range(6)}
        for fut in as_completed(futs):
            p = fut.result()
            print(f"  ✓ Short 0{futs[fut] + 1}/06: {p.name}")

    print("3/4 Rendering 6 Full 1080p60 Stock M-VAVE FM-1 Tutorials in parallel...")
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(render_episode, i): i for i in range(6)}
        for fut in as_completed(futs):
            p = fut.result()
            print(f"  ✓ Episode 0{futs[fut] + 1}/06: {p.name}")

    print(f"\n4/4 COMPLETE! All 12 Stock M-VAVE FM-1 videos + 6 thumbnails written to {OUT_DIR}")


if __name__ == "__main__":
    main()
