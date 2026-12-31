"""D124 (b), 31 Dec 2026: the normal count goes by what the save itself holds (the token, or an epilogue in its journal). An
ending remembered in endings.json shows only with "Count each ending separately", so a save from before the ending keeps its figures."""

import json
import subprocess

import pytest

from tests.test_count import rec, run  # noqa: F401
from tests.test_endings import A, E, endings, main
from tests.test_endings_plugin import KEY, ROOT, ROWS, folder
from tests.test_native_savereader import GXX, cli  # noqa: F401
from tracker.scan import scan_one

DEVIL = [A + "q113_corpo", A + "q113_rescuing_hanako", E + "q201_heir"]
SEEN = {p: True for p in DEVIL}


def test_a_save_before_the_ending_stays_as_it_was(run):  # noqa: F811
    assert main(run, endings(), endings_seen=SEEN) == (1, 2, 0)
    assert main(run, endings(), endings_seen=SEEN, ending_item=True) == (2, 2, 0)


def test_nocturne_stays_open_there(run):  # noqa: F811
    n = rec("quests/meta/02_sickness", "Active")
    lists = run([n] + endings(), {"endings_seen": SEEN}).missions.main
    assert list(lists.open.values()) == [n["hash"]] and not list(lists.finished.values())


@pytest.mark.parametrize("item,each,want", [(False, False, (4, 28)), (True, False, (5, 28)), (False, True, (7, 39))])
def test_the_scanner(tmp_path, item, each, want):
    got = scan_one(folder(tmp_path, item=item), ROWS, "x", endings={KEY: DEVIL}, count_each_ending=each)
    assert (got["categories"]["main"]["done"], got["categories"]["main"]["total"]) == want


@pytest.mark.skipif(GXX is None, reason="needs g++")
@pytest.mark.parametrize("item,each,want", [(False, False, (4, 28)), (True, False, (5, 28)), (False, True, (7, 39))])
def test_the_plugin(cli, tmp_path, item, each, want):  # noqa: F811
    save = folder(tmp_path, item=item)
    mod = tmp_path / "mod"
    mod.mkdir()
    (mod / "settings.json").write_text(json.dumps({"count_each_ending": each}), encoding="utf-8")
    (mod / "endings.json").write_text(json.dumps({KEY: DEVIL}), encoding="utf-8")
    out = subprocess.run([str(cli), "--sidecar", str(save), "--settings", str(mod / "settings.json")],
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    got = json.loads(out)["categories"]["main"]
    assert (got["done"], got["total"]) == want
