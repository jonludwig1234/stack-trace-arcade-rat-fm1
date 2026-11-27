#!/usr/bin/env python3
"""Verify that tools/simulator_template.html and web/fm1_pacman_preview.html stay synchronized."""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / "simulator_template.html"
PREVIEW = ROOT / "web" / "fm1_pacman_preview.html"

def normalize(text: str) -> list[str]:
    out = re.sub(
        r"data:((?:image|audio)/[a-z0-9.+-]+);base64,(?:__STACK_TRACE_[A-Z0-9_]+__|[A-Za-z0-9+/=]{100,})",
        r"data:\1;base64,<B64>",
        text,
    )
    out = re.sub(
        r"(// 1\. Z80 CPU INSTRUCTION INTERPRETER\n).*?(?=\n// 2\. EMBEDDED ARCADE ROMS)",
        r"\1<Z80_SOURCE>\n",
        out,
        flags=re.DOTALL,
    )
    out = re.sub(
        r"(// 2\. EMBEDDED ARCADE ROMS\n).*?(?=\n// 3\. MULTI-ENGINE DEMO SONGS)",
        r"\1const ROMS = <ROMS_PAYLOAD>;\n",
        out,
        flags=re.DOTALL,
    )
    out = re.sub(
        r"(// 3\. MULTI-ENGINE DEMO SONGS\n).*?(?=\nfunction b64ToUint8\(b64\))",
        r"\1const DEMO_SONGS = <DEMO_SONGS>;\n",
        out,
        flags=re.DOTALL,
    )
    return out.splitlines()

def main() -> int:
    t_lines = normalize(TEMPLATE.read_text(encoding="utf-8"))
    p_lines = normalize(PREVIEW.read_text(encoding="utf-8"))
    if t_lines == p_lines:
        print(f"OK: {TEMPLATE.name} and {PREVIEW.name} are 100% synchronized ({len(t_lines)} normalized lines).")
        return 0
    diff = list(difflib.unified_diff(t_lines, p_lines, fromfile=str(TEMPLATE), tofile=str(PREVIEW), n=2))
    print("\n".join(diff[:80]))
    return 1

if __name__ == "__main__":
    sys.exit(main())
