"""Zip the mod for installing into a game root: the CET Lua side and the redscript side.

    uv run python scripts/build_mod.py [--plugin] [--diag]
    uv run python scripts/build_mod.py --check ZIP [ZIP ...]     (only looks for a user folder, in any finished zip)

Writes out/completion_tracker_cet.zip with the layouts
  bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/...   (the Lua files; the user's settings.json is never packed)
  r6/scripts/CompletionTracker/*.reds                               (the redscript side)
  red4ext/plugins/CompletionTracker/CompletionTracker.dll           (with --plugin: the optional RED4ext plugin, D9 (b),
                                                                     built first by scripts/build_plugin.ps1 into out/plugin)
  red4ext/plugins/CompletionTracker/THIRD_PARTY_LICENSE-RED4ext.SDK.md   (with --plugin: the SDK's MIT notice)
and out/completion_tracker_report.zip with only the support report script, at the same install path. The script is kept
out of the mod zip (D70 (a), 15 Dec 2026): Nexus quarantined 1.1.2 for carrying it, so it is a separate optional file.

A zip in which any file names a user's home folder is refused and removed: the push gate reads what git pushes, not what is
uploaded, and every plugin up to 1.2.2 went out with such a path (1 Jan 2027).
"""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "mod" / "completion_tracker"
DEST = "bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker"
REDS_SRC = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"
REDS_DEST = "r6/scripts/CompletionTracker"
PLUGIN_BUILT = ROOT / "out" / "plugin" / "CompletionTracker.dll"
PLUGIN_DEST = "red4ext/plugins/CompletionTracker/CompletionTracker.dll"
# The DLL holds RED4ext.SDK header code (MIT), so its notice ships beside it. Copied from the SDK clone (gitignored) at build
# time, never tracked here: the notice names its author.
SDK_LICENCE = ROOT / "out" / "third_party" / "red4ext-sdk" / "LICENSE.md"
SDK_LICENCE_DEST = "red4ext/plugins/CompletionTracker/THIRD_PARTY_LICENSE-RED4ext.SDK.md"
REPORT = "CompletionTracker-report.bat"
# A profile path in its Windows, MSYS and Linux forms, as the push gate has them; a <placeholder> or a web address is none.
USER_FOLDER = re.compile(
    rb"[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9]|(?<![\w.-])/[A-Za-z]/Users/[A-Za-z]|(?<![\w.-])/home/[A-Za-z][\w.-]*/", re.I)
SKIP_SUFFIXES = (".json", ".pyc", ".log", ".tsv", ".bat")


def diag_lua(text):
    """diag.lua with its one switch on, for a load-test diagnostic zip (--diag); the committed file stays off."""
    on = text.replace("M.ENABLED = false", "M.ENABLED = true", 1)
    if on == text:
        raise ValueError("diag.lua has no 'M.ENABLED = false' line to switch on")
    return on


def user_folders(path):
    """The files in a zip that name a user's home folder, in plain or UTF-16 text (read by dropping its NULs)."""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    return [n for n, data in files.items() if USER_FOLDER.search(data) or USER_FOLDER.search(data.replace(b"\0", b""))]


def refuse_user_folders(path):
    bad = user_folders(path)
    if bad:
        Path(path).unlink()
        raise ValueError(f"a user folder is named in {', '.join(bad)}: {Path(path).name} was not kept")


def add_cet_file(z, f, diag):
    name = f"{DEST}/{f.relative_to(SRC).as_posix()}"
    if diag and f.name == "diag.lua":
        z.writestr(name, diag_lua(f.read_text(encoding="utf-8")))
    else:
        z.write(f, name)


def build(out_dir=None, plugin=None, sdk_licence=SDK_LICENCE, diag=False):
    if plugin is not None and not Path(plugin).is_file():
        raise FileNotFoundError(f"no plugin DLL at {plugin}: run scripts/build_plugin.ps1 first")
    if plugin is not None and not Path(sdk_licence).is_file():
        raise FileNotFoundError(f"no RED4ext.SDK licence at {sdk_licence}: the plugin cannot ship without it")
    out_dir = Path(out_dir) if out_dir else ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "completion_tracker_cet.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in SRC.rglob("*") if p.is_file() and not p.name.endswith(SKIP_SUFFIXES)):
            add_cet_file(z, f, diag)
        for f in sorted(REDS_SRC.glob("*.reds")):
            z.write(f, f"{REDS_DEST}/{f.name}")
        if plugin is not None:
            z.write(plugin, PLUGIN_DEST)
            z.write(sdk_licence, SDK_LICENCE_DEST)
    refuse_user_folders(out)
    return out


def build_report(out_dir=None):
    out_dir = Path(out_dir) if out_dir else ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "completion_tracker_report.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(SRC / REPORT, REPORT)  # top level: it runs from anywhere and asks for the game folder
    refuse_user_folders(out)
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        found = {p: user_folders(p) for p in sys.argv[2:]}
        for p, names in found.items():
            print(f"{p}: {'user folder in ' + ', '.join(names) if names else 'clean'}")
        sys.exit(1 if any(found.values()) or not found else 0)
    print(build(plugin=PLUGIN_BUILT if "--plugin" in sys.argv[1:] else None, diag="--diag" in sys.argv[1:]))
    print(build_report())
    sys.exit(0)
