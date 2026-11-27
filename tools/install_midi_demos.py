#!/usr/bin/env python3
"""
Install the 8 Arcade Rat album MIDI demo projects alongside the existing
5 retro Jukebox symphonies (13 total) and update web/fm1_pacman_preview.html.
"""
import json
import re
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
]

CORE_IDS = {
    "namco_neon",
    "gyruss_odyssey",
    "tempest_surge",
    "plumbers_jump",
    "frogger_theme",
}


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
        if not proj_path.exists():
            raise FileNotFoundError(f"Missing tracker project: {proj_path}")
        song = json.loads(proj_path.read_text(encoding="utf-8"))
        track_names = song.get("trackNames", [])
        tracks = song.get("tracks", [])
        for ti, trk in enumerate(tracks):
            tname = track_names[ti] if ti < len(track_names) else ""
            if DRUM_TRACK_RE.search(tname):
                for step in trk:
                    if len(step) >= 4 and step[0] > 0 and step[1] > 0:
                        step[3] = 1
        meta = meta_by_id.get(sid, {})
        song["midiUrl"] = f"audio/midi/{sid}.mid"
        song["mp3Url"] = f"audio/demos/{sid}_wet.mp3"
        if "duration" in meta:
            song["duration"] = meta["duration"]
        installed.append(song)

    combined = base_songs + installed
    demo_payload = json.dumps(combined, indent=2) + "\n"
    DEMO_JSON.write_text(demo_payload, encoding="utf-8")

    # Update inline DEMO_SONGS in web/fm1_pacman_preview.html without disturbing dual-HTML sync structure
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

    print(f"Installed {len(installed)} MIDI demos alongside {len(base_songs)} retro symphonies ({len(combined)} total).")
    print(f"Updated {DEMO_JSON} and {PREVIEW_HTML} ({len(new_html)} bytes).")


if __name__ == "__main__":
    main()
