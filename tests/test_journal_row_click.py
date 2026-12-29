"""A click on a category row under the journal tab selects it.

Published 1.2.1 read the click from an OnRelease callback registered on the row, and it never arrived: hover worked, but
nothing stayed selected (load test ct-rowclick121-A2, 25 Dec 2026). The journal's global release handler, OnReleaseInput,
does deliver it (seen in the mod.io edition, modio-ctl-11).
"""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "mod" / "r6" / "scripts" / "CompletionTracker" / "JournalTab.reds"


def code():
    return re.sub(r"//[^\n]*", "", SRC.read_text(encoding="utf-8"))


def body(name):
    text = code()
    start = re.search(r"\bfunc " + name + r"\(", text)
    assert start, f"no function {name}"
    rest = text[start.start():]
    return rest[:rest.index("\n}")]


def test_a_click_is_read_in_the_global_release_handler_under_our_tab_only():
    b = body("OnReleaseInput")
    click = re.search(r'e\.IsAction\(n"click"\) \|\| e\.IsAction\(n"tap"\)\)? \{\s*this\.CTClickRow\(this\.m_ctList\.RowOf\(e\.GetTarget\(\)\)\);', b)
    assert click
    assert b.index("if this.m_ctOn {") < click.start() < b.index("return wrappedMethod(e);")


def test_a_click_is_not_also_registered_on_the_rows():
    """Two handlers for one click would select the row and clear it again."""
    assert not re.search(r'hits\[i\]\.RegisterToCallback\(n"OnRelease"', code())


def test_a_click_falls_back_to_the_hovered_row_and_keeps_it_picked():
    """Pointing at a row picks it already, so a click that cleared the pick undid it at once (A116, 29 Dec 2026)."""
    b = body("CTClickRow")
    assert "this.m_ctList.Hovered()" in b
    assert "SetSelected(row)" in b and "-1" not in b
    assert "this.CTShowPane();" in b


def test_leaving_the_tab_forgets_the_hovered_row():
    """Else the click that opens our tab again could select the row the mouse was last over."""
    b = body("CTShow")
    assert re.search(r"if !on \{\s*this\.m_ctList\.SetHovered\(-1\);", b)
