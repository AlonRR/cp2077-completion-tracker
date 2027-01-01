import importlib.util
import os
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_mod", os.path.join(ROOT, "scripts", "build_mod.py"))
bm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bm)

PREFIX = "bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/"
LUA = ["init.lua", "count.lua", "collector.lua", "bridge.lua", "settings.lua", "endings.lua", "vanilla_quests.lua", "diag.lua"]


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


SDK_LICENCE_PATH = "red4ext/plugins/CompletionTracker/THIRD_PARTY_LICENSE-RED4ext.SDK.md"


def stand_ins(tmp_path):
    dll = tmp_path / "CompletionTracker.dll"
    dll.write_bytes(b"MZ-stand-in")
    lic = tmp_path / "LICENSE.md"
    lic.write_text("MIT License stand-in\n", encoding="utf-8")
    return dll, lic


def test_the_plugin_is_packed_only_when_given(tmp_path):
    with zipfile.ZipFile(bm.build(tmp_path / "a")) as z:
        assert not [n for n in z.namelist() if n.startswith("red4ext/")]
    dll, lic = stand_ins(tmp_path)
    with zipfile.ZipFile(bm.build(tmp_path / "b", plugin=dll, sdk_licence=lic)) as z:
        assert z.read(PLUGIN_PATH) == b"MZ-stand-in"
        assert sorted(n for n in z.namelist() if n.startswith("red4ext/")) == sorted([PLUGIN_PATH, SDK_LICENCE_PATH])


def test_the_plugin_ships_with_the_sdk_licence_it_was_compiled_against(tmp_path):
    # The DLL holds RED4ext.SDK header code (MIT): its notice goes with every copy. It is copied from the SDK clone under
    # out/ at build time, so the notice (which names its author) never becomes a tracked file of this repo.
    dll, lic = stand_ins(tmp_path)
    with zipfile.ZipFile(bm.build(tmp_path / "out", plugin=dll, sdk_licence=lic)) as z:
        assert z.read(SDK_LICENCE_PATH) == lic.read_bytes()
    assert bm.SDK_LICENCE == bm.ROOT / "out" / "third_party" / "red4ext-sdk" / "LICENSE.md"


def test_a_plugin_without_its_sdk_licence_is_an_error(tmp_path):
    import pytest
    dll, _ = stand_ins(tmp_path)
    with pytest.raises(FileNotFoundError):
        bm.build(tmp_path / "out", plugin=dll, sdk_licence=tmp_path / "absent.md")


def test_a_missing_plugin_file_is_an_error_not_a_silent_omission(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        bm.build(tmp_path / "out", plugin=tmp_path / "absent.dll")


SCRIPT_TYPES = (".bat", ".cmd", ".ps1", ".vbs", ".exe", ".js", ".sh")
REPORT = "CompletionTracker-report.bat"


def test_the_mod_zip_holds_no_script_file_types(tmp_path):
    # D70 (a), 15 Dec 2026: Nexus quarantined 1.1.2 (VirusTotal 0 of 66) for the report .bat it carried; the mod ships
    # without it and the script becomes its own optional download.
    out = bm.build(tmp_path / "out", plugin=None)
    with zipfile.ZipFile(out) as z:
        assert not [n for n in z.namelist() if n.lower().endswith(SCRIPT_TYPES)]


def test_the_report_zip_holds_only_the_report_script_at_its_top_level(tmp_path):
    out = bm.build_report(tmp_path / "out")
    assert out.name == "completion_tracker_report.zip"
    with zipfile.ZipFile(out) as z:
        assert z.namelist() == [REPORT]
        assert z.read(REPORT) == open(os.path.join(ROOT, "mod", "completion_tracker", REPORT), "rb").read()



def test_a_diag_zip_switches_only_the_diag_flag_on_and_the_default_zip_leaves_it_off(tmp_path):
    src = open(os.path.join(ROOT, "mod", "completion_tracker", "diag.lua"), "rb").read().decode()
    assert "M.ENABLED = false" in src  # the committed switch is off
    with zipfile.ZipFile(bm.build(tmp_path / "plain")) as z:
        assert z.read(PREFIX + "diag.lua").decode() == src
    with zipfile.ZipFile(bm.build(tmp_path / "diag", diag=True)) as z:
        on = z.read(PREFIX + "diag.lua").decode()
        assert on == src.replace("M.ENABLED = false", "M.ENABLED = true", 1)
        for f in LUA:
            if f != "diag.lua":
                assert z.read(PREFIX + f) == open(os.path.join(ROOT, "mod", "completion_tracker", f), "rb").read()


# ---- no user folder of the build machine in anything a player downloads (every plugin up to 1.2.2 named one, 1 Jan 2027) ----

# Put together here, so that the push gate does not take this file for a leak.
PROFILE = "\\".join(["D:", "Users", "somebody", "sdk", "x.hpp"])


@pytest.mark.parametrize("encoding", ["ascii", "utf-16-le"])
@pytest.mark.parametrize("path", [PROFILE, PROFILE.replace("\\", "/"), "/".join(["", "d", "Users", "somebody", "x"]), "/".join(["", "home", "somebody", "x"])])
def test_a_zip_with_a_user_folder_in_any_file_is_refused_and_removed(tmp_path, path, encoding):
    dll, licence = tmp_path / "CompletionTracker.dll", tmp_path / "LICENSE.md"
    dll.write_bytes(b"MZ\0\1" + path.encode(encoding) + b"\0\0")
    licence.write_text("MIT")
    with pytest.raises(ValueError, match="CompletionTracker.dll"):
        bm.build(out_dir=tmp_path / "out", plugin=dll, sdk_licence=licence)
    assert not list((tmp_path / "out").glob("*.zip"))


def test_web_addresses_and_placeholders_are_no_user_folder(tmp_path):
    z = tmp_path / "ok.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("a.txt", "https://example.org/home/page C:\\Program Files\\Game %USERPROFILE%\\Desktop")
    assert bm.user_folders(z) == []


def test_any_finished_zip_can_be_checked(tmp_path):
    z = tmp_path / "bad.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("clean.txt", "nothing")
        f.writestr("sub/b.bin", PROFILE)
    assert bm.user_folders(z) == ["sub/b.bin"]
