"""The compare report (scripts/compare_save_journal.py) on a tiny synthetic node and TSV."""

import importlib.util
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    spec = importlib.util.spec_from_file_location("compare_save_journal", os.path.join(ROOT, "scripts", "compare_save_journal.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_node(path, rows):
    data = struct.pack("<II", 229, len(rows)) + b"".join(struct.pack("<II", h, s) + bytes(7) for h, s in rows) + struct.pack("<I", 0)
    path.write_bytes(data)


V2 = "id\thash\tpath\ttype\tstate\tep1\ttitle\terr\n"


def test_report_counts(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2), (2, 3), (3, 3), (9, 1)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2 + "a\t1\tp\tq\tActive\t\tA\t\nb\t2\tp\tq\tFailed\t\tB\t\nc\t4\tp\tq\tSucceeded\t\tC\t\n", encoding="utf-8")
    rc = load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "entries in node: 4" in out
    assert "entries in tsv: 3" in out
    assert "matched by hash: 2" in out
    assert "state agree: 1, differ: 1" in out
    assert "only in node: 2" in out and "only in tsv: 1" in out
    assert "tsv state Active: 1 of 1 agree" in out
    assert "tsv state Failed: 0 of 1 agree" in out


def test_hex_and_suffixed_hashes(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(255, 2), (7, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2 + "a\t0xFF\tp\tq\tActive\t\tA\t\nb\t7ULL\tp\tq\tActive\t\tB\t\n", encoding="utf-8")
    load().main([str(node), str(tsv)])
    assert "matched by hash: 2" in capsys.readouterr().out


def test_v1_tsv_without_hash_column(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text("id\tpath\ttype\tstate\tep1\ttitle\terr\na\tp\tq\tActive\t\tA\t\n", encoding="utf-8")
    rc = load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    assert rc == 0 and "no hash column" in out


def test_bad_node_is_reported_not_raised(tmp_path, capsys):
    node = tmp_path / "J.bin"
    node.write_bytes(b"\x05\x00\x00\x00")
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2, encoding="utf-8")
    assert load().main([str(node), str(tsv)]) == 0
    assert "offset" in capsys.readouterr().out


def test_negative_signed_hash_in_tsv(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(0xFFFFFFFF, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2 + "a\t-1\tp\tq\tActive\t\tA\t\n", encoding="utf-8")
    load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    assert "matched by hash: 1" in out and "state agree: 1" in out


def test_wrong_argument_count_prints_usage(tmp_path, capsys):
    mod = load()
    assert mod.main([]) == 0
    assert capsys.readouterr().out.startswith("usage:")
    assert mod.main(["a", "b", "c"]) == 0
    assert capsys.readouterr().out.startswith("usage:")


def test_unhashed_row_is_counted(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2 + "a\t1\tp\tq\tActive\t\tA\t\nb\tzz\tp\tq\tActive\t\tB\t\n", encoding="utf-8")
    load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    assert "tsv rows without a usable hash: 1" in out
    assert "matched by hash: 1" in out


def test_header_only_tsv_stops_before_the_match_report(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2, encoding="utf-8")
    assert load().main([str(node), str(tsv)]) == 0
    out = capsys.readouterr().out
    assert "entries in tsv: 0" in out
    assert "matched by hash" not in out and "no hash column" not in out


def test_tail_bytes_line_counts_bytes_not_entries(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2), (2, 2), (3, 2)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2, encoding="utf-8")
    load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    assert "entries in node: 3" in out
    assert "node bytes after the tracked quest: 0" in out


def test_differing_state_is_listed_and_agreeing_is_not(tmp_path, capsys):
    node = tmp_path / "J.bin"
    write_node(node, [(1, 2), (2, 3)])
    tsv = tmp_path / "d.tsv"
    tsv.write_text(V2 + "a\t1\tp\tq\tActive\t\tA\t\nb\t2\tp\tq\tActive\t\tB\t\n", encoding="utf-8")
    load().main([str(node), str(tsv)])
    out = capsys.readouterr().out
    diff_lines = [ln for ln in out.splitlines() if ln.startswith("  differ:")]
    assert len(diff_lines) == 1
    assert "hash 2 " in diff_lines[0] and "tsv=Active" in diff_lines[0] and "id=b" in diff_lines[0]
