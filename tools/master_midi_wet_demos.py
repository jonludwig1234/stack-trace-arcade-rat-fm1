#!/usr/bin/env python3
"""
Studio master all 8 pre-master wet WAVs in /tmp/fm1_midi_raw/<id>_raw.wav
into 48 kHz 320 kbps stereo MP3 files under web/audio/demos/<id>_wet.mp3.

Chain: Pre-EQ polish -> Bus glue compressor -> Stereo widening ->
Two-pass linear EBU R128 loudness normalization (-14.0 LUFS / -1.0 dBTP) ->
320 kbps LAME MP3 + ID3v2 metadata -> ffprobe & ebur128 verification.
"""
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path("/tmp/fm1_midi_raw")
MIDI_DIR = ROOT / "web" / "audio" / "midi"
OUT_DIR = ROOT / "web" / "audio" / "demos"
FFMPEG = "/home/jon/.local/bin/ffmpeg" if os.path.exists("/home/jon/.local/bin/ffmpeg") else "/usr/bin/ffmpeg"
FFPROBE = "/usr/bin/ffprobe"

PRE_CHAIN = (
    "highpass=f=28,"
    "lowpass=f=18000,"
    "equalizer=f=65:t=q:w=1.1:g=1.8,"
    "equalizer=f=260:t=q:w=1.4:g=-1.8,"
    "equalizer=f=2800:t=q:w=1.2:g=1.2,"
    "treble=g=1.5:f=9500,"
    "acompressor=threshold=-16dB:ratio=2.4:attack=18:release=140:makeup=1.5,"
    "extrastereo=m=1.12,"
    "alimiter=limit=0.81:level=false:attack=4:release=60"
)


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr[-2000:]}")
    return res.stderr + "\n" + res.stdout


def main() -> None:
    import sys

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((MIDI_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    target_ids = set(sys.argv[1:])
    all_projects = sorted(manifest["projects"], key=lambda p: p["id"])
    projects = [p for p in all_projects if not target_ids or p["id"] in target_ids]
    out_manifest = OUT_DIR / "MANIFEST.json"
    existing_by_id = {}
    if out_manifest.exists():
        try:
            for item in json.loads(out_manifest.read_text(encoding="utf-8")).get("demos", []):
                existing_by_id[item["id"]] = item
        except Exception:
            existing_by_id = {}

    for idx, proj in enumerate(projects, 1):
        sid = proj["id"]
        raw_wav = RAW_DIR / f"{sid}_raw.wav"
        staged_wav = RAW_DIR / f"{sid}_pre.wav"
        out_mp3 = OUT_DIR / f"{sid}_wet.mp3"
        if not raw_wav.exists():
            raise FileNotFoundError(f"Missing raw render: {raw_wav}")

        # Apply EQ + bus compressor + stereo polish before loudnorm measurement
        run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_wav),
            "-af", PRE_CHAIN,
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le",
            str(staged_wav),
        ])

        # Pass 1: measure true EBU R128 loudness stats (TP=-1.6 + -1.8dBFS ceiling prevents LAME Gibbs overshoot)
        meas = run([
            FFMPEG, "-hide_banner", "-nostats",
            "-i", str(staged_wav),
            "-af", "loudnorm=I=-14.0:TP=-1.6:LRA=11:print_format=json",
            "-f", "null", "-",
        ])
        vals = dict(re.findall(
            r'^\s*"(input_i|input_tp|input_lra|input_thresh|target_offset)"\s*:\s*"([^"]+)"',
            meas, re.M,
        ))
        if len(vals) < 5:
            raise RuntimeError(f"loudnorm pass 1 measurement failed for {sid}:\n{meas}")

        ln_filt = (
            f"loudnorm=I=-14.0:TP=-1.6:LRA=11:"
            f"measured_I={vals['input_i']}:measured_TP={vals['input_tp']}:"
            f"measured_LRA={vals['input_lra']}:measured_thresh={vals['input_thresh']}:"
            f"offset={vals['target_offset']}:linear=true,"
            f"alimiter=limit=0.81:level=false:attack=3:release=50"
        )

        # Pass 2: linear loudness normalization -> 48kHz stereo 320k MP3 with ID3 metadata
        run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(staged_wav),
            "-af", ln_filt,
            "-ar", "48000", "-ac", "2",
            "-codec:a", "libmp3lame", "-b:a", "320k",
            "-metadata", f"title={proj['title']} (FM-1 Wet Mix)",
            "-metadata", "artist=Stack Trace",
            "-metadata", "album=Arcade Rat (FM-1 Wet MIDI Demos)",
            "-metadata", f"track={idx}/{len(projects)}",
            str(out_mp3),
        ])

        # Verify MP3 headers + integrated loudness & true peak
        probe_raw = subprocess.check_output([
            FFPROBE, "-v", "error",
            "-show_entries", "format=duration,bit_rate,size:stream=sample_rate,channels,codec_name",
            "-of", "json", str(out_mp3),
        ], text=True)
        probe = json.loads(probe_raw)
        dur = float(probe["format"]["duration"])
        sr = int(probe["streams"][0]["sample_rate"])
        ch = int(probe["streams"][0]["channels"])
        ebur = run([FFMPEG, "-hide_banner", "-i", str(out_mp3), "-af", "ebur128=peak=true", "-f", "null", "-"])
        lufs_m = re.findall(r"I:\s*(-?[\d.]+)\s+LUFS", ebur)
        peak_m = re.findall(r"Peak:\s*(-?[\d.]+)\s+dBFS", ebur)
        lufs = float(lufs_m[-1]) if lufs_m else -99.0
        peak = float(peak_m[-1]) if peak_m else 99.0

        assert dur > 120.0, f"{sid} too short: {dur}s"
        assert sr == 48000 and ch == 2, f"{sid} format mismatch: {sr}Hz {ch}ch"
        assert -14.8 <= lufs <= -13.2, f"{sid} LUFS out of target range: {lufs}"
        assert peak <= -0.8, f"{sid} peak too hot: {peak} dBFS"

        entry = {
            "id": sid,
            "title": proj["title"],
            "synth": proj["synth"],
            "bpm": proj["bpm"],
            "mp3": f"web/audio/demos/{sid}_wet.mp3",
            "midi": f"web/audio/midi/{sid}.mid",
            "duration_s": round(dur, 2),
            "sample_rate": sr,
            "channels": ch,
            "bitrate_kbps": 320,
            "size_bytes": out_mp3.stat().st_size,
            "lufs": round(lufs, 2),
            "peak_dbfs": round(peak, 2),
        }
        existing_by_id[sid] = entry
        print(
            f"✓ Mastered {out_mp3.name:<44} | {dur:6.2f}s | {lufs:6.2f} LUFS | peak {peak:5.2f} dBFS | {out_mp3.stat().st_size} B"
        )

    verified = [existing_by_id[k] for k in sorted(existing_by_id)]
    out_manifest.write_text(json.dumps({"demos": verified}, indent=2) + "\n", encoding="utf-8")
    print(f"\n>>> ALL {len(verified)} WET MP3 DEMOS MASTERED & VERIFIED IN {OUT_DIR} <<<")


if __name__ == "__main__":
    main()
