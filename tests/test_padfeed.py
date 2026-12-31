"""The pretend controller for tests in the game (native/padfeed, scripts/pad_press.ps1), tried on a small program that reads
controllers through the same import as the game. The tool is for tests only, so it must never reach a release zip.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "native" / "padfeed"
GXX = shutil.which("g++")
PWSH = shutil.which("pwsh")
needs_windows = pytest.mark.skipif(os.name != "nt" or GXX is None or PWSH is None, reason="needs Windows, g++ and pwsh")


def build(out, *args):
    r = subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-static", "-o", str(out), *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("padfeed")
    build(d / "host.exe", str(SRC / "host.cpp"), "-lxinput9_1_0")
    build(d / "padfeed.dll", "-shared", "-Wno-cast-function-type", "-DPADFEED_NO_RED4EXT", str(SRC / "padfeed.cpp"))
    return d


def press(*args):
    return subprocess.run([PWSH, "-NoProfile", "-File", str(ROOT / "scripts" / "pad_press.ps1"), *args],
                          capture_output=True, text=True, timeout=60)


@pytest.fixture
def host(built):
    """The program with the plugin in it, once it has read the controller for the first time."""
    p = subprocess.Popen([str(built / "host.exe"), str(built / "padfeed.dll"), "12000"], stdout=subprocess.PIPE, text=True)
    head = [p.stdout.readline().strip() for _ in range(4)]
    yield p, head
    p.kill()
    p.wait()


def test_the_game_folder_gets_no_other_file_than_the_log():
    text = (SRC / "padfeed.cpp").read_text(encoding="utf-8")
    assert text.count("fopen") == 1
    assert "CreateFileW" not in text
    assert "CreateFileA" not in text


def pads(lines):
    """(buttons, left trigger, right trigger) at each change, and the packet numbers beside them."""
    rows = [x.split() for x in lines if x.startswith("pad ")]
    return [(r[2], int(r[3]), int(r[4])) for r in rows], [int(r[5]) for r in rows]


@needs_windows
def test_until_it_is_switched_on_real_controllers_come_through(built):
    bare = subprocess.run([str(built / "host.exe"), "-", "50"], capture_output=True, text=True)
    with_it = subprocess.run([str(built / "host.exe"), str(built / "padfeed.dll"), "50"], capture_output=True, text=True)
    assert (bare.returncode, with_it.returncode) == (0, 0)
    assert with_it.stdout.splitlines()[:-1] == bare.stdout.splitlines()
    assert with_it.stdout.splitlines()[-1].startswith("stopped ")


@needs_windows
def test_presses_arrive_one_by_one_and_are_let_go(host):
    p, head = host
    assert head[3].startswith("pad ")
    unplugged = "pad 1167" in head[3]
    r = press("-Press", "Down,A,LT,RT,B", "-GapMs", "100")
    assert r.returncode == 0, r.stdout + r.stderr
    off = press("-Off")
    assert off.returncode == 0, off.stdout + off.stderr
    rest, _ = p.communicate(timeout=20)
    seen, packets = pads([x for x in rest.splitlines() if x.startswith("pad 0 ")])
    idle = ("0000", 0, 0)
    if unplugged:
        assert rest.splitlines()[-2].startswith("pad 1167 ")  # switched off: nothing is plugged in again
    assert seen[:11] == [idle, ("0002", 0, 0), idle, ("1000", 0, 0), idle, ("0000", 255, 0), idle, ("0000", 0, 255), idle, ("2000", 0, 0), idle]
    assert packets[:11] == sorted(set(packets[:11]))
    assert rest.splitlines()[-1].startswith("stopped ")


@needs_windows
def test_the_log_names_what_was_hooked(built):
    subprocess.run([str(built / "host.exe"), str(built / "padfeed.dll"), "50"], capture_output=True, text=True, check=True)
    lines = (built / "CtPadFeed.log").read_text().splitlines()
    assert [x.split("+")[0].lower() for x in lines] == [
        "import before: xinput9_1_0.dll", "import after: padfeed.dll", "import at the end: padfeed.dll"]


@needs_windows
def test_a_press_ends_by_itself_when_the_script_dies(host):
    p, _ = host
    script = subprocess.Popen([PWSH, "-NoProfile", "-File", str(ROOT / "scripts" / "pad_press.ps1"), "-Press", "A", "-GapMs", "9000"])
    rows = []
    while not rows or " 1000 " not in rows[-1]:
        rows.append(p.stdout.readline())
        assert rows[-1], rows
    script.kill()
    script.wait()
    assert p.stdout.readline().startswith("pad 0 0000 ")


@needs_windows
def test_the_script_says_when_there_is_no_controller():
    r = press("-Press", "A")
    assert r.returncode == 2
    assert "not running with CtPadFeed" in r.stdout


@needs_windows
def test_an_unknown_button_is_refused_before_anything_is_pressed(host):
    p, _ = host
    r = press("-Press", "A,Jump")
    assert r.returncode == 2
    assert "Jump" in r.stdout
    p.kill()
    rest, _ = p.communicate()
    assert pads(rest.splitlines())[0] == []


def test_no_zip_builder_knows_the_tool():
    for name in ("build_mod.py", "build_modio_vanilla.py", "build_vanilla.py"):
        text = (ROOT / "scripts" / name).read_text(encoding="utf-8").lower()
        assert "padfeed" not in text, name
