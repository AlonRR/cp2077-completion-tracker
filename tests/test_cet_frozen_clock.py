"""Saves made while the game clock stands still.

In the ending missions, and in the scene after the credits, the clock did not move for over an hour of play (30 Dec 2026).
Saves completed there were never counted, so their Load Game rows had no figures."""

import pytest

from cet_sim import lua_list
from test_cet_init import sim  # noqa: F401  (the fixture)


def sidecars(sim):  # noqa: F811
    return [c for c in lua_list(sim.S_["sysCalls"]) if c.startswith("WriteSaveSidecar")]


def saved(sim):  # noqa: F811
    sim.lua_.execute('SIM.fire("gameuiInGameMenuGameController", "OnSavingComplete", true)')


@pytest.fixture
def frozen(sim):  # noqa: F811
    sim.load()
    sim.ready()
    sim.S_["frozen"] = True
    sim.run(5)
    assert sim.sys() == []  # the automatic first count still waits for the clock
    return sim


def test_a_save_is_counted_and_written_while_the_clock_stands_still(frozen):
    saved(frozen)
    frozen.run(3)
    assert len(sidecars(frozen)) == 1
    assert frozen.sys()[-1].startswith("WriteSaveSidecar")


def test_each_save_gets_its_own_figures_and_none_is_left_waiting(frozen):
    saved(frozen)
    frozen.run(3)
    saved(frozen)
    frozen.run(3)
    assert len(sidecars(frozen)) == 2
    frozen.S_["frozen"] = False
    frozen.run(10)  # the clock moves again: the session's count, no late write for a save already done
    assert len(sidecars(frozen)) == 2


def test_a_save_with_the_journal_open_is_written_too(frozen):
    frozen.S_["refresh"] = True
    saved(frozen)
    frozen.run(3)
    assert len(sidecars(frozen)) == 1


def test_a_save_before_a_player_exists_waits_for_one(sim):  # noqa: F811
    sim.load()
    sim.S_["frozen"] = True
    saved(sim)
    sim.run(3)
    assert sim.sys() == []
    sim.ready()
    sim.run(3)
    assert len(sidecars(sim)) == 1
