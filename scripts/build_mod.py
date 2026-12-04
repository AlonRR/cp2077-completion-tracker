"""Zip the mod for installing into a game root: the CET Lua side and the redscript side.

    uv run python scripts/build_mod.py

Writes out/completion_tracker_cet.zip with the layouts
  bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/...   (the Lua files; the user's settings.json is never packed)
  r6/scripts/CompletionTracker/*.reds                               (the redscript side)
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "mod" / "completion_tracker"
DEST = "bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker"
REDS_SRC = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"
REDS_DEST = "r6/scripts/CompletionTracker"
SKIP_SUFFIXES = (".json", ".pyc", ".log", ".tsv")


def build(out_dir=None):
    out_dir = Path(out_dir) if out_dir else ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "completion_tracker_cet.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(SRC.rglob("*")):
            if f.is_file() and not f.name.endswith(SKIP_SUFFIXES):
                z.write(f, f"{DEST}/{f.relative_to(SRC).as_posix()}")
        for f in sorted(REDS_SRC.glob("*.reds")):
            z.write(f, f"{REDS_DEST}/{f.name}")
    return out


if __name__ == "__main__":
    print(build())
    sys.exit(0)
