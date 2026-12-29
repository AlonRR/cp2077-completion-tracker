"""The three panels in the mod.io edition (docs/mission-panels.md), in the game's own script and with no framework call. Static:
the compile check and a load test show the rest."""

import re
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parent.parent / "modio" / "CompletionTracker" / "r6" / "scripts" / "CompletionTrackerLite")


def code(name):
    return re.sub(r"//[^\n]*", "", (SCRIPTS / name).read_text(encoding="utf-8"))


def body(text, name):
    m = re.search(r"\b(?:function|event) " + name + r"\([^{]*\{", text)
    assert m, f"no function {name}"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1]


def tab(name):
    return body(code("Tab.script"), name)


def missions(name):
    return body(code("Missions.script"), name)


def test_the_lists_are_filled_in_the_walk_that_counts():
    b = body(code("Count.script"), "Run")
    add, listed = b.index("CTLCount.Add( f.cats[ cat ]"), b.index("f.missions[ cat ].Take(")
    assert b.index("cat >= 0") < add < listed < b.index("CTLCount.Mods()")  # the figure's own condition, before the total's
    take = body(code("Format.script"), "Take")
    for part in ("open", "finished", "failed"):
        assert f"{part}.PushBack( hash )" in take, part
    assert "gameJournalEntryState.Active" in take


def test_the_walk_takes_a_folders_children_in_journal_order():
    """They go on a stack, so the last one is pushed first (as collector.lua does)."""
    b = body(code("Count.script"), "Run")
    assert re.search(r"k = kids\.Size\(\) - 1;\s*while\( k >= 0 \)", b) and "k -= 1;" in b


def test_open_missions_on_top_then_finished_with_failed_under_them_then_a_number():
    b = missions("Show")
    order = [b.index(s) for s in ('"OPEN  "', "m.open", '"FINISHED  "', "m.finished", "m.failed", '" not found yet"')]
    assert order == sorted(order)
    assert "b.total - m.Count()" in b


def test_the_same_rows_and_texts_as_the_nexus_edition():
    reds = (SCRIPTS.parents[4] / "mod" / "r6" / "scripts" / "CompletionTracker" / "MissionList.reds").read_text(encoding="utf-8")
    ours = (SCRIPTS / "Missions.script").read_text(encoding="utf-8")
    for text in ('"OPEN  "', '"FINISHED  "', '" not found yet"', '"Failed"', '"Unnamed mission"'):
        assert text in reds and text in ours, text
    assert re.search(r"Rows\(\) -> Int32 \{\s*return (\d+);", reds).group(1) == \
        re.search(r"Rows\(\) : Int32\s*\{\s*return (\d+);", ours).group(1)


def test_back_goes_one_step_and_closes_only_from_the_categories():
    assert re.search(r"@wrapMethod\( questLogGameController \)\s+event OnBack\( userData : IScriptable \)", code("Tab.script"))
    b = tab("OnBack")
    assert re.search(r"if\( m_ctlOn && m_ctlStep > 1 \)\s*\{\s*CTLGoTo\( m_ctlStep - 1 \);", b)
    assert re.search(r"return;\s*\}\s*OnBack\( userData \);", b)


def test_a_click_enters_a_category_before_the_old_toggle_can_clear_it():
    b = tab("CTLClickRow")
    assert b.index("CTLOpenCategory( row )") < b.index("SetSelected(")
    assert re.search(r"\.Count\(\) == 0", tab("CTLOpenCategory"))
    assert "CTLGoTo( 3 )" in tab("CTLClickMission")


def test_after_a_move_by_keys_the_marked_row_wins_over_the_one_under_the_cursor():
    b = tab("CTLClickRow")
    assert re.search(r"if\( m_ctlByKeys && m_ctlList\.Selected\(\) >= 0 \)\s*\{\s*row = m_ctlList\.Selected\(\);", b)
    b = tab("CTLClickMission")
    assert re.search(r"if\( m_ctlByKeys && m_ctlStep < 3 \)\s*\{\s*line = -1;", b)
    assert b.index("line = -1;") < b.index("SetCurrentLine( line )")


def test_the_page_is_the_games_own_and_its_quest_is_put_back():
    b = tab("CTLShowPage")
    assert "DisplayQuestData( shown, false )" in b and "m_questData = shown" in b
    b = tab("CTLGiveBackPage")
    assert "m_questData = m_ctlGameQuest" in b and "DisplayQuestData( m_ctlGameQuest, true )" in b
    assert "CTLReset()" in tab("CTLShow")


def test_track_and_map_only_on_the_page_of_an_open_mission():
    live = tab("CTLPageLive")
    assert "m_ctlStep == 3" in live and "CurrentIsOpen()" in live
    b = tab("OnReleaseInput")
    for action in ("track", "toggle_map", "open_map_link"):
        assert f"e.IsAction( '{action}' )" in b, action
    # our rows report hover through the game's own list event, which also blocks its track key
    assert "CTLAllowTracking()" in b and "m_listPanelHoverd = false" in tab("CTLAllowTracking")
    assert "m_ctlShield.SetVisible( m_ctlStep == 2 )" in tab("CTLApply")


def test_the_mod_names_no_tracking_call():
    # A112 (29 Dec 2026): only the handler that refuses such a request may name it, in its signature and to pass it on
    text = code("Tab.script") + code("Missions.script")
    text = text.replace("event OnRequestChangeTrackedObjective( e : RequestChangeTrackedObjective )", "", 1)
    text = text.replace("OnRequestChangeTrackedObjective( e );", "", 1)
    for name in ("TrackEntry", "UntrackEntry", "RequestChangeTrackedObjective", "m_trackedQuest"):
        assert name not in text, name


def test_every_event_is_one_the_games_class_has():
    """An event of our own was never called (load test modio-ctl-2, 25 Dec 2026)."""
    assert not re.search(r"@addMethod\([^)]*\)\s*(?:protected\s+|private\s+)?event\b", code("Tab.script"))


def test_the_wheel_the_right_stick_and_the_slide():
    b = tab("OnAxisInput")
    assert "'mouse_wheel'" in b and "'right_stick_y'" in b and "m_ctlStep < 3" in b
    b = tab("CTLSlide")
    assert "new inkAnimMargin" in b and "SetDuration( 0.25 )" in b and "inkanimInterpolationMode.EasyOut" in b
