"""The plugin is built on one exact RED4ext.SDK commit and uses the handler type that commit defines.

Game 2.51 needs the SDK's PR 241 (docs/research/game-2.51-and-modio.md, "Plugin 1.2.1"). The PR is open and its head
may move or revert the handler signature, so the build pins the commit, not the PR. These checks read text only: they
run without the SDK clone or Visual Studio.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINNED_SDK = "b7dcc7406965258dcf65539e6a753c4b910b94e6"


def build_script():
    return (ROOT / "scripts" / "build_plugin.ps1").read_text(encoding="utf-8")


def main_cpp():
    return (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")


def test_the_build_script_pins_the_pr_241_commit():
    m = re.search(r"^\$SdkCommit = '([0-9a-f]{40})'", build_script(), re.M)
    assert m, "build_plugin.ps1 has no $SdkCommit"
    assert m.group(1) == PINNED_SDK


def test_the_handlers_take_the_type_pointer_the_pinned_sdk_defines():
    # At the pin, NativeFunction<T> is void(*)(IScriptable*, CStackFrame*, T, const rtti::IType*); the old last
    # parameter was int64_t. A handler with the old type does not compile against Register.
    text = main_cpp()
    handlers = re.findall(r"^void (PluginVersion|RequestScan|TakeResult)\(([^)]*)\)", text, re.M)
    assert [h[0] for h in handlers] == ["PluginVersion", "RequestScan", "TakeResult"]
    for name, params in handlers:
        assert params.rstrip().endswith("const RED4ext::rtti::IType*"), (name, params)


def test_register_takes_a_native_function():
    text = main_cpp()
    assert "RED4ext::NativeFunction<T> fn" in text
    assert "ScriptingFunction_t" not in text, "deprecated alias in the pinned SDK"
