"""native/savereader (the C++ port of tracker/save_container.py + tracker/save_journal.py for the D9 (b) plugin).

Built here with the host's g++ (our own code only, no third-party sources) into a small CLI that prints one
"hash<TAB>state" line per journal entry, or "ERROR<TAB><message>" and exit 1. Every case is checked against the Python
reader, which stays the reference: the two must agree entry for entry.
"""

import os
import random
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

from tests.synth_save import journal_payload, make_save, name_bytes, packed_int
from tracker.save_container import find_node
from tracker.save_journal import parse_journal_node

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "native" / "savereader"
PUBLIC_SAVE = ROOT / "out" / "nexus-saves" / "14809" / "save" / "ManualSave-49" / "sav.dat"  # gitignored, may be absent

GXX = shutil.which("g++")
pytestmark = pytest.mark.skipif(GXX is None, reason="no g++ on PATH: the C++ save reader is not built here")


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    out = tmp_path_factory.mktemp("savereader") / ("savereader_cli" + (".exe" if os.name == "nt" else ""))
    sources = [str(SRC / "savereader.cpp"), str(SRC / "scan.cpp"), str(SRC.parent / "plugin" / "scan_queue.cpp"),
               str(SRC / "savereader_cli.cpp")]
    r = subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-static", "-o", str(out), *sources],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out


def run(cli, raw, tmp_path):
    p = tmp_path / "sav.dat"
    p.write_bytes(raw)
    r = subprocess.run([str(cli), str(p)], capture_output=True, text=True)
    return r.returncode, r.stdout


def python_lines(raw):
    node = parse_journal_node(find_node(raw, "JournalManager"))
    return "".join(f"{e.hash}\t{e.state}\n" for e in node.entries)


def save_with(states, chunk=64, filler=b""):
    return make_save([("Before", filler or b"x" * 40), ("JournalManager", journal_payload(states)), ("After", b"y" * 30)],
                     chunk=chunk)


def test_agrees_with_python_on_a_small_journal(cli, tmp_path):
    raw = save_with([(1, 1), (0xFFFFFFFF, 3), (123456789, 4), (42, 2)])
    code, out = run(cli, raw, tmp_path)
    assert code == 0 and out == python_lines(raw)


@pytest.mark.parametrize("chunk", [7, 64, 1000, 1 << 20])
def test_agrees_across_chunk_sizes(cli, tmp_path, chunk):
    rnd = random.Random(chunk)
    states = [(rnd.getrandbits(32), rnd.choice([1, 2, 3, 4])) for _ in range(500)]
    states = list({h: s for h, s in states}.items())
    raw = save_with(states, chunk=chunk)
    code, out = run(cli, raw, tmp_path)
    assert code == 0 and out == python_lines(raw)


def test_lz4_overlapping_matches_and_incompressible_data(cli, tmp_path):
    # runs (match offset shorter than its length) and random bytes (literal-only blocks) in the same container
    rnd = random.Random(7)
    filler = b"ab" * 3000 + bytes(rnd.getrandbits(8) for _ in range(3000)) + b"\x00" * 5000
    raw = save_with([(5, 3), (6, 1)], chunk=4096, filler=filler)
    code, out = run(cli, raw, tmp_path)
    assert code == 0 and out == python_lines(raw)


@pytest.mark.parametrize("damage", ["trailer", "no_node", "bad_state", "truncated_chunk"])
def test_damaged_input_is_an_error_not_a_crash(cli, tmp_path, damage):
    raw = save_with([(1, 1), (2, 3)])
    if damage == "trailer":
        raw = raw[:-4] + b"XXXX"
    elif damage == "no_node":
        raw = make_save([("Other", b"q" * 20)])
    elif damage == "bad_state":
        raw = make_save([("JournalManager", journal_payload([(1, 9)]))])
    elif damage == "truncated_chunk":
        raw = raw[:250] + raw[260:]
    code, out = run(cli, raw, tmp_path)
    assert code == 1 and out.startswith("ERROR\t")


def test_empty_and_missing_file(cli, tmp_path):
    code, out = run(cli, b"", tmp_path)
    assert code == 1 and out.startswith("ERROR\t")
    r = subprocess.run([str(cli), str(tmp_path / "absent.dat")], capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.startswith("ERROR\t")


@pytest.mark.skipif(not PUBLIC_SAVE.exists(), reason="the public Nexus save is not downloaded here (out/ is gitignored)")
def test_agrees_with_python_on_a_real_save(cli):
    raw = PUBLIC_SAVE.read_bytes()
    r = subprocess.run([str(cli), str(PUBLIC_SAVE)], capture_output=True, text=True)
    assert r.returncode == 0
    assert r.stdout == python_lines(raw)
    assert r.stdout.count("\n") > 8000


def test_random_damage_never_crashes(cli, tmp_path):
    # the plugin runs inside the game, where a crash takes the game down: any damaged file must end in a result or an
    # error line, never a crash (exit codes 0 or 1 only)
    rnd = random.Random(2026)
    good = save_with([(rnd.getrandbits(32), rnd.choice([1, 2, 3, 4])) for _ in range(50)], chunk=97)
    for trial in range(300):
        raw = bytearray(good)
        for _ in range(rnd.randint(1, 8)):
            kind = rnd.random()
            pos = rnd.randrange(len(raw))
            if kind < 0.6:
                raw[pos] = rnd.getrandbits(8)
            elif kind < 0.8:
                del raw[pos:pos + rnd.randint(1, 40)]
            else:
                raw[pos:pos] = bytes(rnd.getrandbits(8) for _ in range(rnd.randint(1, 40)))
        code, out = run(cli, bytes(raw), tmp_path)
        assert code in (0, 1), (trial, code)
        assert out.startswith("ERROR\t") if code else True


# --- the sidecar mode: the C++ scanner against tracker/scan.py (D9 (b)) -------------------------------------------------

import json  # noqa: E402

from tracker.catalogue import read_catalogue  # noqa: E402
from tracker.scan import _catalogue_hash, count_records, scan_one, vanilla_paths  # noqa: E402

CATALOGUE = ROOT / "data" / "quest_catalogue.tsv"
ROWS = read_catalogue(CATALOGUE)
STATE_NAMES = {1: "Inactive", 2: "Active", 3: "Succeeded", 4: "Failed"}
COMPARED = ["ok", "dlc_ep1", "overall", "categories", "unclassified", "journal_entries", "catalogue_quests",
            "missing_from_save", "key", "catalogue_hash", "folder"]


def sidecar(cli, folder, *flags):
    r = subprocess.run([str(cli), "--sidecar", str(folder), *flags], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def make_folder(tmp_path, name, states, meta=None, raw_meta=None):
    folder = tmp_path / name
    folder.mkdir()
    (folder / "sav.dat").write_bytes(make_save([("Head", b"h" * 33), ("JournalManager", journal_payload(states))],
                                              chunk=4096))
    if raw_meta is not None:
        (folder / "metadata.9.json").write_text(raw_meta, encoding="utf-8")
    elif meta is not None:
        (folder / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": meta}}), encoding="utf-8")
    return folder


def random_states(seed, with_ep1=True, with_mods=True, unknown=20):
    rnd = random.Random(seed)
    vanilla = vanilla_paths()
    pick = [r for r in ROWS if (with_ep1 or not (r.ep1 or r.path.startswith("ep1/")))
            and (with_mods or r.path in vanilla)]
    chosen = rnd.sample(pick, min(len(pick), 300))
    states = [(r.hash, rnd.choice([1, 2, 3, 3, 3, 4])) for r in chosen]
    states += [(rnd.getrandbits(32) | 1, rnd.choice([1, 3])) for _ in range(unknown)]  # not in the catalogue
    return list({h: s for h, s in states}.items())


META = {"name": "ManualSave-7", "internalName": "Manual Save 7", "timestamp": 1764950400, "timestampString": "x",
        "playthroughID": "abc-123", "saveType": 0, "playTime": 190054.1, "level": 41, "gameVersion": "2.5",
        "additionalContentIds": ["EP1"]}


@pytest.mark.parametrize("case", ["ep1_meta", "ep1_by_entry", "no_dlc", "no_mods", "no_metadata"])
def test_sidecar_equals_the_python_scanner(cli, tmp_path, case):
    meta = dict(META)
    states = random_states(len(case))
    if case == "ep1_by_entry":
        meta["additionalContentIds"] = []
    elif case == "no_dlc":
        meta["additionalContentIds"] = []
        states = random_states(3, with_ep1=False)
    elif case == "no_mods":
        states = random_states(4, with_mods=False)
    folder = make_folder(tmp_path, "ManualSave-7", states, meta=None if case == "no_metadata" else meta)
    want = scan_one(folder, ROWS, _catalogue_hash(CATALOGUE))
    got = sidecar(cli, folder)
    assert {k: got[k] for k in COMPARED} == {k: want[k] for k in COMPARED}
    assert len(got["warnings"]) == len(want["warnings"])


@pytest.mark.parametrize("vehicles,mods", [(True, False), (False, True), (True, True)])
def test_sidecar_switches_equal_count_lua(cli, tmp_path, vehicles, mods):
    states = random_states(11)
    folder = make_folder(tmp_path, "AutoSave-3", states, meta=META)
    s = {h: STATE_NAMES[v] for h, v in states}
    vanilla = vanilla_paths()
    records = [{"hash": r.hash, "path": r.path, "type": r.type, "state": s.get(r.hash, "Inactive"), "ep1": r.ep1}
               for r in ROWS if r.path in vanilla or r.hash in s]
    want = count_records(records, True, count_vehicle_offers=vehicles, count_mod_quests=mods)
    flags = (["--vehicles"] if vehicles else []) + (["--mods"] if mods else [])
    got = sidecar(cli, folder, *flags)
    assert got["overall"] == want["overall"] and got["categories"] == want["categories"]


def test_sidecar_metadata_shapes(cli, tmp_path):
    # metadata without the Data wrapper, keys absent (null), nested values and escapes in strings that must not confuse it
    raw = json.dumps({"internalName": "Quick \"Save\" {1}", "level": 3, "extra": {"a": [1, {"b": "]"}]},
                      "additionalContentIds": ["X", "EP1"]})
    folder = make_folder(tmp_path, "QuickSave-1", random_states(5), raw_meta=raw)
    want = scan_one(folder, ROWS, _catalogue_hash(CATALOGUE))
    got = sidecar(cli, folder)
    assert {k: got[k] for k in COMPARED} == {k: want[k] for k in COMPARED}


def test_sidecar_broken_metadata_is_a_warning_and_a_bad_save_an_error_sidecar(cli, tmp_path):
    folder = make_folder(tmp_path, "AutoSave-9", random_states(6), raw_meta="{not json")
    got, want = sidecar(cli, folder), scan_one(folder, ROWS, _catalogue_hash(CATALOGUE))
    assert got["ok"] and len(got["warnings"]) == 1 == len(want["warnings"]) and got["overall"] == want["overall"]
    (folder / "sav.dat").write_bytes(b"garbage")
    got, want = sidecar(cli, folder), scan_one(folder, ROWS, _catalogue_hash(CATALOGUE))
    assert got["ok"] is False and want["ok"] is False and got["error"] and got["key"] == want["key"]


@pytest.mark.skipif(not PUBLIC_SAVE.exists(), reason="the public Nexus save is not downloaded here (out/ is gitignored)")
def test_sidecar_equals_the_python_scanner_on_a_real_save(cli):
    folder = PUBLIC_SAVE.parent
    want = scan_one(folder, ROWS, _catalogue_hash(CATALOGUE))
    got = sidecar(cli, folder)
    assert {k: got[k] for k in COMPARED} == {k: want[k] for k in COMPARED}


# --- finding the hovered save's folder, and the switches (the plugin's other two jobs) ---------------------------------

def run_cli(cli, *args):
    r = subprocess.run([str(cli), *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.strip()


def saves_dir(tmp_path):
    d = tmp_path / "saves"
    d.mkdir()
    for name, pid, played in [("ManualSave-1", "p1", 100.7), ("AutoSave-0", "p1", 200.2), ("QuickSave-3", "p2", 100.9)]:
        f = d / name
        f.mkdir()
        (f / "sav.dat").write_bytes(b"x")
        (f / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": {"name": name, "playthroughID": pid,
                                                                              "playTime": played}}}))
    (d / "NoMeta").mkdir()
    (d / "stray.txt").write_text("x")
    return d


@pytest.mark.parametrize("internal,pid,played,want", [
    ("AutoSave-0", "", 0, "AutoSave-0"),       # by name: the folder name is the metadata's "name"
    ("", "p2", 100, "QuickSave-3"),            # by playthrough and whole seconds of play time
    ("", "p1", 100, "ManualSave-1"),
    ("Nope-9", "p1", 200, "AutoSave-0"),       # an unknown name falls through to the play time
    ("", "p3", 100, ""),                       # no match: empty
    ("", "", 100, ""),                         # play time alone is not enough when two playthroughs share it
    ("", "p1", 201, "AutoSave-0"),             # one second off, one save that close in the playthrough: taken
    ("", "p1", 202, ""),                       # two seconds off: no
])
def test_find_save_folder(cli, tmp_path, internal, pid, played, want):
    assert run_cli(cli, "--find", saves_dir(tmp_path), internal or "-", pid or "-", played) == want


def test_switches_from_the_cet_settings_file(cli, tmp_path):
    p = tmp_path / "settings.json"
    assert run_cli(cli, "--switches", p) == "vehicles=0 mods=0 pl=1"  # no file: the defaults (D13, D15, settings.lua)
    p.write_text('{"show_in_journal": true, "count_vehicle_offers": true, "count_mod_quests": false}')
    assert run_cli(cli, "--switches", p) == "vehicles=1 mods=0 pl=1"
    p.write_text('{"count_mod_quests": true, "count_phantom_liberty": false}')
    assert run_cli(cli, "--switches", p) == "vehicles=0 mods=1 pl=0"
    p.write_text("{broken")
    assert run_cli(cli, "--switches", p) == "vehicles=0 mods=0 pl=1"


def test_sidecar_without_phantom_liberty_leaves_ep1_out_of_overall_like_bridge_lua(cli, tmp_path):
    # bridge.lua M.build: with count_phantom_liberty off, overall loses the ep1 bucket; the categories stay as they are
    states = random_states(12)
    folder = make_folder(tmp_path, "AutoSave-4", states, meta=META)
    full, cut = sidecar(cli, folder), sidecar(cli, folder, "--no-pl")
    ep1 = full["categories"]["ep1"]
    assert ep1["total"] > 0
    for k in ("done", "total", "failed"):
        assert cut["overall"][k] == full["overall"][k] - ep1[k]
    assert cut["categories"] == full["categories"]
    o = cut["overall"]
    assert abs(o["pct"] - 100 * o["done"] / o["total"]) <= 0.05  # the percentage follows the reduced counts


def test_running_game_with_phantom_liberty_counts_it_on_a_save_made_without_it(cli, tmp_path):
    # Load test 7 (6 Dec 2026): a 2.31 save with no EP1 tag and no ep1 entries read 80 of 290 on the panel, while the
    # journal of the running 2.5 game (DLC installed) read 80 of 343. The live count follows the game (collector.lua
    # dlc_installed), so the plugin passes IsEP1() and the scan counts as if the save carried the EP1 tag.
    states = random_states(3, with_ep1=False)
    bare = dict(META, additionalContentIds=[])
    old = make_folder(tmp_path, "ManualSave-32", states, meta=bare)
    tagged = make_folder(tmp_path, "ManualSave-33", states, meta=dict(bare, additionalContentIds=["EP1"]))
    assert sidecar(cli, old)["dlc_ep1"] is False
    with_game = sidecar(cli, old, "--game-pl")
    want = sidecar(cli, tagged)
    assert with_game["dlc_ep1"] is True and with_game["categories"]["ep1"]["total"] > 0
    for k in ("dlc_ep1", "overall", "categories"):
        assert with_game[k] == want[k], k
    assert sidecar(cli, tagged, "--game-pl")["overall"] == want["overall"]  # a save that has it is unchanged


def test_find_save_folder_one_second_off_but_ambiguous(cli, tmp_path):
    d = saves_dir(tmp_path)
    f = d / "ManualSave-2"
    f.mkdir()
    (f / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": {"name": "ManualSave-2", "playthroughID": "p1",
                                                                          "playTime": 202.0}}}))
    assert run_cli(cli, "--find", d, "-", "p1", 201) == ""      # 200 and 202 both one second away: neither
    assert run_cli(cli, "--find", d, "-", "p1", 202) == "ManualSave-2"  # an exact match still wins


# --- the plugin's request queue (native/plugin/scan_queue.*): no RED4ext, driven through the CLI ------------------------

def queue(cli, commands):
    """req <name> <playthrough> <s> -> its ticket; work -> runs the oldest job (result "done:<ticket>");
    take <ticket> -> the result, or "-" while pending or unknown."""
    script = "".join(c + "\n" for c in commands)
    r = subprocess.run([str(cli), "--queue"], input=script, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.split()


def test_queue_tickets_take_once(cli):
    out = queue(cli, ["req a p 1", "take 1", "work", "take 1", "take 1", "req b p 2", "work", "take 2"])
    assert out == ["1", "-", "done:1", "-", "2", "done:2"]


def test_queue_keeps_only_the_newest_request(cli):
    # one row is highlighted at a time: a waiting request is stale the moment a newer one arrives (load test 1.2.1, 15 Dec 2026:
    # four stale reads ahead of the wanted one made the panel wait and the disk stay busy)
    out = queue(cli, [f"req n p {i}" for i in range(4)] + ["take 1", "take 2", "take 3", "take 4", "work", "take 4"])
    assert out[:4] == ["1", "2", "3", "4"]
    # the three older ones were dropped unrun (the CLI prints results with spaces removed)
    assert out[4:7] == ['{"ok":false,"error":"superseded"}'] * 3
    assert out[7:] == ["-", "done:4"]


def test_queue_unknown_ticket_and_result_cap(cli):
    commands = [c for i in range(300) for c in (f"req n p {i}", "work")] + ["take 1", "take 300", "take 999"]
    out = queue(cli, commands)
    assert out[-3:] == ["-", "done:300", "-"]  # 300 untaken results: the oldest were evicted at 256




def save_with_raw_chunk(compressed, dsize, after=b""):
    """A one-chunk container whose single 4ZLX chunk holds `compressed` as given (a hand-made, possibly invalid LZ4
    block) and claims to unpack to dsize bytes. `after` is
    placed between the chunk and the node table, so it is the file's next bytes after the chunk."""
    base = 200
    chunk = b"4ZLX" + struct.pack("<I", dsize) + compressed
    head = b"VASC" + b"\x15\x01\x00\x00" + b"\x00" * 19 + b"FZLC" + struct.pack("<I", 1)
    head += struct.pack("<III", base, len(chunk), dsize)
    head += b"\x00" * (base - len(head))
    nodes = b"EDON" + packed_int(1) + name_bytes("JournalManager") + struct.pack("<iiii", -1, -1, base, dsize)
    return head + chunk + after + nodes + struct.pack("<I", base + len(chunk) + len(after)) + b"ENOD"


def test_lz4_match_offset_zero_is_rejected(cli, tmp_path):
    # one literal "a", then a match with offset 0 (illegal) of length 4: five bytes, exactly the claimed size
    code, out = run(cli, save_with_raw_chunk(b"\x10a\x00\x00", 5), tmp_path)
    assert code == 1 and out.startswith("ERROR\t") and "LZ4 failed" in out


def lz4_is_accepted(cli, tmp_path, compressed, dsize):
    """True when the container's chunk unpacks to dsize bytes. The unpacked bytes are not a journal, so the run still
    ends in an error, but a different one than "LZ4 failed"."""
    code, out = run(cli, save_with_raw_chunk(compressed, dsize), tmp_path)
    assert code == 1 and out.startswith("ERROR\t")
    return "LZ4 failed" not in out


def test_lz4_a_match_that_ends_the_block_and_fills_the_output_is_accepted(cli, tmp_path):
    # literal "a", offset 1, match length 4: the two offset bytes are the last two of the block, the match the last bytes
    # of the output
    assert lz4_is_accepted(cli, tmp_path, b"\x10a\x01\x00", 5)


def test_lz4_length_byte_251_ends_a_literal_length(cli, tmp_path):
    # token 0xF0 + length byte 0xFB: 15 + 251 = 266 literals, then the block ends. Only a 255 continues the length.
    assert lz4_is_accepted(cli, tmp_path, b"\xf0\xfb" + b"x" * 266, 266)


def test_lz4_a_length_cut_off_by_the_end_of_the_block_is_an_error(cli, tmp_path):
    # token 0xF0 asks for a length byte but the block ends. The bytes that follow in the file would complete a
    # valid-looking 19-byte block (15 literals, offset 1, match 4) if the decoder read past the block's end.
    after = b"\x00" + b"z" * 15 + b"\x01\x00"
    code, out = run(cli, save_with_raw_chunk(b"\xf0", 19, after), tmp_path)
    assert code == 1 and "LZ4 failed" in out


def test_find_save_folder_dash_means_an_empty_field_not_the_text_dash(cli, tmp_path):
    d = saves_dir(tmp_path)
    f = d / "Odd-1"
    f.mkdir()
    (f / "metadata.9.json").write_text(json.dumps({"Data": {"metadata": {"name": "-", "playthroughID": "-",
                                                                          "playTime": 300.0}}}))
    assert run_cli(cli, "--find", d, "-", "-", 300) == ""  # neither the name nor the playthrough is the text "-"
    assert run_cli(cli, "--find", d, "-", "p1", 300) == ""
    assert run_cli(cli, "--find", d, "Odd-1", "-", 0) == ""  # the saved name is "-", so "Odd-1" finds nothing either


@pytest.mark.parametrize("args", [
    ["a.dat", "b.dat"],                                   # two plain arguments
    ["--find", "dir", "-", "p1", "200", "extra"],         # a mode with one argument too many
    ["--switches", "settings.json", "extra"],
    ["--queue", "extra"],
])
def test_wrong_argument_counts_are_a_usage_error(cli, tmp_path, args):
    r = subprocess.run([str(cli), *args], capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 1 and r.stdout.startswith("ERROR\tusage")


# --- the metadata JSON reader (scan.cpp Json::Value and ReadMetadata): what it accepts and rejects -------------------

def meta_folder(tmp_path, raw, name="ManualSave-1"):
    return make_folder(tmp_path, name, random_states(2, with_ep1=False), raw_meta=raw)


def nested_arrays(levels):
    return "[" * levels + "1" + "]" * levels


def test_metadata_nesting_is_accepted_to_depth_64_and_rejected_beyond(cli, tmp_path):
    # a member's value is depth 1, so an array nested 63 deep around a number puts the number at depth 64
    ok = sidecar(cli, meta_folder(tmp_path, '{"x": %s, "additionalContentIds": ["EP1"]}' % nested_arrays(63), "A-1"))
    assert ok["warnings"] == [] and ok["dlc_ep1"] is True
    too_deep = sidecar(cli, meta_folder(tmp_path, '{"x": %s, "additionalContentIds": ["EP1"]}' % nested_arrays(64), "A-2"))
    assert len(too_deep["warnings"]) == 1 and too_deep["dlc_ep1"] is False


def test_metadata_number_right_before_a_closing_bracket(cli, tmp_path):
    got = sidecar(cli, meta_folder(tmp_path, '{"nums": [1, 2], "additionalContentIds": ["EP1"]}'))
    assert got["warnings"] == [] and got["dlc_ep1"] is True


def test_metadata_with_a_missing_value_is_not_json(cli, tmp_path):
    got = sidecar(cli, meta_folder(tmp_path, '{"level": , "additionalContentIds": ["EP1"]}'))
    assert len(got["warnings"]) == 1 and got["dlc_ep1"] is False


def test_metadata_after_a_byte_order_mark_is_read(cli, tmp_path):
    got = sidecar(cli, meta_folder(tmp_path, chr(0xFEFF) + '{"additionalContentIds": ["EP1"]}'))
    assert got["warnings"] == [] and got["dlc_ep1"] is True


def test_the_first_metadata_file_in_name_order_is_the_one_read(cli, tmp_path):
    folder = meta_folder(tmp_path, '{"additionalContentIds": []}')  # metadata.9.json: no EP1
    (folder / "metadata.1.json").write_text('{"additionalContentIds": ["EP1"]}', encoding="utf-8")
    assert sidecar(cli, folder)["dlc_ep1"] is True


def test_a_unicode_escape_in_the_saved_name_is_one_character_for_the_name_lookup(cli, tmp_path):
    d = tmp_path / "saves"
    d.mkdir()
    f = d / "Escaped-1"
    f.mkdir()
    raw = '{"Data": {"metadata": {"name": "ab' + chr(92) + 'u0041c", "playthroughID": "p1", "playTime": 5}}}'
    (f / "metadata.9.json").write_text(raw, encoding="utf-8")
    assert run_cli(cli, "--find", d, "ab?c", "-", 0) == "Escaped-1"  # a \uXXXX is kept as a single "?"


def test_metadata_that_is_not_an_object_is_a_warning(cli, tmp_path):
    got = sidecar(cli, meta_folder(tmp_path, '{"Data": {"metadata": 5}}'))
    assert len(got["warnings"]) == 1 and "not an object" in got["warnings"][0] and got["dlc_ep1"] is False


def test_a_data_wrapper_without_metadata_is_a_warning(cli, tmp_path):
    got = sidecar(cli, meta_folder(tmp_path, '{"Data": {"other": 1}, "additionalContentIds": ["EP1"]}'))
    assert len(got["warnings"]) == 1 and "no metadata in Data" in got["warnings"][0] and got["dlc_ep1"] is False


def test_a_file_called_metadata_dot_dot_json_is_not_a_metadata_file(cli, tmp_path):
    folder = make_folder(tmp_path, "ManualSave-1", random_states(2, with_ep1=False))
    (folder / "metadata..json").write_text('{"additionalContentIds": ["EP1"]}', encoding="utf-8")
    got = sidecar(cli, folder)
    assert got["dlc_ep1"] is False and any("no metadata json" in w for w in got["warnings"])
