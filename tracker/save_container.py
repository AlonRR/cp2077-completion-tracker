"""Read one named node out of a Cyberpunk 2077 sav.dat. Read only: nothing here writes.

The layout was learned from the port repo's scripts/save-reader.py (same author, MIT) and is as read from 2.x saves; this is a
fresh implementation, tested on synthetic containers only:
- header "VASC" ..., then "FZLC", a u32 chunk count, and per chunk (file offset, compressed size, decompressed size) as u32 x3;
- each chunk is "4ZLX" + u32 decompressed size + an LZ4 block; the chunks laid end to end form the data, and the first chunk's
  file offset is the address of the data's first byte;
- the file ends with the node table's offset (u32) and "ENOD"; the table starts "EDON", a packed count, then per node a packed
  name (negative length = ASCII, positive = UTF-16 code units), then int32 next, child, offset, size; offset is an address in
  the data above.
Every layout fact is in this file, so a game-version difference is one edit here.
"""

import struct
from dataclasses import dataclass

import lz4.block

CHUNK_TABLE_MAGIC = b"FZLC"
CHUNK_MAGIC = b"4ZLX"
NODE_TABLE_MAGIC = b"EDON"
TRAILER_MAGIC = b"ENOD"


class SaveContainerError(ValueError):
    """The bytes are not a sav.dat in the known layout."""


class NodeNotFound(SaveContainerError):
    """The container is fine but has no node with that name."""


@dataclass(frozen=True)
class Node:
    id: int
    name: str
    next: int
    child: int
    offset: int
    size: int


def _packed_int(b, i):
    """CDPR packed int: first byte = sign 0x80, continue 0x40, 6 bits; later bytes 7 bits + continue 0x80."""
    c = b[i]
    i += 1
    neg, val, shift, more = c & 0x80, c & 0x3F, 6, c & 0x40
    while more:
        c = b[i]
        i += 1
        val |= (c & 0x7F) << shift
        shift += 7
        more = c & 0x80
    return (-val if neg else val), i


def _name(b, i):
    n, i = _packed_int(b, i)
    if n < 0:
        n = -n
        if i + n > len(b):
            raise IndexError
        return b[i:i + n].decode("ascii", "replace"), i + n
    if i + 2 * n > len(b):
        raise IndexError
    return b[i:i + 2 * n].decode("utf-16-le", "replace"), i + 2 * n


def list_nodes(raw: bytes) -> list:
    if raw[-4:] != TRAILER_MAGIC or len(raw) < 12:
        raise SaveContainerError("file does not end with ENOD")
    tpos = struct.unpack_from("<I", raw, len(raw) - 8)[0]
    if raw[tpos:tpos + 4] != NODE_TABLE_MAGIC:
        raise SaveContainerError(f"no EDON node table at {tpos}")
    try:
        count, i = _packed_int(raw, tpos + 4)
        out = []
        for k in range(count):
            name, i = _name(raw, i)
            nxt, child, off, size = struct.unpack_from("<iiii", raw, i)
            i += 16
            out.append(Node(k, name, nxt, child, off, size))
    except (IndexError, struct.error) as e:
        raise SaveContainerError(f"node table damaged: {e!r}") from e
    return out


def _data(raw: bytes):
    """(base address, decompressed data)."""
    i = raw.find(CHUNK_TABLE_MAGIC)
    if i < 0:
        raise SaveContainerError("no FZLC chunk table")
    try:
        count = struct.unpack_from("<I", raw, i + 4)[0]
        table = [struct.unpack_from("<III", raw, i + 8 + 12 * k) for k in range(count)]
    except struct.error as e:
        raise SaveContainerError(f"chunk table damaged: {e!r}") from e
    if not table:
        raise SaveContainerError("chunk table is empty")
    out = bytearray()
    for off, csize, dsize in table:
        if raw[off:off + 4] != CHUNK_MAGIC or csize < 8:
            raise SaveContainerError(f"chunk at {off} lacks 4ZLX")
        try:
            piece = lz4.block.decompress(raw[off + 8:off + csize], uncompressed_size=dsize)
        except Exception as e:  # lz4 raises LZ4BlockError; anything it raises on bad input is a damaged chunk
            raise SaveContainerError(f"chunk at {off}: LZ4 failed: {e}") from e
        if len(piece) != dsize:
            raise SaveContainerError(f"chunk at {off}: expected {dsize} bytes, got {len(piece)}")
        out += piece
    return table[0][0], bytes(out)


def find_node(raw: bytes, name: str) -> bytes:
    """Payload of the first node called `name`. NodeNotFound if absent, SaveContainerError if the container is damaged."""
    nodes = list_nodes(raw)
    node = next((n for n in nodes if n.name == name), None)
    if node is None:
        raise NodeNotFound(f"no node named {name!r} in {len(nodes)} nodes")
    base, data = _data(raw)
    start = node.offset - base
    if start < 0 or node.size < 0 or start + node.size > len(data):
        raise SaveContainerError(f"node {name!r} lies outside the data (offset {node.offset}, size {node.size})")
    return data[start:start + node.size]


def read_node(path, name: str) -> bytes:
    """find_node on a file, opened 'rb' only."""
    with open(path, "rb") as f:
        return find_node(f.read(), name)
