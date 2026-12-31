"""A controller's select button with nothing under its cursor, and the game's frame beside our mark.

Seen in the first test with controller buttons only (pad1, 31 Dec 2026, docs/pad-button-test.md): A did nothing on the marked
mission until up or down had been pressed, and the game's own frame sat on a filter button while the mark was on a mission.
"""
import pytest

from tests.test_panel_clicks import MODIO, NEXUS, body, modio, nexus

EDITIONS = {
    "nexus": {"tab": nexus, "takes": "CTPadTakesMark", "follow": "CTFrameToMark", "pad": "CTOnPad", "handler": "OnReleaseInput",
              "slid": (NEXUS / "JournalTab.reds", "OnCTSlid"), "slide": "CTSlide", "goto": "CTGoTo", "keys": "m_ctByKeys", "move": ("CTMovedByKeys", "CTMoveMission"),
              "lists": (NEXUS / "CategoryList.reds", NEXUS / "MissionList.reds")},
    "modio": {"tab": modio, "takes": "CTLPadTakesMark", "follow": "CTLFrameToMark", "pad": "CTLOnPad", "handler": "CTLClick",
              "slid": (MODIO / "Missions.script", "OnCTLSlid"), "slide": "CTLSlide", "goto": "CTLGoTo", "keys": "m_ctlByKeys", "move": ("CTLMoveByKeys",),
              "lists": (MODIO / "View.script", MODIO / "Missions.script")},
}


@pytest.fixture(params=EDITIONS)
def ed(request):
    return EDITIONS[request.param]


def test_select_asks_for_the_mark_before_it_picks_a_row(ed):
    b = ed["tab"](ed["handler"])
    first_click = "ClickMission(e.GetTarget())" if ed["tab"] is nexus else "CTLClickMission(target)"
    assert b.index(ed["takes"] + "(") < b.index(first_click)


def test_only_a_controller_takes_the_mark(ed):
    """A mouse click on an empty place still does nothing."""
    b = ed["tab"](ed["takes"])
    assert "!" + ed["pad"] + "()" in b.replace("(" + ed["pad"] + "())", ed["pad"] + "()")
    assert "PlayerLastUsedPad()" in ed["tab"](ed["pad"])


def test_what_is_under_the_cursor_wins(ed):
    """The left stick moves a cursor: a row or the page under it is what select means."""
    b = ed["tab"](ed["takes"])
    assert b.count(".RowOf(target)") == 2
    assert b.count(".Hovered()") == 2
    assert "OverPage" in b
    assert b.index("return") < b.index(ed["keys"] + "=true")


def test_with_no_row_marked_select_marks_the_first(ed):
    b = ed["tab"](ed["takes"])
    assert ".Selected()<0" in b
    assert "Move" in b[b.index(".Selected()<0"):]


def test_the_frame_follows_each_move(ed):
    for name in ed["move"]:
        assert ed["follow"] + "()" in ed["tab"](name), name


def test_the_frame_follows_when_the_panels_have_stopped(ed):
    """While a panel slides its rows are somewhere else."""
    assert "OnFinish" in ed["tab"](ed["slide"]) and ed["slid"][1] in ed["tab"](ed["slide"])
    assert ed["follow"] + "()" in body(*ed["slid"])


def test_the_frame_is_moved_only_for_a_controller_that_marks_by_buttons(ed):
    """It would drag a mouse pointer along."""
    b = ed["tab"](ed["follow"])
    assert ed["keys"] in b
    assert ed["pad"] + "()" in b
    assert b.count(".MarkedHit()") == 2
    assert "SetCursorOverWidget(" in b


def test_the_marked_row_is_the_one_on_screen(ed):
    categories, missions = ed["lists"]
    assert "m_selected" in body(categories, "MarkedHit")
    assert "m_current-m_offset" in body(missions, "MarkedHit")


# ---- where the game's frame was left, run pad3 (31 Dec 2026) ----

def test_a_step_taken_on_a_controller_puts_the_frame_on_the_mark(ed):
    """After Back from a page the frame stayed on the page; after a select by the cursor it stayed round the whole list."""
    b = ed["tab"](ed["goto"])
    assert "if" + ed["pad"] + "()" in b or "if(" + ed["pad"] + "())" in b
    assert b.index(ed["keys"] + "=true") < b.index("ShowPane()") < b.index(ed["follow"] + "()")


def test_a_row_that_comes_under_the_cursor_as_the_tab_opens_gets_the_frame(ed):
    """Leaving the tab puts the cursor on the game's whole list, and on the way back a row of ours is under it."""
    over = ed["tab"]("OnCTRowOver" if ed["tab"] is nexus else "CTLHover")
    show = ed["tab"]("CTShow" if ed["tab"] is nexus else "CTLShow")
    moved = ed["tab"]("OnAxisInput" if ed["tab"] is nexus else "CTLPointerMoved")
    fresh = "m_ctFresh" if ed["tab"] is nexus else "m_ctlFresh"
    assert fresh + "=true" in show
    assert fresh + "=false" in moved
    assert fresh in over and (ed["follow"] + "()" in over or "CTMovedByKeys()" in over)
