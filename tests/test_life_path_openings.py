"""D120 (a), 30 Dec 2026: the three life-path openings are alternatives, so together they count as one Main mission."""

import itertools
import json
import re
import subprocess
from pathlib import Path

import pytest

from tests.synth_save import journal_payload, make_save
from tests.test_count import cat, rec, run  # noqa: F401
from tests.test_native_savereader import GXX, cli  # noqa: F401
from tracker.catalogue import read_catalogue

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
P = "quests/main_quest/prologue/"
OPENINGS = [P + "q000_corpo", P + "q000_nomad", P + "q000_street_kid"]
STATES = {"Undefined": 0, "Inactive": 1, "Active": 2, "Succeeded": 3, "Failed": 4}


def openings(*states):
    return [rec(p, s) for p, s in zip(OPENINGS, states)]


@pytest.mark.parametrize("order", list(itertools.permutations(["Succeeded", "Inactive", "Inactive"])))
def test_the_one_played_counts_and_the_other_two_do_not(run, order):  # noqa: F811
    res = run(openings(*order) + [rec("quests/main_quest/q001")])
    assert cat(res, "main") == (2, 2, 0) and res.overall.total == 2


def test_one_is_still_to_do_when_none_was_met(run):  # noqa: F811
    assert cat(run(openings("Inactive", "Inactive", "Inactive")), "main") == (0, 1, 0)


def test_the_one_under_way_is_listed_and_not_done(run):  # noqa: F811
    recs = openings("Inactive", "Active", "Inactive")
    res = run(recs)
    assert cat(res, "main") == (0, 1, 0)
    assert list(res.missions.main.open.values()) == [recs[1]["hash"]]


def test_a_finished_one_wins_over_one_under_way(run):  # noqa: F811
    assert cat(run(openings("Active", "Inactive", "Succeeded")), "main") == (1, 1, 0)


def test_the_tutorial_and_the_other_missions_are_no_part_of_it(run):  # noqa: F811
    res = run(openings("Succeeded", "Inactive", "Inactive") + [rec(P + "q000_tutorial", "Inactive")])
    assert cat(res, "main") == (1, 2, 0)


def test_the_group_names_real_quests(run):  # noqa: F811
    paths = {r.path.lstrip("/") for r in read_catalogue(CATALOGUE)}
    group = [str(p) for g in run.mod.ONE_OF.values() for p in g.values()]
    assert sorted(group) == OPENINGS and set(group) <= paths


def test_the_modio_edition_holds_the_same_group(run):  # noqa: F811
    text = (ROOT / "modio/CompletionTracker/r6/scripts/CompletionTrackerLite/Count.script").read_text(encoding="utf-8")
    body = text[text.index("function IsOpening("):]
    body = body[:body.index("\n\t}")]
    assert sorted(re.findall(r'"(quests/[^"]+)"', body)) == OPENINGS


@pytest.mark.skipif(GXX is None, reason="no g++ on PATH")
@pytest.mark.parametrize("met", [None, 0, 1, 2])
@pytest.mark.parametrize("state", ["Active", "Succeeded", "Failed"])
def test_the_plugin_counts_as_the_scanner_does(cli, tmp_path, met, state):  # noqa: F811
    from tracker.scan import scan_one
    rows = list(read_catalogue(CATALOGUE))
    by_path = {r.path.lstrip("/"): r.hash for r in rows}
    st = [(by_path[P + "q000_tutorial"], 3)]
    if met is not None:
        st.append((by_path[OPENINGS[met]], STATES[state]))
    d = tmp_path / "ManualSave-1"
    d.mkdir()
    (d / "sav.dat").write_bytes(make_save([("JournalManager", journal_payload(st))]))
    (d / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": {"name": "ManualSave-1"}}}), encoding="utf-8")
    want = scan_one(d, rows, "x")
    assert want["ok"], want
    r = subprocess.run([str(cli), "--sidecar", str(d)], capture_output=True, text=True)
    got = json.loads(r.stdout)
    assert got["categories"]["main"] == want["categories"]["main"] and got["overall"] == want["overall"]
    assert want["categories"]["main"]["total"] == 28
