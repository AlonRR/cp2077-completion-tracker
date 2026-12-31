"""D119 (a) with (b) as a setting, 30 Dec 2026: the 12 ending missions count as one, "finish an ending", unless
count_each_ending is on. After the credits the game goes back to before the ending, so a finished one is known from the item
that stays (Adam Smasher's access token) or from what the mod wrote down when it saw it (endings.json, docs/counting.md)."""

import os

import pytest

from tests.cet_sim import lua_list, make_sim
from tests.test_count import cat, rec, run  # noqa: F401
from tracker.catalogue import read_catalogue

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "mod", "completion_tracker")
A, E = "quests/main_quest/act_01/", "quests/main_quest/epilogues/"
ENDINGS = [A + n for n in ("q113_corpo", "q113_rescuing_hanako", "q114_01_nomad_initiation", "q114_02_maglev_line_assault",
                           "q114_03_attack_on_arasaka_tower", "q115_afterlife", "q115_rogues_last_flight", "q116_cyberspace")]
ENDINGS += [E + n for n in ("q201_heir", "q202_nomads", "q203_legend", "q204_reborn")]


def endings(**met):
    return [rec(p, met.get(p.split("/")[-1], "Inactive")) for p in ENDINGS]


def main(run, recs, **opts):  # noqa: F811
    res = run(recs + [rec("quests/main_quest/act_01/q101")], opts)
    assert res.overall.total == res.categories.main.total
    return cat(res, "main")


def test_the_twelve_count_as_one(run):  # noqa: F811
    assert main(run, endings()) == (1, 2, 0)


def test_part_of_an_ending_is_not_a_finished_ending(run):  # noqa: F811
    recs = endings(q113_corpo="Succeeded", q113_rescuing_hanako="Active")
    assert main(run, recs) == (1, 2, 0)
    assert list(run(recs).missions.main.open.values()) == [recs[0]["hash"]]


@pytest.mark.parametrize("epilogue", ["q201_heir", "q202_nomads", "q203_legend", "q204_reborn"])
def test_an_epilogue_finishes_it(run, epilogue):  # noqa: F811
    recs = endings(q113_corpo="Succeeded", **{epilogue: "Succeeded"})
    assert main(run, recs) == (2, 2, 0)
    assert [r["path"] for r in recs if r["hash"] in run(recs).missions.main.finished.values()] == [E + epilogue]


def test_the_token_counts_back_in_the_world_only(run):  # noqa: F811
    assert main(run, endings(), ending_item=True) == (2, 2, 0)
    # the item comes at the fight, before the ending is over
    assert main(run, endings(q113_corpo="Active"), ending_item=True) == (1, 2, 0)


def test_a_remembered_ending_stays_out_of_the_normal_count(run):  # noqa: F811  (D124 (b))
    assert main(run, endings(), endings_seen={E + "q201_heir": True}) == (1, 2, 0)
    assert main(run, endings(), endings_seen={A + "q113_corpo": True}) == (1, 2, 0)


def test_the_setting_counts_each_with_the_remembered_ones(run):  # noqa: F811
    seen = {E + "q201_heir": True, A + "q113_corpo": True}
    recs = endings(q202_nomads="Active")
    assert main(run, recs, count_each_ending=True) == (1, 13, 0)
    assert main(run, recs, count_each_ending=True, endings_seen=seen, ending_item=True) == (3, 13, 0)


def test_no_ending_is_made_up_where_the_journal_lists_none(run):  # noqa: F811
    assert main(run, [], ending_item=True) == (1, 1, 0)


def test_the_lists_name_real_quests(run):  # noqa: F811
    paths = {r.path.lstrip("/") for r in read_catalogue(os.path.join(ROOT, "data", "quest_catalogue.tsv"))}
    assert sorted(run.mod.ENDINGS.values()) == sorted(ENDINGS) and set(ENDINGS) <= paths
    assert set(run.mod.EPILOGUES.keys()) == set(ENDINGS[-4:])


# ---- endings.json: what the mod saw, per playthrough ----

@pytest.fixture
def mem(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch)
    lua.execute("Endings = require('endings')")

    class Mem:
        path = tmp_path / "endings.json"

        def new(self):
            m = lua.eval("Endings.new()")
            m.load(m)
            return m

        def recs(self, dex=10, **met):
            rows = [(p, "Succeeded", dex + i) for i, p in enumerate(lua.eval("Endings.MARKS").values())]
            rows += [(p, met.get(p.split("/")[-1], "Inactive"), 5) for p in ENDINGS]
            return lua.table_from([lua.table_from({"path": "/" + p, "state": s, "time": t}) for p, s, t in rows])

        def seen(self, m, recs):
            t = m.note(m, recs)
            return sorted(k for k, v in t.items() if v)
    return Mem()


def test_a_finished_mission_is_remembered_after_the_reset_and_a_restart(mem):
    m = mem.new()
    assert mem.seen(m, mem.recs(q113_corpo="Succeeded", q201_heir="Succeeded", q115_afterlife="Failed")) == \
        sorted([A + "q113_corpo", E + "q201_heir"])
    assert mem.seen(m, mem.recs()) == sorted([A + "q113_corpo", E + "q201_heir"])
    assert mem.seen(mem.new(), mem.recs()) == sorted([A + "q113_corpo", E + "q201_heir"])


def test_two_endings_of_one_playthrough_add_up(mem):
    m = mem.new()
    mem.seen(m, mem.recs(q201_heir="Succeeded"))
    mem.seen(m, mem.recs(q203_legend="Succeeded"))
    assert mem.seen(mem.new(), mem.recs()) == [E + "q201_heir", E + "q203_legend"]


def test_another_playthrough_has_its_own(mem):
    m = mem.new()
    mem.seen(m, mem.recs(q201_heir="Succeeded"))
    assert mem.seen(m, mem.recs(dex=99)) == []


def test_a_save_too_early_to_tell_apart_is_not_noted(mem):
    m = mem.new()
    recs = mem.recs(q201_heir="Succeeded")
    recs[1].state = "Active"
    assert mem.seen(m, recs) == [] and not mem.path.exists()


def test_nothing_is_written_when_nothing_is_new(mem):
    m = mem.new()
    mem.seen(m, mem.recs())
    assert not mem.path.exists()
    mem.seen(m, mem.recs(q201_heir="Succeeded"))
    mem.path.unlink()
    mem.seen(m, mem.recs(q201_heir="Succeeded"))
    assert not mem.path.exists()


@pytest.mark.parametrize("text", ["{broken", "[]", '{"1-2-3-4": 7}'])
def test_a_file_that_cannot_be_read_is_not_overwritten(mem, text):
    mem.path.write_text(text)
    m = mem.new()
    assert mem.seen(m, mem.recs(q201_heir="Succeeded")) == [E + "q201_heir"]  # still counts for this session
    assert mem.path.read_text() == text


# ---- the whole Nexus side: item, memory and setting reach the count ----

def test_the_item_reaches_the_count(tmp_path, monkeypatch):
    lua, S = make_sim(tmp_path, monkeypatch)
    lua.execute("SIM.build({" + ",".join(f'{{ path = "{p}", type = "MainQuest", state = "Inactive" }}' for p in ENDINGS) + "})")
    lua.execute("""
        TweakDBID = { new = function(s) return s end }
        ItemID = { FromTDBID = function(s) return s end }
        ASKED = {}
        Game.GetTransactionSystem = function() return { GetItemQuantity = function(_, player, id)
            ASKED[#ASKED + 1] = id; return id == "Keycards.q116_smasher_keycard" and 1 or 0 end } end
    """)
    with open(os.path.join(MOD, "init.lua"), encoding="utf-8") as f:
        lua.execute(f.read())
    lua.execute("SIM.handlers.onInit()")
    S["pre"], S["hasPlayer"] = False, True
    S["run"](10)
    assert "SetCategory(main,1,1,0,1000)" in lua_list(S["sysCalls"])


def test_the_setting_is_off_by_default_and_has_a_switch(tmp_path, monkeypatch):
    lua, _ = make_sim(tmp_path, monkeypatch)
    s = lua.eval("require('settings')")
    assert s.DEFAULTS.count_each_ending is False
    assert "count_each_ending" in s.KEYS.values() and "count_each_ending" in [w.key for w in s.SWITCHES.values()]


# ---- the mod.io edition: the item only, as it can keep no file ----

def test_the_modio_edition_counts_the_same_twelve_as_one(run):  # noqa: F811
    import re
    folder = os.path.join(ROOT, "modio", "CompletionTracker", "r6", "scripts", "CompletionTrackerLite")
    with open(os.path.join(folder, "Count.script"), encoding="utf-8") as f:
        text = f.read()

    def body(name):
        part = text[text.index(f"function {name}("):]
        return part[:part.index("\n\t}")]
    names = re.findall(r'"(quests/[^"]+)"', body("IsEnding"))
    assert sorted(names) == sorted(ENDINGS)
    assert re.findall(r'"(quests/[^"]+)"', body("IsEpilogue")) == ["quests/main_quest/epilogues/"]
    assert 'T"Keycards.q116_smasher_keycard"' in body("HasEndingItem")
    with open(os.path.join(folder, "Tab.script"), encoding="utf-8") as f:
        assert "CTLCount.HasEndingItem( player )" in f.read()
