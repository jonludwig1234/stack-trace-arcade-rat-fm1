#!/usr/bin/env python3
"""
Parallel 2-pass EBU R128 mastering (-14.0 LUFS, <= -1.0 dBFS peak) and 60 fps
FFT / oscilloscope telemetry extraction for all 6 Full Tutorials + 6 Paired Shorts.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from master_youtube_audio import master_track

TMP_DIR = Path("/tmp/fm1_tut_build")
AUDIO_DIR = TMP_DIR / "audio"
OUT_DIR = Path("/home/jon/projects/fm1-pacman/youtube_tutorials")

JOBS = [
    ("tut01", "Arcade Rat v2.0 Ep1: Quick Start & Dual-Hardware Setup", 150.0),
    ("short01", "Arcade Rat v2.0 Short 1: Rev1+Rev2 Flash Safe", 36.0),
    ("tut02", "Arcade Rat v2.0 Ep2: 5-Chip Sound Design & Real-Time DSP", 195.0),
    ("short02", "Arcade Rat v2.0 Short 2: 5 Sound Chips + DSP", 38.0),
    ("tut03", "Arcade Rat v2.0 Ep3: DAW Integration, WebMIDI CCs & .MID Export", 185.0),
    ("short03", "Arcade Rat v2.0 Short 3: Full MIDI CC Automation", 38.0),
    ("tut04", "Arcade Rat v2.0 Ep4: 16-Step Multi-Chip Tracker & Beatmaking", 185.0),
    ("short04", "Arcade Rat v2.0 Short 4: 16-Step Chiptune Tracker", 38.0),
    ("tut05", "Arcade Rat v2.0 Ep5: 108-Pad SFX Soundboard & Riser FX", 165.0),
    ("short05", "Arcade Rat v2.0 Short 5: 108 SFX Ear Candy", 36.0),
    ("tut06", "Arcade Rat v2.0 Ep6: Live Performance, Drops & Stage FX", 205.0),
    ("short06", "Arcade Rat v2.0 Short 6: Rewind & Glitch Live Drops", 40.0),
]


def _run_job(job: tuple[str, str, float]) -> tuple[str, dict]:
    key, title, dur = job
    res = master_track(
        key,
        AUDIO_DIR / f"{key}_raw.wav",
        AUDIO_DIR / f"{key}_master.wav",
        AUDIO_DIR / f"{key}_master.mp3",
        AUDIO_DIR / f"{key}_tel.json",
        title,
        dur,
    )
    return key, res


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = {}
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_run_job, j) for j in JOBS]
        for fut in as_completed(futs):
            k, res = fut.result()
            summary[k] = res
    (AUDIO_DIR / "master_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n>>> ALL {len(JOBS)} TUTORIAL AUDIO MASTERS (-14 LUFS) & TELEMETRY READY <<<")


if __name__ == "__main__":
    main()
