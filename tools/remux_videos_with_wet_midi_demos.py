#!/usr/bin/env python3
"""
Remux the demo and walkthrough videos with mastered medleys/highlights synthesized
from the 8 wet mastered Arcade Rat MIDI demo MP3s (web/audio/demos/*_wet.mp3).

Preserves existing H.264 video streams losslessly (-c:v copy) and 14 chapter markers
on 04_longform_demo_walkthrough_1080p.mp4, normalized to -14.0 LUFS / -1.0 dBTP @ 48kHz AAC.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "web" / "audio" / "demos"
TMP_DIR = Path("/tmp/fm1_video_audio")
FFMPEG = "/home/jon/.local/bin/ffmpeg" if os.path.exists("/home/jon/.local/bin/ffmpeg") else "/usr/bin/ffmpeg"
FFPROBE = "/usr/bin/ffprobe"

VIDEOS = {
    "showcase": ROOT / "web" / "fm1_firmware_showcase_demo.mp4",
    "walkthrough": Path("/home/jon/projects/fm1-pacman/media_v2/04_longform_demo_walkthrough_1080p.mp4"),
    "short_9x16": Path("/home/jon/projects/fm1-pacman/media_v2/05_short_9x16_30s.mp4"),
    "short_1x1": Path("/home/jon/projects/fm1-pacman/media_v2/06_short_1x1_50s.mp4"),
}


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr[-2500:]}")
    return res.stderr + "\n" + res.stdout


def probe_video_duration(mp4_path: Path) -> float:
    out = subprocess.check_output([
        FFPROBE, "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(mp4_path),
    ], text=True).strip()
    return float(out)


def build_medley_wav(segments: list[tuple[Path, float, float]], total_dur: float, crossfade_s: float, out_wav: Path) -> None:
    """Slice high-energy sections, concatenate with equal-power acrossfade, and two-pass loudnorm to exact duration."""
    args = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
    for src, start_s, clip_dur in segments:
        args.extend(["-ss", f"{start_s:.3f}", "-t", f"{clip_dur:.3f}", "-i", str(src)])

    if len(segments) == 1:
        filter_str = (
            f"[0:a]afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.5, total_dur - 1.8):.3f}:d=1.8,"
            f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[aout]"
        )
    else:
        chains = []
        prev = "[0:a]"
        for i in range(1, len(segments)):
            out_lbl = "[m" + str(i) + "]" if i < len(segments) - 1 else "[mixed]"
            chains.append(f"{prev}[{i}:a]acrossfade=d={crossfade_s:.2f}:c1=tri:c2=tri{out_lbl}")
            prev = out_lbl
        fade_out_st = max(1.0, total_dur - 2.4)
        chains.append(
            f"[mixed]afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_st:.3f}:d=2.4,"
            f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[aout]"
        )
        filter_str = ";".join(chains)

    pre_wav = out_wav.with_name(out_wav.stem + "_pre.wav")
    run(args + ["-filter_complex", filter_str, "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(pre_wav)])

    meas = run([FFMPEG, "-hide_banner", "-nostats", "-i", str(pre_wav), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=11:print_format=json", "-f", "null", "-"])
    vals = dict(re.findall(
        r'^\s*"(input_i|input_tp|input_lra|input_thresh|target_offset)"\s*:\s*"([^"]+)"',
        meas, re.M,
    ))
    ln = (
        f"loudnorm=I=-14.0:TP=-1.2:LRA=11:"
        f"measured_I={vals['input_i']}:measured_TP={vals['input_tp']}:"
        f"measured_LRA={vals['input_lra']}:measured_thresh={vals['input_thresh']}:"
        f"offset={vals['target_offset']}:linear=true,"
        f"alimiter=limit=0.87:level=false:attack=3:release=50"
    )
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(pre_wav), "-af", ln, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(out_wav)])


def remux_mp4(video_path: Path, wav_path: Path) -> dict:
    tmp_out = TMP_DIR / (video_path.stem + "_remux.mp4")
    # Preserve video bitstream & all chapters/metadata cleanly
    run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_path), "-i", str(wav_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-map_chapters", "0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(tmp_out),
    ])
    shutil.move(str(tmp_out), str(video_path))

    p = json.loads(subprocess.check_output([
        FFPROBE, "-v", "error", "-show_chapters",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels",
        "-of", "json", str(video_path),
    ], text=True))
    ebur = run([FFMPEG, "-hide_banner", "-i", str(video_path), "-af", "ebur128=peak=true", "-f", "null", "-"])
    lufs = float(re.findall(r"I:\s*(-?[\d.]+)\s+LUFS", ebur)[-1])
    peak = float(re.findall(r"Peak:\s*(-?[\d.]+)\s+dBFS", ebur)[-1])
    dur = float(p["format"]["duration"])
    chapters = len(p.get("chapters", []))
    print(f"✓ Remuxed {video_path.name:<42} | {dur:6.2f}s | chapters={chapters} | {lufs:6.2f} LUFS | peak {peak:5.2f} dBFS")
    return {"path": str(video_path), "duration_s": round(dur, 2), "chapters": chapters, "lufs": round(lufs, 2), "peak_dbfs": round(peak, 2)}


def main() -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    reports = []

    # 1. Showcase 120s demo video: 5-song studio medley
    showcase_dur = probe_video_duration(VIDEOS["showcase"])
    cf = 2.0
    seg_dur = (showcase_dur + 4 * cf) / 5.0
    showcase_segs = [
        (DEMO_DIR / "01_error_404_wet.mp3", 32.0, seg_dur),
        (DEMO_DIR / "06_arcade_rat_wet.mp3", 48.0, seg_dur),
        (DEMO_DIR / "04_refactoring_wet.mp3", 38.0, seg_dur),
        (DEMO_DIR / "07_atari_wet.mp3", 44.0, seg_dur),
        (DEMO_DIR / "08_off_by_one_wet.mp3", 36.0, seg_dur),
    ]
    w_showcase = TMP_DIR / "showcase_120s.wav"
    build_medley_wav(showcase_segs, showcase_dur, cf, w_showcase)
    reports.append(remux_mp4(VIDEOS["showcase"], w_showcase))

    # 2. Long-form walkthrough 1080p video (~296s, 14 chapters): full 8-song medley
    if VIDEOS["walkthrough"].exists():
        walk_dur = probe_video_duration(VIDEOS["walkthrough"])
        seg8 = (walk_dur + 7 * cf) / 8.0
        walk_segs = [
            (DEMO_DIR / "01_error_404_wet.mp3", 28.0, seg8),
            (DEMO_DIR / "02_null_pointer_exception_wet.mp3", 36.0, seg8),
            (DEMO_DIR / "03_dead_code_wet.mp3", 30.0, seg8),
            (DEMO_DIR / "04_refactoring_wet.mp3", 34.0, seg8),
            (DEMO_DIR / "05_concurrent_modification_exception_wet.mp3", 24.0, seg8),
            (DEMO_DIR / "06_arcade_rat_wet.mp3", 64.0, seg8),
            (DEMO_DIR / "07_atari_wet.mp3", 42.0, seg8),
            (DEMO_DIR / "08_off_by_one_wet.mp3", 32.0, seg8),
        ]
        w_walk = TMP_DIR / "walkthrough_296s.wav"
        build_medley_wav(walk_segs, walk_dur, cf, w_walk)
        r = remux_mp4(VIDEOS["walkthrough"], w_walk)
        assert r["chapters"] == 14, f"Expected 14 chapters on walkthrough video, got {r['chapters']}"
        reports.append(r)

    # 3. 30s vertical 9x16 short: highlight of Error 404
    if VIDEOS["short_9x16"].exists():
        d30 = probe_video_duration(VIDEOS["short_9x16"])
        w30 = TMP_DIR / "short_30s.wav"
        build_medley_wav([(DEMO_DIR / "01_error_404_wet.mp3", 45.0, d30)], d30, 0.0, w30)
        reports.append(remux_mp4(VIDEOS["short_9x16"], w30))

    # 4. 50s square 1x1 short: highlight of Arcade Rat
    if VIDEOS["short_1x1"].exists():
        d50 = probe_video_duration(VIDEOS["short_1x1"])
        w50 = TMP_DIR / "short_50s.wav"
        build_medley_wav([(DEMO_DIR / "06_arcade_rat_wet.mp3", 72.0, d50)], d50, 0.0, w50)
        reports.append(remux_mp4(VIDEOS["short_1x1"], w50))

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print(f"\n>>> ALL {len(reports)} DEMO & WALKTHROUGH VIDEOS REMUXED CLEANLY <<<")


if __name__ == "__main__":
    main()
