"""The plugin declares the one game build it was built for, so RED4ext skips it on any other build.

RED4ext loads a plugin only when its declared runtime equals the running exe's file version. The SDK (1.1.0) has no
named constant for patch 2.51, so the file version is written out; it is RED4ext 1.32.0's own minimum version
(src/dll/App.cpp, "RED4EXT_V1_RUNTIME_VERSION_2_51").
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME_FILE_VERSION = (3, 0, 88, 65183)  # patch 2.51


def plugin_runtime():
    text = (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")
    m = re.search(r"aInfo->runtime\s*=\s*RED4EXT_V1_FILEVER\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", text)
    assert m, "Main.cpp declares no RED4EXT_V1_FILEVER runtime"
    return tuple(int(g) for g in m.groups())


def test_the_plugin_declares_the_2_51_exe():
    assert plugin_runtime() == GAME_FILE_VERSION
