#!/usr/bin/env python3
"""
Parallel 2-pass EBU R128 mastering (-14.0 LUFS, <= -1.0 dBFS peak) and 60 fps
FFT / oscilloscope telemetry extraction for all 6 Stock M-VAVE FM-1 Tutorials
and 6 Paired YouTube Shorts.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from master_youtube_audio import master_track

TMP_DIR = Path("/tmp/fm1_stock_build")
AUDIO_DIR = TMP_DIR / "audio"
OUT_DIR = Path("/home/jon/projects/fm1-pacman/youtube_stock_fm1_tutorials")

JOBS = [
    ("stock01", "Stock M-VAVE FM-1 Tutorial #1: Hardware Tour & Firmware V16 Upgrade", 165.0),
    ("stock_short01", "Stock M-VAVE FM-1 Short 1: Firmware V16 Unlocks 20 Voices", 36.0),
    ("stock02", "Stock M-VAVE FM-1 Tutorial #2: 6-Op FM, Algorithms 01-32 & EDIT", 205.0),
    ("stock_short02", "Stock M-VAVE FM-1 Short 2: 6-Operator FM Synthesis Visualized", 38.0),
    ("stock03", "Stock M-VAVE FM-1 Tutorial #3: ENV, LFO, SCL, 7-Mode ARP & 6-Block FX", 195.0),
    ("stock_short03", "Stock M-VAVE FM-1 Short 3: Warm Up FM with LFO, ARP & FX", 38.0),
    ("stock04", "Stock M-VAVE FM-1 Tutorial #4: Free Classic DX7 .syx Patches via Dexed", 165.0),
    ("stock_short04", "Stock M-VAVE FM-1 Short 4: Load 1000s of Free DX7 Patches", 36.0),
    ("stock05", "Stock M-VAVE FM-1 Tutorial #5: V16 8-Voice Multitimbral & 64-Step Matrix", 205.0),
    ("stock_short05", "Stock M-VAVE FM-1 Short 5: V16 8-Part FM Groovebox Matrix", 38.0),
    ("stock06", "Stock M-VAVE FM-1 Tutorial #6: Triple MIDI, CC 70-93 & Breath Control", 180.0),
    ("stock_short06", "Stock M-VAVE FM-1 Short 6: Triple MIDI & CC 11 Breath Control", 38.0),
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
    print(f"\n>>> ALL {len(JOBS)} STOCK FM-1 AUDIO MASTERS (-14 LUFS) & TELEMETRY READY <<<")


if __name__ == "__main__":
    main()
