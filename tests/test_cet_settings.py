"""mod/completion_tracker/settings.lua: defaults, the json file in the mod folder, the Native Settings UI entry."""

import json

import pytest

from cet_sim import lua_list, make_sim

HARNESS = r"""
Settings = require("settings")
CHANGES = {}
"""


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch, after_prelude=HARNESS)
    return lua, S, tmp_path


def test_defaults_when_there_is_no_file(sim):
    lua, S, folder = sim
    lua.execute("ST = Settings.new(); ST:load()")
    assert lua.eval("ST:get('show_in_journal')") is True
    assert lua.eval("ST:get('show_on_load_screen')") is True
    assert lua.eval("ST:get('count_phantom_liberty')") is True
    assert not list(folder.iterdir())  # loading writes nothing


def test_set_persists_and_reloads(sim):
    lua, S, folder = sim
    lua.execute("ST = Settings.new(); ST:load(); ST:set('count_phantom_liberty', false)")
    data = json.loads((folder / "settings.json").read_text())
    assert data == {"count_phantom_liberty": False, "show_in_journal": True, "show_on_load_screen": True}
    lua.execute("ST2 = Settings.new(); ST2:load()")
    assert lua.eval("ST2:get('count_phantom_liberty')") is False
    assert lua.eval("ST2:get('show_in_journal')") is True


def test_malformed_or_unknown_content_falls_back_to_defaults(sim):
    lua, S, folder = sim
    (folder / "settings.json").write_text('{"show_in_journal": "yes", "bogus": false, "count_phantom_liberty": fal')
    lua.execute("ST = Settings.new(); ST:load()")
    assert lua.eval("ST:get('show_in_journal')") is True
    assert lua.eval("ST:get('count_phantom_liberty')") is True
    assert lua.eval("ST:get('bogus')") is None


def test_file_is_a_relative_name_in_the_mod_folder(sim):
    lua, S, folder = sim
    path = lua.eval("Settings.FILE")
    assert path == "settings.json"


def test_an_unwritable_file_does_not_raise(sim):
    lua, S, folder = sim
    (folder / "settings.json").mkdir()  # a directory in the way
    lua.execute("ST = Settings.new(); ST:load(); ST:set('show_in_journal', false)")
    assert lua.eval("ST:get('show_in_journal')") is False  # in memory still


def test_no_native_settings_is_silent(sim):
    lua, S, folder = sim
    lua.execute("ST = Settings.new(); ST:load()")
    assert lua.eval("ST:registerUI(function() end)") is False
    assert lua_list(S["log"]) == []


def test_native_settings_entry(sim):
    lua, S, folder = sim
    lua.execute("SIM.installNativeSettings(); ST = Settings.new(); ST:load()")
    assert lua.eval("ST:registerUI(function(k, v) CHANGES[#CHANGES + 1] = k .. '=' .. tostring(v) end)") is True
    ns = lua_list(S["nsCalls"])
    assert ns[0].startswith("addTab(") and "Completion Tracker" in ns[0]
    switches = [c for c in ns if c.startswith("addSwitch(")]
    assert len(switches) == 3
    assert any("Show in journal" in c and c.endswith("|true|true)") for c in switches)
    assert any("Show on load screen" in c for c in switches)
    assert any("Count Phantom Liberty in the total" in c and c.endswith("|true|true)") for c in switches)


def test_switch_callback_stores_and_notifies(sim):
    lua, S, folder = sim
    lua.execute("SIM.installNativeSettings(); ST = Settings.new(); ST:load()\n"
                "ST:registerUI(function(k, v) CHANGES[#CHANGES + 1] = k .. '=' .. tostring(v) end)")
    S["nsCallbacks"]["Count Phantom Liberty in the total"](False)
    assert lua.eval("ST:get('count_phantom_liberty')") is False
    assert json.loads((folder / "settings.json").read_text())["count_phantom_liberty"] is False
    assert lua_list(lua.eval("CHANGES")) == ["count_phantom_liberty=false"]


def test_registering_twice_adds_the_tab_once(sim):
    lua, S, folder = sim
    lua.execute("SIM.installNativeSettings(); ST = Settings.new(); ST:load()")
    assert lua.eval("ST:registerUI(function() end)") is True
    assert lua.eval("ST:registerUI(function() end)") is True
    assert len([c for c in lua_list(S["nsCalls"]) if c.startswith("addTab(")]) == 1
