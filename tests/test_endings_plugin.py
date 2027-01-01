"""D119 in the save scanner and in the RED4ext plugin's reader: both must count an ending as the running mod does."""

import json
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

from tests.synth_save import make_save
from tests.test_endings import A, E, ENDINGS
from tests.test_native_savereader import GXX, cli  # noqa: F401
from tracker.catalogue import read_catalogue
from tracker.scan import ending_marks, scan_one

ROOT = Path(__file__).resolve().parent.parent
ROWS = list(read_catalogue(ROOT / "data" / "quest_catalogue.tsv"))
HASH = {r.path.lstrip("/"): r.hash for r in ROWS}
TOKEN = b"Keycards.q116_smasher_keycard"
TOKEN_ID = struct.pack("<IB3x", zlib.crc32(TOKEN), len(TOKEN))
KEY = "10-11-12-13"


def folder(tmp_path, met=(), item=False, marks=(3, 3, 3, 3), inventory=True):
    st = [(HASH[p], s, 10 + i) for i, (p, s) in enumerate(zip(ending_marks(), marks))] + [(HASH[p], s, 500) for p, s in met]
    payload = struct.pack("<II", 7, len(st)) + b"".join(struct.pack("<III3x", *e) for e in st) + struct.pack("<I", st[0][0])
    nodes = [("JournalManager", payload)]
    if inventory:
        nodes.append(("inventory", b"\x01" * 33 + (TOKEN_ID if item else b"") + b"\x02" * 40))
    d = tmp_path / "ManualSave-1"
    d.mkdir()
    (d / "sav.dat").write_bytes(make_save(nodes))
    (d / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": {"name": "ManualSave-1"}}}), encoding="utf-8")
    return d


CASES = [
    ("nothing", dict(), None, False, (4, 28)),
    ("item", dict(item=True), None, False, (5, 28)),
    ("item in the middle", dict(item=True, met=[(A + "q113_corpo", 3)]), None, False, (4, 28)),
    ("epilogue", dict(met=[(E + "q201_heir", 3)]), None, False, (5, 28)),
    ("remembered", dict(), {KEY: [E + "q201_heir"]}, False, (4, 28)),
    ("remembered part", dict(), {KEY: [A + "q113_corpo"]}, False, (4, 28)),
    ("another playthrough", dict(), {"10-11-12-99": [E + "q201_heir"]}, False, (4, 28)),
    ("each", dict(item=True), {KEY: [E + "q201_heir", A + "q113_corpo"]}, True, (6, 39)),
    ("too early to tell", dict(marks=(3, 3, 3, 2)), {KEY: [E + "q201_heir"]}, False, (3, 28)),
    ("no inventory node", dict(inventory=False), None, False, (4, 28)),
]


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_the_scanner(tmp_path, case):
    _, save, seen, each, want = case
    r = scan_one(folder(tmp_path, **save), ROWS, "x", endings=seen, count_each_ending=each)
    assert r["ok"], r
    assert (r["categories"]["main"]["done"], r["categories"]["main"]["total"]) == want


@pytest.mark.skipif(GXX is None, reason="no g++ on PATH")
@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_the_plugin_reads_the_same(cli, tmp_path, case):  # noqa: F811
    _, save, seen, each, want = case
    d = folder(tmp_path, **save)
    (tmp_path / "settings.json").write_text(json.dumps({"count_each_ending": each}))
    if seen:
        (tmp_path / "endings.json").write_text(json.dumps(seen))
    out = subprocess.run([str(cli), "--sidecar", str(d), "--settings", str(tmp_path / "settings.json")],
                         capture_output=True, text=True).stdout
    got = json.loads(out)
    ref = scan_one(d, ROWS, "x", endings=seen, count_each_ending=each)
    assert got["categories"]["main"] == ref["categories"]["main"] and got["overall"] == ref["overall"]
    assert (got["categories"]["main"]["done"], got["categories"]["main"]["total"]) == want


def test_the_marks_and_endings_are_real_main_missions():
    assert len(ending_marks()) == 4 and set(ending_marks()) | set(ENDINGS) <= set(HASH)


def test_the_signature_changes_with_every_count_setting_and_with_a_new_ending(cli, tmp_path):  # noqa: F811
    # stored beside each save's figures (D132): a differing one means the figures were counted under other settings
    def sig(settings=None, endings=None):
        (tmp_path / "settings.json").write_text(json.dumps(settings or {}))
        (tmp_path / "endings.json").write_text(json.dumps(endings or {}))
        r = subprocess.run([str(cli), "--signature", str(tmp_path / "settings.json")], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout.strip()

    one, two = {KEY: [E + "q201_heir"]}, {KEY: [E + "q201_heir", E + "q202_nomads"]}
    assert sig() == "pl1-veh0-mod0-end0" == sig(endings=one)  # the normal count goes by the save, not by endings.json
    got = [sig(), sig({"count_phantom_liberty": False}), sig({"count_vehicle_offers": True}), sig({"count_mod_quests": True}),
           sig({"count_each_ending": True}), sig({"count_each_ending": True}, one), sig({"count_each_ending": True}, two)]
    assert len(set(got)) == len(got), got
    assert sig({"show_in_journal": False}) == sig()
