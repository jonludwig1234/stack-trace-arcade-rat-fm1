#!/usr/bin/env python3
"""
Master the Walkthrough (345.00s) and Short (44.00s) raw scores to YouTube specs
(-14.0 LUFS, -1.2 dBTP @ 48 kHz 24-bit WAV + 320k MP3) and extract 60 fps
per-frame stereo oscilloscope, peak VU, and 32-band FFT telemetry for video rendering.
"""
from __future__ import annotations

import cmath
import json
import math
import os
import re
import struct
import subprocess
import wave
from pathlib import Path

TMP_DIR = Path("/tmp/fm1_yt_build")
OUT_RELEASE = Path("/home/jon/projects/fm1-pacman/youtube_release")
FFMPEG = "/home/jon/.local/bin/ffmpeg" if os.path.exists("/home/jon/.local/bin/ffmpeg") else "/usr/bin/ffmpeg"
FFPROBE = "/usr/bin/ffprobe"

PRE_CHAIN = (
    "highpass=f=28,"
    "lowpass=f=18000,"
    "equalizer=f=65:t=q:w=1.1:g=1.6,"
    "equalizer=f=260:t=q:w=1.4:g=-1.5,"
    "equalizer=f=2900:t=q:w=1.2:g=1.1,"
    "treble=g=1.2:f=9500,"
    "acompressor=threshold=-16dB:ratio=2.2:attack=18:release=140:makeup=1.4,"
    "extrastereo=m=1.10,"
    "alimiter=limit=0.83:level=false:attack=4:release=60"
)


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr[-2000:]}")
    return res.stderr + "\n" + res.stdout


def fft_radix2(x: list[complex]) -> list[complex]:
    n = len(x)
    if n <= 1:
        return x
    even = fft_radix2(x[0::2])
    odd = fft_radix2(x[1::2])
    out = [0j] * n
    factor = -2j * math.pi / n
    for k in range(n // 2):
        t = cmath.exp(factor * k) * odd[k]
        out[k] = even[k] + t
        out[k + n // 2] = even[k] - t
    return out


def extract_telemetry(wav_path: Path, out_json: Path, fps: int = 60) -> None:
    """Extract lightweight 60fps RMS L/R, peak, 48-pt oscilloscope, and 32-band spectrum."""
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    # Convert 24-bit or 16-bit PCM to normalized float arrays via ffmpeg s16le stdout
    pcm16 = subprocess.check_output([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(wav_path), "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "2", "-ar", "48000", "-"
    ])
    total_samples = len(pcm16) // 4
    samples = struct.unpack(f"<{total_samples * 2}h", pcm16)
    spvf = sr // fps
    total_frames = total_samples // spvf
    hann = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / 255)) for i in range(256)]

    frames_data = []
    for f in range(total_frames):
        base = f * spvf * 2
        sum_l = sum_r = peak_l = peak_r = 0.0
        for i in range(spvf):
            idx = base + i * 2
            l = samples[idx] / 32768.0
            r = samples[idx + 1] / 32768.0
            sum_l += l * l
            sum_r += r * r
            al, ar = abs(l), abs(r)
            if al > peak_l:
                peak_l = al
            if ar > peak_r:
                peak_r = ar

        rms_l = min(255, int(math.sqrt(sum_l / spvf) * 380))
        rms_r = min(255, int(math.sqrt(sum_r / spvf) * 380))

        # 48-pt oscilloscope waveform
        step_w = max(1, spvf // 48)
        osc = [
            max(-127, min(127, int(((samples[base + (k * step_w) * 2] + samples[base + (k * step_w) * 2 + 1]) / 65536.0) * 140)))
            for k in range(48)
        ]

        # 256-pt radix-2 FFT -> 32 log-ish magnitude bands (0..255)
        fft_in = [
            complex(((samples[base + min(spvf - 1, k * 3) * 2] + samples[base + min(spvf - 1, k * 3) * 2 + 1]) / 65536.0) * hann[k], 0.0)
            for k in range(256)
        ]
        spec = fft_radix2(fft_in)
        bands = []
        for b in range(32):
            b0 = 1 + (b * 120) // 32
            b1 = max(b0 + 1, 1 + ((b + 1) * 120) // 32)
            mag = max(abs(spec[k]) for k in range(b0, b1)) / 24.0
            bands.append(min(255, int(math.sqrt(mag) * 220)))

        frames_data.append([rms_l, rms_r, min(255, int(max(peak_l, peak_r) * 255)), osc, bands])

    out_json.write_text(json.dumps({
        "fps": fps,
        "frames": len(frames_data),
        "duration_s": round(total_frames / fps, 3),
        "data": frames_data,
    }, separators=(",", ":")), encoding="utf-8")


def master_track(name: str, raw_wav: Path, master_wav: Path, out_mp3: Path, tel_json: Path, title: str, target_dur: float) -> dict:
    staged = raw_wav.with_name(raw_wav.stem + "_pre.wav")
    run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_wav), "-af", PRE_CHAIN,
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(staged),
    ])
    meas = run([
        FFMPEG, "-hide_banner", "-nostats", "-i", str(staged),
        "-af", "loudnorm=I=-14.0:TP=-1.4:LRA=8:print_format=json", "-f", "null", "-",
    ])
    vals = dict(re.findall(
        r'^\s*"(input_i|input_tp|input_lra|input_thresh|target_offset)"\s*:\s*"([^"]+)"',
        meas, re.M,
    ))
    ln = (
        f"loudnorm=I=-14.0:TP=-1.4:LRA=8:"
        f"measured_I={vals['input_i']}:measured_TP={vals['input_tp']}:"
        f"measured_LRA={vals['input_lra']}:measured_thresh={vals['input_thresh']}:"
        f"offset={vals['target_offset']}:linear=true,"
        f"alimiter=limit=0.84:level=false:attack=3:release=50,"
        f"apad=whole_dur={target_dur:.3f},atrim=0:{target_dur:.3f}"
    )
    run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(staged), "-af", ln,
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(master_wav),
    ])
    run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(master_wav), "-codec:a", "libmp3lame", "-b:a", "320k",
        "-metadata", f"title={title}", "-metadata", "artist=Stack Trace",
        "-metadata", "album=Arcade Rat FM-1 YouTube Suite",
        str(out_mp3),
    ])

    probe = json.loads(subprocess.check_output([
        FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=sample_rate,channels",
        "-of", "json", str(master_wav),
    ], text=True))
    dur = float(probe["format"]["duration"])
    ebur = run([FFMPEG, "-hide_banner", "-i", str(master_wav), "-af", "ebur128=peak=true", "-f", "null", "-"])
    lufs = float(re.findall(r"I:\s*(-?[\d.]+)\s+LUFS", ebur)[-1])
    peak = float(re.findall(r"Peak:\s*(-?[\d.]+)\s+dBFS", ebur)[-1])
    assert -14.6 <= lufs <= -13.4, f"{name} LUFS out of bounds: {lufs}"
    assert peak <= -1.0, f"{name} peak too hot: {peak}"

    extract_telemetry(master_wav, tel_json, fps=60)
    staged.unlink(missing_ok=True)
    print(f"✓ Mastered {name:<12} | dur={dur:6.2f}s | {lufs:6.2f} LUFS | peak={peak:5.2f} dBFS | tel={tel_json.name}")
    return {"dur": dur, "lufs": lufs, "peak": peak}


def main() -> None:
    OUT_RELEASE.mkdir(parents=True, exist_ok=True)
    master_track(
        "walkthrough",
        TMP_DIR / "walkthrough_raw.wav",
        TMP_DIR / "walkthrough_master.wav",
        OUT_RELEASE / "01_walkthrough_soundtrack_master_320k.mp3",
        TMP_DIR / "walkthrough_telemetry.json",
        "Arcade Rat FM-1 Walkthrough Soundtrack",
        345.0,
    )
    master_track(
        "short",
        TMP_DIR / "short_raw.wav",
        TMP_DIR / "short_master.wav",
        OUT_RELEASE / "02_short_soundtrack_master_320k.mp3",
        TMP_DIR / "short_telemetry.json",
        "Silicon Overture (FM-1 YouTube Short Score)",
        44.0,
    )


if __name__ == "__main__":
    main()
