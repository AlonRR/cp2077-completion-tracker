"""Build the vanilla quest list the CET mod and the scanner load (D15).

    uv run python scripts/build_vanilla.py            # writes mod/completion_tracker/vanilla_quests.lua
    uv run python scripts/build_vanilla.py --check    # exits 1 when the file on disk differs from what would be written

Reads data/quest_catalogue.tsv; the mod-added rows are left out by name (tracker/vanilla.py)."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tracker.catalogue import read_catalogue  # noqa: E402
from tracker.vanilla import render_lua  # noqa: E402

CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
DEFAULT_OUT = ROOT / "mod" / "completion_tracker" / "vanilla_quests.lua"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-c", "--catalogue", default=str(CATALOGUE))
    ap.add_argument("-o", "--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true", help="compare, do not write")
    a = ap.parse_args(argv)
    try:
        text = render_lua(read_catalogue(a.catalogue))
    except (OSError, KeyError, ValueError) as e:
        print(f"cannot read {a.catalogue}: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    if a.check:
        same = out.exists() and out.read_bytes() == text.encode("utf-8")
        print(f"{out}: {'up to date' if same else 'differs from the catalogue'}")
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{text.count('= true,')} vanilla paths -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
