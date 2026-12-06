# The save scanner (D9 (a))

Reads each save's journal outside the game and writes one sidecar JSON per save, so the load-save screen can show a save's
completion without loading it (`docs/design.md`, D9). Code: `tracker/scan.py`, `tracker/save_container.py`,
`tracker/catalogue.py`; commands: `scripts/build_catalogue.py`, `scripts/scan_saves.py`.

## Read only on saves

The scanner opens `sav.dat` and `metadata.*.json` in mode `rb` / `r` and never writes, renames or deletes anything under the
saves folder. It refuses an `--out` folder that is the saves folder or inside it. Tests check the saves folder byte for byte
and mtime for mtime after a scan, and that no file under it is ever opened for writing. It does not launch or touch the game.

## Steps

1. `uv run python scripts/build_catalogue.py <journal_tree.tsv> -o <catalogue.tsv>`: keeps the `gameJournalQuest` rows of the
   probe's tree: hash (unsigned u32; the tree prints it signed), path (leading `/` stripped), type, ep1 flag; sorted by path
   then hash, one row per hash. The shipped catalogue is `data/quest_catalogue.tsv`: 453 quests, 56 of them Phantom
   Liberty, built from the probe v3 tree (5 Dec 2026; the same file from both saves). `tests/test_quest_catalogue.py` holds
   its size and that `count.lua` classifies every row; `scripts/build_vanilla.py` derives the vanilla list from it. The catalogue is the denominator: a quest the save has never
   met is not in the save's journal node, so the join counts it as `Inactive`.
2. `uv run python scripts/scan_saves.py <saves dir> --catalogue <catalogue.tsv> --out <dir>`: for every subfolder that has a
   `sav.dat` or a `metadata.*.json` (`ManualSave-N`, `AutoSave-N`, `QuickSave-N`, `PointOfNoReturn`, ...):
   - `tracker/save_container.py` finds the `JournalManager` node (chunked LZ4, node table; layout in its docstring);
   - `tracker/save_journal.py` parses it (`docs/save-journal.md`: measured on two saves);
   - the states join onto the catalogue by hash; entries in the save that the catalogue does not hold are ignored;
   - `tracker/scan.py` runs `mod/completion_tracker/count.lua` through lupa on the joined records: the rules exist only there.
     It passes the shipped vanilla list (`mod/completion_tracker/vanilla_quests.lua`, D15) and the mod's defaults: vehicle
     offers and mod quests are left out of the overall figures (D13, D15). A catalogue row outside the vanilla list is a mod's
     quest from the author's install, so it joins only when the save's journal holds it (Mods line); the others are skipped.
   Phantom Liberty counts when the metadata's `additionalContentIds` has `EP1`, or when the save holds an entry the
   catalogue flags ep1 (a save with no metadata still decides). The plugin adds the running game: there it also counts
   when `IsEP1()` is true, as the live journal does (`docs/research/red4ext-plugin.md`, Built).
3. One `<folder>.json` per save in `--out`, written by a temporary file and a rename.

Exit code 0 when the scan ran (the summary line gives `N saves, K ok, M errors`); 2 when it could not start.

## Sidecar

    { "ok": true, "scanner_version": "1", "catalogue_hash": "<sha256 of the catalogue file>", "folder": "ManualSave-3",
      "key": { "name", "internalName", "timestamp", "timestampString", "playthroughID", "saveType", "playTime", "level",
               "gameVersion" },                      // copied from the metadata, null when absent
      "dlc_ep1": false, "warnings": [],
      "overall": {"done", "total", "failed", "pct"}, // pct is null when total is 0
      "categories": { "main": {...}, "side": {...}, "gigs": {...}, "ncpd": {...}, "cyberpsycho": {...}, "ep1": {...}, "other": {...},
                      "mods": {...} },   // "mods" (D15) is in no overall figure; sidecars from before it have no such key
      "unclassified": [paths no rule matched], "journal_entries": 0, "catalogue_quests": 0, "missing_from_save": 0 }

A save that cannot be read gets `{ "ok": false, "error": "<Type: message>", "key": {...}, "warnings": [...], scanner_version,
catalogue_hash, folder }` and no figures; the scan goes on. Causes: damaged or missing `sav.dat`, no `JournalManager` node,
a journal layout that does not match (`docs/save-journal.md`: strict checks).

## Assumed, not measured

- **Container** (from the port repo's `scripts/save-reader.py`, MIT, same author; fresh code here, synthetic tests only):
  `VASC` header, `FZLC` chunk table, `4ZLX` LZ4 chunks, `EDON` node table at the end, `ENOD` trailer; node offsets are
  addresses relative to the first chunk's file offset. Not run against any real save in this work.
- **Metadata**: `metadata.9.json` as `{"Data": {"metadata": {...}}}` (shape seen in the port repo's tests); the names
  `internalName`, `timestamp`, `playthroughID`, `saveType` are the `SaveMetadataInfo` field names from
  `docs/research/display-and-saves.md`, and are assumed to be the JSON keys too (`name`, `playthroughID`, `playTime`, `level`,
  `additionalContentIds`, `timestampString`, `gameVersion` are seen in the port repo's tests). A key the file lacks stays null.
  The first real run should check which of these exist.
- A catalogue quest absent from the save's journal counts as `Inactive` (not done, in the total).

## Measured on a public 2.2 save (5 Dec 2026)

Nexus mod 14809's `ManualSave-49` (game version 2.2, `docs/counting.md`): the container and journal parse with no error
(8,303 entries), and the metadata keys `name`, `playthroughID`, `playTime`, `level`, `additionalContentIds`,
`timestampString`, `gameVersion` exist; it also has `finishedQuests` (space-separated names) and `activeQuests` (hex
hashes). **A trap for older saves:** 10 NCPD hustles its `finishedQuests` lists (`ma_hey_spr_11`, `ma_pac_wwd_02`,
`ma_std_arr_03`, `ma_std_rcr_08`, `ma_wat_lch_01`, `ma_wat_nid_01`/`02`/`03`/`06` absent, `ma_wat_lch_05` Active) are not
done in its journal by the 2.5 catalogue's hashes. Not yet known whether 2.5 moved those entries (new path, new hash) or
the game keeps NCPD completion elsewhere; the in-game count reads the live 2.5 journal, so this affects only the scanner
on saves from before 2.5.

## How the load screen will find the sidecars (to be wired later)

The folder name is not a field of a load-screen row (`docs/research/display-and-saves.md`, Q1), so the sidecar's file name is
for people; the loader reads every `*.json` in the sidecar folder and matches a row on the `key` block: `internalName` (with
`saveType`) first, then `timestamp`, then `playthroughID` with `playTime`. A row with no match shows nothing; an `ok: false`
sidecar shows nothing but may say why. A sidecar whose `catalogue_hash` or `scanner_version` differs from the mod's is stale.
