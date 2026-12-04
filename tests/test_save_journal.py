"""Parser for the JournalManager node, on synthetic bytes only (no save data)."""

import struct

import pytest

from tracker.save_journal import JournalFormatError, parse_journal_node


NODE_ID = 229  # the node's index, the first u32 of the dump (measured)


def entry(h, state, rest=b"\x00" * 7):
    return struct.pack("<II", h, state) + rest  # 15 bytes: hash, state, 7 bytes not decoded


def node(entries, tracked=0, tail=b""):
    return struct.pack("<II", NODE_ID, len(entries)) + b"".join(entries) + struct.pack("<I", tracked) + tail


def test_round_trip():
    j = parse_journal_node(node([entry(10, 2, bytes(range(7))), entry(11, 3), entry(12, 4), entry(13, 1)], tracked=11))
    assert [e.hash for e in j.entries] == [10, 11, 12, 13]
    assert [e.state_name for e in j.entries] == ["Active", "Succeeded", "Failed", "Inactive"]
    assert j.entries[0].rest == bytes(range(7))
    assert j.node_id == NODE_ID
    assert j.tracked_quest == 11
    assert j.by_hash()[12].state == 4


def test_empty_node():
    j = parse_journal_node(node([], tracked=0))
    assert j.entries == [] and j.tracked_quest == 0


def test_unknown_state_rejected_with_offset():
    # 8 = id + count; entry 1 starts at 8 + 15; its state is 4 bytes in
    with pytest.raises(JournalFormatError, match=r"offset 27: state 99"):
        parse_journal_node(node([entry(1, 2), entry(2, 99)]))


def test_tail_kept_raw():
    j = parse_journal_node(node([entry(1, 2)], tracked=1, tail=b"\x00\x00\x00\x00\xaa"))
    assert j.tracked_quest == 1 and j.tail == b"\x00\x00\x00\x00\xaa"


def test_count_too_large_rejected():
    data = struct.pack("<II", NODE_ID, 5) + entry(1, 2) + struct.pack("<I", 0)
    with pytest.raises(JournalFormatError, match="offset 8"):
        parse_journal_node(data)


def test_truncated_header_and_tracked():
    with pytest.raises(JournalFormatError, match="offset 0"):
        parse_journal_node(b"\x00")
    with pytest.raises(JournalFormatError, match="offset"):
        parse_journal_node(struct.pack("<II", NODE_ID, 0))


def test_duplicate_hash_rejected():
    with pytest.raises(JournalFormatError, match="duplicate"):
        parse_journal_node(node([entry(1, 2), entry(1, 3)]))


def test_non_bytes_rejected():
    with pytest.raises(TypeError):
        parse_journal_node("abc")
