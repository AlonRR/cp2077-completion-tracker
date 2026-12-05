"""The vanilla list (D15): mod/completion_tracker/vanilla_quests.lua, generated from data/quest_catalogue.tsv by
scripts/build_vanilla.py. A quest whose path is not in it is a mod's."""

import subprocess
import sys
from pathlib import Path

import pytest

from tracker.catalogue import read_catalogue
from tracker.vanilla import is_mod_added, render_lua, vanilla_paths

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
SHIPPED = ROOT / "mod" / "completion_tracker" / "vanilla_quests.lua"


def test_the_shipped_file_is_what_the_script_produces():
    assert SHIPPED.read_bytes() == render_lua(read_catalogue(CATALOGUE)).encode("utf-8")


def test_sizes_35_mod_rows_leave_418_vanilla():
    rows = read_catalogue(CATALOGUE)
    mods = [r.path for r in rows if is_mod_added(r.path)]
    assert len(rows) == 453 and len(mods) == 35
    assert len(vanilla_paths(rows)) == 418
    assert not set(mods) & set(vanilla_paths(rows))


@pytest.mark.parametrize("path,mod", [
    ("quests/arman3_quest/lizzies_bds/bd_1", True),
    ("quests/minor_quest/dedra_lucy_hangout", True),
    ("quests/main_quest/prologue/nq_californication", True),
    ("ep1/quests/minor_quest/nq_cali_hotel", True),   # the ep1/ prefix is stripped before the match
    ("quests/minor_quest/mq001_y", False),
    ("quests/minor_quest/build_the_fire", True),      # Lucy Romanced (found in its archive, 5 Dec 2026)
    ("quests/main_quest/prologue/nq_panam_sex", True),  # Encore
    ("quests/main_quest/prologue/q005_heist", False),   # a vanilla prologue job stays vanilla
    ("quests/street_stories/generic_sts_quest", False),  # a vanilla non-quest is not a mod
])
def test_mod_name_rules(path, mod):
    assert is_mod_added(path) is mod


def test_the_list_is_sorted_slashless_and_has_unix_newlines():
    data = SHIPPED.read_bytes()
    assert b"\r" not in data and data.endswith(b"\n")
    paths = [r for r in vanilla_paths(read_catalogue(CATALOGUE))]
    assert paths == sorted(paths) and len(set(paths)) == len(paths)
    assert not any(p.startswith("/") for p in paths)


def test_the_header_carries_no_machine_detail():
    head = SHIPPED.read_text(encoding="utf-8").split("return", 1)[0]
    assert ":\\" not in head and ":/" not in head and "Users" not in head


def test_the_script_checks_and_writes(tmp_path):
    script = str(ROOT / "scripts" / "build_vanilla.py")
    ok = subprocess.run([sys.executable, script, "--check"], capture_output=True, text=True, cwd=ROOT)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    out = tmp_path / "v.lua"
    r = subprocess.run([sys.executable, script, "-o", str(out)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert out.read_bytes() == SHIPPED.read_bytes()
    out.write_text("-- stale\n", encoding="utf-8")
    bad = subprocess.run([sys.executable, script, "--check", "-o", str(out)], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode != 0
