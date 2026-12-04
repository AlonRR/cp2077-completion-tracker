# Reading a save's progress without loading it (4 Dec 2026)

Read-only research for design item D9. No save file was opened, copied or read; nothing was run in the game; no downloaded code
was run. Each claim is **checked** (text of a source seen this session, with where) or **inferred** (reasoned, not verified).
"The install" is the port's game install, read as text only (`.reds`, `.lua`, the script string table).

## Short answer

- The journal's per-entry state **is stored in sav.dat**, in a node named `JournalManager`, and a third-party parser
  (CyberCAT) shows how to read it. It is parseable offline, from outside the game, with a small script.
- The engine gives a mod **no way to read another save's data** from inside the game. The load menu gets only the save's
  metadata. A background partial load is not feasible with the tools the install has.
- So the realistic route is a **companion tool outside the game** that reads each save's `JournalManager` node, and writes the
  figures to a sidecar file in the mod's folder, which the mod reads (Lua, inside its sandbox). Whether it is worth building
  depends on three unverified points in section 1 (hash, state values, completeness), each testable without the game.

## 1. sav.dat: where the journal states are

**Container** (checked): the RED modding wiki page "save file" (wiki.redmodding.org, file-formats/save-file-.dat) describes a
chunk table plus a node table; each node has a name, next-node, child-node, offset and size. The port's
`scripts/save-reader.py` implements the same (docstring: header, compressed chunks, `EDON` node table, `ENOD` trailer).

**Journal node** (checked, source): CyberCAT, `Deweh/CyberCAT`, files
`CyberCAT.Core/Classes/NodeRepresentations/JournalManager.cs` and `Classes/Parsers/JournalManagerParser.cs`;
`Constants.NodeNames.JOURNAL_MANAGER = "JournalManager"`. The parser reads, after skipping 4 bytes (the node id):

| Part | Layout |
|------|--------|
| entries | uint32 count, then per entry four uint32: `Unk1_PathHash`, `Unk2_State`, `Unknown3`, `Unknown4` |
| tracked quest | one uint32 (`Unk1_TrackedQuestPath`, a path hash) |
| unknown list A | uint32 count, then uint64 each (author's comment: "could be wrong, strings with length 2?") |
| unknown list B | uint32 count, then four uint32 each |
| rest | trailing bytes kept raw |

The same repo has `Enums/Dumped Enums/gameJournalEntryState.cs`: `Undefined 0, Inactive 1, Active 2, Succeeded 3, Failed 4`.

What this settles and what it does not:

- **Keyed by a hash of the journal path** (checked: field named `PathHash`; the game's `gameJournalPath` has `realPath`,
  `className`, `fileEntryIndex`). **Which hash is not established** by what I read. The in-game API has `GetEntryHash`
  (checked, name in the vanilla script table, `docs/research/journal-api.md`), so the mapping hash -> quest can be built in
  game (see Verification below) with no need to know the algorithm.
- **State values match `gameJournalEntryState`: inferred.** The field is called `Unk2_State` and CyberCAT's own authors left it
  "Unk"; the enum's 0..4 range is the obvious fit but nobody there states it. Needs a check.
- **Only changed entries stored (inactive = absent): unknown.** The author's name for the list is just `Entries`. Both layouts
  are possible; the count-per-save check below answers it. If inactive quests are absent, "total" must come from the live game
  (or a shipped 2.5 catalogue), not from the save, and absent counts as not started.
- **Unknown3 / Unknown4** per entry: probably visited flag and timestamp (inferred, `GetEntryTimestamp`, `IsEntryVisited`
  exist in the script table). Not needed for counting.
- **Staleness risk, checked:** CyberCAT.Core's last commit is 18 Jun 2021 (game 1.2x). The wiki's compatibility table lists
  later CyberCAT builds for 2.0 and later, so the node still exists in 2.x, but the 2.5 layout is **unchecked**. The
  port's `save-reader.py` lists nodes by name for 2.x saves, so "is there a node named `JournalManager` in a 2.5 save" is
  a one-line check there (not done: no save read).
- **Mod-added quests** (`CreateScriptedQuestFromTemplate`) would be keyed by hashes not in the vanilla catalogue; D1 already
  leaves them out, so they simply have no catalogue entry.

**The port's reader** (checked, read the code only, 367 lines): `scripts/save-reader.py` has `nodes` (list names, offsets,
sizes) and `dump` (write one node's bytes by name). Its only structured decoder is for the character-customisation node
(`CharacetrCustomization_Appearances`, the game's spelling) used by the torso fix. It does **not** decode the journal node;
`grep` for "Journal" in it finds nothing. But `dump SAV JournalManager` would hand over the raw node bytes, which the
CyberCAT layout above then parses. The container reader is therefore the hard part, and it exists.

**Other readers** (checked, names only): CyberCAT-SimpleGUI and its Reloaded fork; PixelRick's CyberpunkSaveEditor (C++,
holiday project); Night City Save Editor (desfpc, Rust; "Quests & Facts" means quest facts, not journal states). The RED wiki's
CyberCAT page says quest state is "currently not editable". None is known to export a journal list; a search found no tool
that reports completed quests from a sav.dat.

### Verification plan for section 1 (needs saves; for the user or the port session, not this agent)

1. `save-reader.py nodes` on one 2.5 save: does `JournalManager` exist, what size.
2. Parse it with the layout above (a 30-line Python function, tested offline first on a synthetic node built to that layout).
   Check: entry count, all states in 1..4, the tracked-quest hash is one of the entries.
3. In game, the probe (or a small CET script) dumps `GetEntryHash` for every quest `GetQuests` returns (all four filter
   flags), with its `GetEntryState`, from the same save just loaded. Compare: every hash in the save node should appear in
   the dump with the same state. A match on two saves proves hash, state meaning and completeness together; the count of
   inactive quests present in the node answers the "absent = inactive" question.

## 2. Engine API to read another save without loading it

**What the load menu reads** (checked, the install's `final.redscripts` string table plus a mod's source). Names present:
`LoadGameMenuGameController`, `SaveGameMenuGameController`, `SingleplayerMenuGameController`, each with `OnSaveMetadataReady`
(called with a `SaveMetadataInfo`); system requests `RequestSavesForLoad`, `RequestSavesForSave`, `RequestSavesCountSync`,
`GetLatestSaveMetadata`, `LoadSaveInGame`, `LoadSavedGame`, `LoadModdedSave`, `DeleteSavedGame`, `RequestSavedGameScreenshot`.
The installed mod QuestTrackingToggle (`init.lua` lines 2393-2410) does
`Observe('LoadGameMenuGameController', 'OnSaveMetadataReady', function(self, info) ... info.trackedQuest = ... end)`, so the
metadata object is available per row at display time and its string `trackedQuest` is **writable** from a mod.

**`SaveMetadataInfo` fields** (inferred: names in the string table around the type, not an authoritative struct dump):
`saveID`, `internalName`, `saveType`, `saveStatus`, `isModded`, `playthroughID`, `fileSize`, `locationName`, `level`,
`lifePath`, `playTime`, `playthroughTime`, `difficulty`, `trackedQuest`, `timestamp`, `gameVersion`, `isEp1Save`,
`additionalContentIds`, `initialLoadingScreenID`. Codeware adds `gameVersion` and `additionalContentIds` to
`LatestSaveMetadataInfo` (checked, `scripts/Base/Addons/LatestSaveMetadataInfo.reds`). There is no completion or journal field.
The on-disk `metadata.9.json` is the save-side source of these (wiki: a save is icon, a JSON file, `sav.dat`); I did not read
one, so its field list is unchecked, but it is by design small and holds no journal data (inferred from the list above).

**Partial load / peek: nothing exists.** No script-table name or Codeware/RED4ext-SDK-addon I found reads another save's
node data. Loading goes only through `LoadSaveInGame`/`LoadSavedGame`, which replaces the running session. A "background
partial load" would mean the engine deserialising a second save into a second set of game systems while one is running (or
sitting in the menu with no world, where the journal manager does not yet exist); the journal is a live game system
(`GameInstance.GetJournalManager`), not a standalone parser (inferred). **Not feasible** with redscript, CET or the install's
frameworks. Only a native plugin calling unexported engine save-reader functions could, which needs reverse engineering the
2.5 executable per patch, and it still has no world to put the data in.

## 3. Reading a save's journal from inside the game

- **CET Lua `io` is sandboxed to the mod's folder** (checked, source). CyberEngineTweaks `src/scripting/LuaSandbox.cpp`
  replaces `io.open`/`io.lines`/`os.rename`/`os.remove` with versions that call `GetLuaPath(path, sandboxRoot, ...)`; that
  function returns empty (so the open fails) for an absolute path, a path starting `..\`, or one whose resolved path leaves the
  root. So Lua cannot open the saves folder. (Symlinks/junctions inside the mod folder are not tested; relying on one would
  be a hack and fragile.)
- **RedFileSystem** (installed as a RED4ext plugin): reads and writes only inside its own storage directory under `r6`
  (Nexus mod 2380 page, as returned by a search; the page calls this a safeguard). Not able to reach the saves folder.
- **Codeware** (checked, repo tree): no file-system API; its save-related addons are `gameuiSaveHandlingController` and
  `LatestSaveMetadataInfo` fields only. `JournalManagerEx` adds `GetEntries`, for the live journal.
- **RedData, RedFunctions, MCMStorage** are installed too; I did not read them (names only; unverified whether any reaches
  outside its folder).
- **A custom RED4ext C++ plugin** could read any file with normal C++ `fstream`, so reading `sav.dat` is possible in
  principle: it would decompress (LZ4 chunks) and parse the node in C++ and expose a function to redscript/Lua. That is
  equivalent to the outside-the-game tool but linked into the game; needs a C++ build, a RED4ext SDK version matching 2.5,
  and the plugin install. It could not call "the engine's own save reader" for a non-running save (section 2).
- **Shipping a native plugin is the largest risk**: a crash in a RED4ext plugin takes the game down, and a mod that reads the
  user's saves wants user trust. Not recommended before the simpler routes.

## 4. Outside the game: a companion tool

**Prior art for the pattern** (checked): QuestTrackingToggle keeps `untracked_saves_cache.json` in its own folder, keyed by
the metadata of each save (`playthroughTime`, then `isSameSaveMetadata` over several fields; `init.lua` lines 888-940), and
uses it at the load menu to set a per-row field. This is the same idea (per-save sidecar, matched from the metadata the menu
already has), written by the mod when it sees saves. So matching a row to a sidecar by metadata fields rather than by folder
name is workable; the folder name is not in the metadata object (inferred: no such field in the list above), so a companion
tool must key by the same fields (`playthroughID`/`playthroughTime`/`timestamp`/`playTime`/`level`, whichever proves unique), which
it can read from `metadata.9.json`, or by `saveID`/`internalName` if equal to the folder name (unchecked).
No existing tool that scans saves for completion was found.

**Design of the tool** (inferred): a Python script (stdlib only, using the port's container reader) that, for every save folder,
finds `sav.dat`, dumps `JournalManager`, parses entries, maps hashes through the catalogue, counts per kind and writes one JSON
file per save into the mod's own folder, plus the save's identifying metadata. It must be run by the user (after play, before
loading), or by a scheduled task or a launcher wrapper. It reads saves only; it never writes the saves folder.

**Catalogue** (inferred): hash -> (kind, DLC flag, display name) for the 2.5 vanilla journal, produced once by the in-game
probe (it already enumerates quests; add `GetEntryHash`), and committed as data. The counting categories then come from one
source for both the in-game counting (D1-D3) and the tool, which keeps the two from drifting. Note the in-game counting must
use the same rules (what counts, failed as resolved) as the tool; one shared rules table.

## 5. Routes: needs, offline testing, risk

| Route | Needs | Offline test | Risk |
|-------|-------|--------------|------|
| A. Sidecar written at save time by the mod (current design) | nothing new | counting via lupa; display compiled by `scc` | old saves show nothing until re-saved |
| B. Companion Python tool scans `sav.dat`, writes sidecars | Python on the user's machine; container reader (exists); catalogue from the probe; matching key | full: synthetic node in CyberCAT layout; real-save checks per section 1 by the port session | 2.5 node layout unverified; user must run it (or a scheduled task); key matching |
| C. Same tool, but mod calls it automatically | a launcher or scheduled hook outside the game | as B | the game cannot start a process from Lua/redscript (inferred; CET sandbox has no `os.execute`: unchecked), so it has to be external |
| D. RED4ext C++ plugin parses `sav.dat` | C++ build, SDK match for 2.5, plugin install | parser unit-testable; plugin only in game | crash risk; per-patch breakage; trust |
| E. Background partial load / engine "peek" | reverse engineering the executable | none | not feasible (section 2) |
| F. Add a metadata field the load menu already shows | n/a | n/a | the only writable field seen is `trackedQuest`: a free text string shown on the row; it could show "72%" in that slot but it is the game's own display and only a hack, replacing "tracked quest" text |

## Ranking

1. **A plus B together.** A (mod writes at save time) is the design and covers all new saves with no extra tool; B covers
   saves made before the mod with a small outside script, and can run once. It adds no game-side framework.
2. **B alone as a one-off**, if the user only cares about back-filling old saves: the script, run once, writes sidecars the
   mod already knows how to read (the sidecar format is the same as A's).
3. **D (RED4ext plugin).** Automatic and no external step, but the biggest build, test and crash risk; defer unless B proves
   awkward to run.
4. **F (the `trackedQuest` string)** as a cheap display fallback only, not a data route.
5. **E: not feasible.**

The deciding facts: Q1 is yes (node and per-entry state exist in sav.dat, parsed by CyberCAT's layout), but the three
unverified points (which hash, state values, inactive entries present or absent) need one comparison on two saves
(section 1, step 3) before B is committed to. Q3: Lua, RedFileSystem and Codeware cannot reach the saves folder.
