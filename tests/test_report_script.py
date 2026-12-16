"""The player-facing support report: mod/completion_tracker/CompletionTracker-report.bat (D56 (a))."""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_mod", os.path.join(ROOT, "scripts", "build_mod.py"))
bm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bm)

NAME = "CompletionTracker-report.bat"
MOD_REL = "bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker"
SRC = os.path.join(ROOT, "mod", "completion_tracker", NAME)
NOTEPAD = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "notepad.exe")

needs_windows = pytest.mark.skipif(sys.platform != "win32", reason="runs a Windows batch file")


def put(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return path


def spam(profile, n=300):
    """Plugin lines that carry the profile path, more than the 80-line cap."""
    return "".join(f"plugin spam {i} from {profile}\\x\n" for i in range(n))


LATE_ERROR = "[error] LATEERRORLINE a plugin failed\n" + "".join(f"quiet line {i}\n" for i in range(100))


def run_report(tmp_path, with_desktop=True, with_exe=True, log_extra=None, elsewhere=None):
    """Fake game tree plus a fake user profile; returns (report text, game root, profile, CompletedProcess).

    elsewhere: None runs the script from our mod folder; "argument" runs it from another folder with the game root as
    its argument; a function (game, tmp_path) -> str runs it from another folder and answers its prompt with that text.
    """
    game = tmp_path / "Game (x86)"  # a space and parentheses, as Steam paths have
    profile = tmp_path / "profile"
    profile.mkdir()
    if with_desktop:
        (profile / "Desktop").mkdir()
    for rel in ("bin/x64/Cyberpunk2077.exe", "bin/x64/winmm.dll", "red4ext/RED4ext.dll",
                "red4ext/plugins/Codeware/Codeware.dll", "bin/x64/plugins/cyber_engine_tweaks.asi"):
        if rel.endswith("Cyberpunk2077.exe") and not with_exe:
            continue
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(NOTEPAD, game / rel)
    put(game / "red4ext/plugins/RedFileSystem/RedFileSystem.dll", b"x")  # a DLL with no version resource
    # RedData and scc.exe are left out on purpose: they must read "missing".
    put(game / "r6/scripts/CompletionTracker/Format.reds", "x")
    put(game / MOD_REL / "init.lua", "x")
    old = put(game / "red4ext/logs/red4ext-2026-12-01-10-00-00.log", "OLD red4ext log\n")
    new = put(game / "red4ext/logs/red4ext-2026-12-14-09-00-00.log",
              "[info] Loaded plugin Codeware 1.21.5 EARLYPLUGINLINE\n"
              + "\n".join(f"red4ext line {i}" for i in range(100)) + "\n"
              + (log_extra(profile) if log_extra else ""))
    os.utime(old, (1_000_000_000, 1_000_000_000))
    os.utime(new, (2_000_000_000, 2_000_000_000))
    put(game / "r6/logs/redscript_old.log", "OLD redscript log\n")
    newest = put(game / "r6/logs/redscript_new.log", f"NEW redscript log, home {profile}\\r6\n")
    os.utime(game / "r6/logs/redscript_old.log", (1_000_000_000, 1_000_000_000))
    os.utime(newest, (2_000_000_000, 2_000_000_000))
    put(game / "bin/x64/plugins/cyber_engine_tweaks/cyber_engine_tweaks.log",
        f"cet line, profile {profile}\\Documents and game {game}\\bin and {os.environ['COMPUTERNAME']} "
        f"by {os.environ['USERNAME']}\n")
    put(game / MOD_REL / "completion_tracker.log", "mod log line\n")
    bat = game / MOD_REL / NAME
    if elsewhere is not None:
        bat = tmp_path / "elsewhere" / NAME
        bat.parent.mkdir()
    shutil.copy(SRC, bat)
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("ONEDRIVE", "ONEDRIVECONSUMER", "ONEDRIVECOMMERCIAL")}
    env["USERPROFILE"] = str(profile)
    args = [str(game)] if elsewhere == "argument" else []
    answers = elsewhere(game, tmp_path).encode("utf-8") if callable(elsewhere) else b""
    # from a file, not a pipe: set /p reads a pipe in one block and drops every line after the first
    put(tmp_path / "answers.txt", answers + b"\r\n")
    with open(tmp_path / "answers.txt", "rb") as stdin:
        r = subprocess.run(["cmd", "/c", str(bat), *args], stdin=stdin, capture_output=True, env=env, timeout=180)
    report = profile / "Desktop" / "CompletionTracker-report.txt"
    fallback = bat.parent / "CompletionTracker-report.txt"
    path = report if report.exists() else fallback
    return (path.read_text(encoding="utf-8", errors="replace") if path.exists() else None), game, profile, r, path


@needs_windows
def test_report_has_every_section_and_is_private(tmp_path):
    text, game, profile, r, path = run_report(tmp_path)
    assert text is not None, r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace")
    assert path.parent == profile / "Desktop"
    ps = ("$v=(Get-Item $env:CT_N).VersionInfo; '{0}.{1}.{2}.{3}' -f $v.FileMajorPart,$v.FileMinorPart,"
          "$v.FileBuildPart,$v.FilePrivatePart")
    parts = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           env={**os.environ, "CT_N": NOTEPAD}).stdout.strip()
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", parts)
    assert re.search(rf"Game exe: Notepad, FileVersion {re.escape(parts)}, ProductVersion \S+", text)
    assert "WinBuild" not in text  # the free-text FileVersion string is not printed
    assert len(re.findall(rf"FileVersion {re.escape(parts)}", text)) >= 5  # exe, winmm, RED4ext, Codeware, CET
    assert re.search(r"RedFileSystem: present, no version info, 1 bytes, modified \d{4}-\d\d-\d\d \d\d:\d\d", text)
    assert not re.search(r"(FileVersion|ProductVersion) *$", text, re.M)  # never a blank version
    assert "Game folder found from: script location" in text
    for section in ("Game exe", "RED4ext", "Codeware", "RedFileSystem", "RedData", "Cyber Engine Tweaks",
                    "redscript", "Our files", "red4ext log", "redscript", "cyber_engine_tweaks.log"):
        assert section in text, section
    assert re.search(r"RedData.*missing", text)
    assert re.search(r"scc\.exe.*missing", text)
    assert re.search(r"init\.lua.*present", text)
    assert re.search(r"count\.lua.*missing", text)
    assert "red4ext line 99" in text and "red4ext line 40" in text and "red4ext line 39" not in text  # last 60
    assert "red4ext-2026-12-14-09-00-00.log" in text and "OLD red4ext log" not in text  # newest by mtime, named
    assert "EARLYPLUGINLINE" in text  # a plugin line outside the tail survives
    assert "NEW redscript log" in text and "OLD redscript log" not in text
    assert "mod log line" in text
    assert "%USERPROFILE%" in text and "<game>" in text
    low = text.lower()
    real_profile = os.environ["USERPROFILE"].lower()
    for secret in (real_profile, str(profile).lower(), str(game).lower(), os.environ["COMPUTERNAME"].lower(),
                   os.environ["USERNAME"].lower()):
        assert secret not in low, secret
    assert "Press any key" in r.stdout.decode(errors="replace")
    # the report is the only thing written to the Desktop (PowerShell itself makes AppData under a fake profile)
    assert os.listdir(profile / "Desktop") == [path.name]


@needs_windows
def test_report_survives_a_missing_game_and_a_missing_desktop(tmp_path):
    text, game, profile, r, path = run_report(tmp_path, with_desktop=False, with_exe=False)
    assert text is not None  # fell back to the script's own folder
    assert path.parent == game / MOD_REL
    assert re.search(r"Game exe.*missing", text)
    assert "Press any key" in r.stdout.decode(errors="replace")


def test_report_zip_holds_the_script_at_its_top_level(tmp_path):
    # D70 (a), 15 Dec 2026: the script left the mod zip (Nexus quarantined 1.1.2 for it) for its own optional download.
    # 15 Dec 2026, the user: the install path was too complicated; the script asks for the game folder instead, so the
    # zip holds it at the top, to extract and run anywhere.
    with zipfile.ZipFile(bm.build_report(tmp_path / "out")) as z:
        assert z.namelist() == [NAME]
        assert z.read(NAME) == open(SRC, "rb").read()


def test_script_names_every_file_the_zip_packs(tmp_path):
    """Drift guard: a file added to the build must be added to the script's own-files check."""
    text = open(SRC, encoding="utf-8").read().lower()
    with zipfile.ZipFile(bm.build(tmp_path / "out")) as z:
        packed = [n for n in z.namelist() if not n.endswith(NAME)]
    packed += [bm.PLUGIN_DEST, bm.SDK_LICENCE_DEST]
    for n in packed:
        assert os.path.basename(n).lower() in text, n


def test_script_has_no_network_commands():
    text = open(SRC, encoding="utf-8").read().lower()
    for word in ("invoke-webrequest", "invoke-restmethod", "curl", "bitsadmin", "iwr", "wget", "start-bitstransfer",
                 "net.webclient", "downloadstring", "downloadfile", "frombase64string", "-encodedcommand", "reg add",
                 "reg import", "set-itemproperty"):
        assert word not in text, word


def test_script_is_plain_ascii_crlf():
    raw = open(SRC, "rb").read()
    raw.decode("ascii")
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")


@needs_windows
def test_plugin_lines_are_capped_at_80_and_redacted(tmp_path):
    text, game, profile, r, path = run_report(tmp_path, log_extra=spam)
    assert text.count("plugin spam") <= 80 + 60  # at most 80 matched lines, plus whatever the 60-line tail holds
    assert text.count("plugin spam") >= 60
    assert str(profile).lower() not in text.lower()


@needs_windows
def test_game_root_argument_overrides_the_walk_up(tmp_path):
    text, game, profile, r, path = run_report(tmp_path, elsewhere="argument")
    assert text is not None, r.stdout.decode(errors="replace")
    assert "Game folder found from: argument" in text
    assert re.search(r"Game exe: Notepad, FileVersion \d+\.\d+\.\d+\.\d+", text)
    assert str(game).lower() not in text.lower()


@needs_windows
def test_late_errors_survive_the_cap(tmp_path):
    # Port session, 14 Dec 2026: a real log had 112 matching lines, so an error after the first 80 was dropped.
    text, game, profile, r, path = run_report(tmp_path, log_extra=lambda p: spam(p) + LATE_ERROR)
    assert "LATEERRORLINE" in text


@needs_windows
def test_a_pasted_game_folder_is_used(tmp_path):
    # 15 Dec 2026, the user: run the script from anywhere, paste the game folder path, and it runs. Explorer's
    # "Copy as path" gives the path in quotes.
    text, game, profile, r, path = run_report(tmp_path, elsewhere=lambda g, t: f'"{g}"\r\n')
    out = r.stdout.decode(errors="replace")
    assert text is not None, out
    assert "Paste your Cyberpunk 2077 game folder" in out
    assert "Game folder found from: pasted path" in text
    assert re.search(r"Game exe: Notepad, FileVersion \d+\.\d+\.\d+\.\d+", text)
    assert re.search(r"init\.lua.*present", text)
    assert str(game).lower() not in text.lower()


@needs_windows
def test_a_wrong_paste_is_asked_again_and_a_path_inside_the_game_works(tmp_path):
    text, game, profile, r, path = run_report(
        tmp_path,
        elsewhere=lambda g, t: f"{t}\\nowhere\r\n{g}\\bin\\x64\\Cyberpunk2077.exe\r\n")
    out = r.stdout.decode(errors="replace")
    assert text is not None, out
    assert "No Cyberpunk2077.exe found" in out
    assert "Game folder found from: pasted path" in text
    assert re.search(r"Game exe: Notepad, FileVersion \d+\.\d+\.\d+\.\d+", text)


def test_the_report_goes_to_the_desktop_windows_shows():
    """A second (work) OneDrive sets %OneDrive% to a folder with no Desktop while the shown Desktop is the personal
    OneDrive one (seen 16 Dec 2026), so the report landed in a Desktop folder Explorer does not show. The script asks
    Windows for the Desktop (the Desktop known folder) and uses it when it lies inside the user profile, which also keeps
    the tests' fake profile from reaching the real Desktop. Static: a test cannot redirect the known folder."""
    bat = open(SRC, encoding="utf-8").read()
    where = bat.index("rem --- Where the report goes.")
    block = bat[where:bat.index('set "OUT=', where)]
    assert "GetFolderPath('Desktop')" in block
    assert "$env:USERPROFILE" in block
    assert block.index("GetFolderPath('Desktop')") > block.index('"%OneDrive%\\Desktop\\"')  # the known folder wins
