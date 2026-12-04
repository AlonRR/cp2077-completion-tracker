"""tracker/save_container.py: find a node by name in a (synthetic) sav.dat and return its payload."""

import pytest

from tests.synth_save import make_save
from tracker.save_container import NodeNotFound, SaveContainerError, find_node, list_nodes, read_node

NODES = [("Alpha", b"a" * 50), ("JournalManager", bytes(range(200))), ("Omega", b"z" * 70)]


def test_finds_node_across_chunk_boundaries():
    raw = make_save(NODES, chunk=64)  # the 200-byte payload spans four chunks
    assert find_node(raw, "JournalManager") == bytes(range(200))
    assert find_node(raw, "Alpha") == b"a" * 50
    assert find_node(raw, "Omega") == b"z" * 70


def test_single_chunk_and_odd_chunk_sizes():
    for chunk in (7, 64, 10_000):
        assert find_node(make_save(NODES, chunk=chunk), "JournalManager") == bytes(range(200))


def test_lists_nodes_with_names_in_table_order():
    assert [n.name for n in list_nodes(make_save(NODES))] == ["Alpha", "JournalManager", "Omega"]


def test_first_node_with_a_name_wins():
    raw = make_save([("X", b"one"), ("X", b"two")])
    assert find_node(raw, "X") == b"one"


def test_missing_node_raises_named_error():
    with pytest.raises(NodeNotFound, match="JournalManager"):
        find_node(make_save([("Alpha", b"a")]), "JournalManager")


def test_empty_payload_node():
    assert find_node(make_save([("A", b"abc"), ("E", b""), ("B", b"x")]), "E") == b""


@pytest.mark.parametrize("cut", [lambda r: r[:-4], lambda r: r[:10], lambda r: b"", lambda r: r[:-4] + b"XXXX"])
def test_damaged_container_is_a_container_error_not_a_crash(cut):
    with pytest.raises(SaveContainerError):
        find_node(cut(make_save(NODES)), "JournalManager")


def test_bad_chunk_magic_rejected():
    raw = bytearray(make_save(NODES))
    raw[200:204] = b"BAD!"
    with pytest.raises(SaveContainerError, match="4ZLX"):
        find_node(bytes(raw), "JournalManager")


def test_corrupt_lz4_data_rejected():
    raw = bytearray(make_save(NODES, chunk=10_000))
    raw[210:230] = b"\xff" * 20
    with pytest.raises(SaveContainerError):
        find_node(bytes(raw), "JournalManager")


def test_node_outside_data_rejected():
    raw = make_save([("A", b"abc")])
    # the node table sits at the end: patch the node's size (last int32 before the 8-byte trailer) to run past the data
    patched = raw[:-12] + (10_000).to_bytes(4, "little") + raw[-8:]
    with pytest.raises(SaveContainerError, match="outside"):
        find_node(patched, "A")


def test_read_node_opens_read_only_and_leaves_the_file_unchanged(tmp_path):
    p = tmp_path / "sav.dat"
    raw = make_save(NODES)
    p.write_bytes(raw)
    before = p.stat().st_mtime_ns
    assert read_node(p, "Omega") == b"z" * 70
    assert p.read_bytes() == raw and p.stat().st_mtime_ns == before
