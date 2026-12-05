"""count.lua (mod/completion_tracker/count.lua) under LuaJIT with synthetic quest records only. No game is started.
Needs `lupa` (uv run pytest)."""

import os

import pytest

lupa = pytest.importorskip("lupa.luajit21", reason="needs lupa")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COUNT = os.path.join(ROOT, "mod", "completion_tracker", "count.lua")


@pytest.fixture
def run():
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    with open(COUNT, encoding="utf-8") as f:
        mod = rt.execute(f.read())

    def go(records, opts=None):
        recs = rt.table_from([rt.table_from(r) for r in records])
        o = rt.table_from(opts or {}, recursive=True)
        return mod.count(recs, o)

    go.rt, go.mod = rt, mod
    return go


_n = [0]


def rec(path, state="Succeeded", qtype="SideQuest", ep1=False):
    _n[0] += 1
    return {"hash": _n[0], "path": path, "type": qtype, "state": state, "ep1": ep1}


def cat(res, name):
    c = res.categories[name]
    return (c.done, c.total, c.failed)


@pytest.mark.parametrize(
    "path,name",
    [
        ("quests/main_quest/q001_main", "main"),
        ("quests/side_quest/sq032_x", "side"),
        ("quests/minor_quest/mq001_y", "side"),
        ("quests/street_stories/watson/sts_wat_02", "gigs"),
        ("/quests/street_stories/heywood/glen/sts_hey_gle_06", "gigs"),
        ("/quests/minor_activities/watson/ncpd_a/mq_x", "ncpd"),
        ("/quests/main_quest/epilogues/ep_a", "main"),
        ("/quests/main_quest/prologue/q000_x", "main"),
        ("/quests/vehicle_metaquest/thorton_colby", "other"),
        ("/quests/minor_quest/ue_metro_start", "other"),
        ("/quests/minor_quest/mq055_romance_apartment", "side"),
        ("/quests/minor_quest/mws_wat_08_trauma_drama", "other"),
        ("quests/minor_activities/watson", "ncpd"),
        ("quests/minor_quest/ma_wat_nid_04", "cyberpsycho"),
        ("ep1/quests/main_quest/q301_a", "ep1"),
        ("ep1/quests/sandbox_activities/courier_outro", "ep1"),
        ("ep1/quests/street_stories/sts_ep1_01", "ep1"),
        ("quests/vehicle_metaquest/x", "other"),
        ("quests/apartment/y", "other"),
    ],
)
def test_category_rules(run, path, name):
    res = run([rec(path)], {"dlc_installed": True})
    assert cat(res, name) == (1, 1, 0)
    assert res.overall.total == 1
    assert len(res.unclassified) == 0


def test_path_beats_type(run):
    res = run([rec("quests/side_quest/sq032", qtype="MainQuest")])
    assert cat(res, "side") == (1, 1, 0) and cat(res, "main") == (0, 0, 0)


@pytest.mark.parametrize(
    "path",
    [
        "quests/game_version_tracking/x",
        "quests/templates/t",
        "quests/street_stories/generic_sts_quest",
        "quests/meta/m1",
        "/quests/meta/01_climbing_the_ladder",
        "/quests/game_version_tracking/patch_2_2",
        "/quests/street_stories/generic_sts_quest",
        "/quests/street_stories/watson/watson_reward",
        "/quests/street_stories/e3_vm_hack_v2/asdasd",
        "ep1/quests/game_version_tracking/x",
        # mod-added on the port's install (D1: mods' quests do not count): Lizzie's Braindances, Dedra
        "/quests/arman3_quest/lizzies_bds/bd_1",
        "/quests/minor_quest/dedra_lucy_hangout",
        # names of installed mods' .journal files (out/journal-xl, from the port's ArchiveXL .xl files)
        "/quests/minor_quest/betcha_never",
        "/quests/minor_quest/false_alarm",
        "/quests/minor_quest/heres_brendan",
        "/quests/minor_quest/sompar_peralez",
        "/quests/minor_quest/nccab_fare",
        "/quests/minor_quest/ncpizza_delivery",
        "/quests/minor_quest/nctrauma_objective",
        "/quests/minor_quest/imm_fix_quest",
        "/quests/main_quest/prologue/nq_californication",
        "/quests/main_quest/prologue/re_californication",
        # probe v3 tree (5 Dec 2026): Phantom Liberty's reward entry, a courier test entry, a mod quest (hotel_cali)
        "ep1/quests/street_stories/combat_zone_reward",
        "ep1/quests/sandbox_activities/courier_test",
        "ep1/quests/minor_quest/nq_cali_hotel",
    ],
)
def test_exclusions(run, path):
    # with Phantom Liberty installed, so an ep1 path is dropped by its rule, not by the DLC switch
    res = run([rec(path), rec("quests/main_quest/q1")], {"dlc_installed": True})
    assert res.overall.total == 1
    assert len(res.unclassified) == 0


def test_mod_added_excluded(run):
    res = run([rec("quests/side_quest/modq"), rec("quests/side_quest/sq1")],
              {"mod_added": {"quests/side_quest/modq": True}})
    assert cat(res, "side") == (1, 1, 0)


def test_ep1_flag_without_prefix(run):
    res = run([rec("quests/side_quest/x", ep1=True)], {"dlc_installed": True})
    assert cat(res, "ep1") == (1, 1, 0)


def test_ep1_in_total_when_installed(run):
    rs = [rec("quests/main_quest/q1"), rec("ep1/quests/main_quest/q3", state="Active")]
    res = run(rs, {"dlc_installed": True})
    assert cat(res, "ep1") == (0, 1, 0)
    assert (res.overall.done, res.overall.total) == (1, 2)


def test_ep1_out_when_not_installed(run):
    rs = [rec("quests/main_quest/q1"), rec("ep1/quests/main_quest/q3")]
    res = run(rs)
    assert cat(res, "ep1") == (0, 0, 0)
    assert (res.overall.done, res.overall.total) == (1, 1)


def test_states_and_failed(run):
    rs = [rec("quests/side_quest/a", s) for s in ("Succeeded", "Failed", "Active", "Inactive")]
    res = run(rs)
    assert cat(res, "side") == (2, 4, 1)
    assert (res.overall.done, res.overall.total, res.overall.failed) == (2, 4, 1)
    assert res.overall.pct == 50.0


def test_unclassified(run):
    res = run([rec("quests/zzz/new_thing"), rec("quests/zzz/other")])
    assert cat(res, "other") == (2, 2, 0)
    assert sorted(res.unclassified.values()) == ["quests/zzz/new_thing", "quests/zzz/other"]


def test_ncpd_quest_unit_default(run):
    res = run([rec("quests/minor_activities/watson", "Active"), rec("quests/minor_activities/heywood")],
              {"objectives": [{"parent_hash": 1, "state": "Succeeded"}]})
    assert cat(res, "ncpd") == (1, 2, 0)


def test_objective_mode(run):
    a = rec("quests/minor_activities/watson", "Active")
    b = rec("quests/minor_activities/heywood", "Active")
    c = rec("quests/main_quest/q1")
    objs = [
        {"parent_hash": a["hash"], "state": "Succeeded"},
        {"parent_hash": a["hash"], "state": "Failed"},
        {"parent_hash": a["hash"], "state": "Active"},
        {"parent_hash": b["hash"], "state": "Inactive"},
        {"parent_hash": c["hash"], "state": "Succeeded"},  # main is in quest mode: ignored
        {"parent_hash": 99999, "state": "Succeeded"},  # unknown parent: ignored
    ]
    res = run([a, b, c], {"units": {"ncpd": "objective"}, "objectives": objs})
    assert cat(res, "ncpd") == (2, 4, 1)
    assert (res.overall.done, res.overall.total) == (3, 5)


def test_rounding(run):
    rs = [rec("quests/side_quest/a")] + [rec("quests/side_quest/b", "Active")] * 2
    assert run(rs).overall.pct == 33.3
    rs = [rec("quests/side_quest/a")] * 2 + [rec("quests/side_quest/b", "Active")]
    assert run(rs).overall.pct == 66.7


def test_empty(run):
    res = run([])
    assert (res.overall.done, res.overall.total, res.overall.failed) == (0, 0, 0)
    assert res.overall.pct is None
    for n in ("main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other"):
        assert res.categories[n].total == 0 and res.categories[n].pct is None
    assert len(res.unclassified) == 0
