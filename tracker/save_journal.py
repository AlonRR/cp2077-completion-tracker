"""Parser for the JournalManager node of a Cyberpunk 2077 save (the node's payload bytes, already extracted).

The layout is MEASURED on two 2.5 saves, not CyberCAT's (4 x u32 per entry does not fit): see docs/save-journal.md for what
is measured and what is inferred. Every layout fact lives in the constants below, so a later difference is one edit here.
"""

import struct
from dataclasses import dataclass, field

# --- the layout: edit here for a different game version ---------------------------------------------------------------
NODE_ID_FMT = "<I"  # the node's index in the node table (measured: equals "index N of M" from the node table)
COUNT_FMT = "<I"  # number of entries
ENTRY_FMT = "<II7s"  # 15 bytes: path hash, state, 7 bytes not decoded (a u32 that is often 43200, then 3 bytes)
TRACKED_FMT = "<I"  # after the entries: path hash of the tracked quest (measured: it is one of the entry hashes)
# Everything after the tracked quest (further lists, a block of hashes) is not decoded and is returned raw in `tail`.

# gameJournalEntryState order. Measured: the node's state equals the game's GetEntryState for every hash matched.
STATE_NAMES = {0: "Undefined", 1: "Inactive", 2: "Active", 3: "Succeeded", 4: "Failed"}
VALID_STATES = {1, 2, 3, 4}  # the only values seen in real data; anything else means a misaligned stride -> error
# -----------------------------------------------------------------------------------------------------------------------

_ID_SIZE = struct.calcsize(NODE_ID_FMT)
_COUNT_SIZE = struct.calcsize(COUNT_FMT)
_ENTRY_SIZE = struct.calcsize(ENTRY_FMT)
_TRACKED_SIZE = struct.calcsize(TRACKED_FMT)


class JournalFormatError(ValueError):
    """The bytes do not match the layout. The message names the byte offset."""


@dataclass(frozen=True)
class JournalEntry:
    hash: int
    state: int
    rest: bytes

    @property
    def state_name(self) -> str:
        return STATE_NAMES.get(self.state, f"Unknown({self.state})")


@dataclass
class JournalNode:
    node_id: int = 0
    entries: list = field(default_factory=list)
    tracked_quest: int = 0
    tail: bytes = b""

    def by_hash(self) -> dict:
        return {e.hash: e for e in self.entries}


def parse_journal_node(payload: bytes) -> JournalNode:
    """Parse the payload. Offsets in errors count from its first byte. Strict on what is known: header, count against
    size, a state outside 1..4 and duplicate hashes are errors. Bytes after the tracked quest go to `.tail` unparsed."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("payload must be bytes")
    data = bytes(payload)
    if len(data) < _ID_SIZE + _COUNT_SIZE:
        raise JournalFormatError(f"offset 0: need {_ID_SIZE + _COUNT_SIZE} header bytes, {len(data)} present")
    (node_id,) = struct.unpack_from(NODE_ID_FMT, data, 0)
    pos = _ID_SIZE
    (count,) = struct.unpack_from(COUNT_FMT, data, pos)
    pos += _COUNT_SIZE
    need = count * _ENTRY_SIZE + _TRACKED_SIZE
    if len(data) - pos < need:
        raise JournalFormatError(
            f"offset {pos}: count {count} needs {need} bytes (entries and tracked quest), {len(data) - pos} left"
        )
    entries, seen = [], set()
    for i in range(count):
        h, state, rest = struct.unpack_from(ENTRY_FMT, data, pos)
        if state not in VALID_STATES:
            raise JournalFormatError(f"offset {pos + 4}: state {state} in entry {i} (expected one of {sorted(VALID_STATES)})")
        if h in seen:
            raise JournalFormatError(f"offset {pos}: duplicate hash {h} (entry {i})")
        seen.add(h)
        entries.append(JournalEntry(h, state, rest))
        pos += _ENTRY_SIZE
    (tracked,) = struct.unpack_from(TRACKED_FMT, data, pos)
    pos += _TRACKED_SIZE
    return JournalNode(node_id, entries, tracked, data[pos:])
