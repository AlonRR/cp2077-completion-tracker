"""The diagnostic log (D43): mod/completion_tracker/diag.lua and the lines init, collector and bridge send to it."""

import os

import pytest

from cet_sim import MOD, lua_list, make_sim


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch)
    # the shipped switch is off (test_the_shipped_switch_is_off); these tests run with it on
    lua.execute('require("diag").ENABLED = true')

    class Sim:
        folder = tmp_path
        lua_ = lua
        S_ = S

        def load(self):
            with open(os.path.join(MOD, "init.lua"), encoding="utf-8") as f:
                lua.execute(f.read())
            lua.execute("SIM.handlers.onInit()")

        def ready(self):
            S["pre"] = False
            S["hasPlayer"] = True

        def run(self, s):
            S["run"](s)

        def log(self):
            return [m for m in lua_list(S["log"]) if m.startswith("[CT]")]

        def file(self):
            p = self.folder / "ct_diag.log"
            return p.read_text(encoding="utf-8").splitlines() if p.exists() else []

    return Sim()


def has(lines, *parts):
    return any(all(p in l for p in parts) for l in lines)


def test_lines_are_printed_and_written_to_a_file_at_once(sim):
    sim.load()
    assert has(sim.log(), "onInit")
    # the file already holds them (opened, written and closed per line): no exit flush is waited for
    assert sim.file() == sim.log()
    assert all(l.startswith("[CT] ") for l in sim.file())


def test_the_whole_counting_path_is_logged_in_order(sim):
    sim.load()
    sim.ready()
    sim.run(10)
    lines = sim.file()
    wanted = ["onInit", "in play", "count requested", "walk started", "walk finished", "counted overall",
              "SetSettings ok", "SetCurrent ok", "SetCategory main ok", "Commit ok"]
    at = []
    for w in wanted:
        idx = next((i for i, l in enumerate(lines) if w in l), None)
        assert idx is not None, w
        at.append(idx)
    assert at == sorted(at), list(zip(wanted, at))
    assert has(lines, "CompletionSystem found")


def test_not_in_play_says_why_and_a_heartbeat_shows_the_inputs(sim):
    sim.load()
    sim.run(25)
    assert has(sim.file(), "waiting", "pre=true", "player=false")
    assert sum("alive" in l for l in sim.file()) >= 2  # one per HEARTBEAT seconds
    sim.S_["pre"] = False
    sim.S_["hasPlayer"] = True
    sim.S_["gameT"] = 1234
    sim.run(11)  # a frozen or slow game clock is the first thing a heartbeat must show
    assert has(sim.file(), "alive", "gameT=")
    sim.S_["pre"] = True
    sim.S_["hasPlayer"] = False
    sim.S_["pre"] = False
    sim.S_["hasPlayer"] = True
    sim.run(1)
    assert has(sim.file(), "waiting", "pre=false", "player=true")
    sim.run(10)
    assert has(sim.file(), "in play")


def test_refresh_polls_are_throttled_but_every_true_is_logged(sim):
    sim.load()
    sim.ready()
    sim.run(15)
    polls = [l for l in sim.file() if "TakeRefreshRequest" in l]
    assert 5 <= len(polls) <= 6  # the first five, then one per 30 s
    sim.S_["refresh"] = True
    sim.run(1)
    assert has(sim.file(), "TakeRefreshRequest", "true")
    assert has(sim.file(), "count requested", "journal")


def test_a_missing_system_and_a_failing_call_are_logged(sim):
    sim.S_["hasSystem"] = False
    sim.load()
    sim.ready()
    sim.run(10)
    assert has(sim.file(), "CompletionSystem", "nil")
    assert has(sim.file(), "push skipped")


def test_a_failing_bridge_call_is_logged_with_its_error(sim):
    sim.S_["sc"]["failOn"] = "SetCurrent"
    sim.load()
    sim.ready()
    sim.run(10)
    assert has(sim.file(), "SetCurrent failed", "SetCurrent failed")


def test_the_redscript_ring_is_switched_on_and_drained_into_the_same_file(sim):
    sim.load()
    sim.lua_.execute('SIM.rsDiag = { "RequestRefresh called", "Commit received" }')
    sim.run(1)
    assert "SetDiagEnabled(true)" in lua_list(sim.S_["storeCalls"])
    assert has(sim.file(), "[rs] RequestRefresh called") and has(sim.file(), "[rs] Commit received")


def test_the_redscript_tick_is_asked_for_about_once_a_second_not_every_frame(sim):
    sim.load()
    sim.run(5)  # seconds: 100 frames
    calls = [c for c in lua_list(sim.S_["storeCalls"]) if c == "DiagTick"]
    assert 4 <= len(calls) <= 6


def test_the_redscript_ring_is_drained_before_the_save_is_in_play(sim):
    # the load screen runs at the main menu: nothing may wait for the in-play state
    sim.load()
    sim.lua_.execute('SIM.rsDiag = { "row 1 figures=none" }')
    sim.run(1)
    assert has(sim.file(), "[rs] row 1 figures=none")


def test_one_switch_turns_everything_off(sim):
    sim.lua_.execute('package.loaded["diag"] = nil; require("diag").ENABLED = false')
    sim.load()
    sim.ready()
    sim.run(10)
    assert sim.log() == [] and sim.file() == []
    assert not any("SetDiagEnabled(true)" in c for c in lua_list(sim.S_["storeCalls"]))


# ---- load test 4: menus pause the game clock, so 30 game seconds never pass while the journal is open ----

def commits(sim):
    return [c for c in lua_list(sim.S_["sysCalls"]) if c == "Commit()"]


def test_a_journal_request_counts_without_the_game_clock_moving(sim):
    sim.load()
    sim.ready()
    sim.S_["frozen"] = True   # the player is in a menu from the first seconds: the game clock does not move
    sim.run(5)
    assert commits(sim) == []  # the automatic first count still waits for its 30 game seconds
    sim.S_["refresh"] = True   # the journal opened
    sim.run(3)
    assert len(commits(sim)) == 1
    assert has(sim.file(), "count requested (journal)")
    assert not has(sim.file(), "in play")  # it did not pretend the save was in play


def test_a_journal_request_before_a_player_exists_is_kept_not_lost(sim):
    sim.load()
    sim.S_["refresh"] = True
    sim.run(3)
    assert commits(sim) == []
    assert sim.S_["refresh"] is True   # nobody took the flag: the redscript side still holds it
    sim.ready()
    sim.S_["frozen"] = True
    sim.run(3)
    assert len(commits(sim)) == 1


def test_a_request_during_the_menu_does_not_block_the_later_automatic_count(sim):
    sim.load()
    sim.ready()
    sim.S_["frozen"] = True
    sim.S_["refresh"] = True
    sim.run(3)
    sim.S_["frozen"] = False
    sim.run(10)
    assert has(sim.file(), "in play")
    assert len(commits(sim)) == 2   # the journal's count, then the session's


def test_the_shipped_switch_is_off():
    # the diagnostic log was for load tests 4 and 5 (D43); a release writes no ct_diag.log
    with open(os.path.join(MOD, "diag.lua"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    assert "M.ENABLED = false" in [line.split("--")[0].strip() for line in lines]
