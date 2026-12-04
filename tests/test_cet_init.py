"""mod/completion_tracker/init.lua, the CET entry, against the simulated game: collection, counting, bridge, hooks, settings."""

import json
import os

import pytest

from cet_sim import MOD, lua_list, make_sim

CATS = ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other"]


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch)

    class Sim:
        folder = tmp_path
        lua_ = lua
        S_ = S

        def load(self, native=False):
            if native:
                lua.execute("SIM.installNativeSettings()")
            with open(os.path.join(MOD, "init.lua"), encoding="utf-8") as f:
                lua.execute(f.read())
            lua.execute("SIM.handlers.onInit()")

        def ready(self):
            S["pre"] = False
            S["hasPlayer"] = True

        def run(self, s):
            S["run"](s)

        def sys(self):
            return lua_list(S["sysCalls"])

        def clear(self):
            lua.execute("SIM.sysCalls = {}")

        def log(self):
            return lua_list(S["log"])

        def calls(self):
            return lua_list(S["calls"])

    return Sim()


def test_first_walk_pushes_counts_then_commit_and_no_sidecar(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    s = sim.sys()
    assert s[0] == "SetSettings(true,true,true)"
    # 9 quests: main 1/2 (q001 active), side 1+0/2 ... overall counts come from count.lua; check shape and order
    assert s[1].startswith("SetCurrent(")
    assert [c.split("(")[1].split(",")[0] for c in s if c.startswith("SetCategory")] == CATS
    assert s[-1] == "Commit()"
    assert "WriteSaveSidecar()" not in s


def test_counts_are_those_of_count_lua(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    s = sim.sys()
    # done: q002, sq010, sts(failed), ma(ncpd), q301 = 5 of 9; failed 1
    assert "SetCurrent(5,9,1,556)" in s
    assert "SetCategory(ep1,1,2,0,500)" in s
    assert "SetCategory(main,1,2,0,500)" in s


def test_save_complete_recollects_pushes_then_writes_the_sidecar_last(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    sim.clear()
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')
    sim.run(5)
    s = sim.sys()
    assert s[0] == "SetSettings(true,true,true)" and "Commit()" in s
    assert s[-2:] == ["Commit()", "WriteSaveSidecar()"]
    assert s.count("WriteSaveSidecar()") == 1


def test_save_complete_with_success_as_first_argument(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    sim.clear()
    sim.lua_.execute('SIM.hooks["before:gameuiInGameMenuGameController.OnSavingComplete"](true, true)')
    sim.run(5)
    assert sim.sys()[-1] == "WriteSaveSidecar()"


def test_failed_save_does_nothing(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    sim.clear()
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", false)')
    sim.run(5)
    assert sim.sys() == []


def test_the_sidecar_waits_for_the_walk_started_after_the_save(sim):
    sim.load()
    sim.ready()
    sim.lua_.execute(
        "local l = {}\n"
        + "".join(f'l[#l+1] = {{ path = "quests/side_quest/bulk{i}", type = "SideQuest", state = "Succeeded" }}\n'
                  for i in range(700))
        + "SIM.build(l)")
    sim.run(5)  # the session walk is under way
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')
    sim.run(30)
    s = sim.sys()
    assert s.count("WriteSaveSidecar()") == 1
    assert s[-1] == "WriteSaveSidecar()" and s[-2] == "Commit()"
    assert s.count("Commit()") == 2  # the walk under way, then the one for the save


def test_redscript_refresh_request_recollects_without_sidecar(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    sim.clear()
    sim.S_["refresh"] = True
    sim.run(3)
    s = sim.sys()
    assert s[-1] == "Commit()" and "WriteSaveSidecar()" not in s


def test_settings_change_recollects_and_persists(sim):
    sim.load(native=True)
    sim.ready()
    sim.run(10)
    sim.clear()
    sim.S_["nsCallbacks"]["Count Phantom Liberty in the total"](False)
    sim.run(3)
    s = sim.sys()
    assert s[0] == "SetSettings(true,true,false)"
    assert "SetCurrent(4,7,1,571)" in s  # PL left out of the total: 4 of 7
    assert json.loads((sim.folder / "settings.json").read_text())["count_phantom_liberty"] is False


def test_saved_settings_are_loaded_at_start(sim):
    (sim.folder / "settings.json").write_text('{"show_in_journal": false, "show_on_load_screen": true, '
                                              '"count_phantom_liberty": true}')
    sim.load()
    sim.ready()
    sim.run(10)
    assert sim.sys()[0] == "SetSettings(false,true,true)"


def test_defaults_apply_silently_without_native_settings(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    assert sim.sys()[0] == "SetSettings(true,true,true)"
    assert sim.log() == []


def test_missing_system_logs_once_and_does_not_spam(sim):
    sim.S_["hasSystem"] = False
    sim.load()
    sim.ready()
    sim.run(10)
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')
    sim.run(10)
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')
    sim.run(10)
    assert len([m for m in sim.log() if "CompletionSystem" in m]) == 1
    assert sim.sys() == []


def test_read_only_no_state_changing_journal_calls(sim):
    sim.load(native=True)
    sim.ready()
    sim.run(10)
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')
    sim.run(10)
    assert sim.calls()
    assert not [c for c in sim.calls() if c.startswith("MUTATE")]


def test_nothing_is_called_before_a_save_is_in_play(sim):
    sim.load()
    sim.run(5)
    assert sim.sys() == []
    assert not [c for c in sim.calls() if c.startswith("jm:")]


def test_no_error_when_the_journal_is_empty(sim):
    sim.lua_.execute("SIM.build({})")
    sim.load()
    sim.ready()
    sim.run(10)
    assert sim.sys() == []  # no counts to show: nothing pushed
    assert len(sim.log()) == 1
