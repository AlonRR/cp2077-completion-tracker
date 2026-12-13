"""The details panel's category rows fit: a name never runs into its count (the 1.1.0 release shot, 13 Dec 2026).

What the 1.1.0 Load Game shot showed: "Phantom Liberty0/53". The count and % labels were created right-aligned, but an
inkText placed by its left edge rendered its text from that edge (the counts "11/41", "9/110", "1/73" start at one x in the
journal shot), so the count began where the label column ended. A right-aligned label is therefore placed by its right
edge (CTStyle.PlaceRight: anchor top-right, pivot (1, 0)), the way the panel itself is placed on the load screen.

Widths are modelled from that shot (size 34, 3840-unit screen): "Phantom Liberty" spans about 230 units, 0.45 em a
character; digits and "/" about 0.48 em. Totals are the game's (2.5 with Phantom Liberty), Mods taken at three digits.
"""
import re

from test_redscript_static import reds, strip_comments

LETTER_EM = 0.45
DIGIT_EM = 0.48
MIN_GAP_EM = 0.4
TOTALS = {"Main": 41, "Side": 110, "Gigs": 73, "NCPD": 46, "Cyberpsychos": 17, "Phantom Liberty": 53, "Other": 3,
          "Mods": 999}


def panels():
    """(width, row size) of every CTDetailsView.Create call."""
    text = reds("LoadScreen.reds") + reds("JournalTab.reds")
    found = [(float(w), int(r)) for w, r in re.findall(r"CTDetailsView\.Create\(([\d.]+), (\d+), \d+\)", text)]
    assert len(found) == 2, found
    return found


def set_row():
    body = strip_comments(reds("DetailsPanel.reds"))
    m = re.search(r"private func SetRow\(.*?\n  \}", body, re.S)
    assert m, "no SetRow in DetailsPanel.reds"
    return m.group(0)


def test_counts_and_percentages_are_placed_by_their_right_edge():
    row = set_row()
    for field in ("m_counts", "m_pcts"):
        assert re.search(r"CTStyle\.PlaceRight\(this\.%s\[slot\]" % field, row), field + " is not placed by its right edge"
        assert not re.search(r"CTStyle\.Place\(this\.%s\[slot\]" % field, row), field + " is still placed by its left edge"


def test_only_right_edge_placed_labels_ask_for_right_alignment():
    body = strip_comments(reds("DetailsPanel.reds"))
    right = re.findall(r'CTStyle\.Label\(root, n"(\w+)"[^;]*textHorizontalAlignment\.Right\)', body)
    assert sorted(right) == ["count", "rowPct"], right


def test_every_category_name_clears_its_longest_count():
    row = set_row()
    m = re.search(r"let pctW = this\.m_row \* ([\d.]+);", row)
    assert m, "SetRow has no pctW"
    pct_em = float(m.group(1))
    for width, size in panels():
        pad = size * 0.5
        count_right = width - pad - pct_em * size
        for name, total in TOTALS.items():
            label_end = pad + len(name) * LETTER_EM * size
            count = "%d/%d" % (total, total)
            count_start = count_right - len(count) * DIGIT_EM * size
            assert count_start - label_end >= MIN_GAP_EM * size, (width, name, count_start - label_end)
