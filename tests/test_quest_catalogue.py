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


def test_count_classifies_every_catalogue_row():
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    mod = rt.execute((ROOT / "mod" / "completion_tracker" / "count.lua").read_text(encoding="utf-8"))
    recs = [rt.table_from({"hash": r.hash, "path": r.path, "type": r.type, "state": "Inactive", "ep1": r.ep1})
            for r in read_catalogue(CATALOGUE)]
    res = mod.count(rt.table_from(recs), rt.table_from({"dlc_installed": True}))
    assert len(res.unclassified) == 0
    totals = {c: res.categories[c].total for c in ("main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other")}
    assert totals == {"main": 46, "side": 113, "gigs": 73, "ncpd": 46, "cyberpsycho": 17, "ep1": 53, "other": 39}
    assert res.overall.total == 387
