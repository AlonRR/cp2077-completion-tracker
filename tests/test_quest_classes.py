"""The plugin's per-quest classes (D9 (b), D-D): count.lua classifies every catalogue row at build time, into
native/savereader/quest_classes.generated.hpp, so the rules keep one source (count.lua) and the DLL holds no copy."""

import subprocess
import sys
from pathlib import Path

from tracker.catalogue import read_catalogue
from tracker.quest_classes import CLASS_NAMES, classify_rows, render_header

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
HEADER = ROOT / "native" / "savereader" / "quest_classes.generated.hpp"


def classes():
    return classify_rows(read_catalogue(CATALOGUE))


def test_every_row_gets_a_class_with_and_without_the_vehicle_switch():
    rows = classes()
    assert len(rows) == 453
    assert all(r.cls_off in CLASS_NAMES and r.cls_on in CLASS_NAMES for r in rows)


def test_class_sizes_match_the_counts_count_lua_gives():
    # the same figures as tests/test_quest_catalogue.py, from the classes alone (defaults: no vehicle offers, mods apart)
    rows = classes()
    off = {}
    for r in rows:
        off[r.cls_off] = off.get(r.cls_off, 0) + 1
    assert off["main"] == 41 and off["side"] == 110 and off["gigs"] == 73 and off["ncpd"] == 46
    assert off["cyberpsycho"] == 17 and off["ep1"] == 53 and off["other"] == 3 and off["mods"] == 35
    # the 36 vehicle offers are excluded with the switch off and "other" with it on
    moved = [r for r in rows if r.cls_off == "excluded" and r.cls_on != "excluded"]
    assert len(moved) == 36 and {r.cls_on for r in moved} == {"other"}


def test_the_shipped_header_is_current():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_quest_classes.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_header_embeds_the_catalogue_hash_the_scanner_uses():
    from tracker.scan import _catalogue_hash  # the sidecar's catalogue_hash: a stale sidecar is told by it
    text = render_header(read_catalogue(CATALOGUE), CATALOGUE)
    assert f'"{_catalogue_hash(CATALOGUE)}"' in text
