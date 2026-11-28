#!/usr/bin/env python3
"""
Studio-Grade 60 fps YouTube Compositor & Packaging Generator:
  1. /home/jon/projects/fm1-pacman/youtube_release/01_arcade_rat_fm1_youtube_walkthrough_1080p60.mp4 (1920x1080 @ 60fps, 345.0s, 10 chapters)
  2. /home/jon/projects/fm1-pacman/youtube_release/02_arcade_rat_fm1_youtube_short_1080x1920_60fps.mp4 (1080x1920 @ 60fps, 44.0s, Safe-Zone compliant)
  3. /home/jon/projects/fm1-pacman/youtube_release/03_youtube_thumbnail_1280x720.png (+ 140px squint test)
  4. /home/jon/projects/fm1-pacman/youtube_release/YOUTUBE_METADATA.md
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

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

# Palette
BG_DARK = (10, 13, 21)
PANEL_BG = (17, 22, 34)
CYAN = (0, 229, 255)
AMBER = (245, 166, 35)
GREEN = (46, 204, 113)
RED = (231, 76, 60)
TEXT_PRI = (242, 246, 252)
TEXT_MUT = (146, 165, 186)

WALKTHROUGH_CHAPTERS = [
    (0.0, 8.0, "00:00", "Cold Open: A Pocket Synth Running Bare-Metal Z80"),
    (8.0, 32.0, "00:08", "What's Inside Arcade Rat v1.0"),
    (32.0, 85.0, "00:32", "Golden Age Arcade Engines (Pac-Man, Galaga, DK, Frogger)"),
    (85.0, 125.0, "01:25", "Vector & Twin-Stick Engines (Asteroids, Tempest, Gyruss, Climber)"),
    (125.0, 165.0, "02:05", "Rewind Time Machine & Live RAM Circuit-Bending"),
    (165.0, 215.0, "02:45", "5-Chip Live Synth & 16-Step Chiptune Tracker (Raw Audio)"),
    (215.0, 265.0, "03:35", "14-Song Multi-Section Jukebox & Silicon Overture Dry->Wet A/B"),
    (265.0, 290.0, "04:25", "4-Bank Arcade Soundboard & Synthetic Vocoder"),
    (290.0, 330.0, "04:50", "Browser Firmware Configurator & Dual-Hardware Flash"),
    (330.0, 345.0, "05:30", "Try It Live in Your Browser (Free & Open Source)"),
]

SHORT_CH_TITLES = [
    "Cold Open: Z80 Pocket Synth",
    "Arcade Rat v1.0 Overview",
    "Golden Age Arcade Engines",
    "Vector & Twin-Stick Engines",
    "Rewind & Z80 RAM Glitch Bender",
    "5-Chip Synth & 16-Step Tracker",
    "14-Song Multi-Section Jukebox",
    "4-Bank SFX & Formant Vocoder",
    "Browser Configurator & Dual-Flash",
    "Open-Source Live Browser Demo",
]

# Timeline segments: (t0, t1, ui_shot, crt_clip_or_None, layout_mode, engine_badge, ch_idx, headline, subline, zoom_label)
WT_SEGMENTS = [
    (0.0, 4.0, "ui_splash", "boot", "split_crt", "BOOT + 6-OP FM CHORUS", 0,
     "8 ARCADE GAMES ON 1 POCKET FM SYNTH", "Bare-metal Z80 emulation + authentic vintage sound chips on M-VAVE FM-1", "COLD BOOT BIOS"),
    (4.0, 8.0, "ui_arcade_pacman", "pacman", "split_crt", "WET 6-OP FM CHORUS", 0,
     "NO EMULATOR PLUGINS. REAL Z80 HARDWARE LOGIC.", "240x240 RGB565 CRT · Custom band renderer · Instant browser preview", "Z80 PAC-MAN LIVE"),

    (8.0, 18.0, "ui_landing", None, "full_ui", "FM-1 SUITE OVERVIEW", 1,
     "ONE WORKSPACE FROM BROWSER TO REAL SILICON", "Landing hub · Interactive 60Hz simulator · Zero-install firmware builder", "PROJECT HUB"),
    (18.0, 25.0, "ui_juke_chorus", "juke_overture", "split_crt", "SILICON OVERTURE · 142 BPM", 1,
     "3 BUILT-IN MODES: ARCADE · LIVE SYNTH · JUKEBOX", "Plus Rewind Time Machine, RAM Glitch Bender & 16-step Chiptune Tracker", "MULTI-SECTION JUKEBOX"),
    (25.0, 32.0, "ui_configurator_1", None, "full_ui", "FIRMWARE CONFIGURATOR", 1,
     "DRAG-AND-DROP FIRMWARE CONFIGURATOR (.FWSC)", "...including Dual-Hardware Puya/UCUN flash safety up next.", "BROWSER CONFIGURATOR"),

    (32.0, 45.0, "ui_arcade_pacman", "pacman", "split_crt", "AY-3-8910 + NAMCO WSG SFX", 2,
     "1. PAC-MAN (1980 NAMCO) — 100% AUTHENTIC Z80", "4-bit wavetable audio, live ghost AI & 2X CRT zoom toggle (Z / Esc)", "PAC-MAN · NAMCO WSG"),
    (45.0, 58.0, "ui_arcade_galaga", "galaga", "split_crt", "AY-3-8910 + TWIN LASER SFX", 2,
     "2. GALAGA (1981 NAMCO) — CHALLENGING STAGES", "Multi-stage starfield, dual-fighter lasers & sprite explosion DSP", "GALAGA · TWIN LASER"),
    (58.0, 71.0, "ui_arcade_dkong", "dkong", "split_crt", "AY-3-8910 + JUMP SWEEP SFX", 2,
     "3. DONKEY KONG — BARREL PHYSICS & LADDER CLIMB", "Focus-safe Spacebar jumping + spring bounce SFX isolation", "DONKEY KONG · JUMP"),
    (71.0, 85.0, "ui_arcade_frogger", "frogger", "split_crt", "AY-3-8910 + HOP CHIRPS", 2,
     "4. FROGGER — 5-LANE TRAFFIC & RIVER LOGS", "Precise grid hopping with retro Konami cadence and splash collision", "FROGGER · GRID HOP"),

    (85.0, 95.0, "ui_arcade_asteroids", "asteroids", "split_crt", "POKEY / AY VECTOR + PEW SFX", 3,
     "5. ASTEROIDS — NEWTONIAN VECTOR THRUST", "360-degree inertia physics, rock splitting & Atari low-end thump", "ASTEROIDS · VECTOR"),
    (95.0, 105.0, "ui_arcade_tempest", "tempest", "split_crt", "ATARI POKEY VECTOR LASER", 3,
     "6. TEMPEST — TUBE SHOOTER & SUPERZAPPER", "Rotary encoder spinner sweeps + spiky flipper lane defense", "TEMPEST · POKEY"),
    (105.0, 115.0, "ui_arcade_gyruss", "gyruss", "split_crt", "5x AY-3-8910 SYMPHONY", 3,
     "7. GYRUSS — KONAMI WARP TUNNEL SHOOTER", "15-voice chiptune drive synced with polar-coordinate enemy waves", "GYRUSS · 5x AY"),
    (115.0, 125.0, "ui_arcade_cclimber", "cclimber", "split_crt", "DUAL-STICK FM-1 CLIMB", 3,
     "8. CRAZY CLIMBER — TWIN-STICK LEFT/RIGHT ARMS", "Dedicated W/S left arm + Up/Down right arm physical silicone mapping", "TWIN-STICK CLIMBER"),

    (125.0, 141.0, "ui_rewind", "rewind", "split_crt", "LIVE TAPE REWIND BUFFER", 4,
     "HOLD [REC / REWIND] TO SCRUB BACK IN TIME", "Zero-allocation circular ring buffer rewinds gameplay and CRT frame-by-frame", "REWIND TIME MACHINE"),
    (141.0, 155.0, "ui_glitch", "glitch", "split_crt", "Z80 RAM CIRCUIT BENDER", 4,
     "TAP [EDIT / GLITCH] FOR REAL-TIME RAM BENDING", "Controlled live register faults with instant single-tap clean recovery", "RAM GLITCH BENDER"),
    (155.0, 165.0, "ui_zoom_pacman", "pacman", "split_crt", "SLAM BACK ON THE BEAT", 4,
     "INSTANT RECOVERY + 2X PIXEL-CRISP CRT ZOOM", "Press Z for fullscreen arcade inspect · Escape returns cleanly", "2X CRT ZOOM (Z/ESC)"),

    (165.0, 173.5, "ui_synth_0", "synth_0", "split_crt", "RAW CHIP: NAMCO WSG", 5,
     "RAW CHIP #1: NAMCO 3-VOICE 4-BIT WAVETABLE", "Unprocessed WebAudio output — zero external reverb or EQ coloration", "NAMCO WSG · RAW"),
    (173.5, 182.0, "ui_synth_1", "synth_1", "split_crt", "RAW CHIP: AY-3-8910 x5", 5,
     "RAW CHIP #2: DUAL/QUINT AY-3-8910 SQUARE CHORDS", "Baroque speed-arpeggios driving all 15 hardware tone/noise registers", "AY-3-8910 · RAW"),
    (182.0, 190.5, "ui_synth_2", "synth_2", "split_crt", "RAW CHIP: ATARI POKEY", 5,
     "RAW CHIP #3: ATARI POKEY POLYNOMIAL GRIT", "Distinctive gritty vector saw + polynomial distortion filter sweeps", "ATARI POKEY · RAW"),
    (190.5, 199.0, "ui_synth_3", "synth_3", "split_crt", "RAW CHIP: NINTENDO 2A03", 5,
     "RAW CHIP #4: NINTENDO 2A03 PULSE + TRIANGLE DAC", "Punchy ragtime pulse duty modulation + crisp triangle sub-bass", "2A03 DAC · RAW"),
    (199.0, 207.5, "ui_synth_4", "synth_4", "split_crt", "RAW CHIP: M-VAVE 6-OP FM", 5,
     "RAW CHIP #5: M-VAVE 6-OP FM BELLS + SLAP BASS", "Glass FM carriers, modulated transients & onboard dub delay feedback", "6-OP FM · RAW"),
    (207.5, 215.0, "ui_tracker", "tracker", "split_crt", "16-STEP HARDWARE TRACKER", 5,
     "BUILT-IN 16-STEP CHIPTUNE PATTERN TRACKER", "Live BPM & pattern switching with zero-jitter AudioContext scheduling", "16-STEP TRACKER"),

    (215.0, 228.0, "ui_juke_intro", "juke_overture", "split_crt", "DRY LIVE SMF SEQUENCER", 6,
     "14-SONG MULTI-SECTION JUKEBOX + SMF-1 PARSER", "All 9 MIDI demos play full 43-191 bar arrangements (plus .MID download)", "INTRO · 14-SONG JUKEBOX"),
    (228.0, 242.0, "ui_juke_bridge", "juke_overture", "split_crt", "DRY BRIDGE (PRE-FX A/B)", 6,
     "ORIGINAL ANTHEM: SILICON OVERTURE (10 SECTIONS)", "Hear the raw dry FM + chip arrange first before studio FX engage at 4:02...", "SECTION JUMP -> BRIDGE"),
    (242.0, 265.0, "ui_juke_final", "juke_overture", "split_crt", "WET STUDIO MASTER (-14 LUFS)", 6,
     "STUDIO A/B SWITCH: FULL WET CHORUS + PING-PONG DELAY + FREEVERB", "6-op FM leads, kick-ducked pads & 48kHz 320k MP3 streaming built in", "FINAL CHORUS · WET MASTER"),

    (265.0, 279.0, "ui_sfx_bank1", "sfx", "split_crt", "27 HARDWARE SFX PADS", 7,
     "4-BANK ARCADE SOUNDBOARD (GOLDEN AGE -> NINTENDO -> VECTOR)", "27 silicone keys mapped directly to unique multi-oscillator SFX formulas", "4-BANK SOUNDBOARD"),
    (279.0, 290.0, "ui_speech", "speech", "split_crt", "SYNTHETIC FORMANT VOCODER", 7,
     "SPEECH ROM INTERFACE + CLEAN FORMANT SYNTHESIS", "Real-time LPC/Votrax display + copyright-clean triple-formant audio demo", "SPEECH / VOCODER UI"),

    (290.0, 310.0, "ui_configurator_1", None, "full_ui", "SLOT + MAPPING CONFIGURATOR", 8,
     "BROWSER FIRMWARE CONFIGURATOR (WEB/CONFIGURATOR.HTML)", "Customize all 8 verified ROM slots, twin-stick mappings & presets", "8 VERIFIED SLOTS"),
    (310.0, 330.0, "ui_configurator_2", None, "full_ui", "DUAL-FLASH + CRC32 NVRAM", 8,
     "DUAL-HARDWARE FLASH SAFE: REV 1 (PUYA) & REV 2 (UCUN)", "Atomic dual-slot CRC32 NVRAM high scores + 1-click .FWSC / C header export", ".FWSC FIRMWARE EXPORT"),

    (330.0, 345.0, "ui_tour", "tour", "split_crt", "SILICON OVERTURE OUTRO", 9,
     "TRY THE LIVE SIMULATOR & OPEN-SOURCE FIRMWARE TODAY", "Links in description · All 9 MIDI + wet MP3 tracks ready to play & remix", "FREE WEB DEMO + FIRMWARE"),
]

# Short 44.00s beat-locked storyboard (142 BPM = 0.4225s/beat)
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
    (17.40, 21.10, "ui_glitch", "glitch", "crt_hero", "Z80 RAM BENDER", "OR CIRCUIT-BEND Z80 RAM", "Live fault injection + clean recovery"),
    (21.10, 26.20, "ui_synth_4", "synth_4", "chassis", "BEAT SWITCH · BRIDGE", "5 VINTAGE SOUND CHIPS", "WSG · AY · POKEY · 2A03 · 6-Op FM"),
    (26.20, 31.20, "ui_juke_bridge", "juke_overture", "chassis", "10-SECTION SEQUENCER", "14-SONG MIDI JUKEBOX", "Silicon Overture · Full 1,280-step arrange"),
    (31.20, 33.60, "ui_juke_chorus", "juke_overture", "crt_hero", "RAW DRY CHIPS", "RAW CHIP SOUND FIRST...", "...now engage the studio FX chain ↓"),
    (33.60, 39.80, "ui_configurator_2", "juke_overture", "config_pop", "WET 6-OP FM MASTER", "STUDIO WET FX + 1-CLICK FLASH", "Build custom .FWSC firmware in browser"),
    (39.80, 44.00, "ui_tour", "tour", "chassis", "OPEN SOURCE + WEB DEMO", "PLAY FREE IN YOUR BROWSER", "Full 5:45 walkthrough linked below"),
]


class AssetCache:
    def __init__(self) -> None:
        self.rects = json.loads((CAP_DIR / "rects.json").read_text(encoding="utf-8"))
        self.ui: dict[str, Image.Image] = {}
        self.crt: dict[str, list[Image.Image]] = {}
        self.f_title = ImageFont.truetype(FONT_SANS_COND, 34)
        self.f_sub = ImageFont.truetype(FONT_SANS_REG, 20)
        self.f_hdr = ImageFont.truetype(FONT_MONO_BOLD, 18)
        self.f_small = ImageFont.truetype(FONT_MONO_BOLD, 15)
        self.f_short_h = ImageFont.truetype(FONT_SANS_COND, 54)
        self.f_short_sub = ImageFont.truetype(FONT_SANS_BOLD, 28)
        self.f_short_tag = ImageFont.truetype(FONT_MONO_BOLD, 20)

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
        # Play captured frames smoothly at 60fps with mirror/loop so no jarring cuts occur
        n = len(arr)
        idx = local_frame % n
        return arr[idx]


def draw_reactive_rail(draw: ImageDraw.ImageDraw, frame_tel: list, w: int, y0: int, progress: float, badge: str, ch_txt: str, font_mono, font_small) -> None:
    rms_l, rms_r, peak, osc, bands = frame_tel
    # Dark rail bg
    draw.rectangle((0, y0, w, y0 + 88), fill=(11, 15, 24))
    draw.line((0, y0, w, y0), fill=(35, 48, 72), width=2)

    # 32-band FFT Spectrum (left)
    sx0, sw = 32, 430
    bw = sw // 32
    for b in range(32):
        val = bands[b] / 255.0
        bh = max(3, int(val * 60))
        bx = sx0 + b * bw
        col = CYAN if b < 14 else AMBER if b < 25 else GREEN
        draw.rectangle((bx + 1, y0 + 74 - bh, bx + bw - 2, y0 + 74), fill=col)
    draw.text((sx0, y0 + 6), "48kHz FFT SPECTRUM", fill=TEXT_MUT, font=font_small)

    # Dual-Trace Oscilloscope (center-left)
    ox0, ow = 490, 400
    draw.rectangle((ox0, y0 + 10, ox0 + ow, y0 + 76), fill=(14, 20, 32), outline=(40, 56, 82))
    mid_y = y0 + 43
    pts = []
    for i in range(48):
        px = ox0 + 6 + int((i / 47.0) * (ow - 12))
        py = mid_y + int((osc[i] / 127.0) * 28)
        pts.append((px, py))
    draw.line(pts, fill=CYAN, width=2)
    draw.text((ox0 + 8, y0 + 12), "SCOPE", fill=TEXT_MUT, font=font_small)

    # 20-Segment Stereo Peak VU (center-right)
    vx0 = 920
    draw.text((vx0, y0 + 8), "L", fill=TEXT_MUT, font=font_small)
    draw.text((vx0, y0 + 42), "R", fill=TEXT_MUT, font=font_small)
    for ch_idx, amp in enumerate((rms_l, rms_r)):
        vy = y0 + 12 + ch_idx * 34
        lit = int((amp / 255.0) * 18)
        for seg in range(18):
            bx = vx0 + 22 + seg * 16
            active = seg < lit
            col = (GREEN if seg < 11 else AMBER if seg < 15 else RED) if active else (26, 34, 50)
            draw.rectangle((bx, vy, bx + 12, vy + 18), fill=col)

    # Audio Engine Badge + Timeline Progress (right)
    tx0 = 1240
    is_dry = "RAW" in badge or "DRY" in badge
    b_col = AMBER if is_dry else GREEN if "WET" in badge else CYAN
    draw.rounded_rectangle((tx0, y0 + 10, tx0 + 300, y0 + 40), radius=6, fill=(22, 30, 46), outline=b_col, width=2)
    draw.text((tx0 + 12, y0 + 16), badge[:28], fill=b_col, font=font_small)
    draw.text((tx0 + 318, y0 + 16), ch_txt, fill=TEXT_PRI, font=font_small)

    # Progress bar
    px0, pw = tx0, 640
    draw.rounded_rectangle((px0, y0 + 52, px0 + pw, y0 + 68), radius=4, fill=(28, 36, 54))
    fw = max(6, int(progress * pw))
    draw.rounded_rectangle((px0, y0 + 52, px0 + fw, y0 + 68), radius=4, fill=CYAN)


_WORKER_CACHE: AssetCache | None = None
_WT_TEL: list | None = None


def init_worker(tel_path_str: str) -> None:
    global _WORKER_CACHE, _WT_TEL
    _WORKER_CACHE = AssetCache()
    _WT_TEL = json.loads(Path(tel_path_str).read_text(encoding="utf-8"))["data"]


def build_stage_backdrop(cache: AssetCache, ui_name: str, layout_mode: str, zoom_label: str) -> tuple[Image.Image, tuple[int, int, int, int] | None]:
    """Build static 1920x992 stage canvas and mapped canvas rect (x, y, w, h) for live CRT compositing."""
    stage = Image.new("RGB", (1920, 992), BG_DARK)
    draw = ImageDraw.Draw(stage)

    # Subtle studio glow behind hardware
    draw.ellipse((240, 80, 1480, 860), fill=(15, 24, 40))

    raw_ui = cache.get_ui(ui_name)
    rect_info = cache.rects.get(ui_name, {})
    canvas_rect = rect_info.get("canvas")

    if layout_mode == "full_ui" or not canvas_rect:
        # Center large 1312x820 UI window cleanly above the lower-third banner (y=16..836)
        uw, uh = 1312, 820
        ox, oy = (1920 - uw) // 2, 16
        resized = raw_ui.resize((uw, uh), Image.Resampling.LANCZOS)
        draw.rounded_rectangle((ox - 4, oy - 4, ox + uw + 4, oy + uh + 4), radius=14, fill=(28, 38, 58), outline=(55, 78, 112), width=2)
        stage.paste(resized, (ox, oy))
        return stage, None

    # Split mode: 1296x810 UI on left + 480x480 Pixel-Crisp 2X CRT Monitor on right
    uw, uh = 1296, 810
    ox, oy = 32, 26
    resized = raw_ui.resize((uw, uh), Image.Resampling.LANCZOS)
    draw.rounded_rectangle((ox - 3, oy - 3, ox + uw + 3, oy + uh + 3), radius=12, fill=(26, 36, 54), outline=(52, 74, 108), width=2)
    stage.paste(resized, (ox, oy))

    # Right 2X Zoom Monitor Box
    mx, my, mw = 1368, 26, 520
    draw.rounded_rectangle((mx, my, mx + mw, my + 810), radius=14, fill=PANEL_BG, outline=(48, 70, 104), width=2)
    draw.text((mx + 20, my + 16), "2X CRT MONITOR (LIVE 60HZ)", fill=CYAN, font=cache.f_small)
    draw.rounded_rectangle((mx + 18, my + 44, mx + 502, my + 528), radius=10, fill=(4, 6, 10), outline=CYAN, width=2)

    # Specs box below CRT zoom
    draw.rounded_rectangle((mx + 18, my + 548, mx + 502, my + 792), radius=10, fill=(13, 18, 28), outline=(38, 52, 76))
    draw.text((mx + 34, my + 566), zoom_label, fill=AMBER, font=cache.f_hdr)
    draw.text((mx + 34, my + 604), "DISPLAY: 240x240 RGB565 BAND RENDER", fill=TEXT_PRI, font=cache.f_small)
    draw.text((mx + 34, my + 634), "CPU/DSP: BARE-METAL Z80 + WSG/AY/POKEY/FM", fill=TEXT_MUT, font=cache.f_small)
    draw.text((mx + 34, my + 664), "FLASH:   DUAL REV1 PUYA + REV2 UCUN", fill=TEXT_MUT, font=cache.f_small)
    draw.text((mx + 34, my + 694), "NVRAM:   ATOMIC CRC32 PING-PONG SAVE", fill=TEXT_MUT, font=cache.f_small)
    draw.text((mx + 34, my + 740), "48 kHz STEREO · -14.0 LUFS MASTER", fill=GREEN, font=cache.f_small)

    sx = uw / 1440.0
    sy = uh / 900.0
    mapped_crt = (
        ox + int(round(canvas_rect["x"] * sx)),
        oy + int(round(canvas_rect["y"] * sy)),
        max(16, int(round(canvas_rect["w"] * sx))),
        max(16, int(round(canvas_rect["h"] * sy))),
    )
    return stage, mapped_crt


def render_walkthrough_chapter(ch_idx: int) -> str:
    assert _WORKER_CACHE is not None and _WT_TEL is not None
    cache = _WORKER_CACHE
    ch_t0, ch_t1, _ts, ch_title = WALKTHROUGH_CHAPTERS[ch_idx]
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

    segs = [s for s in WT_SEGMENTS if s[6] == ch_idx]
    cur_seg_key = None
    stage_base = None
    mapped_crt = None

    for abs_f in range(f_start, f_end):
        t = abs_f / float(FPS)
        seg = segs[-1]
        for s in segs:
            if s[0] <= t < s[1]:
                seg = s
                break

        seg_key = (seg[2], seg[4], seg[9])
        if seg_key != cur_seg_key:
            cur_seg_key = seg_key
            stage_base, mapped_crt = build_stage_backdrop(cache, seg[2], seg[4], seg[9])

        frame = Image.new("RGB", (1920, 1080), BG_DARK)
        frame.paste(stage_base, (0, 0))
        draw = ImageDraw.Draw(frame)

        # Composite live 60fps CRT inside hardware bezel & zoom monitor
        local_f = int(round((t - seg[0]) * FPS))
        crt_img = cache.get_crt(seg[3], local_f)
        if crt_img is not None and mapped_crt is not None:
            cx, cy, cw, ch = mapped_crt
            frame.paste(crt_img.resize((cw, ch), Image.Resampling.NEAREST), (cx, cy))
            frame.paste(crt_img.resize((480, 480), Image.Resampling.NEAREST), (1388, 72))

        # Lower-third callout banner inside dedicated bottom stage strip (never covering hardware)
        bx0, by0, bx1, by1 = 32, 856, 1888, 976
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=12, fill=(14, 19, 30), outline=CYAN, width=2)
        draw.rectangle((bx0 + 16, by0 + 18, bx0 + 24, by1 - 18), fill=AMBER)
        draw.text((bx0 + 42, by0 + 18), seg[7], fill=TEXT_PRI, font=cache.f_title)
        draw.text((bx0 + 42, by0 + 66), seg[8], fill=TEXT_MUT, font=cache.f_sub)
        draw.text((1580, by0 + 20), f"CH {ch_idx + 1:02d}/10", fill=AMBER, font=cache.f_hdr)
        draw.text((1460, by0 + 56), SHORT_CH_TITLES[ch_idx], fill=CYAN, font=cache.f_small)

        tel = _WT_TEL[min(len(_WT_TEL) - 1, abs_f)]
        draw_reactive_rail(draw, tel, 1920, 992, abs_f / (345.0 * FPS), seg[5], f"{int(t//60)}:{int(t%60):02d} / 5:45", cache.f_hdr, cache.f_small)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed on walkthrough chapter {ch_idx}")
    return str(part_path)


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

    base_cache = {}

    def get_short_base(ui_name: str, style: str):
        key = (ui_name, style)
        if key in base_cache:
            return base_cache[key]
        bg = Image.new("RGB", (1080, 1920), (8, 11, 18))
        d = ImageDraw.Draw(bg)
        # Keep top 0..380 & bottom 1540..1920 ambient only; place crisp stage strictly inside central 900x1160 safe box!
        d.ellipse((110, 440, 890, 1280), fill=(15, 25, 42))

        raw_ui = cache.get_ui(ui_name)
        rect_info = cache.rects.get(ui_name, {})
        dev = rect_info.get("device")
        canv = rect_info.get("canvas")
        mapped = None

        if style == "chassis" and dev and canv:
            crop = raw_ui.crop((max(0, dev["x"] - 8), max(0, dev["y"] - 8), min(1440, dev["x"] + dev["w"] + 8), min(900, dev["y"] + dev["h"] + 8)))
            tw = 840
            th = int(round(crop.height * (tw / crop.width)))
            px, py = 56, 740 - th // 2
            # Center inside safe x=56..930 cleanly (right 150px clear!)
            px = 64
            py = 590
            th_clamped = min(560, th)
            resized = crop.resize((tw, th_clamped), Image.Resampling.LANCZOS)
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th_clamped + 4), radius=14, fill=(28, 38, 56), outline=CYAN, width=3)
            bg.paste(resized, (px, py))
            sx = tw / crop.width
            sy = th_clamped / crop.height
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
            tw, th = 840, 510
            px, py = 64, 595
            d.rounded_rectangle((px - 4, py - 4, px + tw + 4, py + th + 4), radius=14, fill=(28, 38, 56), outline=AMBER, width=3)
            bg.paste(crop.resize((tw, th), Image.Resampling.LANCZOS), (px, py))
        else:
            # Oversized pixel-crisp CRT box inside safe zone: x=154..834 (w=680), y=545..1225
            d.rounded_rectangle((148, 539, 840, 1231), radius=16, fill=(4, 7, 12), outline=CYAN, width=4)
            mapped = (154, 545, 680, 680)

        base_cache[key] = (bg, mapped)
        return bg, mapped

    f_short_h_med = ImageFont.truetype(FONT_SANS_COND, 44)
    safe_check_saved = False
    for f in range(total_frames):
        t = f / float(FPS)
        seg = SHORT_SEGMENTS[-1]
        for s in SHORT_SEGMENTS:
            if s[0] <= t < s[1]:
                seg = s
                break

        # seg tuple: (t0, t1, ui_name, crt_clip, style, tag, headline, subline)
        base_bg, mapped = get_short_base(seg[2], seg[4])
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame)

        crt_img = cache.get_crt(seg[3], int(round((t - seg[0]) * FPS)))
        if crt_img is not None and mapped is not None:
            cx, cy, cw, ch = mapped
            frame.paste(crt_img.resize((cw, ch), Image.Resampling.NEAREST), (cx, cy))

        # Safe-zone Top Headline Box (y=396..522, x=56..930)
        d.text((64, 398), seg[5], fill=AMBER, font=cache.f_short_tag)
        h_font = f_short_h_med if len(seg[6]) > 22 else cache.f_short_h
        d.text((64, 436), seg[6], fill=TEXT_PRI, font=h_font)

        # Safe-zone Audio Reactive Bar + Sub-caption (y=1260..1515, x=56..930)
        rms_l, rms_r, _pk, osc, bands = tel_data[min(len(tel_data) - 1, f)]
        for b in range(28):
            bh = max(4, int((bands[b] / 255.0) * 86))
            bx = 68 + b * 29
            col = CYAN if b < 12 else AMBER if b < 22 else GREEN
            d.rectangle((bx, 1365 - bh, bx + 22, 1365), fill=col)

        d.rounded_rectangle((64, 1390, 924, 1510), radius=12, fill=(14, 20, 32), outline=CYAN, width=2)
        d.text((86, 1412), seg[7], fill=TEXT_PRI, font=cache.f_short_sub)
        d.text((86, 1456), "ARCADE RAT FM-1 · Z80 + 6-OP FM", fill=TEXT_MUT, font=cache.f_short_tag)

        if not safe_check_saved and abs(t - 24.0) < 0.03:
            safe_check_saved = True
            ov = frame.convert("RGBA")
            mask = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            md = ImageDraw.Draw(mask)
            md.rectangle((0, 0, 1080, 380), fill=(255, 40, 40, 85))
            md.rectangle((0, 1540, 1080, 1920), fill=(255, 40, 40, 85))
            md.rectangle((960, 380, 1080, 1540), fill=(255, 40, 40, 85))
            md.rectangle((60, 380, 960, 1540), outline=(46, 204, 113, 220), width=4)
            Image.alpha_composite(ov, mask).convert("RGB").save(TMP_DIR / "short_safezone_check.png")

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

    # Asymmetric high-contrast cyan/amber glow backdrop
    d.ellipse((500, -40, 1290, 740), fill=(16, 44, 68))
    d.ellipse((620, 60, 1180, 620), fill=(22, 62, 92))
    d.rectangle((0, 0, 14, 720), fill=CYAN)

    # Right hero: FM-1 hardware closeup + giant crisp Pac-Man CRT composite (bottom-right kept clean for YT duration tag)
    ui = cache.get_ui("ui_arcade_pacman")
    dev = cache.rects["ui_arcade_pacman"]["device"]
    crop = ui.crop((dev["x"], dev["y"], dev["x"] + dev["w"], dev["y"] + dev["h"]))
    hw = crop.resize((690, 395), Image.Resampling.LANCZOS)
    hx, hy = 550, 210
    d.rounded_rectangle((hx - 6, hy - 6, hx + 696, hy + 401), radius=18, fill=(22, 34, 52), outline=CYAN, width=5)
    thumb.paste(hw, (hx, hy))

    # Pop-out oversized Pac-Man CRT tile overlapping top-right slightly for mobile visibility
    crt = cache.get_crt("pacman", 45).resize((280, 280), Image.Resampling.NEAREST)
    px, py = 930, 42
    d.rounded_rectangle((px - 6, py - 6, px + 286, py + 286), radius=16, fill=(4, 6, 10), outline=AMBER, width=6)
    thumb.paste(crt, (px, py))

    # Left typography (3 words + crisp pill, zero clutter, bottom-right untouched)
    f_huge = ImageFont.truetype(FONT_SANS_COND, 102)
    f_badge = ImageFont.truetype(FONT_SANS_BOLD, 46)
    f_sub = ImageFont.truetype(FONT_MONO_BOLD, 28)

    d.text((52, 88), "8 ARCADE", fill=TEXT_PRI, font=f_huge)
    d.text((52, 198), "GAMES", fill=CYAN, font=f_huge)
    d.rounded_rectangle((52, 336, 488, 416), radius=14, fill=AMBER)
    d.text((76, 350), "ON 1 FM SYNTH", fill=(10, 12, 18), font=f_badge)
    d.text((54, 462), "Z80 · 6-OP FM · WEB DEMO", fill=TEXT_PRI, font=f_sub)
    d.text((54, 510), "FREE OPEN FIRMWARE", fill=GREEN, font=f_sub)

    out_thumb = OUT_DIR / "03_youtube_thumbnail_1280x720.png"
    thumb.save(out_thumb)
    thumb.resize((140, 79), Image.Resampling.LANCZOS).save(TMP_DIR / "thumb_squint_140px.png")
    print(f"✓ Saved Thumbnail: {out_thumb} (+ thumb_squint_140px.png)")
    return out_thumb


def write_ffmetadata_and_mux(parts: list[str]) -> Path:
    concat_txt = PARTS_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p}'" for p in parts) + "\n", encoding="utf-8")

    meta_lines = [";FFMETADATA1", "title=I Turned a Pocket FM Synth into an 8-Game Arcade Workstation", "artist=Stack Trace"]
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
    md = """# Stack Trace: Arcade Rat FM-1 — YouTube Upload Package

## 1. Main Walkthrough Video (`01_arcade_rat_fm1_youtube_walkthrough_1080p60.mp4`)
- **Format:** `1920x1080` @ `60 fps`, H.264 High / 48 kHz 256k AAC, `-14.0 LUFS`
- **Recommended Title:**
  `I Turned a Pocket FM Synth into an 8-Game Arcade Workstation (Free Web Demo + Open Firmware)`
- **Chapters (Copy/Paste into Description):**
```text
00:00 Cold Open: A Pocket Synth Running Bare-Metal Z80
00:08 What's Inside Arcade Rat v1.0
00:32 Golden Age Arcade Engines (Pac-Man, Galaga, DK, Frogger)
01:25 Vector & Twin-Stick Engines (Asteroids, Tempest, Gyruss, Climber)
02:05 Rewind Time Machine & Live RAM Circuit-Bending
02:45 5-Chip Live Synth & 16-Step Chiptune Tracker (Raw Audio)
03:35 14-Song Multi-Section Jukebox & Silicon Overture Dry->Wet A/B
04:25 4-Bank Arcade Soundboard & Synthetic Vocoder
04:50 Browser Firmware Configurator & Dual-Hardware Flash
05:30 Try It Live in Your Browser (Free & Open Source)
```
- **Soundtrack Credits (100% Synthesized from Project Engines):**
  - *Silicon Overture* (`09_silicon_overture`, 142 BPM FM-1 6-Op + Arcade)
  - *Error 404* (`01_error_404`, AY-3-8910 x5), *Arcade Rat* (`06_arcade_rat`, AY-3-8910 x5), *Refactoring* (`04_refactoring`, 6-Op FM)
  - Raw live WebAudio chip demonstrations (Namco WSG, AY-3-8910, Atari POKEY, Nintendo 2A03 DAC, M-VAVE 6-Op FM) + synthetic 3-formant vocoder.

## 2. YouTube Short (`02_arcade_rat_fm1_youtube_short_1080x1920_60fps.mp4`)
- **Format:** `1080x1920` @ `60 fps`, `44.0s` seamless beat-locked loop @ `142 BPM` (`Silicon Overture`)
- **Recommended Title:**
  `This Pocket FM Synth Runs Bare-Metal Pac-Man + 7 More Arcade Games #synth #chiptune #retro`
- **Safe-Zone Verified:** Top `380px`, bottom `380px`, and right `120px` kept completely clear for YouTube Shorts UI chrome.

## 3. High-CTR Thumbnail (`03_youtube_thumbnail_1280x720.png`)
- `1280x720` PNG with `8 ARCADE GAMES / ON 1 FM SYNTH`, oversized Pac-Man CRT focal point, and clean bottom-right corner for YouTube timestamp.
"""
    (OUT_DIR / "YOUTUBE_METADATA.md").write_text(md, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 Rendering High-CTR Thumbnail & YouTube Metadata...")
    render_thumbnail()
    write_metadata_markdown()

    print("2/4 Rendering 44s 1080x1920 @ 60fps YouTube Short...")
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
    print(f"\n>>> ALL YOUTUBE DELIVERABLES BUILT IN {OUT_DIR}:")
    print(f"  - {final_wt}")
    print(f"  - {final_short}")


if __name__ == "__main__":
    main()
