"""The journal tab's three panels in the Nexus edition (docs/mission-panels.md): categories, a category's missions, the game's
mission page. Static: only a load test shows the slide, the focus and the scrolling themselves."""

import re
from pathlib import Path

REDS = Path(__file__).resolve().parent.parent / "mod" / "r6" / "scripts" / "CompletionTracker"


def code(name):
    return re.sub(r"//[^\n]*", "", (REDS / name).read_text(encoding="utf-8"))


def body(text, name):
    m = re.search(r"\bfunc " + name + r"\([^{]*\{", text)
    assert m, f"no function {name}"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1]


def tab(name):
    return body(code("JournalTab.reds"), name)


def missions(name):
    return body(code("MissionList.reds"), name)


# ---- the list ----

def test_open_missions_on_top_then_finished_with_failed_under_them_then_a_number():
    b = missions("Show")
    order = [b.index(s) for s in ('"OPEN  "', "m.open", '"FINISHED  "', "m.finished", "m.failed", '" not found yet"')]
    assert order == sorted(order)
    assert re.search(r"b\.total - m\.Count\(\)", b)  # the rest of the total, never names


def test_a_failed_mission_says_so_beside_its_name():
    assert '"Failed"' in missions("Paint")


def test_names_come_from_the_journal_when_a_row_is_drawn():
    """Only the rows on screen ask for a name, so a long category costs no more than a short one."""
    text = code("MissionList.reds")
    assert text.count("GetTitle(") == 1
    assert "GetEntry(Cast<Uint32>(" in text
    assert "this.TitleOf(" in missions("Paint")


def test_a_header_line_is_never_the_current_mission():
    assert "IsMission(" in missions("Move") and "IsMission(" in missions("SetCurrentLine")


def test_the_list_scrolls_inside_its_rows_and_keeps_the_current_mission_in_view():
    assert "this.Reveal(" in missions("Move")
    assert "this.MaxOffset()" in missions("Scroll")


def test_the_same_category_shown_again_keeps_its_place():
    """A fresh count arrives about a second after the journal opens; the reader must not be thrown to the top."""
    assert re.search(r"cat != this\.m_cat", missions("Show"))


# ---- the three steps ----

def test_a_category_under_the_mouse_or_the_keys_shows_its_missions_and_none_shows_the_overall_figure():
    b = tab("CTShowPane")
    assert "this.m_ctMissions.Show(" in b and "this.m_ctView.ShowFigures(" in b
    assert "this.m_ctMissions.Root().SetVisible(cat >= 0)" in b and "this.m_ctView.Root().SetVisible(cat < 0)" in b
    assert "SetSelected(row)" in tab("OnCTRowOver")  # the category stays picked on the way across to its missions


def test_a_category_without_missions_is_not_entered():
    b = tab("CTOpenCategory")
    assert re.search(r"\.Count\(\) == 0 \{\s*return false;", b)
    assert b.index("Count() == 0") < b.index("this.CTGoTo(2)")


def test_a_click_enters_a_category_before_the_old_toggle_can_clear_it():
    b = tab("CTClickRow")
    assert b.index("this.CTOpenCategory(row)") < b.index("SetSelected(")


def test_a_mission_click_goes_to_the_page():
    assert "this.CTGoTo(3)" in tab("CTClickMission")
    b = tab("OnReleaseInput")
    assert "this.CTClickMission(e.GetTarget())" in b


def test_after_a_move_by_keys_the_marked_row_wins_over_the_one_under_the_cursor():
    """The pad's cursor rests where it was while up and down mark another row; select must mean the marked one."""
    b = tab("CTClickRow")
    assert re.search(r"if this\.m_ctByKeys && this\.m_ctList\.Selected\(\) >= 0 \{\s*row = this\.m_ctList\.Selected\(\);\s*\} else", b)
    b = tab("CTClickMission")
    # not at step 3: a hover there changes nothing, so the flag could be stale when the mouse clicks another mission
    assert re.search(r"if this\.m_ctByKeys && this\.m_ctStep < 3 \{\s*line = -1;", b)
    assert b.index("line = -1;") < b.index("SetCurrentLine(line)")


def test_back_goes_one_step_and_closes_only_from_the_categories():
    text = code("JournalTab.reds")
    assert re.search(r"@wrapMethod\(questLogGameController\)\s+protected cb func OnBack\(userData: ref<IScriptable>\) -> Bool", text)
    b = tab("OnBack")
    assert re.search(r"if this\.m_ctOn && this\.m_ctStep > 1 \{\s*this\.CTGoTo\(this\.m_ctStep - 1\);", b)
    assert re.search(r"else \{\s*result = wrappedMethod\(userData\);", b)


def test_another_filter_starts_again_at_the_categories():
    show = tab("CTShow")
    left = show[show.index("else if this.m_ctShown"):]
    assert "this.CTReset()" in left
    assert left.index("this.CTReset()") < left.index("this.UpdateTrackingInputHint()")  # the game's quest first, then its hint
    b = tab("CTReset")
    assert "this.m_ctStep = 1" in b and "SetSelected(-1)" in b and "this.CTGiveBackPage()" in b


# ---- the mission page is the game's own ----

def test_the_page_is_filled_by_the_games_own_code():
    b = tab("CTShowPage")
    assert "this.DisplayQuestData(quest, false)" in b and "this.m_questData = quest" in b


def test_the_games_quest_is_kept_and_put_back():
    """The game's track key and its filters go by the quest it last displayed: ours must not stay there."""
    assert "this.m_ctGameQuest = this.m_questData" in tab("CTGoTo")
    b = tab("CTGiveBackPage")
    assert "this.m_questData = this.m_ctGameQuest" in b and "this.DisplayQuestData(this.m_ctGameQuest, true)" in b
    assert "this.m_ctGameQuest = this.m_questData" in tab("CTKeepPane")  # the game picked another one meanwhile


def test_track_and_map_only_on_the_page_of_an_open_mission():
    live = tab("CTPageLive")
    assert "this.m_ctStep == 3" in live and "CurrentIsOpen()" in live
    b = tab("OnReleaseInput")
    for action in ("track", "toggle_map", "open_map_link"):
        assert f'e.IsAction(n"{action}")' in b, action
    assert b.count("!this.CTPageLive()") >= 1
    assert "this.CTPageLive()" in tab("CTHints")


def test_the_page_takes_no_clicks_until_it_has_the_focus():
    """Its objectives and links would track or open the map at step 2 already."""
    assert "this.m_ctShield.SetVisible(this.m_ctStep == 2)" in tab("CTApply")


# ---- scrolling and the slide ----

def test_the_wheel_and_the_right_stick_scroll_the_missions():
    text = code("JournalTab.reds")
    assert re.search(r"@wrapMethod\(questLogGameController\)\s+protected cb func OnAxisInput\(evt: ref<inkPointerEvent>\) -> Bool", text)
    b = tab("OnAxisInput")
    assert 'evt.IsAction(n"mouse_wheel")' in b and 'evt.IsAction(n"right_stick_y")' in b
    assert "this.m_ctStep < 3" in b  # on the page the game's own scrolling has it


def test_the_panels_slide_as_mocked_up():
    b = tab("CTSlide")
    assert "new inkAnimMargin()" in b and "SetDuration(0.25)" in b and "inkanimInterpolationMode.EasyOut" in b
    assert "StopAllAnimations()" in b  # Back during a slide starts from where the panel is


def test_the_new_file_changes_no_tracking_and_no_fixed_colour():
    text = code("MissionList.reds")
    assert re.search(r"^module CompletionTracker\s*$", text, re.M)
    for name in ("TrackEntry", "UntrackEntry", "RequestChangeTrackedObjective", "SetEntryVisited", "ChangeEntryState", "HDRColor"):
        assert name not in text, name
    assert not re.search(r"n\"\w*[Tt]rack", text)  # as the other files: only JournalTab names the track key
