"""Build the quest catalogue from the probe's journal_tree.tsv.

    uv run python scripts/build_catalogue.py <journal_tree.tsv> -o <catalogue.tsv>

Keeps only gameJournalQuest rows: hash (unsigned u32), path (no leading slash), type, ep1 flag. Deterministic sort."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.catalogue import build_catalogue, write_catalogue  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("tree", help="journal_tree.tsv from the probe")
    ap.add_argument("-o", "--out", required=True, help="catalogue TSV to write")
    a = ap.parse_args(argv)
    try:
        rows = build_catalogue(a.tree)
    except OSError as e:
        print(f"cannot read {a.tree}: {e}", file=sys.stderr)
        return 1
    write_catalogue(rows, a.out)
    print(f"{len(rows)} quests -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
