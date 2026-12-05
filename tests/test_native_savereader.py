"""native/savereader (the C++ port of tracker/save_container.py + tracker/save_journal.py for the D9 (b) plugin).

Built here with the host's g++ (our own code only, no third-party sources) into a small CLI that prints one
"hash<TAB>state" line per journal entry, or "ERROR<TAB><message>" and exit 1. Every case is checked against the Python
reader, which stays the reference: the two must agree entry for entry.
"""

import os
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.synth_save import journal_payload, make_save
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
    sources = [str(SRC / "savereader.cpp"), str(SRC / "savereader_cli.cpp")]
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
