"""Zip the journal dump probe for installing into a game root.

    uv run python scripts/build_probe.py

Writes out/journal_dump_probe.zip with the layout bin/x64/plugins/cyber_engine_tweaks/mods/journal_dump/...
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "probe" / "journal_dump"
DEST = "bin/x64/plugins/cyber_engine_tweaks/mods/journal_dump"
SKIP_SUFFIXES = (".tsv", ".done", ".pyc")


def build(out_dir=None):
    out_dir = Path(out_dir) if out_dir else ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "journal_dump_probe.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(SRC.rglob("*")):
            if f.is_file() and not f.name.endswith(SKIP_SUFFIXES) and f.name != "journal_summary.txt":
                z.write(f, f"{DEST}/{f.relative_to(SRC).as_posix()}")
    return out


if __name__ == "__main__":
    print(build())
    sys.exit(0)
