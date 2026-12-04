"""Synthetic sav.dat and journal-node builders for the tests. No real save data. The container layout is the one read from
2.x saves and described in tracker/save_container.py; the builder is written here independently of the reader."""

import struct

import lz4.block

from tracker.save_journal import NODE_ID_FMT


def packed_int(v):
    neg, v = v < 0, abs(v)
    first = (0x80 if neg else 0) | (v & 0x3F)
    v >>= 6
    out = bytearray()
    if v:
        first |= 0x40
    out.append(first)
    while v:
        c = v & 0x7F
        v >>= 7
        out.append(c | (0x80 if v else 0))
    return bytes(out)


def name_bytes(s):
    return packed_int(-len(s)) + s.encode("ascii")


def make_save(nodes, chunk=64, base=None):
    """nodes: list of (name, payload bytes). Header, FZLC table, 4ZLX chunks of `chunk` bytes, EDON table, trailer."""
    data = b"".join(p for _, p in nodes)
    pieces = [data[i:i + chunk] for i in range(0, len(data), chunk)]
    base = base or max(200, 35 + 12 * len(pieces) + 16)
    body, table, off = b"", [], base
    for p in pieces:
        c = b"4ZLX" + struct.pack("<I", len(p)) + lz4.block.compress(p, store_size=False)
        table.append((off, len(c), len(p)))
        body += c
        off += len(c)
    head = b"VASC" + b"\x15\x01\x00\x00" + b"\x00" * 19 + b"FZLC" + struct.pack("<I", len(table))
    head += b"".join(struct.pack("<III", *t) for t in table)
    head += b"\x00" * (base - len(head))
    nt = b"EDON" + packed_int(len(nodes))
    o = base
    for k, (name, nd) in enumerate(nodes):
        nt += name_bytes(name) + struct.pack("<iiii", k + 1 if k + 1 < len(nodes) else -1, -1, o, len(nd))
        o += len(nd)
    tpos = base + len(body)
    return head + body + nt + struct.pack("<I", tpos) + b"ENOD"


def journal_payload(states, tracked=0, tail=b"\x00\x01", node_id=3):
    """A JournalManager payload in the measured layout. states: list of (hash, state int)."""
    out = struct.pack(NODE_ID_FMT, node_id) + struct.pack("<I", len(states))
    for h, s in states:
        out += struct.pack("<II7s", h & 0xFFFFFFFF, s, bytes(7))
    return out + struct.pack("<I", tracked) + tail
