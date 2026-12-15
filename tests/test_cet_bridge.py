"""mod/completion_tracker/bridge.lua: counts to the redscript CompletionSystem, against the fake system."""

import pytest

from cet_sim import lua_list, make_sim

HARNESS = r"""
Count = require("count")
Bridge = require("bridge")
B = Bridge.new({ log = function(m) print(m) end })
RECS = {
    { hash = 1, path = "quests/main_quest/a", state = "Succeeded", ep1 = false },
    { hash = 2, path = "quests/main_quest/b", state = "Active", ep1 = false },
    { hash = 3, path = "quests/side_quest/c", state = "Failed", ep1 = false },
    { hash = 4, path = "quests/side_quest/d", state = "Succeeded", ep1 = false },
    { hash = 5, path = "quests/side_quest/e", state = "Succeeded", ep1 = false },
    { hash = 6, path = "quests/side_quest/f", state = "Inactive", ep1 = false },
    { hash = 7, path = "ep1/quests/main_quest/p", state = "Succeeded", ep1 = true },
    { hash = 8, path = "ep1/quests/main_quest/q", state = "Active", ep1 = true },
}
function COUNTED(dlc) return Count.count(RECS, { dlc_installed = dlc }) end
DEFAULTS = { show_in_journal = true, show_on_load_screen = true, count_phantom_liberty = true }
"""

CATS = ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"]


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch, after_prelude=HARNESS)
    S["pre"] = False
    return lua, S


def calls(S):
    return lua_list(S["sysCalls"])


def test_push_call_order_and_values(sim):
    lua, S = sim
    assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is True
    assert calls(S) == (
        ["SetSettings(true,true,true,false,false)", "SetCurrent(5,8,1,625)"]
        + [
            "SetCategory(main,1,2,0,500)",
            "SetCategory(side,3,4,1,750)",
            "SetCategory(gigs,0,0,0,-1)",
            "SetCategory(ncpd,0,0,0,-1)",
            "SetCategory(cyberpsycho,0,0,0,-1)",
            "SetCategory(ep1,1,2,0,500)",
            "SetCategory(other,0,0,0,-1)",
            "SetCategory(mods,0,0,0,-1)",
        ]
        + ["Commit()"]
    )


def test_categories_are_sent_in_count_lua_order(sim):
    lua, S = sim
    lua.execute("B:push(COUNTED(true), DEFAULTS)")
    names = [c.split("(")[1].split(",")[0] for c in calls(S) if c.startswith("SetCategory")]
    assert names == CATS
    assert names == lua_list(lua.eval("Count.CATEGORIES"))


def test_pl_not_counted_in_the_total_keeps_its_own_line(sim):
    lua, S = sim
    lua.execute("local s = {}; for k, v in pairs(DEFAULTS) do s[k] = v end; s.count_phantom_liberty = false; "
                "B:push(COUNTED(true), s)")
    c = calls(S)
    assert "SetSettings(true,true,false,false,false)" in c
    assert "SetCurrent(4,6,1,667)" in c  # 5/8 minus the two PL quests: 4 of 6
    assert "SetCategory(ep1,1,2,0,500)" in c


def test_without_the_dlc_the_ep1_line_is_empty(sim):
    lua, S = sim
    lua.execute("B:push(COUNTED(false), DEFAULTS)")
    assert "SetCategory(ep1,0,0,0,-1)" in calls(S)
    assert "SetCurrent(4,6,1,667)" in calls(S)


def test_empty_overall_has_no_percentage(sim):
    lua, S = sim
    lua.execute("B:push(Count.count({}, {}), DEFAULTS)")
    assert "SetCurrent(0,0,0,-1)" in calls(S)


def test_write_save_sidecar_is_its_own_call(sim):
    lua, S = sim
    assert lua.eval("B:writeSidecar()") is True
    assert calls(S) == ["WriteSaveSidecar()"]


def test_the_system_is_looked_up_by_its_full_name(sim):
    lua, S = sim
    lua.execute("B:push(COUNTED(true), DEFAULTS)")
    assert S["lastSystemName"] == "CompletionTracker.CompletionSystem"


def test_missing_system_logs_once_and_returns_false(sim):
    lua, S = sim
    S["hasSystem"] = False
    for _ in range(3):
        assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is False
        assert lua.eval("B:writeSidecar()") is False
        assert lua.eval("B:takeRefreshRequest()") is False
    log = [m for m in lua_list(S["log"]) if "CompletionSystem" in m]
    assert len(log) == 1
    assert calls(S) == []


def test_a_system_that_appears_later_is_used(sim):
    lua, S = sim
    S["hasSystem"] = False
    lua.execute("B:push(COUNTED(true), DEFAULTS)")
    S["hasSystem"] = True
    assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is True
    assert calls(S)[-1] == "Commit()"


def test_a_failing_call_stops_the_sequence_and_logs_once(sim):
    lua, S = sim
    S["sc"]["failOn"] = "SetCategory"
    for _ in range(3):
        assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is False
    assert "Commit()" not in calls(S)
    assert len([m for m in lua_list(S["log"]) if "SetCategory" in m]) == 1


def test_take_refresh_request(sim):
    lua, S = sim
    assert lua.eval("B:takeRefreshRequest()") is False
    S["refresh"] = True
    assert lua.eval("B:takeRefreshRequest()") is True
    assert lua.eval("B:takeRefreshRequest()") is False


def test_set_settings_carries_the_mod_quest_switch(sim):
    lua, S = sim
    lua.execute("local s = {}; for k, v in pairs(DEFAULTS) do s[k] = v end; s.count_mod_quests = true; "
                "B:push(COUNTED(true), s)")
    assert "SetSettings(true,true,true,true,false)" in calls(S)


def test_set_settings_carries_the_vehicle_offers_switch(sim):
    lua, S = sim
    lua.execute("local s = {}; for k, v in pairs(DEFAULTS) do s[k] = v end; s.count_vehicle_offers = true; "
                "B:push(COUNTED(true), s)")
    assert "SetSettings(true,true,true,false,true)" in calls(S)


def test_the_mods_line_is_sent_whatever_the_switch_says(sim):
    lua, S = sim
    lua.execute("local recs = { { hash = 1, path = 'quests/main_quest/a', state = 'Succeeded', ep1 = false },"
                " { hash = 2, path = 'quests/minor_quest/m', state = 'Succeeded', ep1 = false } };"
                "local c = Count.count(recs, { vanilla = { ['quests/main_quest/a'] = true } });"
                "B:push(c, DEFAULTS)")
    c = calls(S)
    assert "SetCategory(mods,1,1,0,1000)" in c and "SetCurrent(1,1,0,1000)" in c
