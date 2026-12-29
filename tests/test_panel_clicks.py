"""Clicks in the three panels, both editions. Load test ct-panels1-A1 (29 Dec 2026) found three faults at step 2: a click on a
mission did nothing, a click on an objective of the page changed what is tracked, and after a move by keys the select button
pressed a filter button. The target of the game's global release event names none of our widgets there, so what the mouse is
over is kept from the hover events. Static: only a load test shows the clicks themselves."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEXUS = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"
MODIO = ROOT / "modio" / "CompletionTracker" / "r6" / "scripts" / "CompletionTrackerLite"


def code(path):
    return re.sub(r"//[^\n]*", "", path.read_text(encoding="utf-8"))


def body(path, name):
    text = code(path)
    m = re.search(r"\b(?:func|function|event) " + name + r"\([^{]*\{", text)
    assert m, f"no function {name}"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return re.sub(r"\s+", "", text[m.end():i - 1]).replace("this.", "")


def nexus(name):
    return body(NEXUS / "JournalTab.reds", name)


def modio(name):
    return body(MODIO / "Tab.script", name)


# ---- a click on a mission ----

def test_the_mission_under_the_mouse_is_kept_from_the_hover_events():
    assert "m_ctMissions.SetHovered(" in nexus("OnCTMissionOver")
    assert "m_ctMissions.SetHovered(-1)" in nexus("OnCTMissionOut")
    assert 'RegisterToCallback(n"OnHoverOut",this,n"OnCTMissionOut")' in nexus("CTBuildMissions")
    assert "m_ctlMissions.SetHovered(row)" in modio("CTLHover")
    assert "m_ctlMissions.SetHovered(-1)" in modio("CTLHoverOut") and "CTLHoverOut(" in modio("OnQuestListLeave")


def test_a_mission_click_falls_back_to_the_mission_under_the_mouse():
    b = nexus("CTClickMission")
    assert b.index("LineOf(m_ctMissions.RowOf(target))") < b.index("LineOf(m_ctMissions.Hovered())") < b.index("CTGoTo(3)")
    b = modio("CTLClickMission")
    assert b.index("LineOf(m_ctlMissions.RowOf(target))") < b.index("LineOf(m_ctlMissions.Hovered())") < b.index("CTLGoTo(3)")


def test_the_hover_fall_back_yields_to_the_keys():
    """At step 3 too: the pad's select there must not open the row its cursor was left on."""
    assert "line<0&&!m_ctByKeys" in nexus("CTClickMission")
    assert "line<0&&!(m_ctlByKeys)" in modio("CTLClickMission")


def test_a_row_that_holds_no_mission_is_no_line():
    """Scrolling can put a header under a resting mouse, and a hidden row may never report that the mouse left."""
    assert "IsMission(row+m_offset)" in body(NEXUS / "MissionList.reds", "LineOf")
    assert "IsMission(row+m_offset)" in body(MODIO / "Missions.script", "LineOf")


def test_nothing_is_under_the_mouse_to_begin_with():
    """A field starts at 0, which is the first row."""
    assert "m_hovered=-1" in body(NEXUS / "MissionList.reds", "Init")
    assert "m_hovered=-1" in body(MODIO / "Missions.script", "Init")


# ---- the page at step 2 ----

def test_a_click_on_the_page_goes_to_it_by_hover_not_by_target():
    assert "m_ctOverPage" in nexus("CTClickMission") and "m_ctShield" not in nexus("CTClickMission")
    assert "m_ctlOverPage" in modio("CTLClickMission") and "m_ctlShield" not in modio("CTLClickMission")


def test_a_tracking_request_is_refused_unless_an_open_missions_page_has_the_focus():
    b = nexus("OnRequestChangeTrackedObjective")
    assert re.search(r"ifCTRefusesTracking\(\)\{returntrue;\}returnwrappedMethod\(e\);", b)
    b = modio("OnRequestChangeTrackedObjective")
    assert re.search(r"if\(CTLRefusesTracking\(\)\)\{return;\}OnRequestChangeTrackedObjective\(e\);", b)
    for b, live in ((nexus("CTRefusesTracking"), "CTPageLive()"), (modio("CTLRefusesTracking"), "CTLPageLive()")):
        assert live in b and "Refuse" in b


def test_the_click_that_opens_the_page_does_not_track():
    """The objective's request is queued: it arrives after the same click has already gone to step 3."""
    b = nexus("OnReleaseInput")
    assert b.index("m_ctRefuse=m_ctStep<3") < b.index("CTClickMission(")
    b = modio("OnReleaseInput")
    assert b.index("m_ctlRefuse=m_ctlStep<3") < b.index("CTLClick(")


def test_the_mod_only_refuses_requests_and_never_makes_one():
    for path in (NEXUS / "JournalTab.reds", MODIO / "Tab.script"):
        text = code(path)
        assert not re.search(r"new\s+RequestChangeTrackedObjective", text)
        assert len(re.findall(r"\bRequestChangeTrackedObjective\b", text)) == 1  # the handler's own parameter


def test_the_map_link_shows_only_where_it_works():
    """A finished mission's page offered 'Open map', and so did the page at step 2, where it does nothing."""
    assert "CTShowMapLinks(CTPageLive())" in nexus("CTApply") and "CTShowMapLinks(true)" in nexus("CTGiveBackPage")
    assert "CTLShowMapLinks(CTLPageLive())" in modio("CTLApply") and "CTLShowMapLinks(true)" in modio("CTLGiveBackPage")


# ---- select after a move by keys ----

def test_select_after_the_keys_is_not_a_filter_buttons_click():
    """The game also moves its own focus frame onto a filter button, which then took the select button's click."""
    b = nexus("OnFilterReleased")
    assert b.index("m_ctOn&&m_ctByKeys") < b.index("wrappedMethod(evt)")
    assert "!m_ctByKeys&&CTIsFilterButton(" in nexus("OnReleaseInput")
    b = modio("OnFilterReleased")
    assert b.index("m_ctlOn&&m_ctlByKeys") < b.index("OnFilterReleased(evt)")
    assert "!(m_ctlByKeys)&&target" in modio("CTLClick")


def test_moving_the_mouse_or_the_stick_ends_the_keys_turn():
    """Or the filter buttons would stop answering the mouse after any arrow key."""
    for b in (nexus("OnAxisInput"), modio("OnAxisInput")):
        for action in ("mouse_x", "mouse_y", "left_stick_x", "left_stick_y"):
            assert f'"{action}"' in b or f"'{action}'" in b, action
        assert "ByKeys=false" in b or "CTLPointerMoved(" in b
    assert "m_ctlByKeys=false" in modio("CTLPointerMoved")


# ---- load test ct-panels2-A1 (29 Dec 2026) ----

def test_only_a_press_that_can_track_decides_whether_tracking_is_refused():
    """One mouse press reaches OnReleaseInput once for each action bound to it. The click opened the page and refused; the same
    press's next action then found step 3 and allowed the request, which comes later: an objective clicked at step 2 was tracked."""
    assert re.search(r'letclick=e\.IsAction\(n"click"\)\|\|e\.IsAction\(n"tap"\);ifclick\|\|e\.IsAction\(n"track"\)\{m_ctRefuse=m_ctStep<3;\}',
                     nexus("OnReleaseInput"))
    assert re.search(r"if\(e\.IsAction\('click'\)\|\|e\.IsAction\('tap'\)\|\|e\.IsAction\('track'\)\)\{m_ctlRefuse=m_ctlStep<3;\}",
                     modio("OnReleaseInput"))
    for path, name in ((NEXUS / "JournalTab.reds", "m_ctRefuse"), (MODIO / "Tab.script", "m_ctlRefuse")):
        assert len(re.findall(name + r"\s*=[^=]", code(path))) == 1, "set in one place only"


def test_the_mission_rows_leave_no_gap():
    """Between two rows the last one stays marked, and a click there did nothing."""
    for path in (NEXUS / "MissionList.reds", MODIO / "Missions.script"):
        text = code(path)
        pitch = re.search(r"y = 276\.0 \+[^;\n]*\* (\d+\.\d)", text).group(1)
        for name in ("hit", "mark"):
            height = re.search(r"Place\(\s*" + name + r",[^;]*?(\d+\.\d)\s*\);", text).group(1)
            assert height == pitch, f"{path.name}: {name} is {height} high on a pitch of {pitch}"


# ---- code review of the branch (29 Dec 2026) ----

def test_the_wheel_ends_the_keys_turn():
    """Turning the wheel without moving the mouse left the keys in charge: a click then opened the mission they had marked."""
    b = nexus("OnAxisInput")
    assert re.search(r'IsAction\(n"mouse_wheel"\)\{ifby!=0\.0\{m_ctByKeys=false;', b)
    assert "m_ctlByKeys=false" in modio("CTLWheel")


def test_the_mission_that_comes_under_the_mouse_is_the_marked_one():
    """The rows stay and their missions move, so no hover event tells: the page showed one mission and a click opened another."""
    assert "CTFollowMouse()" in nexus("OnAxisInput") and "CTLFollowMouse()" in modio("CTLWheel")
    for b, n in ((nexus("CTFollowMouse"), "CT"), (modio("CTLFollowMouse"), "CTL")):
        assert "Step==2" in b and "Missions.LineOf(" in b and "Missions.Hovered())" in b
        assert b.index("line>=0") < b.index("SetCurrentLine(line)") < b.index(n + "ShowPage()")


def test_missions_that_never_arrived_are_not_called_not_found():
    b = body(NEXUS / "MissionList.reds", "Show")
    assert "ifrest>0&&ArraySize(m.finished)+ArraySize(m.failed)==b.done{" in b


def test_the_categories_are_gone_on_a_wide_screen_too():
    """A 21:9 screen shows about 600 units left of the 3840 canvas; the list is 1420 wide."""
    for slide, goto, reset, n in ((nexus("CTSlide"), nexus("CTGoTo"), nexus("CTReset"), "ct"),
                                  (modio("CTLSlide"), modio("CTLGoTo"), modio("CTLReset"), "ctl")):
        assert "-2100.0" in goto and "-1500.0" not in goto
        assert re.search(r"if\(?left<0\.0\)?\{", slide) and "SetEndTransparency(0.0)" in slide and "SetStartDelay(0.25)" in slide
        assert f"m_{n}List.Root().SetOpacity(1.0)" in goto
        assert "SetOpacity(1.0)" in reset


def test_a_click_on_a_category_with_nothing_to_open_keeps_it_picked():
    """A116 (29 Dec 2026). The click cleared the pick: after the keys the next Down began at the first category again."""
    for b in (nexus("CTClickRow"), modio("CTLClickRow")):
        assert "List.SetSelected(row)" in b and "SetSelected(-1)" not in b and "?-1:row" not in b


# ---- load test modio-ctl-19 (30 Dec 2026) ----

def test_a_row_that_slides_under_a_resting_mouse_does_not_take_the_keys_mark():
    """Main opened by keys; the list slid under the mouse left beside it, and the third mission was marked, not the first."""
    b = nexus("OnCTRowOver")
    assert b.index("m_ctUnder=row") < b.index("ifm_ctByKeys{returntrue;}") < b.index("SetSelected(row)")
    assert "ByKeys=false" not in b
    b = nexus("OnCTMissionOver")
    assert b.index("SetHovered(row)") < b.index("ifm_ctStep==2&&!m_ctByKeys{") < b.index("SetCurrentLine(")
    assert "ByKeys=false" not in b
    b = modio("CTLHover")
    assert b.index("m_ctlUnder=row") < b.index("if(m_ctlStep==1&&row>=0&&!(m_ctlByKeys)){") < b.index("SetSelected(row)")
    assert b.index("SetHovered(row);}if(m_ctlStep==2&&row>=0&&!(m_ctlByKeys)){") < b.index("SetCurrentLine(")
    assert "ByKeys=false" not in b


def test_the_row_under_the_mouse_is_marked_once_the_mouse_moves():
    """The hover event may come before the move that ends the keys' turn."""
    assert "m_ctByKeys{m_ctByKeys=false;CTPointerBack();}" in nexus("OnAxisInput")
    assert "m_ctlByKeys=false;CTLPointerBack();}" in modio("CTLPointerMoved")
    for b, n in ((nexus("CTPointerBack"), "ct"), (modio("CTLPointerBack"), "ctl")):
        assert b.index(f"SetSelected(m_{n}Under)") < b.index("FollowMouse()")
    for b, n in ((nexus("OnCTRowOut"), "ct"), (nexus("CTReset"), "ct"), (modio("OnQuestListLeave"), "ctl"), (modio("CTLReset"), "ctl")):
        assert f"m_{n}Under=-1" in b
