"""data/quest_catalogue.tsv: the shipped catalogue, built from the probe v3 journal tree (5 Dec 2026, the same on both saves).
It is the scanner's denominator; count.lua must classify every row."""

from pathlib import Path

import pytest

from tracker.catalogue import read_catalogue

lupa = pytest.importorskip("lupa.luajit21", reason="needs lupa")

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"


def test_catalogue_size_and_phantom_liberty():
    rows = read_catalogue(CATALOGUE)
    assert len(rows) == 453
    assert len({r.hash for r in rows}) == 453
    assert sum(r.ep1 for r in rows) == 56
    assert all(r.ep1 == r.path.startswith("ep1/") for r in rows)


CATS = ("main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods")


def count_catalogue(**opts):
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    mod = rt.execute((ROOT / "mod" / "completion_tracker" / "count.lua").read_text(encoding="utf-8"))
    vanilla = rt.execute((ROOT / "mod" / "completion_tracker" / "vanilla_quests.lua").read_text(encoding="utf-8"))
    recs = [rt.table_from({"hash": r.hash, "path": r.path, "type": r.type, "state": "Inactive", "ep1": r.ep1})
            for r in read_catalogue(CATALOGUE)]
    res = mod.count(rt.table_from(recs), rt.table_from(dict({"dlc_installed": True, "vanilla": vanilla}, **opts)))
    assert len(res.unclassified) == 0
    return res.overall.total, {c: res.categories[c].total for c in CATS}


def test_defaults_leave_out_vehicle_offers_and_mod_quests():
    # D13 (36 vehicle offers out: Other 39 -> 3) and D15 (35 mod-added rows shown as Mods, not in the total; 8 of them
    # confirmed from the mod archives by the port session, 5 Dec 2026: main 47 -> 41, side 112 -> 110)
    # D120: the three life-path openings count as one: main 41 -> 39; D119: the 12 ending missions too: 39 -> 28
    total, cats = count_catalogue()
    assert cats == {"main": 28, "side": 110, "gigs": 73, "ncpd": 46, "cyberpsycho": 17, "ep1": 53, "other": 3, "mods": 35}
    assert total == 330


def test_vehicle_offers_switch_adds_the_36_offers():
    total, cats = count_catalogue(count_vehicle_offers=True)
    assert cats["other"] == 39 and cats["mods"] == 35
    assert total == 330 + 36


def test_mod_quests_switch_adds_the_mods_line_to_the_total():
    total, cats = count_catalogue(count_mod_quests=True)
    assert total == 330 + 35 and cats["mods"] == 35
    total, _ = count_catalogue(count_mod_quests=True, count_vehicle_offers=True)
    assert total == 330 + 36 + 35


def test_without_the_vanilla_list_the_old_387_has_no_mod_rule():
    # count.lua holds no mod names: with no list the 35 mod rows are ordinary rows of their folders
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    mod = rt.execute((ROOT / "mod" / "completion_tracker" / "count.lua").read_text(encoding="utf-8"))
    recs = [rt.table_from({"hash": r.hash, "path": r.path, "type": r.type, "state": "Inactive", "ep1": r.ep1})
            for r in read_catalogue(CATALOGUE)]
    res = mod.count(rt.table_from(recs), rt.table_from({"dlc_installed": True, "count_vehicle_offers": True}))
    assert res.overall.total == 374 + 27 and res.categories["mods"].total == 0
