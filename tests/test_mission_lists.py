"""The mission lists behind the journal's three panels (docs/mission-panels.md): made by the same walk, the same rules and in the
same pass as the figures, so the two can't disagree, and handed over between the figures and Commit."""

import re
from pathlib import Path

import pytest

from cet_sim import lua_list, make_sim

ROOT = Path(__file__).resolve().parent.parent
REDS = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"

HARNESS = r"""
Count = require("count")
Bridge = require("bridge")
B = Bridge.new({ log = function(m) print(m) end })
RECS = {
    { hash = 11, path = "/quests/main_quest/a", state = "Succeeded", ep1 = false },
    { hash = -12, path = "/quests/main_quest/b", state = "Active", ep1 = false },
    { hash = 21, path = "/quests/side_quest/c", state = "Failed", ep1 = false },
    { hash = 22, path = "/quests/side_quest/d", state = "Succeeded", ep1 = false },
    { hash = 23, path = "/quests/side_quest/e", state = "Active", ep1 = false },
    { hash = 24, path = "/quests/side_quest/f", state = "Inactive", ep1 = false },
    { hash = 25, path = "/quests/side_quest/g", state = "Active", ep1 = false },
    { hash = 31, path = "/quests/meta/x", state = "Active", ep1 = false },
    { hash = 32, path = "/quests/vehicle_metaquest/y", state = "Active", ep1 = false },
    { hash = 41, path = "/ep1/quests/main_quest/p", state = "Active", ep1 = true },
}
function COUNTED(dlc) return Count.count(RECS, { dlc_installed = dlc }) end
DEFAULTS = { show_in_journal = true, show_on_load_screen = true, count_phantom_liberty = true }
SYS = Game.GetScriptableSystemsContainer():Get("CompletionTracker.CompletionSystem")
function LISTEN(fails)
    SYS.SetMissions = function(self, name, open, finished, failed)
        SIM.sysCalls[#SIM.sysCalls + 1] = "SetMissions(" .. table.concat({ name, open, finished, failed }, "|") .. ")"
        if fails then error("refused") end
    end
end
"""


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch, after_prelude=HARNESS)
    S["pre"] = False
    return lua, S


def calls(S):
    return lua_list(S["sysCalls"])


def missions(lua, dlc, cat):
    m = lua.eval(f"COUNTED({dlc}).missions.{cat}")
    return [lua_list(m[k]) for k in ("open", "finished", "failed")]


def test_open_finished_and_failed_missions_per_category_in_journal_order(sim):
    lua, _ = sim
    assert missions(lua, "true", "main") == [[-12], [11], []]
    assert missions(lua, "true", "side") == [[23, 25], [22], [21]]
    assert missions(lua, "true", "gigs") == [[], [], []]


def test_what_the_figures_leave_out_is_in_no_list(sim):
    """Containers, vehicle offers, and Phantom Liberty without the DLC: the figures' own rules."""
    lua, _ = sim
    listed = [h for c in lua_list(lua.eval("Count.CATEGORIES")) for part in missions(lua, "false", c) for h in part]
    assert sorted(listed) == [-12, 11, 21, 22, 23, 25]
    assert missions(lua, "true", "ep1") == [[41], [], []]


def test_the_lists_and_the_figures_add_up(sim):
    lua, _ = sim
    for c in lua_list(lua.eval("Count.CATEGORIES")):
        o, f, x = missions(lua, "true", c)
        b = lua.eval(f"COUNTED(true).categories.{c}")
        assert len(f) + len(x) == b["done"] and len(x) == b["failed"]
        assert b["total"] - b["done"] - len(o) == (1 if c == "side" else 0)  # the inactive one: a number, never a name


def test_the_lists_are_sent_after_the_figures_and_before_commit(sim):
    lua, S = sim
    lua.execute("LISTEN(false)")
    assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is True
    c = calls(S)
    sent = [x for x in c if x.startswith("SetMissions")]
    assert len(sent) == 8
    assert "SetMissions(main|-12|11|)" in sent and "SetMissions(side|23,25|22|21)" in sent
    assert "SetMissions(gigs|||)" in sent  # an empty list is sent too: it clears nothing it should keep
    assert c[-1] == "Commit()" and c.index(sent[0]) > max(i for i, x in enumerate(c) if x.startswith("SetCategory"))


def test_a_refused_list_does_not_cost_the_figures(sim):
    lua, S = sim
    lua.execute("LISTEN(true)")
    for _ in range(3):
        assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is True
    assert calls(S)[-1] == "Commit()"
    assert len([m for m in lua_list(S["log"]) if "SetMissions" in m]) == 1


def test_an_older_script_side_without_the_method_gets_the_figures_and_no_noise(sim):
    lua, S = sim
    assert lua.eval("B:push(COUNTED(true), DEFAULTS)") is True
    assert calls(S)[-1] == "Commit()" and not lua_list(S["log"])


def code(name):
    return re.sub(r"//[^\n]*", "", (REDS / name).read_text(encoding="utf-8"))


def test_the_script_side_takes_the_lists_into_the_pending_figures():
    text = code("CompletionSystem.reds")
    m = re.search(r"public func SetMissions\(name: String, open: String, finished: String, failed: String\) \{(.*?)\n  \}", text, re.S)
    assert m and "this.m_pending.missions[i]" in m.group(1)
    fmt = code("Format.reds")
    assert re.search(r"public let missions: array<ref<CTMissions>>;", fmt)
    for part in ("open", "finished", "failed"):
        assert re.search(rf"public let {part}: array<Int32>;", fmt), part


def test_the_method_is_documented_with_its_signature():
    doc = (ROOT / "docs" / "bridge.md").read_text(encoding="utf-8")
    assert "SetMissions(name: String, open: String, finished: String, failed: String)" in doc
