"""Build the plugin's class table from count.lua (D9 (b)).

    uv run python scripts/build_quest_classes.py            # writes native/savereader/quest_classes.generated.hpp
    uv run python scripts/build_quest_classes.py --check    # exits 1 when the file on disk differs

Rerun after any change to data/quest_catalogue.tsv, count.lua's rules or the vanilla list."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tracker.catalogue import read_catalogue  # noqa: E402
from tracker.quest_classes import render_header  # noqa: E402

CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
DEFAULT_OUT = ROOT / "native" / "savereader" / "quest_classes.generated.hpp"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-c", "--catalogue", default=str(CATALOGUE))
    ap.add_argument("-o", "--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true", help="compare, do not write")
    a = ap.parse_args(argv)
    text = render_header(read_catalogue(a.catalogue), a.catalogue)
    out = Path(a.out)
    if a.check:
        same = out.exists() and out.read_bytes() == text.encode("utf-8")
        print(f"{out}: {'up to date' if same else 'stale: rerun scripts/build_quest_classes.py'}")
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{out}: written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
