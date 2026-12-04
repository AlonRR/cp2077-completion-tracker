# Reading the journal from a save (design item D9, step a)

`tracker/save_journal.py` parses the payload of a save's `JournalManager` node. `scripts/compare_save_journal.py` checks it
against the probe's TSVs. Background: `docs/research/save-progress-without-loading.md`.

## Layout (measured on two 2.5 saves)

CyberCAT's layout (4 x u32 per entry) does **not** hold: with it the sizes do not add up. What does:

| Part | Bytes | Status |
|------|-------|--------|
| node id | u32 | measured: equals the node's index in the node table |
| entry count | u32 | measured |
| entries | count x 15 bytes: hash u32, state u32, 7 more bytes | stride measured (every entry's state is 1..4 on both saves) |
| tracked quest | u32 | measured: one of the entry hashes on both saves |
| tail | rest of the node (116 and 580 bytes on the two saves) | not decoded; returned raw in `.tail` |

All integers little-endian. The layout constants are at the top of the module; a later difference is one edit there.

## Measured

- Hash: the node's u32 equals the game's `GetEntryHash` (read as unsigned; the tree TSV prints it signed, the compare masks it).
- State: the node's u32 equals `GetEntryState` as 0 Undefined, 1 Inactive, 2 Active, 3 Succeeded, 4 Failed. Only 1..4 occur.
- Match rates (node vs probe v2, hashes matched / states agreeing):

| Save | Entries in node | journal_dump.tsv (quests) | journal_tree.tsv |
|------|-----------------|---------------------------|------------------|
| ManualSave-46 | 1189 | 17 / 17 | 651 / 651 |
| AutoSave-1 | 4688 | 105 / 105 | 2808 / 2808 |

  `journal_tree.tsv` holds 20000 rows on both runs, which looks like a row cap, so the large "only in tsv" and "only in node"
  counts there are not a finding. Zero state disagreements in any matched row.
- Both nodes' entry counts exceed the quest list: inactive entries are stored (the nodes hold phases, objectives and more).

## Inferred or unknown

- The 7 bytes after the state: often a u32 equal to 43200 followed by a small counter-like 3 bytes. Meaning unknown (a visited
  flag or timestamp is a guess). Kept raw as `JournalEntry.rest`.
- The tail (lists and a block of hashes) is not decoded.
- Whether other 2.x versions, or a save from a different play state, keep this layout: two saves only.
- The strictness that catches a layout change: count against size, a state outside 1..4, duplicate hashes. The tail is
  accepted whatever it holds, so a tail-only change goes unnoticed.

## Running the compare

The save fixer session puts node dumps in `out/save-nodes/<save>/JournalManager.bin` (gitignored). With the probe output
(v2 has a `hash` column; v1 cannot be matched):

    uv run python scripts/compare_save_journal.py out/save-nodes/<save>/JournalManager.bin out/probe-runs-v2/<save>/journal_dump.tsv

It prints entry counts, matches by hash, state agreement per TSV state with each disagreement, and the hashes on one side only.
It always exits 0. TSV hashes may be signed or unsigned decimal or `0x` hex. No dump is committed; tests use synthetic bytes.
