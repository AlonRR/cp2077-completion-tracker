"""mod/completion_tracker/collector.lua against the simulated game (tests/cet_sim.py)."""

import pytest

from pathlib import Path

from cet_sim import MOD, lua_list, make_sim

MOD_DIR = Path(MOD)

HARNESS = r"""
Coll = require("collector")
SIM.done = {}
C = Coll.new({ onDone = function(r) SIM.done[#SIM.done + 1] = r; SIM.events[#SIM.events + 1] = "done" end,
               log = function(m) print(m) end })
SIM.handlers.onUpdate = function(dt) C:update() end
function SIM.recs(i)
    local out = {}
    for _, r in ipairs(SIM.done[i].records) do
        out[#out + 1] = table.concat({ r.path, r.type, r.state, tostring(r.ep1), tostring(r.hash) }, "|")
    end
    table.sort(out)
    return table.concat(out, "\n")
end
"""


class Sim:
    def __init__(self, lua, S):
        self.lua_ = lua
        self.S_ = S

    def ready(self):
        self.S_["pre"] = False
        self.S_["hasPlayer"] = True

    def run(self, s):
        self.S_["run"](s)

    def request(self, reason="test"):
        self.lua_.eval("C")["request"](self.lua_.eval("C"), reason)

    def done(self):
        return int(self.lua_.eval("#SIM.done"))

    def recs(self, i=1):
        return self.S_["recs"](i).split("\n") if self.S_["recs"](i) else []

    def result(self, i=1):
        return self.lua_.eval(f"SIM.done[{i}]")

    def calls(self):
        return lua_list(self.S_["calls"])

    def events(self):
        return lua_list(self.S_["events"])

    def log(self):
        return lua_list(self.S_["log"])

    def sc(self, **kw):
        for k, v in kw.items():
            self.S_["sc"][k] = v


@pytest.fixture
def sim(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch, after_prelude=HARNESS)
    return Sim(lua, S)


def test_nothing_is_read_before_a_save_is_in_play(sim):
    sim.request()
    sim.run(5)
    sim.S_["pre"] = False  # out of pre-game, still no player
    sim.run(5)
    assert sim.done() == 0
    assert not any(c.startswith("jm:") for c in sim.calls())


def test_waits_for_the_game_clock_to_move(sim):
    sim.S_["pre"] = False
    sim.S_["hasPlayer"] = True
    sim.request()
    sim.run(0.5)  # 4 game seconds: a loading screen, not play
    assert sim.done() == 0
    sim.run(10)
    assert sim.done() == 1


def test_a_save_coming_into_play_is_collected_without_a_request(sim):
    sim.ready()
    sim.run(10)
    assert sim.done() == 1


def test_records_have_path_type_state_ep1_hash(sim):
    sim.ready()
    sim.run(10)
    recs = sim.recs()
    assert len(recs) == 9
    by_path = {r.split("|")[0]: r.split("|") for r in recs}
    assert by_path["quests/main_quest/q001_main"][1:4] == ["MainQuest", "Active", "false"]
    assert by_path["quests/street_stories/watson/lch/sts_wat_lch_01"][1:4] == ["StreetStory", "Failed", "false"]
    assert by_path["ep1/quests/main_quest/q301_pl"][1:4] == ["MainQuest", "Succeeded", "true"]
    assert all(r.split("|")[4].isdigit() for r in recs)


def test_walk_reaches_inactive_quests_with_all_four_filter_bits(sim):
    sim.ready()
    sim.run(10)
    assert any(r.startswith("quests/minor_quest/mq002_minor|MinorQuest|Inactive") for r in sim.recs())
    f = sim.S_["childFilter"]
    assert all(f[k] is True for k in ("inactive", "active", "succeeded", "failed"))


def test_per_frame_bound_and_spread_over_frames(sim):
    extra = "".join(
        f'{{ path = "quests/side_quest/bulk{i}", type = "SideQuest", state = "Active" }},' for i in range(1000))
    sim.lua_.execute(
        "local l = {}; for _, n in ipairs(SIM.all) do l[#l+1] = { path = '', type = n.qtype, state = n.state } end\n"
        "SIM.build({" + extra + "})")
    sim.ready()
    sim.run(30)
    assert sim.done() == 1
    assert len(sim.recs()) == 1000
    per = sim.S_["perFrame"]
    counts = [per[k] for k in per]
    assert max(counts) <= 300
    assert len([c for c in counts if c > 0]) >= 4


def test_requests_during_a_walk_coalesce_and_walks_never_overlap(sim):
    sim.lua_.execute(
        "local l = {}\n"
        + "".join(f'l[#l+1] = {{ path = "quests/side_quest/bulk{i}", type = "SideQuest", state = "Active" }}\n'
                  for i in range(700))
        + "SIM.build(l)")
    sim.ready()
    sim.run(4)  # in play, walk started
    sim.request("a")
    sim.request("b")
    sim.request("c")
    sim.run(30)
    assert sim.events().count("root") == sim.done()
    assert sim.events() == ["root", "done", "root", "done"]  # one running, the three requests became one more


def test_requests_carry_their_reasons(sim):
    sim.ready()
    sim.run(10)
    sim.request("save")
    sim.run(10)
    assert sim.done() == 2
    r1, r2 = sim.result(1), sim.result(2)
    assert r1["reasons"]["session"] is True
    assert r2["reasons"]["save"] is True


def test_dlc_from_ep1_quests(sim):
    sim.ready()
    sim.run(10)
    r = sim.result()
    assert r["dlc_installed"] is True and r["dlc_source"] == "ep1_quests"


def test_dlc_falls_back_to_isep1_then_none(sim):
    sim.lua_.execute(
        'SIM.build({ { path = "quests/main_quest/q001", type = "MainQuest", state = "Active" } })\n'
        "function IsEP1() return true end")
    sim.ready()
    sim.run(10)
    r = sim.result()
    assert r["dlc_installed"] is True and r["dlc_source"] == "IsEP1"
    sim.lua_.execute("function IsEP1() return false end")
    sim.request()
    sim.run(10)
    r = sim.result(2)
    assert r["dlc_installed"] is False and r["dlc_source"] == "none"


def test_read_only_no_state_changing_calls(sim):
    sim.ready()
    sim.run(10)
    sim.request()
    sim.run(10)
    assert sim.calls()
    assert not [c for c in sim.calls() if c.startswith("MUTATE")]


def test_undefined_state_skipped_and_bad_entry_does_not_stop_the_walk(sim):
    sim.lua_.execute("""SIM.build({
        { path = "quests/main_quest/q001", type = "MainQuest", state = "Active" },
        { path = "quests/main_quest/q002", type = "MainQuest", state = "Undefined" },
        { path = "quests/main_quest/q003", type = "MainQuest", state = "Active", bad = true },
    })""")
    sim.ready()
    sim.run(10)
    paths = [r.split("|")[0] for r in sim.recs()]
    assert paths == ["quests/main_quest/q001"]
    assert (sim.result()["skipped"], sim.result()["errors"]) == (1, 1)


def test_roots_by_ancestors_when_get_entry_by_string_fails(sim):
    sim.sc(noByString=True)
    sim.ready()
    sim.run(10)
    assert len(sim.recs()) == 9


def test_get_children_pair_return_form(sim):
    sim.sc(pairReturn=True)
    sim.ready()
    sim.run(10)
    assert len(sim.recs()) == 9


def test_no_journal_found_reports_an_error_once_and_no_records(sim):
    sim.lua_.execute("SIM.build({})")
    sim.ready()
    sim.run(10)
    r = sim.result()
    assert r["error"] and len(r["records"]) == 0
    sim.request()
    sim.run(10)
    assert len([m for m in sim.log() if "no quests" in m]) == 1  # the same message is logged once


def test_leaving_play_aborts_and_the_next_session_collects_again(sim):
    sim.ready()
    sim.run(10)
    assert sim.done() == 1
    sim.S_["pre"] = True
    sim.run(2)
    sim.S_["pre"] = False
    sim.run(10)
    assert sim.done() == 2


def test_no_coroutine_in_the_mod_lua():
    # CET on 2.5 has no coroutine library (cet_sim.CET_LIBS)
    for f in sorted(MOD_DIR.glob("*.lua")):
        assert "coroutine." not in f.read_text(encoding="utf-8"), f.name


def test_loading_an_earlier_save_in_game_collects_again(sim):
    # Load test 9 (5 Dec 2026): AutoSave-1 (62 h) was loaded, then ManualSave-46 (7 h) from the pause menu's Load Game.
    # The game never went back to pre-game, the game clock went backwards, and the journal showed no header at all.
    sim.ready()
    sim.S_["gameT"] = 220000  # a late save's clock
    sim.run(10)
    assert sim.done() == 1
    sim.S_["hasPlayer"] = False  # the loading screen
    sim.run(2)
    sim.S_["gameT"] = 1000  # far behind the first save's clock
    sim.S_["hasPlayer"] = True
    sim.run(10)
    assert sim.done() == 2


def test_the_game_clock_going_back_alone_still_collects_again(sim):
    # the same load, if the player object were never seen missing in between
    sim.ready()
    sim.S_["gameT"] = 220000
    sim.run(10)
    assert sim.done() == 1
    sim.S_["gameT"] = 1000
    sim.run(10)
    assert sim.done() == 2


def build_one(sim, *paths):
    entries = ",".join(f'{{ path = "{p}", type = "SideQuest", state = "Active" }}' for p in paths)
    sim.lua_.execute("SIM.build({" + entries + "})")


def deep_quest(folders):
    return "quests/" + "/".join(f"f{i}" for i in range(1, folders + 1)) + "/q"


def test_folders_are_expanded_down_to_the_depth_limit_and_no_further(sim):
    # the root "quests" is depth 0, so f11 is at depth 11 (expanded) and f12 at depth 12 (not expanded)
    build_one(sim, deep_quest(11), deep_quest(12), "quests/side_quest/top")
    sim.ready()
    sim.run(10)
    paths = [r.split("|")[0] for r in sim.recs()]
    assert deep_quest(11) in paths
    assert deep_quest(12) not in paths
    assert "quests/side_quest/top" in paths


def test_a_folder_listed_twice_is_walked_once(sim):
    build_one(sim, "quests/a/q1", "quests/a/q2")
    sim.lua_.execute(
        "local jm = Game.GetJournalManager()\n"
        "local orig = jm.GetChildren\n"
        "jm.GetChildren = function(self, e, f)\n"
        "    local out = orig(self, e, f)\n"
        '    if e:GetId() == "quests" then out[#out + 1] = out[1] end\n'
        "    return out\n"
        "end")
    sim.ready()
    sim.run(10)
    assert sorted(r.split("|")[0] for r in sim.recs()) == ["quests/a/q1", "quests/a/q2"]


def test_records_come_in_journal_order(sim):
    build_one(sim, "quests/a/q1", "quests/a/q2", "quests/a/q3", "quests/b/q4")
    sim.ready()
    sim.run(10)
    recs = sim.result()["records"]
    assert [recs[i]["path"] for i in range(1, 5)] == ["quests/a/q1", "quests/a/q2", "quests/a/q3", "quests/b/q4"]


def test_a_root_whose_id_cannot_be_read_is_skipped_for_the_next_class(sim):
    sim.lua_.execute(
        "local jm = Game.GetJournalManager()\n"
        "local orig = jm.GetEntryByString\n"
        "jm.GetEntryByString = function(self, p, cls)\n"
        '    if cls == "gameJournalPrimaryFolderEntry" then return { GetId = function() error("no id") end } end\n'
        "    return orig(self, p, cls)\n"
        "end")
    sim.ready()
    sim.run(10)
    assert len(sim.recs()) == 9
    assert sim.result()["errors"] == 0


def test_ep1_flag_falls_back_to_the_path_when_the_game_gives_no_boolean(sim):
    sim.lua_.execute("Game.GetJournalManager().IsEp1Entry = function() return nil end")
    sim.ready()
    sim.run(10)
    flags = {r.split("|")[0]: r.split("|")[3] for r in sim.recs()}
    assert flags["ep1/quests/main_quest/q301_pl"] == "true"
    assert flags["quests/main_quest/q001_main"] == "false"


def test_ep1_flag_follows_the_game_when_it_gives_a_boolean(sim):
    sim.lua_.execute("Game.GetJournalManager().IsEp1Entry = function() return false end")
    sim.ready()
    sim.run(10)
    assert {r.split("|")[3] for r in sim.recs()} == {"false"}
