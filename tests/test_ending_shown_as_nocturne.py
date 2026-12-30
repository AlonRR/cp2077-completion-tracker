"""D114 (a), 30 Dec 2026: the one ending mission is listed as Nocturne Op55N1, the quest every ending starts from. Its name
spoils no ending, and it is there also when only the item tells of a finished one. It adds nothing to the totals."""

import os
import re

import pytest

from tests.test_count import cat, rec, run  # noqa: F401
from tests.test_endings import E, ROOT, endings

NOCTURNE = "quests/meta/02_sickness"


def listed(res):
    m = res.missions.main
    return {k: list(m[k].values()) for k in ("open", "finished", "failed")}


@pytest.mark.parametrize("nocturne,met,opts,where", [
    ("Active", {}, {}, "open"),
    ("Active", {}, {"ending_item": True}, "finished"),
    ("Active", {}, {"endings_seen": {E + "q201_heir": True}}, "finished"),
    ("Succeeded", {"q113_corpo": "Active"}, {}, "open"),
    ("Succeeded", {"q113_corpo": "Succeeded", "q201_heir": "Succeeded"}, {}, "finished"),
    ("Inactive", {}, {}, None),
])
def test_nocturne_stands_for_the_ending(run, nocturne, met, opts, where):  # noqa: F811
    n = rec(NOCTURNE, nocturne)
    res = run([n] + endings(**met), opts)
    want = {"open": [], "finished": [], "failed": []}
    if where:
        want[where] = [n["hash"]]
    assert listed(res) == want
    assert cat(res, "main") == (int(where == "finished"), 1, 0) and res.overall.total == 1


def test_it_stays_out_when_each_ending_counts(run):  # noqa: F811
    res = run([rec(NOCTURNE, "Active")] + endings(), {"count_each_ending": True})
    assert cat(res, "main") == (0, 12, 0) and listed(res)["open"] == []


def test_the_other_meta_quests_stay_out(run):  # noqa: F811
    res = run([rec("quests/meta/07_nc_underground")] + endings())
    assert cat(res, "main") == (0, 1, 0) and listed(res)["finished"] == []


def test_the_modio_edition_lists_nocturne_too():
    path = os.path.join(ROOT, "modio/CompletionTracker/r6/scripts/CompletionTrackerLite/Count.script")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert re.search(r'GetEntryByString\( "' + NOCTURNE + r'", "gameJournalQuest" \)', text)
