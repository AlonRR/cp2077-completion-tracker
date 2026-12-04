# Reading the journal from a save (design item D9, step a)

`tracker/save_journal.py` parses the payload of a save's `JournalManager` node. `scripts/compare_save_journal.py` checks it
against the probe's `journal_dump.tsv`. Background: `docs/research/save-progress-without-loading.md`.

## What the parser assumes

From CyberCAT's documented layout (source read as text only, last updated for game 1.2x):

- uint32 entry count, then per entry four little-endian uint32: path hash, state, unknown, unknown;
- then one uint32: the tracked quest's path hash;
- strict mode: nothing may follow. Wrong sizes raise `JournalFormatError` naming the byte offset. Duplicate hashes are an error.
- state names: 0 Undefined, 1 Inactive, 2 Active, 3 Succeeded, 4 Failed (CyberCAT's `gameJournalEntryState`). Other values are
  kept and named `Unknown(n)`.
- the layout constants are at the top of the module; a 2.5 change is an edit there.

## What is unverified

- That the layout holds for a 2.x/2.5 save at all. CyberCAT also has two further lists and raw bytes after the tracked quest,
  so a real node probably fails strict mode with "trailing bytes". `allow_trailing=True` (what the compare script uses) keeps
  them in `.tail`. Whether the dump from the save reader includes the 4-byte node id is unknown: `skip=4` handles it.
- That the stored field is the `gameJournalEntryState` value (CyberCAT calls it only "Unk2_State").
- That the hash equals the game's `GetEntryHash` (the compare is the test). Whether inactive entries are stored at all.

## Running the compare

The save fixer session puts node dumps in `out/save-nodes/<save>/JournalManager.bin` (gitignored). With the probe's output
(probe v2 has a `hash` column; v1 cannot be matched):

    uv run python scripts/compare_save_journal.py out/save-nodes/<save>/JournalManager.bin <path to journal_dump.tsv>

It prints entry counts, the number matched by hash, state agreement per TSV state (with each disagreement), and the hashes
found on one side only. It always exits 0. Hashes in the TSV may be decimal or `0x` hex.
