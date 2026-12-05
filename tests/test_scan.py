"""tracker/scan.py and scripts/scan_saves.py on synthetic save folders (synthetic container + metadata). No real save."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("lupa.luajit21", reason="needs lupa")

from tests.synth_save import journal_payload, make_save  # noqa: E402
from tracker import scan  # noqa: E402
from tracker.catalogue import CatalogueRow, write_catalogue  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INACTIVE, ACTIVE, SUCCEEDED, FAILED = 1, 2, 3, 4

# real vanilla paths (the scanner loads the shipped vanilla list); rows 8-10 are the mod and vehicle-offer cases
CATALOGUE = [
    CatalogueRow(0x80000001, "quests/main_quest/act_01/q101_01_firestorm", "MainQuest", False),
    CatalogueRow(2, "quests/main_quest/act_01/q101_resurrection", "MainQuest", False),
    CatalogueRow(3, "quests/side_quest/sq004_riders_on_the_storm", "SideQuest", False),
    CatalogueRow(4, "quests/side_quest/sq006_dream_on", "SideQuest", False),
    CatalogueRow(5, "quests/street_stories/watson/little_china/sts_wat_lch_01", "StreetStory", False),
    CatalogueRow(6, "quests/templates/test_template_quest", "SideQuest", False),  # excluded by the rules
    CatalogueRow(7, "ep1/quests/minor_quest/mq033_ep1", "SideQuest", True),
    CatalogueRow(8, "quests/minor_quest/some_mod_quest", "MinorQuest", False),  # not in the vanilla list: a mod's, in the save
    CatalogueRow(9, "quests/minor_quest/other_mod_quest", "MinorQuest", False),  # a mod's, never in this save
    CatalogueRow(10, "quests/vehicle_metaquest/arch", "VehicleQuest", False),  # D13: left out by default
]


@pytest.fixture
def cat_path(tmp_path):
    p = tmp_path / "catalogue.tsv"
    write_catalogue(CATALOGUE, p)
    return p


def metadata(**kw):
    m = {"name": "ManualSave-3", "internalName": "Manual Save 3", "timestamp": 1700000000, "timestampString": "x",
         "playthroughID": "abc123", "playTime": 3600.5, "level": 20, "saveType": "ManualSave", "additionalContentIds": []}
    m.update(kw)
    return {"Data": {"metadata": m}}


def make_folder(saves, name, states, meta=None, extra_nodes=(), journal=True):
    d = saves / name
    d.mkdir(parents=True)
    nodes = [("Other", b"o" * 30)] + ([("JournalManager", journal_payload(states))] if journal else []) + list(extra_nodes)
    (d / "sav.dat").write_bytes(make_save(nodes))
    if meta is not None:
        (d / "metadata.9.json").write_text(json.dumps(meta), encoding="utf-8")
    return d


def snapshot(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(root.rglob("*")) if p.is_file()}


def run_scan(saves, cat_path, out):
    return scan.scan_saves(saves, cat_path, out)


def sidecar(out, folder):
    return json.loads((out / f"{folder}.json").read_text(encoding="utf-8"))


# --- the join and the counts -----------------------------------------------------------------------------------------

def test_join_by_hash_and_counts(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    # q001 Succeeded (hash given as the unsigned u32), q002 Failed, sq001 Active; sq002 and the gig absent -> Inactive;
    # an entry that is not in the catalogue (hash 99) is ignored
    make_folder(saves, "ManualSave-3", [(0x80000001, SUCCEEDED), (2, FAILED), (3, ACTIVE), (99, SUCCEEDED)], metadata())
    run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    assert s["ok"] is True
    assert s["categories"]["main"] == {"done": 2, "total": 2, "failed": 1, "pct": 100.0}
    assert s["categories"]["side"] == {"done": 0, "total": 2, "failed": 0, "pct": 0.0}
    assert s["categories"]["gigs"] == {"done": 0, "total": 1, "failed": 0, "pct": 0.0}
    assert s["overall"] == {"done": 2, "total": 5, "failed": 1, "pct": 40.0}  # template excluded; ep1 off, no PL


def test_a_mod_quest_in_the_save_is_the_mods_line_and_not_in_the_total(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", [(0x80000001, SUCCEEDED), (8, FAILED)], metadata())
    run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    assert s["categories"]["mods"] == {"done": 1, "total": 1, "failed": 1, "pct": 100.0}  # row 9 is not in the save
    assert s["overall"] == {"done": 1, "total": 5, "failed": 0, "pct": 20.0}
    assert s["unclassified"] == []


def test_vehicle_offers_are_left_out_of_the_sidecar(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", [(10, ACTIVE)], metadata())
    run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    assert s["categories"]["other"]["total"] == 0 and s["overall"]["total"] == 5


def test_ep1_counts_when_metadata_says_phantom_liberty(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", [(7, SUCCEEDED)], metadata(additionalContentIds=["EP1"]))
    run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    assert s["dlc_ep1"] is True
    assert s["categories"]["ep1"] == {"done": 1, "total": 1, "failed": 0, "pct": 100.0}


def test_ep1_counts_when_save_has_ep1_entries_but_no_metadata(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "AutoSave-1", [(7, ACTIVE)], meta=None)
    run_scan(saves, cat_path, out)
    s = sidecar(out, "AutoSave-1")
    assert s["dlc_ep1"] is True and s["categories"]["ep1"]["total"] == 1


def test_empty_category_has_null_pct(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", [], metadata())
    run_scan(saves, cat_path, out)
    assert sidecar(out, "ManualSave-3")["categories"]["ncpd"] == {"done": 0, "total": 0, "failed": 0, "pct": None}


def test_counts_equal_count_lua_called_directly(tmp_path, cat_path):
    """One rules table: the scanner's numbers are count.lua's, for a spread of states."""
    import lupa.luajit21 as lupa
    states = [(0x80000001, SUCCEEDED), (2, ACTIVE), (3, FAILED), (4, SUCCEEDED), (5, SUCCEEDED), (7, SUCCEEDED), (8, FAILED)]
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", states, metadata(additionalContentIds=["EP1"]))
    run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    mod = rt.execute((ROOT / "mod" / "completion_tracker" / "count.lua").read_text(encoding="utf-8"))
    vanilla = rt.execute((ROOT / "mod" / "completion_tracker" / "vanilla_quests.lua").read_text(encoding="utf-8"))
    names = {1: "Inactive", 2: "Active", 3: "Succeeded", 4: "Failed"}
    st = dict(states)
    # a mod's row counts only when the save holds it (the scanner cannot know the mod is installed otherwise)
    recs = rt.table_from([rt.table_from({"hash": r.hash, "path": r.path, "type": r.type,
                                          "state": names[st.get(r.hash, 1)], "ep1": r.ep1})
                          for r in CATALOGUE if vanilla[r.path] or r.hash in st])
    res = mod.count(recs, rt.table_from({"dlc_installed": True, "vanilla": vanilla}))
    assert s["overall"]["done"] == res.overall.done and s["overall"]["total"] == res.overall.total
    for c in mod.CATEGORIES.values():
        assert s["categories"][c]["done"] == res.categories[c].done
        assert s["categories"][c]["total"] == res.categories[c].total


def test_no_python_copy_of_the_rules():
    src = (ROOT / "tracker" / "scan.py").read_text(encoding="utf-8")
    assert "main_quest" not in src and "street_stories" not in src


# --- the sidecar ------------------------------------------------------------------------------------------------------

def test_sidecar_shape_and_key_fields(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-3", [(2, SUCCEEDED)], metadata())
    result = run_scan(saves, cat_path, out)
    s = sidecar(out, "ManualSave-3")
    assert {"ok", "folder", "scanner_version", "catalogue_hash", "key", "dlc_ep1", "overall", "categories", "unclassified",
            "journal_entries", "catalogue_quests", "missing_from_save"} <= set(s)
    assert s["scanner_version"] == scan.SCANNER_VERSION
    assert s["catalogue_hash"] == hashlib.sha256(cat_path.read_bytes()).hexdigest()
    assert s["folder"] == "ManualSave-3"
    assert s["key"]["internalName"] == "Manual Save 3" and s["key"]["timestamp"] == 1700000000
    assert s["key"]["playthroughID"] == "abc123" and s["key"]["saveType"] == "ManualSave"
    assert set(s["categories"]) == {"main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"}
    assert (s["journal_entries"], s["catalogue_quests"], s["missing_from_save"]) == (1, 10, 9)
    assert result == {"saves": 1, "ok": 1, "errors": 0}


def test_missing_metadata_gives_null_key_fields_and_still_counts(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "QuickSave-1", [(2, SUCCEEDED)], meta=None)
    run_scan(saves, cat_path, out)
    s = sidecar(out, "QuickSave-1")
    assert s["ok"] and s["key"]["internalName"] is None and s["key"]["timestamp"] is None
    assert any("metadata" in w for w in s["warnings"])


def test_broken_metadata_json_is_a_warning_not_an_error(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    d = make_folder(saves, "QuickSave-1", [(2, SUCCEEDED)], meta=None)
    (d / "metadata.9.json").write_text("{not json", encoding="utf-8")
    run_scan(saves, cat_path, out)
    assert sidecar(out, "QuickSave-1")["ok"] is True


def test_many_folders_one_sidecar_each_and_non_saves_skipped(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    for n in ("ManualSave-1", "AutoSave-2", "QuickSave-0", "PointOfNoReturn"):
        make_folder(saves, n, [(2, SUCCEEDED)], metadata(name=n))
    (saves / "notes").mkdir()
    (saves / "notes" / "readme.txt").write_text("x")
    (saves / "stray.txt").write_text("x")
    assert run_scan(saves, cat_path, out) == {"saves": 4, "ok": 4, "errors": 0}
    assert sorted(p.name for p in out.iterdir()) == ["AutoSave-2.json", "ManualSave-1.json", "PointOfNoReturn.json",
                                                      "QuickSave-0.json"]


# --- failures ---------------------------------------------------------------------------------------------------------

def test_bad_saves_get_error_sidecars_and_the_scan_goes_on(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-1", [(2, SUCCEEDED)], metadata())                      # good
    d = make_folder(saves, "ManualSave-2", [(2, SUCCEEDED)], metadata(internalName="Manual Save 2"))
    (d / "sav.dat").write_bytes(b"VASC not a save at all")                                  # container damaged
    make_folder(saves, "ManualSave-3", [], metadata(), journal=False)                       # no JournalManager node
    make_folder(saves, "ManualSave-4", [(2, 99)], metadata())                               # journal layout mismatch
    (saves / "ManualSave-5").mkdir()
    (saves / "ManualSave-5" / "metadata.9.json").write_text(json.dumps(metadata()), encoding="utf-8")  # sav.dat missing
    assert run_scan(saves, cat_path, out) == {"saves": 5, "ok": 1, "errors": 4}
    for n in (2, 3, 4, 5):
        e = sidecar(out, f"ManualSave-{n}")
        assert e["ok"] is False and e["error"] and e["folder"] == f"ManualSave-{n}"
        assert e["scanner_version"] == scan.SCANNER_VERSION and "overall" not in e
    assert "JournalManager" in sidecar(out, "ManualSave-3")["error"]
    assert sidecar(out, "ManualSave-2")["key"]["internalName"] == "Manual Save 2"  # key kept so the row can still say why
    assert sidecar(out, "ManualSave-1")["ok"] is True


def test_unreadable_catalogue_stops_before_writing_anything(tmp_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-1", [], metadata())
    with pytest.raises(scan.ScanError):
        run_scan(saves, tmp_path / "nope.tsv", out)
    assert not out.exists()


def test_out_dir_inside_saves_refused(tmp_path, cat_path):
    saves = tmp_path / "saves"
    make_folder(saves, "ManualSave-1", [], metadata())
    before = snapshot(saves)
    for bad in (saves, saves / "sidecars", saves / "ManualSave-1"):
        with pytest.raises(scan.ScanError, match="inside"):
            run_scan(saves, cat_path, bad)
    assert snapshot(saves) == before


# --- read only --------------------------------------------------------------------------------------------------------

def test_saves_dir_identical_after_a_scan_including_a_failed_one(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-1", [(2, SUCCEEDED)], metadata())
    d = make_folder(saves, "AutoSave-2", [], metadata())
    (d / "sav.dat").write_bytes(b"junk")
    (saves / "stray.txt").write_text("x")
    before = snapshot(saves)
    run_scan(saves, cat_path, out)
    assert snapshot(saves) == before  # bytes and mtimes, no new files
    assert out.exists() and list(out.iterdir())


def test_scan_never_opens_a_file_for_writing_under_saves(tmp_path, cat_path, monkeypatch):
    import builtins
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-1", [(2, SUCCEEDED)], metadata())
    real_open, bad = builtins.open, []

    def spy(file, mode="r", *a, **k):
        if saves in Path(file).resolve().parents and any(c in mode for c in "wax+"):
            bad.append((str(file), mode))
        return real_open(file, mode, *a, **k)

    monkeypatch.setattr(builtins, "open", spy)
    run_scan(saves, cat_path, out)
    assert bad == []


# --- the CLI ----------------------------------------------------------------------------------------------------------

def test_cli_end_to_end(tmp_path, cat_path):
    saves, out = tmp_path / "saves", tmp_path / "out"
    make_folder(saves, "ManualSave-1", [(2, SUCCEEDED)], metadata())
    d = make_folder(saves, "ManualSave-2", [], metadata())
    (d / "sav.dat").write_bytes(b"junk")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "scan_saves.py"), str(saves), "--catalogue", str(cat_path),
                        "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "2 saves, 1 ok, 1 errors" in r.stdout
    assert sidecar(out, "ManualSave-1")["ok"] and not sidecar(out, "ManualSave-2")["ok"]


def test_cli_bad_catalogue_exits_2(tmp_path):
    (tmp_path / "saves").mkdir()
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "scan_saves.py"), str(tmp_path / "saves"), "--catalogue",
                        str(tmp_path / "none.tsv"), "--out", str(tmp_path / "out")], capture_output=True, text=True)
    assert r.returncode == 2 and "catalogue" in r.stderr
