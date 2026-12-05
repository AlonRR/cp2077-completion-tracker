import importlib.util
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_mod", os.path.join(ROOT, "scripts", "build_mod.py"))
bm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bm)

PREFIX = "bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/"
LUA = ["init.lua", "count.lua", "collector.lua", "bridge.lua", "settings.lua", "vanilla_quests.lua"]


def test_zip_layout(tmp_path):
    out = bm.build(tmp_path / "out")
    assert out.name == "completion_tracker_cet.zip"
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        for f in LUA:
            assert PREFIX + f in names
            assert z.read(PREFIX + f) == open(os.path.join(ROOT, "mod", "completion_tracker", f), "rb").read()
        assert all(n.startswith((PREFIX, "r6/scripts/CompletionTracker/")) for n in names)


def test_every_lua_file_of_the_mod_is_packed(tmp_path):
    on_disk = sorted(f for f in os.listdir(os.path.join(ROOT, "mod", "completion_tracker")) if f.endswith(".lua"))
    assert on_disk == sorted(LUA)


def test_no_backslashes_settings_or_leftovers(tmp_path):
    out = bm.build(tmp_path / "out")
    with zipfile.ZipFile(out) as z:
        for n in z.namelist():
            assert "\\" not in n
            assert not n.endswith((".json", ".pyc", ".log", ".tsv"))


def test_the_game_folder_is_never_written(tmp_path):
    out = bm.build(tmp_path / "out")
    assert str(out).startswith(str(tmp_path))


def test_redscript_files_are_packed_at_game_root_layout(tmp_path):
    src = os.path.join(ROOT, "mod", "r6", "scripts", "CompletionTracker")
    on_disk = sorted(f for f in os.listdir(src) if f.endswith(".reds"))
    assert on_disk, "no .reds files"
    with zipfile.ZipFile(bm.build(tmp_path / "out")) as z:
        for f in on_disk:
            n = "r6/scripts/CompletionTracker/" + f
            assert z.read(n) == open(os.path.join(src, f), "rb").read()


PLUGIN_PATH = "red4ext/plugins/CompletionTracker/CompletionTracker.dll"


def test_the_plugin_is_packed_only_when_given(tmp_path):
    with zipfile.ZipFile(bm.build(tmp_path / "a")) as z:
        assert not [n for n in z.namelist() if n.startswith("red4ext/")]
    dll = tmp_path / "CompletionTracker.dll"
    dll.write_bytes(b"MZ-stand-in")
    with zipfile.ZipFile(bm.build(tmp_path / "b", plugin=dll)) as z:
        assert z.read(PLUGIN_PATH) == b"MZ-stand-in"
        assert [n for n in z.namelist() if n.startswith("red4ext/")] == [PLUGIN_PATH]


def test_a_missing_plugin_file_is_an_error_not_a_silent_omission(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        bm.build(tmp_path / "out", plugin=tmp_path / "absent.dll")
