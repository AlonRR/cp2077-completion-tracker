"""Parser for the JournalManager node, on synthetic bytes only (no save data)."""

import struct

import pytest

from tracker.save_journal import JournalFormatError, parse_journal_node


def entry(h, state, u1=0, u2=0):
    return struct.pack("<4I", h, state, u1, u2)


def node(entries, tracked=0, tail=b""):
    return struct.pack("<I", len(entries)) + b"".join(entries) + struct.pack("<I", tracked) + tail


def test_round_trip():
    j = parse_journal_node(node([entry(10, 2, 1, 7), entry(11, 3), entry(12, 4), entry(13, 1)], tracked=11))
    assert [e.hash for e in j.entries] == [10, 11, 12, 13]
    assert [e.state_name for e in j.entries] == ["Active", "Succeeded", "Failed", "Inactive"]
    assert (j.entries[0].unk1, j.entries[0].unk2) == (1, 7)
    assert j.tracked_quest == 11
    assert j.by_hash()[12].state == 4


def test_empty_node():
    j = parse_journal_node(node([], tracked=0))
    assert j.entries == [] and j.tracked_quest == 0


def test_unknown_state_is_kept_and_named():
    e = parse_journal_node(node([entry(1, 99)])).entries[0]
    assert e.state == 99 and e.state_name == "Unknown(99)"


def test_trailing_bytes_rejected_with_offset():
    data = node([entry(1, 2)], tail=b"\x00\x00")
    with pytest.raises(JournalFormatError, match=r"offset 24"):
        parse_journal_node(data)


def test_count_too_large_rejected():
    data = struct.pack("<I", 5) + entry(1, 2) + struct.pack("<I", 0)
    with pytest.raises(JournalFormatError, match="offset"):
        parse_journal_node(data)


def test_truncated_header_and_tracked():
    with pytest.raises(JournalFormatError, match="offset 0"):
        parse_journal_node(b"\x01\x00")
    with pytest.raises(JournalFormatError, match="offset"):
        parse_journal_node(struct.pack("<I", 0))


def test_duplicate_hash_rejected():
    with pytest.raises(JournalFormatError, match="duplicate"):
        parse_journal_node(node([entry(1, 2), entry(1, 3)]))


def test_non_bytes_rejected():
    with pytest.raises(TypeError):
        parse_journal_node("abc")
