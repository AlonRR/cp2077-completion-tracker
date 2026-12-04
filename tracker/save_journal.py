"""Parser for the JournalManager node of a Cyberpunk 2077 save (the node's payload bytes, already extracted).

Layout as documented by CyberCAT (see docs/research/save-progress-without-loading.md and docs/save-journal.md). It is
UNVERIFIED against a real 2.x save. Every layout fact lives in the constants below, so a 2.5 difference is one edit here.
"""

import struct
from dataclasses import dataclass, field

# --- the layout: edit here for a different game version ---------------------------------------------------------------
COUNT_FMT = "<I"  # number of entries
ENTRY_FMT = "<4I"  # per entry: path hash, state, unknown1, unknown2 (CyberCAT: Unk1_PathHash, Unk2_State, Unknown3/4)
TRACKED_FMT = "<I"  # after the entries: path hash of the tracked quest
# CyberCAT then has two further lists (uint32 count + uint64 each; uint32 count + 4 x uint32 each) and raw rest bytes.
# They are not parsed: strict mode treats them as trailing bytes; allow_trailing=True keeps them in JournalNode.tail.

# gameJournalEntryState order from CyberCAT's dumped enum. UNVERIFIED as the meaning of the stored field (CyberCAT calls
# it "Unk2_State"); the TSV compare (scripts/compare_save_journal.py) is the check.
STATE_NAMES = {0: "Undefined", 1: "Inactive", 2: "Active", 3: "Succeeded", 4: "Failed"}
# -----------------------------------------------------------------------------------------------------------------------

_COUNT_SIZE = struct.calcsize(COUNT_FMT)
_ENTRY_SIZE = struct.calcsize(ENTRY_FMT)
_TRACKED_SIZE = struct.calcsize(TRACKED_FMT)


class JournalFormatError(ValueError):
    """The bytes do not match the documented layout. The message names the byte offset."""


@dataclass(frozen=True)
class JournalEntry:
    hash: int
    state: int
    unk1: int
    unk2: int

    @property
    def state_name(self) -> str:
        return STATE_NAMES.get(self.state, f"Unknown({self.state})")


@dataclass
class JournalNode:
    entries: list = field(default_factory=list)
    tracked_quest: int = 0
    tail: bytes = b""

    def by_hash(self) -> dict:
        return {e.hash: e for e in self.entries}


def parse_journal_node(payload: bytes, *, skip: int = 0, allow_trailing: bool = False) -> JournalNode:
    """Parse the payload. `skip` drops that many leading bytes (CyberCAT skips 4, the node id, if the dump includes it).
    Offsets in errors count from the start of `payload`. Strict: bytes left after the tracked quest are an error unless
    `allow_trailing` (then they are returned in `.tail`)."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("payload must be bytes")
    data = bytes(payload)
    pos = skip
    if len(data) < pos + _COUNT_SIZE:
        raise JournalFormatError(f"offset {pos}: need {_COUNT_SIZE} bytes for the entry count, {max(len(data) - pos, 0)} left")
    (count,) = struct.unpack_from(COUNT_FMT, data, pos)
    pos += _COUNT_SIZE
    need = count * _ENTRY_SIZE + _TRACKED_SIZE
    if len(data) - pos < need:
        raise JournalFormatError(
            f"offset {pos}: count {count} needs {need} bytes (entries and tracked quest), {len(data) - pos} left"
        )
    entries, seen = [], set()
    for i in range(count):
        h, state, u1, u2 = struct.unpack_from(ENTRY_FMT, data, pos)
        if h in seen:
            raise JournalFormatError(f"offset {pos}: duplicate hash {h} (entry {i})")
        seen.add(h)
        entries.append(JournalEntry(h, state, u1, u2))
        pos += _ENTRY_SIZE
    (tracked,) = struct.unpack_from(TRACKED_FMT, data, pos)
    pos += _TRACKED_SIZE
    tail = data[pos:]
    if tail and not allow_trailing:
        raise JournalFormatError(f"offset {pos}: {len(tail)} trailing bytes after the tracked quest")
    return JournalNode(entries, tracked, tail)
