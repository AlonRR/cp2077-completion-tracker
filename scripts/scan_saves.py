"""Scan Cyberpunk 2077 saves outside the game and write one sidecar JSON per save.

    uv run python scripts/scan_saves.py <saves dir> --catalogue <catalogue.tsv> --out <dir>

Read only on the saves dir (the output dir must be elsewhere). Exit 0 when the scan ran, even if some saves got error
sidecars (see the summary line); exit 2 when it could not start (bad catalogue, unsafe output dir)."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.scan import ScanError, scan_saves  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("saves", help="the saves folder (holds ManualSave-N, AutoSave-N, ...)")
    ap.add_argument("--catalogue", required=True, help="catalogue TSV from build_catalogue.py")
    ap.add_argument("--out", required=True, help="folder for the sidecar JSON files (not inside the saves folder)")
    a = ap.parse_args(argv)
    try:
        r = scan_saves(a.saves, a.catalogue, a.out)
    except ScanError as e:
        print(f"scan not started: {e}", file=sys.stderr)
        return 2
    print(f"{r['saves']} saves, {r['ok']} ok, {r['errors']} errors -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
