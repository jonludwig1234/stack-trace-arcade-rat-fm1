#!/usr/bin/env python3
"""
Install all 9 multi-section MIDI demo projects alongside the existing
5 retro Jukebox symphonies (14 total), parse full multi-section timelines from
the .mid files, update tools/demo_songs.json, and inject DEMO_SONGS into
web/fm1_pacman_preview.html.
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIDI_DIR = ROOT / "web" / "audio" / "midi"
DEMO_JSON = ROOT / "tools" / "demo_songs.json"
PREVIEW_HTML = ROOT / "web" / "fm1_pacman_preview.html"

DRUM_TRACK_RE = re.compile(r"(kick|snare|hat|perc|ghost|open|drum|rim)", re.I)

ALBUM_ORDER = [
    "01_error_404",
    "02_null_pointer_exception",
    "03_dead_code",
    "04_refactoring",
    "05_concurrent_modification_exception",
    "06_arcade_rat",
    "07_atari",
    "08_off_by_one",
    "09_silicon_overture",
]

CORE_IDS = {
    "namco_neon",
    "gyruss_odyssey",
    "tempest_surge",
    "plumbers_jump",
    "frogger_theme",
}


def read_vlq(buf: bytes, pos: int, end: int) -> tuple[int, int]:
    v = 0
    while pos < end:
        b = buf[pos]
        pos += 1
        v = (v << 7) | (b & 0x7F)
        if (b & 0x80) == 0:
            break
    return v, pos


def analyze_midi_sections(mid_path: Path, fallback_bpm: int) -> dict:
    """Parse SMF Type-1 file and extract totalBars, totalSteps, and multi-section map."""
    buf = mid_path.read_bytes()
    if buf[:4] != b"MThd":
        raise ValueError(f"Invalid MIDI header in {mid_path}")
    header_len, _fmt, num_tracks, tpq = struct.unpack(">IHHH", buf[4:14])
    pos = 8 + header_len
    step_ticks = max(1, tpq // 4)
    bar_ticks = step_ticks * 16

    tempo_us = int(round(60_000_000 / max(1, fallback_bpm)))
    max_tick = 0
    markers: list[tuple[int, str]] = []
    # per bar: set of active role names + total notes + drum note count
    bar_roles: dict[int, set[str]] = {}
    bar_notes: dict[int, int] = {}
    bar_drums: dict[int, int] = {}

    for t in range(num_tracks):
        if pos + 8 > len(buf) or buf[pos : pos + 4] != b"MTrk":
            break
        trk_len = struct.unpack(">I", buf[pos + 4 : pos + 8])[0]
        pos += 8
        trk_end = min(len(buf), pos + trk_len)
        tick = 0
        running = 0
        trk_name = f"Track {t}"

        while pos < trk_end:
            delta, pos = read_vlq(buf, pos, trk_end)
            tick += delta
            if tick > max_tick:
                max_tick = tick
            if pos >= trk_end:
                break
            st = buf[pos]
            if st < 0x80:
                st = running
            else:
                pos += 1
                if st < 0xF0:
                    running = st

            if st == 0xFF:
                if pos >= trk_end:
                    break
                mtype = buf[pos]
                pos += 1
                mlen, pos = read_vlq(buf, pos, trk_end)
                mdata = buf[pos : min(trk_end, pos + mlen)]
                pos += mlen
                if mtype == 0x03:
                    trk_name = mdata.decode("utf-8", errors="ignore").strip() or trk_name
                elif mtype == 0x06 and mdata:
                    markers.append((tick, mdata.decode("utf-8", errors="ignore").strip()))
                elif mtype == 0x51 and len(mdata) == 3:
                    tempo_us = (mdata[0] << 16) | (mdata[1] << 8) | mdata[2]
                elif mtype == 0x2F:
                    break
            elif st in (0xF0, 0xF7):
                slen, pos = read_vlq(buf, pos, trk_end)
                pos += slen
            else:
                ev = st & 0xF0
                ch = st & 0x0F
                if ev in (0xC0, 0xD0):
                    pos += 1
                else:
                    if pos + 1 < trk_end and ev == 0x90 and buf[pos + 1] > 0:
                        bar = tick // bar_ticks
                        bar_notes[bar] = bar_notes.get(bar, 0) + 1
                        low = trk_name.lower()
                        if ch == 9 or DRUM_TRACK_RE.search(low):
                            bar_drums[bar] = bar_drums.get(bar, 0) + 1
                        else:
                            bar_roles.setdefault(bar, set()).add(low)
                    pos += 2
        pos = trk_end

    bpm = int(round(60_000_000 / max(1, tempo_us)))
    sec_per_step = 60.0 / max(1, bpm) / 4.0
    total_bars = max(4, (max_tick + bar_ticks - 1) // bar_ticks)
    total_steps = total_bars * 16

    sections = []
    if markers:
        markers_sorted = sorted(markers, key=lambda x: x[0])
        dedup: list[tuple[int, str]] = []
        for tk, name in markers_sorted:
            bar_idx = max(0, min(total_bars - 1, tk // bar_ticks))
            if dedup and dedup[-1][0] == bar_idx:
                continue
            dedup.append((bar_idx, name))
        if dedup[0][0] != 0:
            dedup.insert(0, (0, "INTRO"))
        for i, (b_start, label) in enumerate(dedup):
            b_end = dedup[i + 1][0] if i + 1 < len(dedup) else total_bars
            st = b_start * 16
            en = b_end * 16
            sections.append({
                "name": label,
                "startStep": st,
                "endStep": en,
                "startBar": b_start + 1,
                "endBar": b_end,
                "startSec": round(st * sec_per_step, 2),
                "endSec": round(en * sec_per_step, 2),
            })
        return {"bars": total_bars, "totalSteps": total_steps, "sections": sections}

    # Segment MIDI files without explicit 0x06 markers into musically meaningful sections
    block_bars = 4 if total_bars < 64 else 8
    blocks = []
    for b0 in range(0, total_bars, block_bars):
        b1 = min(total_bars, b0 + block_bars)
        roles = set()
        notes = 0
        drums = 0
        for b in range(b0, b1):
            roles.update(bar_roles.get(b, set()))
            notes += bar_notes.get(b, 0)
            drums += bar_drums.get(b, 0)
        span = max(1, b1 - b0)
        blocks.append({
            "b0": b0,
            "b1": b1,
            "roles": roles,
            "density": notes / span,
            "drumDensity": drums / span,
        })

    if blocks:
        avg_density = sum(bl["density"] for bl in blocks) / len(blocks)
        for idx, bl in enumerate(blocks):
            rset = " ".join(sorted(bl["roles"]))
            if idx == 0:
                kind = "INTRO"
            elif idx == len(blocks) - 1:
                kind = "OUTRO"
            elif "bridge" in rset:
                kind = "BRIDGE"
            elif bl["drumDensity"] < 1.5:
                kind = "BREAKDOWN"
            elif any(k in rset for k in ("chorus", "highhook", "turn")) or bl["density"] >= avg_density * 1.15:
                kind = "CHORUS"
            elif "solo" in rset:
                kind = "SOLO"
            else:
                kind = "VERSE"
            bl["kind"] = kind

        # Merge adjacent same-kind blocks while keeping 6..10 crisp navigable sections
        merged = []
        max_merge = block_bars * 4
        for bl in blocks:
            if merged and merged[-1]["kind"] == bl["kind"] and (merged[-1]["b1"] - merged[-1]["b0"]) < max_merge:
                merged[-1]["b1"] = bl["b1"]
            else:
                merged.append({"b0": bl["b0"], "b1": bl["b1"], "kind": bl["kind"]})

        # If more than 10 sections remain, merge the shortest adjacent interior section into its neighbor
        while len(merged) > 10:
            best_i = 1
            best_len = 10**9
            for i in range(1, len(merged) - 1):
                cur_len = merged[i]["b1"] - merged[i]["b0"]
                if cur_len < best_len:
                    best_len = cur_len
                    best_i = i
            # Prefer merging into previous if same kind or if next is OUTRO
            if best_i + 1 < len(merged) - 1 and (merged[best_i + 1]["kind"] == merged[best_i]["kind"]):
                merged[best_i + 1]["b0"] = merged[best_i]["b0"]
                merged.pop(best_i)
            else:
                merged[best_i - 1]["b1"] = merged[best_i]["b1"]
                merged.pop(best_i)

        # Number repeated section labels (except singleton INTRO / OUTRO / BRIDGE)
        totals: dict[str, int] = {}
        for m in merged:
            totals[m["kind"]] = totals.get(m["kind"], 0) + 1
        seen: dict[str, int] = {}
        for m in merged:
            k = m["kind"]
            seen[k] = seen.get(k, 0) + 1
            label = k if totals[k] == 1 else f"{k} {seen[k]}"
            st = m["b0"] * 16
            en = m["b1"] * 16
            sections.append({
                "name": label,
                "startStep": st,
                "endStep": en,
                "startBar": m["b0"] + 1,
                "endBar": m["b1"],
                "startSec": round(st * sec_per_step, 2),
                "endSec": round(en * sec_per_step, 2),
            })

    return {"bars": total_bars, "totalSteps": total_steps, "sections": sections}


def main() -> None:
    manifest = json.loads((MIDI_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    meta_by_id = {p["id"]: p for p in manifest["projects"]}

    existing = json.loads(DEMO_JSON.read_text(encoding="utf-8"))
    base_songs = [s for s in existing if s.get("id") in CORE_IDS]
    if len(base_songs) != 5:
        raise RuntimeError(f"Expected 5 core retro songs in {DEMO_JSON}, found {len(base_songs)}")

    installed = []
    for sid in ALBUM_ORDER:
        proj_path = MIDI_DIR / f"{sid}.json"
        mid_path = MIDI_DIR / f"{sid}.mid"
        if not proj_path.exists():
            raise FileNotFoundError(f"Missing tracker project: {proj_path}")
        if not mid_path.exists():
            raise FileNotFoundError(f"Missing MIDI file: {mid_path}")
        song = json.loads(proj_path.read_text(encoding="utf-8"))
        track_names = song.get("trackNames", [])
        tracks = song.get("tracks", [])
        for ti, trk in enumerate(tracks):
            tname = track_names[ti] if ti < len(track_names) else ""
            if DRUM_TRACK_RE.search(tname):
                for step in trk:
                    if len(step) >= 4 and step[0] > 0 and step[1] > 0:
                        step[3] = 1

        midi_info = analyze_midi_sections(mid_path, song.get("bpm", 128))
        meta = meta_by_id.get(sid, {})
        song["midiUrl"] = f"audio/midi/{sid}.mid"
        song["mp3Url"] = f"audio/demos/{sid}_wet.mp3"
        song["bars"] = midi_info["bars"]
        song["totalSteps"] = midi_info["totalSteps"]
        song["sections"] = midi_info["sections"]
        if "duration" in meta:
            song["duration"] = meta["duration"]
        installed.append(song)
        print(
            f"  + {sid:<38} bars={song['bars']:3d} steps={song['totalSteps']:4d} "
            f"sections={len(song['sections']):2d} ({', '.join(s['name'] for s in song['sections'][:4])}...)"
        )

    combined = base_songs + installed
    DEMO_JSON.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")

    # Update inline DEMO_SONGS in web/fm1_pacman_preview.html cleanly
    html = PREVIEW_HTML.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(// 3\. MULTI-ENGINE DEMO SONGS\n).*?(?=\nfunction b64ToUint8\(b64\))",
        re.DOTALL,
    )
    compact_payload = json.dumps(combined, separators=(",", ":"))
    new_html, n = pattern.subn(rf"\1const DEMO_SONGS = {compact_payload};\n", html, count=1)
    if n != 1:
        raise RuntimeError("Could not locate DEMO_SONGS marker in web/fm1_pacman_preview.html")
    PREVIEW_HTML.write_text(new_html, encoding="utf-8")

    print(f"Installed {len(installed)} multi-section MIDI demos alongside {len(base_songs)} retro symphonies ({len(combined)} total).")
    print(f"Updated {DEMO_JSON} and {PREVIEW_HTML} ({len(new_html)} bytes).")


if __name__ == "__main__":
    main()
