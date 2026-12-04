"""scripts/build_catalogue.py: journal_tree.tsv (probe output) -> catalogue.tsv. Synthetic rows only."""

import subprocess
import sys
from pathlib import Path

from tracker.catalogue import build_catalogue, read_catalogue

ROOT = Path(__file__).resolve().parent.parent
HEADER = "depth\thash\tid\tpath\tclass\tstate\ttype\tep1\terr\n"


def row(h, path, cls="gameJournalQuest", qtype="SideQuest", ep1="false", depth=1):
    return f"{depth}\t{h}\t7\t{path}\t{cls}\tInactive\t{qtype}\t{ep1}\t\n"


def write_tree(tmp_path, rows):
    p = tmp_path / "journal_tree.tsv"
    p.write_text(HEADER + "".join(rows), encoding="utf-8", newline="")
    return p


def test_keeps_only_quest_rows(tmp_path):
    p = write_tree(tmp_path, [
        row(1, "/quests/side_quest/sq001"),
        row(2, "/quests/side_quest", cls="gameJournalFolderEntry"),
        row(3, "/quests/side_quest/sq001/ph1", cls="gameJournalQuestPhase"),
        row(4, "/quests/side_quest/sq001/ph1/o1", cls="gameJournalQuestObjective"),
    ])
    assert [r.hash for r in build_catalogue(p)] == [1]


def test_negative_hash_masked_to_unsigned_u32(tmp_path):
    p = write_tree(tmp_path, [row(-1, "/quests/side_quest/a"), row(-2147483648, "/quests/side_quest/b")])
    assert sorted(r.hash for r in build_catalogue(p)) == [0x80000000, 0xFFFFFFFF]


def test_leading_slash_stripped_and_fields_kept(tmp_path):
    p = write_tree(tmp_path, [row(5, "/ep1/quests/side_quest/x", qtype="SideQuest", ep1="true")])
    (r,) = build_catalogue(p)
    assert (r.path, r.type, r.ep1) == ("ep1/quests/side_quest/x", "SideQuest", True)


def test_ep1_flag_spellings(tmp_path):
    p = write_tree(tmp_path, [row(1, "/q/a", ep1="true"), row(2, "/q/b", ep1="1"), row(3, "/q/c", ep1="false"),
                              row(4, "/q/d", ep1="0"), row(5, "/q/e", ep1="")])
    assert {r.hash: r.ep1 for r in build_catalogue(p)} == {1: True, 2: True, 3: False, 4: False, 5: False}


def test_duplicate_hash_kept_once(tmp_path):
    p = write_tree(tmp_path, [row(9, "/q/a"), row(9, "/q/a", depth=2)])
    assert len(build_catalogue(p)) == 1


def test_sorted_by_path_then_hash_whatever_the_input_order(tmp_path):
    a = [row(30, "/q/b"), row(20, "/q/a"), row(10, "/q/c")]
    p1 = write_tree(tmp_path, a)
    out1 = build_catalogue(p1)
    p1.write_text(HEADER + "".join(reversed(a)), encoding="utf-8", newline="")
    assert out1 == build_catalogue(p1)
    assert [r.path for r in out1] == ["q/a", "q/b", "q/c"]


def test_cli_writes_tsv_deterministically_and_round_trips(tmp_path):
    p = write_tree(tmp_path, [row(-5, "/quests/main_quest/q1", qtype="MainQuest"), row(6, "/ep1/quests/x", ep1="true")])
    outs = []
    for name in ("a.tsv", "b.tsv"):
        out = tmp_path / name
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_catalogue.py"), str(p), "-o", str(out)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        outs.append(out.read_bytes())
    assert outs[0] == outs[1]
    assert outs[0].startswith(b"hash\tpath\ttype\tep1\n")
    rows = read_catalogue(tmp_path / "a.tsv")
    assert [(r.hash, r.path, r.ep1) for r in rows] == [(6, "ep1/quests/x", True), (4294967291, "quests/main_quest/q1", False)]


def test_cli_missing_input_exits_nonzero(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_catalogue.py"), str(tmp_path / "nope.tsv"), "-o",
                        str(tmp_path / "o.tsv")], capture_output=True, text=True)
    assert r.returncode != 0


def test_cli_creates_missing_output_folder(tmp_path):
    # found by the save fixer session's real-save check (4 Dec 2026): -o into a folder that did not exist failed
    p = write_tree(tmp_path, [row(1, "/quests/side_quest/sq001")])
    out = tmp_path / "not" / "yet" / "catalogue.tsv"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_catalogue.py"), str(p), "-o", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert [x.hash for x in read_catalogue(out)] == [1]
