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
    res = run([rec(path)], {"dlc_installed": True, "count_vehicle_offers": True})
    assert cat(res, name) == (1, 1, 0)
    assert res.overall.total == 1
    assert len(res.unclassified) == 0


def test_path_beats_type(run):
    res = run([rec("quests/side_quest/sq032", qtype="MainQuest")])
    assert cat(res, "side") == (1, 1, 0) and cat(res, "main") == (0, 0, 0)


def test_tapeworm_counts_as_main(run):
    # D20 (a), 5 Dec 2026: Tapeworm sits under side_quest/ but the game types it MainQuest; it counts as main
    res = run([rec("quests/side_quest/sq032_tapeworm", qtype="MainQuest")])
    assert cat(res, "main") == (1, 1, 0) and cat(res, "side") == (0, 0, 0)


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
        # probe v3 tree (5 Dec 2026): Phantom Liberty's reward entry, a courier test entry
        "ep1/quests/street_stories/combat_zone_reward",
        "ep1/quests/sandbox_activities/courier_test",
    ],
)
def test_exclusions(run, path):
    # with Phantom Liberty installed, so an ep1 path is dropped by its rule, not by the DLC switch
    res = run([rec(path), rec("quests/main_quest/q1")], {"dlc_installed": True})
    assert res.overall.total == 1
    assert len(res.unclassified) == 0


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
    for n in ("main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"):
        assert res.categories[n].total == 0 and res.categories[n].pct is None
    assert len(res.unclassified) == 0


# --- vehicle offers (D13): left out by default, a setting counts them again under Other ---------------------------------

VEHICLE = ["quests/vehicle_metaquest/thorton_colby", "quests/vehicle_metaquest_x/y"]


def test_vehicle_offers_are_left_out_by_default(run):
    res = run([rec(p, "Active") for p in VEHICLE] + [rec("quests/main_quest/q1")])
    assert cat(res, "other") == (0, 0, 0)
    assert (res.overall.done, res.overall.total) == (1, 1)
    assert len(res.unclassified) == 0


def test_vehicle_offers_count_under_other_when_switched_on(run):
    res = run([rec(p, "Active") for p in VEHICLE] + [rec("quests/main_quest/q1")], {"count_vehicle_offers": True})
    assert cat(res, "other") == (0, 2, 0)
    assert (res.overall.done, res.overall.total) == (1, 3)
    assert len(res.unclassified) == 0


def test_a_vehicle_offer_in_the_ep1_tree_is_left_out_too(run):
    res = run([rec("ep1/quests/vehicle_metaquest/z")], {"dlc_installed": True})
    assert res.overall.total == 0


# --- quests added by mods (D15): anything not in opts.vanilla ---------------------------------------------------------

VANILLA = {"quests/main_quest/q1": True, "quests/side_quest/sq1": True, "ep1/quests/main_quest/q3": True,
           "quests/templates/t": True}
MODQ = "quests/minor_quest/some_mod_quest"


def mods_run(run, recs, **opts):
    return run(recs, dict({"vanilla": VANILLA}, **opts))


def test_a_path_outside_the_vanilla_list_is_a_mod_quest_left_out_of_the_total(run):
    res = mods_run(run, [rec("quests/main_quest/q1"), rec(MODQ), rec(MODQ + "2", "Active")], dlc_installed=True)
    assert cat(res, "mods") == (1, 2, 0)
    assert cat(res, "side") == (0, 0, 0)
    assert (res.overall.done, res.overall.total) == (1, 1)
    assert len(res.unclassified) == 0


def test_mod_quests_join_the_total_when_switched_on(run):
    res = mods_run(run, [rec("quests/main_quest/q1"), rec(MODQ), rec(MODQ + "2", "Failed")], count_mod_quests=True)
    assert cat(res, "mods") == (2, 2, 1)
    assert (res.overall.done, res.overall.total, res.overall.failed) == (3, 3, 1)


def test_without_a_vanilla_list_nothing_is_a_mod(run):
    res = run([rec(MODQ)])
    assert cat(res, "mods") == (0, 0, 0) and cat(res, "side") == (1, 1, 0)


def test_vanilla_container_exclusions_beat_the_mod_check(run):
    res = mods_run(run, [rec("quests/templates/not_listed"), rec("quests/meta/m"), rec("quests/main_quest/q1")])
    assert cat(res, "mods") == (0, 0, 0) and res.overall.total == 1


def test_a_vanilla_path_keeps_its_category_and_the_ep1_line(run):
    res = mods_run(run, [rec("ep1/quests/main_quest/q3", ep1=True), rec("quests/side_quest/sq1")], dlc_installed=True)
    assert cat(res, "ep1") == (1, 1, 0) and cat(res, "side") == (1, 1, 0) and cat(res, "mods") == (0, 0, 0)


def test_leading_slashes_do_not_hide_a_vanilla_path(run):
    res = mods_run(run, [rec("/quests/main_quest/q1")])
    assert cat(res, "main") == (1, 1, 0) and cat(res, "mods") == (0, 0, 0)


def test_a_mod_quest_flagged_ep1_is_dropped_without_the_dlc(run):
    res = mods_run(run, [rec("ep1/quests/minor_quest/ep1_mod", ep1=True), rec("quests/main_quest/q1")])
    assert cat(res, "mods") == (0, 0, 0) and res.overall.total == 1
    res = mods_run(run, [rec("ep1/quests/minor_quest/ep1_mod", ep1=True)], dlc_installed=True)
    assert cat(res, "mods") == (1, 1, 0)


def test_mods_in_objective_mode_follow_the_same_total_rule(run):
    a = rec(MODQ + "/hustle", "Active")
    objs = [{"parent_hash": a["hash"], "state": "Succeeded"}]
    res = mods_run(run, [a], units={"mods": "objective"}, objectives=objs)
    assert cat(res, "mods") == (1, 1, 0) and res.overall.total == 0


def test_categories_list_ends_with_mods(run):
    names = [run.mod.CATEGORIES[i] for i in range(1, 9)]
    assert names == ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"]


def test_mod_quests_stay_out_of_the_total_when_switched_off_explicitly(run):
    res = mods_run(run, [rec("quests/main_quest/q1"), rec(MODQ), rec(MODQ + "2", "Failed")], count_mod_quests=False)
    assert cat(res, "mods") == (2, 2, 1)
    assert (res.overall.done, res.overall.total, res.overall.failed) == (1, 1, 0)
