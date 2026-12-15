"""Zip the mod for installing into a game root: the CET Lua side and the redscript side.

    uv run python scripts/build_mod.py [--plugin] [--diag]

Writes out/completion_tracker_cet.zip with the layouts
  bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/...   (the Lua files; the user's settings.json is never packed)
  r6/scripts/CompletionTracker/*.reds                               (the redscript side)
  red4ext/plugins/CompletionTracker/CompletionTracker.dll           (with --plugin: the optional RED4ext plugin, D9 (b),
                                                                     built first by scripts/build_plugin.ps1 into out/plugin)
  red4ext/plugins/CompletionTracker/THIRD_PARTY_LICENSE-RED4ext.SDK.md   (with --plugin: the SDK's MIT notice)
and out/completion_tracker_report.zip with only the support report script, at the same install path. The script is kept
out of the mod zip (D70 (a), 15 Dec 2026): Nexus quarantined 1.1.2 for carrying it, so it is a separate optional file.
"""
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
SKIP_SUFFIXES = (".json", ".pyc", ".log", ".tsv", ".bat")


def diag_lua(text):
    """diag.lua with its one switch on, for a load-test diagnostic zip (--diag); the committed file stays off."""
    on = text.replace("M.ENABLED = false", "M.ENABLED = true", 1)
    if on == text:
        raise ValueError("diag.lua has no 'M.ENABLED = false' line to switch on")
    return on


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
    return out


def build_report(out_dir=None):
    out_dir = Path(out_dir) if out_dir else ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "completion_tracker_report.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(SRC / REPORT, REPORT)  # top level: it runs from anywhere and asks for the game folder
    return out


if __name__ == "__main__":
    print(build(plugin=PLUGIN_BUILT if "--plugin" in sys.argv[1:] else None, diag="--diag" in sys.argv[1:]))
    print(build_report())
    sys.exit(0)
