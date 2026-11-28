#!/usr/bin/env python3
"""
Compose an original 6-track, 142 BPM, D Minor multi-section chiptune anthem:
  "09_silicon_overture" ("SILICON OVERTURE", FM-1 6-Op + Arcade)

Generates 4 synchronized assets:
  1. web/audio/midi/09_silicon_overture.mid  (SMF Type-1, 480 TPQ, Meta 0x06 section markers)
  2. web/audio/midi/09_silicon_overture.json (64-step Chorus fallback + 1280-step multi-section metadata)
  3. web/audio/midi/MANIFEST.json              (appends/updates 09_silicon_overture -> 9 projects)
  4. src/pac_silicon_overture_data.h           (ROM pattern tables, s_overture_sections[6], s_overture_order[10])
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIDI_DIR = ROOT / "web" / "audio" / "midi"
SRC_DIR = ROOT / "src"

SONG_ID = "09_silicon_overture"
SONG_TITLE = "SILICON OVERTURE"
SYNTH_NAME = "FM-1 6-Op + Arcade"
CHIP_TYPE = "fm"
BPM = 142
TPQ = 480
STEP_TICKS = TPQ // 4  # 120 ticks per 16th-note step
STEPS_PER_PATTERN = 128  # 8 bars per unique pattern

TRACK_META = [
    {"name": "lead", "ch": 0, "prog": 80, "inst": 2, "fx": 0},
    {"name": "counterArp", "ch": 1, "prog": 81, "inst": 1, "fx": 0},
    {"name": "chordPad", "ch": 2, "prog": 89, "inst": 3, "fx": 0},
    {"name": "slapBass", "ch": 3, "prog": 38, "inst": 0, "fx": 0},
    {"name": "kickSnare", "ch": 9, "prog": 0, "inst": 0, "fx": 1},
    {"name": "hihatPerc", "ch": 9, "prog": 0, "inst": 0, "fx": 1},
]

ARRANGEMENT = [
    (0, "INTRO"),
    (1, "VERSE 1"),
    (2, "PRE-CHORUS 1"),
    (3, "CHORUS 1"),
    (1, "VERSE 2"),
    (2, "PRE-CHORUS 2"),
    (3, "CHORUS 2"),
    (4, "BRIDGE"),
    (3, "FINAL CHORUS"),
    (5, "OUTRO"),
]

C_SECTION_NAMES = ["INTRO", "VERSE", "PRE-CHORUS", "CHORUS", "BRIDGE", "OUTRO"]

# Pitch helpers (MIDI note numbers)
D2, E2, F2, G2, A2, Bb2, C3, Cs3 = 38, 40, 41, 43, 45, 46, 48, 49
D3, Eb3, E3, F3, G3, A3, Bb3, B3, C4, Cs4 = 50, 51, 52, 53, 55, 57, 58, 59, 60, 61
D4, Eb4, E4, F4, Fs4, G4, Gs4, A4, Bb4, C5, Cs5 = 62, 63, 64, 65, 66, 67, 68, 69, 70, 72, 73
D5, Eb5, E5, F5, G5, Gs5, A5, Bb5, C6, Cs6, D6, E6 = 74, 75, 76, 77, 79, 80, 81, 82, 84, 85, 86, 88

# GM Drum notes
KICK, RIM, SNARE, TOM_MID, CHH, OHH, CRASH = 36, 37, 38, 45, 42, 46, 49

# Event tuple inside a pattern: (step, pitches_list, vel_1_127, dur_steps)
PatternEvents = list[tuple[int, list[int], int, int]]


def make_empty_pattern() -> list[PatternEvents]:
    return [[] for _ in range(6)]


def add_evt(pat: list[PatternEvents], trk: int, step: int, notes: int | list[int], vel: int, dur: int = 1) -> None:
    plist = [notes] if isinstance(notes, int) else list(notes)
    pat[trk].append((step, plist, max(1, min(127, vel)), max(1, dur)))


def add_arp_bar(
    pat: list[PatternEvents],
    bar: int,
    chord_notes: list[int],
    vel_base: int = 86,
    density: int = 16,
    trkid: int = 1,
) -> None:
    base = bar * 16
    seq = chord_notes + list(reversed(chord_notes[1:-1]))
    step_inc = 16 // density
    for i in range(0, 16, step_inc):
        n = seq[(i // step_inc) % len(seq)]
        vel = vel_base + (10 if i % 4 == 0 else -4)
        add_evt(pat, trkid, base + i, n, vel, max(1, step_inc))


def add_bass_bar(
    pat: list[PatternEvents],
    bar: int,
    root: int,
    fifth: int | None = None,
    vel: int = 112,
    style: str = "drive",
) -> None:
    b = bar * 16
    oct_up = root + 12
    fth = fifth if fifth is not None else root + 7
    if style == "sparse":
        add_evt(pat, 3, b + 0, root, vel, 4)
        add_evt(pat, 3, b + 8, root, vel - 10, 4)
        add_evt(pat, 3, b + 14, fth, vel - 14, 2)
    elif style == "drive":
        # Syncopated FM slap bass
        add_evt(pat, 3, b + 0, root, vel, 2)
        add_evt(pat, 3, b + 3, root, vel - 14, 1)
        add_evt(pat, 3, b + 4, oct_up, vel - 6, 2)
        add_evt(pat, 3, b + 6, root, vel - 10, 2)
        add_evt(pat, 3, b + 8, root, vel, 2)
        add_evt(pat, 3, b + 10, fth, vel - 8, 2)
        add_evt(pat, 3, b + 12, oct_up, vel - 4, 2)
        add_evt(pat, 3, b + 14, fth, vel - 10, 2)
    elif style == "octave":
        # Energetic chorus octave bounce
        for s in range(0, 16, 2):
            note = oct_up if (s % 4 == 2) else root
            v = vel if (s % 4 == 0) else vel - 10
            if s == 14:
                note = fth
            add_evt(pat, 3, b + s, note, v, 2)
    elif style == "halftime":
        add_evt(pat, 3, b + 0, root, vel - 6, 6)
        add_evt(pat, 3, b + 8, fth, vel - 16, 4)
        add_evt(pat, 3, b + 12, oct_up, vel - 12, 4)


def add_drums_bar(pat: list[PatternEvents], bar: int, style: str = "drive", crash: bool = False) -> None:
    b = bar * 16
    if crash:
        add_evt(pat, 5, b + 0, CRASH, 118, 4)
    if style == "intro_pulse":
        for s in (0, 4, 8, 12):
            add_evt(pat, 4, b + s, KICK, 108, 2)
        for s in (2, 6, 10, 14):
            add_evt(pat, 5, b + s, CHH, 68, 1)
    elif style == "intro_fill":
        for s in (0, 4, 8):
            add_evt(pat, 4, b + s, KICK, 112, 2)
        for s in (10, 12, 13, 14, 15):
            add_evt(pat, 4, b + s, SNARE, 76 + (s - 10) * 9, 1)
        add_evt(pat, 5, b + 15, OHH, 98, 2)
    elif style == "drive":
        for s in (0, 6, 8, 10):
            add_evt(pat, 4, b + s, KICK, 116 if s in (0, 8) else 98, 2)
        add_evt(pat, 4, b + 4, SNARE, 114, 2)
        add_evt(pat, 4, b + 12, SNARE, 116, 2)
        for s in range(0, 16, 2):
            if s == 14:
                add_evt(pat, 5, b + s, OHH, 92, 2)
            else:
                add_evt(pat, 5, b + s, CHH, 82 if s % 4 == 0 else 66, 1)
    elif style == "build_pre":
        for s in (0, 4, 8, 12):
            add_evt(pat, 4, b + s, KICK, 114, 2)
        for s in range(16):
            add_evt(pat, 4, b + s, SNARE, 68 + s * 3, 1)
        for s in range(0, 16, 2):
            add_evt(pat, 5, b + s, OHH if s >= 12 else CHH, 76 + s * 2, 1)
    elif style == "chorus":
        for s in (0, 3, 8, 10, 14):
            add_evt(pat, 4, b + s, KICK, 120 if s in (0, 8) else 102, 2)
        add_evt(pat, 4, b + 4, SNARE, 118, 2)
        add_evt(pat, 4, b + 12, SNARE, 120, 2)
        for s in range(0, 16, 2):
            is_open = s in (6, 14)
            add_evt(pat, 5, b + s, OHH if is_open else CHH, 94 if is_open else 76, 1)
    elif style == "chorus_fill":
        add_evt(pat, 4, b + 0, KICK, 120, 2)
        add_evt(pat, 4, b + 4, SNARE, 118, 2)
        add_evt(pat, 4, b + 8, KICK, 112, 2)
        for i, s in enumerate((10, 11, 12, 13, 14, 15)):
            add_evt(pat, 4, b + s, SNARE, 88 + i * 6, 1)
        add_evt(pat, 5, b + 12, TOM_MID, 100, 1)
        add_evt(pat, 5, b + 14, OHH, 104, 2)
    elif style == "halftime":
        add_evt(pat, 4, b + 0, KICK, 108, 3)
        add_evt(pat, 4, b + 8, RIM, 96, 2)
        add_evt(pat, 4, b + 14, KICK, 90, 2)
        for s in (0, 4, 8, 12):
            add_evt(pat, 5, b + s, CHH, 68, 1)
    elif style == "outro_fade":
        add_evt(pat, 4, b + 0, KICK, 96, 2)
        add_evt(pat, 4, b + 8, RIM, 84, 2)
        add_evt(pat, 5, b + 4, CHH, 60, 1)
        add_evt(pat, 5, b + 12, CHH, 55, 1)


def add_melody_steps(pat: list[PatternEvents], bar: int, phrases: list[tuple[int, int, int, int]]) -> None:
    """phrases: list of (step_in_bar, note, vel, dur)"""
    b = bar * 16
    for s, note, vel, dur in phrases:
        add_evt(pat, 0, b + s, note, vel, dur)


def build_p0_intro() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Dm9 -> Bbmaj7 -> Gm7 -> A7sus4->A7 (bars 0..7)
    chords = [
        ([D4, F4, A4, E5], D2, [D5, F5, A5, E6]),
        ([D4, F4, A4, E5], D2, [D5, F5, A5, E6]),
        ([Bb3, D4, F4, A4], Bb2, [D5, F5, A5, D6]),
        ([Bb3, D4, F4, A4], Bb2, [D5, F5, A5, D6]),
        ([G3, Bb3, D4, F4], G2, [G4, Bb4, D5, F5]),
        ([G3, Bb3, D4, F4], G2, [G4, Bb4, D5, F5]),
        ([A3, D4, E4, G4], A2, [A4, D5, E5, A5]),
        ([A3, Cs4, E4, G4], A2, [A4, Cs5, E5, A5]),
    ]
    for bar, (pad_ch, bass_r, arp_ch) in enumerate(chords):
        if bar % 2 == 0 or bar == 7:
            add_evt(pat, 2, bar * 16, pad_ch, 78 + bar * 3, 16 if bar == 7 else 30)
        add_arp_bar(pat, bar, arp_ch, vel_base=74 + bar * 4, density=8 if bar < 4 else 16)
        if bar >= 2:
            add_bass_bar(pat, bar, bass_r, vel=94 + bar * 3, style="sparse" if bar < 6 else "drive")
        if bar >= 4:
            add_drums_bar(pat, bar, "intro_fill" if bar == 7 else "intro_pulse", crash=(bar == 4))

    # Motif teaser in bars 4..7
    add_melody_steps(pat, 4, [(0, D5, 92, 6), (6, F5, 90, 4), (10, A5, 98, 6)])
    add_melody_steps(pat, 5, [(0, G5, 94, 4), (4, F5, 90, 4), (8, E5, 92, 8)])
    add_melody_steps(pat, 6, [(0, D5, 96, 4), (4, E5, 96, 4), (8, F5, 100, 4), (12, G5, 104, 4)])
    add_melody_steps(pat, 7, [(0, A5, 112, 8), (10, Cs5, 102, 3), (13, E5, 108, 3)])
    return pat


def build_p1_verse() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Dm -> C -> Bb -> A7 | Dm -> F -> Gm -> A7
    prog = [
        ([D4, F4, A4], D2, A2, [D5, F5, A5, D6]),
        ([C4, E4, G4], C3, G2, [C5, E5, G5, C6]),
        ([Bb3, D4, F4], Bb2, F2, [Bb4, D5, F5, Bb5]),
        ([A3, Cs4, E4, G4], A2, E2, [A4, Cs5, E5, G5]),
        ([D4, F4, A4], D2, A2, [D5, F5, A5, D6]),
        ([F4, A4, C5], F2, C3, [F5, A5, C6, F5]),
        ([G3, Bb3, D4, F4], G2, D3, [G4, Bb4, D5, G5]),
        ([A3, Cs4, E4, G4], A2, E2, [A4, Cs5, E5, A5]),
    ]
    melodies = [
        [(0, D5, 112, 3), (4, F5, 106, 2), (6, D5, 100, 2), (8, A4, 104, 4), (12, C5, 106, 4)],
        [(0, E5, 112, 3), (4, G5, 108, 3), (8, C5, 102, 4), (12, D5, 104, 4)],
        [(0, F5, 110, 3), (3, E5, 100, 3), (6, D5, 106, 4), (10, Bb4, 100, 3), (13, D5, 104, 3)],
        [(0, E5, 112, 4), (4, Cs5, 106, 4), (8, A4, 102, 4), (12, G4, 98, 2), (14, A4, 104, 2)],
        [(0, D5, 114, 2), (2, E5, 106, 2), (4, F5, 112, 4), (8, A5, 116, 4), (12, G5, 108, 4)],
        [(0, F5, 112, 4), (4, C5, 104, 2), (6, F5, 108, 2), (8, A5, 116, 4), (12, G5, 108, 4)],
        [(0, Bb5, 118, 4), (4, A5, 112, 2), (6, G5, 108, 2), (8, F5, 106, 4), (12, G5, 110, 4)],
        [(0, A5, 118, 6), (8, E5, 108, 3), (11, F5, 110, 2), (13, G5, 114, 3)],
    ]
    for bar, (pad_ch, br, bf, arp_ch) in enumerate(prog):
        add_evt(pat, 2, bar * 16, pad_ch, 80, 14)
        add_arp_bar(pat, bar, arp_ch, vel_base=82, density=16)
        add_bass_bar(pat, bar, br, bf, vel=114, style="drive")
        add_drums_bar(pat, bar, "chorus_fill" if bar == 7 else "drive", crash=(bar == 0))
        add_melody_steps(pat, bar, melodies[bar])
    return pat


def build_p2_prechorus() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Bb -> C -> Dm -> F | Bb -> C -> Asus4 -> A7 (rising tension)
    prog = [
        ([Bb3, D4, F4], Bb2, F2, [Bb4, D5, F5, Bb5]),
        ([C4, E4, G4], C3, G2, [C5, E5, G5, C6]),
        ([D4, F4, A4], D3, A2, [D5, F5, A5, D6]),
        ([F4, A4, C5], F2, C3, [F5, A5, C6, F5]),
        ([Bb3, D4, F4], Bb2, F2, [Bb4, D5, F5, Bb5]),
        ([C4, E4, G4], C3, G2, [C5, E5, G5, C6]),
        ([A3, D4, E4, A4], A2, E2, [A4, D5, E5, A5]),
        ([A3, Cs4, E4, G4], A2, E2, [A4, Cs5, E5, A5]),
    ]
    melodies = [
        [(0, Bb4, 106, 4), (4, D5, 108, 4), (8, F5, 112, 4), (12, D5, 104, 4)],
        [(0, C5, 108, 4), (4, E5, 110, 4), (8, G5, 114, 6), (14, A5, 112, 2)],
        [(0, F5, 114, 4), (4, A5, 116, 4), (8, D6, 120, 4), (12, C6, 114, 4)],
        [(0, A5, 116, 6), (6, G5, 110, 2), (8, F5, 112, 4), (12, E5, 108, 4)],
        [(0, D5, 110, 3), (3, F5, 110, 3), (6, Bb5, 116, 4), (10, A5, 112, 3), (13, G5, 110, 3)],
        [(0, E5, 112, 4), (4, G5, 114, 4), (8, C6, 120, 4), (12, Bb5, 116, 4)],
        [(0, A5, 118, 8), (8, D5, 112, 4), (12, E5, 114, 4)],
        [(0, A5, 122, 4), (4, G5, 118, 4), (8, E5, 120, 4), (12, Cs5, 124, 4)],
    ]
    for bar, (pad_ch, br, bf, arp_ch) in enumerate(prog):
        # Syncopated chord stabs
        add_evt(pat, 2, bar * 16 + 0, pad_ch, 88, 6)
        add_evt(pat, 2, bar * 16 + 6, pad_ch, 84, 4)
        add_evt(pat, 2, bar * 16 + 12, pad_ch, 90, 4)
        add_arp_bar(pat, bar, arp_ch, vel_base=88 + bar * 2, density=16)
        add_bass_bar(pat, bar, br, bf, vel=116, style="octave" if bar >= 4 else "drive")
        add_drums_bar(pat, bar, "build_pre" if bar >= 6 else "drive", crash=(bar == 0))
        add_melody_steps(pat, bar, melodies[bar])
    return pat


def build_p3_chorus() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Dm -> Bb -> F -> C | Gm -> Dm -> Bb -> A7 (soaring anthemic chorus hook)
    prog = [
        ([D4, F4, A4, D5], D2, A2, [D5, A5, F5, D6]),
        ([Bb3, D4, F4, Bb4], Bb2, F2, [Bb4, F5, D5, Bb5]),
        ([F4, A4, C5, F5], F2, C3, [F5, C6, A5, F5]),
        ([C4, E4, G4, C5], C3, G2, [C5, G5, E5, C6]),
        ([G3, Bb3, D4, G4], G2, D3, [G4, D5, Bb4, G5]),
        ([D4, F4, A4, D5], D2, A2, [D5, A5, F5, D6]),
        ([Bb3, D4, F4, Bb4], Bb2, F2, [Bb4, F5, D5, Bb5]),
        ([A3, Cs4, E4, A4], A2, E2, [A4, E5, Cs5, A5]),
    ]
    melodies = [
        [(0, D5, 122, 3), (3, A5, 124, 3), (6, F5, 118, 2), (8, G5, 120, 2), (10, A5, 124, 3), (13, D6, 126, 3)],
        [(0, C6, 122, 4), (4, Bb5, 120, 2), (6, A5, 116, 2), (8, F5, 118, 4), (12, G5, 116, 4)],
        [(0, A5, 124, 4), (4, C6, 124, 4), (8, F5, 118, 3), (11, G5, 116, 2), (13, A5, 120, 3)],
        [(0, G5, 122, 4), (4, E5, 116, 4), (8, C5, 114, 4), (12, E5, 116, 2), (14, G5, 118, 2)],
        [(0, Bb5, 124, 4), (4, G5, 118, 3), (7, A5, 116, 3), (10, Bb5, 120, 3), (13, G5, 116, 3)],
        [(0, A5, 124, 4), (4, F5, 118, 2), (6, D5, 116, 2), (8, F5, 118, 4), (12, A5, 122, 4)],
        [(0, D6, 126, 4), (4, C6, 122, 2), (6, Bb5, 118, 2), (8, A5, 120, 4), (12, F5, 116, 4)],
        [(0, E5, 122, 4), (4, A5, 124, 4), (8, Cs6, 126, 4), (12, A5, 120, 2), (14, E5, 118, 2)],
    ]
    for bar, (pad_ch, br, bf, arp_ch) in enumerate(prog):
        add_evt(pat, 2, bar * 16 + 0, pad_ch, 94, 14)
        add_arp_bar(pat, bar, arp_ch, vel_base=92, density=16)
        add_bass_bar(pat, bar, br, bf, vel=120, style="octave")
        add_drums_bar(pat, bar, "chorus_fill" if bar == 7 else "chorus", crash=(bar in (0, 4)))
        add_melody_steps(pat, bar, melodies[bar])
    return pat


def build_p4_bridge() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Bbmaj7 -> Am7 -> Gm7 -> Dm7 | Eb -> Bb -> C -> A7 (half-time FM breakdown + solo)
    prog = [
        ([Bb3, D4, F4, A4], Bb2, F2, [Bb4, D5, F5, A5]),
        ([A3, C4, E4, G4], A2, E2, [A4, C5, E5, G5]),
        ([G3, Bb3, D4, F4], G2, D3, [G4, Bb4, D5, F5]),
        ([D4, F4, A4, C5], D2, A2, [D5, F5, A5, C6]),
        ([Eb3, G3, Bb3, D4], Eb3, Bb2, [Eb4, G4, Bb4, D5]),
        ([Bb3, D4, F4, A4], Bb2, F2, [Bb4, D5, F5, A5]),
        ([C4, E4, G4, Bb4], C3, G2, [C5, E5, G5, Bb5]),
        ([A3, Cs4, E4, G4], A2, E2, [A4, Cs5, E5, A5]),
    ]
    melodies = [
        [(0, F5, 108, 8), (8, D5, 104, 4), (12, A4, 100, 4)],
        [(0, E5, 110, 6), (6, C5, 104, 4), (10, G5, 110, 6)],
        [(0, D5, 108, 4), (4, F5, 112, 4), (8, Bb5, 114, 4), (12, A5, 110, 4)],
        [(0, A5, 116, 10), (10, G5, 108, 3), (13, F5, 106, 3)],
        [(0, G5, 118, 6), (6, Bb5, 116, 4), (10, G5, 112, 3), (13, Eb5, 108, 3)],
        [(0, F5, 116, 4), (4, D5, 112, 4), (8, Bb4, 108, 4), (12, F5, 114, 4)],
        [(0, G5, 120, 4), (4, A5, 120, 4), (8, Bb5, 122, 4), (12, C6, 124, 4)],
        [(0, Cs6, 124, 6), (6, A5, 118, 4), (10, G5, 116, 3), (13, E5, 114, 3)],
    ]
    for bar, (pad_ch, br, bf, arp_ch) in enumerate(prog):
        add_evt(pat, 2, bar * 16 + 0, pad_ch, 86, 16)
        add_arp_bar(pat, bar, arp_ch, vel_base=78, density=8)
        add_bass_bar(pat, bar, br, bf, vel=106, style="halftime")
        add_drums_bar(pat, bar, "build_pre" if bar == 7 else "halftime", crash=(bar in (0, 4)))
        add_melody_steps(pat, bar, melodies[bar])
    return pat


def build_p5_outro() -> list[PatternEvents]:
    pat = make_empty_pattern()
    # Dm -> Bb -> F -> C | Dm -> Bb -> Asus4 -> Dm9 (resolve cleanly)
    prog = [
        ([D4, F4, A4, E5], D2, A2, [D5, F5, A5, E6]),
        ([Bb3, D4, F4, A4], Bb2, F2, [Bb4, D5, F5, A5]),
        ([F4, A4, C5, F5], F2, C3, [F5, A5, C6, F5]),
        ([C4, E4, G4, C5], C3, G2, [C5, E5, G5, C6]),
        ([D4, F4, A4, E5], D2, A2, [D5, F5, A5, E6]),
        ([Bb3, D4, F4, A4], Bb2, F2, [Bb4, D5, F5, A5]),
        ([A3, D4, E4, A4], A2, E2, [A4, D5, E5, A5]),
        ([D4, F4, A4, E5], D2, A2, [D5, F5, A5, D6]),
    ]
    melodies = [
        [(0, D5, 118, 4), (4, A5, 120, 4), (8, F5, 114, 4), (12, D6, 122, 4)],
        [(0, C6, 118, 4), (4, Bb5, 114, 4), (8, F5, 112, 4), (12, A5, 114, 4)],
        [(0, A5, 116, 4), (4, C6, 118, 4), (8, F5, 112, 4), (12, G5, 110, 4)],
        [(0, G5, 114, 6), (6, E5, 108, 4), (10, C5, 106, 6)],
        [(0, D5, 108, 6), (6, F5, 104, 4), (10, A5, 108, 6)],
        [(0, F5, 104, 6), (6, D5, 100, 4), (10, A4, 96, 6)],
        [(0, E5, 98, 8), (8, D5, 94, 4), (12, Cs5, 92, 4)],
        [(0, D5, 110, 16)],
    ]
    for bar, (pad_ch, br, bf, arp_ch) in enumerate(prog):
        dur_pad = 16 if bar < 7 else 16
        add_evt(pat, 2, bar * 16 + 0, pad_ch, 86 - bar * 3, dur_pad)
        if bar < 7:
            add_arp_bar(pat, bar, arp_ch, vel_base=84 - bar * 4, density=16 if bar < 4 else 8)
        else:
            add_evt(pat, 1, bar * 16 + 0, [D5, A5, E6], 76, 16)
        if bar < 6:
            add_bass_bar(pat, bar, br, bf, vel=112 - bar * 6, style="drive" if bar < 4 else "sparse")
        if bar < 6:
            add_drums_bar(pat, bar, "chorus" if bar < 4 else "outro_fade", crash=(bar == 0))
        add_melody_steps(pat, bar, melodies[bar])
    return pat


# ---------------- SMF Type-1 Binary Writer ----------------
def encode_vlq(val: int) -> bytes:
    buf = [val & 0x7F]
    val >>= 7
    while val:
        buf.append((val & 0x7F) | 0x80)
        val >>= 7
    return bytes(reversed(buf))


def build_midi_track(events: list[tuple[int, int, bytes]]) -> bytes:
    events_sorted = sorted(events, key=lambda x: (x[0], x[1]))
    out = bytearray()
    last_tick = 0
    for tick, _, payload in events_sorted:
        delta = max(0, tick - last_tick)
        out.extend(encode_vlq(delta))
        out.extend(payload)
        last_tick = tick
    out.extend(encode_vlq(0))
    out.extend(b"\xFF\x2F\x00")
    return b"MTrk" + struct.pack(">I", len(out)) + bytes(out)


def write_midi_file(patterns: list[list[PatternEvents]], out_path: Path) -> None:
    us_per_beat = int(round(60_000_000 / BPM))
    raw_tracks: list[list[tuple[int, int, bytes]]] = [[] for _ in range(len(TRACK_META))]

    # Track 0: tempo meta event + section marker meta events (0x06) + track name
    raw_tracks[0].append((0, 0, b"\xFF\x51\x03" + us_per_beat.to_bytes(3, "big")))
    raw_tracks[0].append((0, 0, b"\xFF\x58\x04\x04\x02\x18\x08"))  # 4/4 time sig

    for ti, meta in enumerate(TRACK_META):
        tname = meta["name"].encode("utf-8")
        raw_tracks[ti].append((0, 1, bytes([0xFF, 0x03, len(tname)]) + tname))
        if meta["ch"] != 9:
            raw_tracks[ti].append((0, 2, bytes([0xC0 | meta["ch"], meta["prog"] & 0x7F])))

    step_cursor = 0
    for pat_idx, sec_label in ARRANGEMENT:
        pat = patterns[pat_idx]
        lbl_bytes = sec_label.encode("utf-8")
        raw_tracks[0].append((step_cursor * STEP_TICKS, 1, bytes([0xFF, 0x06, len(lbl_bytes)]) + lbl_bytes))
        for ti in range(len(TRACK_META)):
            ch = TRACK_META[ti]["ch"]
            for rel_step, notes, vel, dur in pat[ti]:
                t_on = (step_cursor + rel_step) * STEP_TICKS
                t_off = (step_cursor + rel_step + dur) * STEP_TICKS - 10
                if t_off <= t_on:
                    t_off = t_on + 40
                for pitch in notes:
                    raw_tracks[ti].append((t_on, 4, bytes([0x90 | ch, pitch & 0x7F, vel & 0x7F])))
                    raw_tracks[ti].append((t_off, 3, bytes([0x80 | ch, pitch & 0x7F, 0])))
        step_cursor += STEPS_PER_PATTERN

    chunks = [b"MThd" + struct.pack(">IHHH", 6, 1, len(raw_tracks), TPQ)]
    for trk_evts in raw_tracks:
        chunks.append(build_midi_track(trk_evts))
    out_path.write_bytes(b"".join(chunks))


def pattern_to_tracker_grid(pat: list[PatternEvents], length: int = STEPS_PER_PATTERN) -> list[list[list[int]]]:
    grid = [[[0, 0, 0, 0] for _ in range(length)] for _ in range(6)]
    for ti in range(6):
        fx = TRACK_META[ti]["fx"]
        inst = TRACK_META[ti]["inst"]
        for step, notes, vel, _dur in pat[ti]:
            if 0 <= step < length and notes:
                vol = max(1, min(15, round(vel / 127.0 * 15)))
                # For polyphonic chordPad in monophonic tracker array, store highest/characteristic voicing note
                rep_note = notes[-1] if ti == 2 and len(notes) > 1 else notes[0]
                grid[ti][step] = [rep_note, vol, inst, fx]
    return grid


def write_c_header(patterns: list[list[PatternEvents]], out_path: Path) -> None:
    lines = [
        "/* SPDX-License-Identifier: GPL-3.0-only WITH GPL-3.0-linking-exception",
        " * Auto-generated by tools/compose_silicon_overture.py",
        " * Original 6-Track, 142 BPM Multi-Section Anthem: \"Silicon Overture\"",
        " */",
        "#ifndef PAC_SILICON_OVERTURE_DATA_H",
        "#define PAC_SILICON_OVERTURE_DATA_H",
        "",
        '#include <stddef.h>',
        '#include "pac_demo_songs.h"',
        "",
        f"#define OVERTURE_PATTERN_STEPS {STEPS_PER_PATTERN}",
        f"#define OVERTURE_SECTION_COUNT {len(patterns)}",
        f"#define OVERTURE_ORDER_LENGTH {len(ARRANGEMENT)}",
        f"#define OVERTURE_TOTAL_STEPS {STEPS_PER_PATTERN * len(ARRANGEMENT)}",
        "",
    ]

    for pi, pat in enumerate(patterns):
        grid = pattern_to_tracker_grid(pat, STEPS_PER_PATTERN)
        lines.append(f"/* Pattern {pi}: {C_SECTION_NAMES[pi]} ({STEPS_PER_PATTERN} steps) */")
        for ti, meta in enumerate(TRACK_META):
            lines.append(f"static const tracker_step_t s_overture_p{pi}_trk{ti}[{STEPS_PER_PATTERN}] = {{")
            for s in range(0, STEPS_PER_PATTERN, 8):
                chunk = ", ".join(
                    f"{{{grid[ti][j][0]}, {grid[ti][j][1]}, {grid[ti][j][2]}, {grid[ti][j][3]}}}"
                    for j in range(s, s + 8)
                )
                comma = "," if (s + 8) < STEPS_PER_PATTERN else ""
                lines.append(f"    {chunk}{comma}")
            lines.append("};")
        lines.append("")

    lines.append(f"static const demo_section_t s_overture_sections[{len(patterns)}] = {{")
    for pi in range(len(patterns)):
        ptrs = ", ".join(f"s_overture_p{pi}_trk{ti}" for ti in range(6)) + ", " + ", ".join(["NULL"] * 9)
        comma = "," if pi < len(patterns) - 1 else ""
        lines.append(f'    {{ .name = "{C_SECTION_NAMES[pi]}", .steps = {STEPS_PER_PATTERN}, .tracks = {{ {ptrs} }} }}{comma}')
    lines.append("};")
    lines.append("")
    order_str = ", ".join(str(p_idx) for p_idx, _ in ARRANGEMENT)
    lines.append(f"static const uint8_t s_overture_order[{len(ARRANGEMENT)}] = {{ {order_str} }};")
    lines.append("")
    lines.append("#endif /* PAC_SILICON_OVERTURE_DATA_H */")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    MIDI_DIR.mkdir(parents=True, exist_ok=True)
    patterns = [
        build_p0_intro(),
        build_p1_verse(),
        build_p2_prechorus(),
        build_p3_chorus(),
        build_p4_bridge(),
        build_p5_outro(),
    ]

    mid_path = MIDI_DIR / f"{SONG_ID}.mid"
    write_midi_file(patterns, mid_path)

    total_steps = STEPS_PER_PATTERN * len(ARRANGEMENT)
    total_bars = total_steps // 16
    sec_per_step = 60.0 / BPM / 4.0
    duration_s = round(total_steps * sec_per_step, 1)

    sections_meta = []
    for idx, (_pat_idx, label) in enumerate(ARRANGEMENT):
        st = idx * STEPS_PER_PATTERN
        en = st + STEPS_PER_PATTERN
        sections_meta.append({
            "name": label,
            "startStep": st,
            "endStep": en,
            "startBar": (st // 16) + 1,
            "endBar": en // 16,
            "startSec": round(st * sec_per_step, 2),
            "endSec": round(en * sec_per_step, 2),
        })

    # Backward-compatible 64-step Chorus preview in .json + full section metadata
    chorus_preview = pattern_to_tracker_grid(patterns[3], 128)
    chorus_64 = [trk[:64] for trk in chorus_preview]
    tracker_json = {
        "id": SONG_ID,
        "title": SONG_TITLE,
        "synth": SYNTH_NAME,
        "chipType": CHIP_TYPE,
        "bpm": BPM,
        "bars": total_bars,
        "totalSteps": total_steps,
        "duration": duration_s,
        "sections": sections_meta,
        "trackNames": [m["name"] for m in TRACK_META],
        "tracks": chorus_64,
    }
    json_path = MIDI_DIR / f"{SONG_ID}.json"
    json_path.write_text(json.dumps(tracker_json, indent=2) + "\n", encoding="utf-8")

    # Update web/audio/midi/MANIFEST.json cleanly
    manifest_path = MIDI_DIR / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    note_count = sum(
        len(notes) * sum(1 for p_idx, _ in ARRANGEMENT if p_idx == pi)
        for pi, pat in enumerate(patterns)
        for trk in pat
        for _s, notes, _v, _d in trk
    )
    new_entry = {
        "id": SONG_ID,
        "title": SONG_TITLE,
        "synth": SYNTH_NAME,
        "voices": len(TRACK_META),
        "bpm": BPM,
        "duration": duration_s,
        "midi": f"{SONG_ID}.mid",
        "tracker": f"{SONG_ID}.json",
        "noteCount": note_count,
        "sections": len(ARRANGEMENT),
    }
    projects = [p for p in manifest["projects"] if p.get("id") != SONG_ID]
    projects.append(new_entry)
    manifest["projects"] = projects
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    hdr_path = SRC_DIR / "pac_silicon_overture_data.h"
    write_c_header(patterns, hdr_path)

    print(
        f"✓ Composed {SONG_ID}: {len(ARRANGEMENT)} sections, {total_bars} bars, {total_steps} steps, "
        f"{duration_s}s ({note_count} MIDI notes)\n"
        f"  - MIDI:   {mid_path} ({mid_path.stat().st_size} B)\n"
        f"  - JSON:   {json_path}\n"
        f"  - Header: {hdr_path}\n"
        f"  - Manifest entries: {len(projects)}"
    )


if __name__ == "__main__":
    main()
