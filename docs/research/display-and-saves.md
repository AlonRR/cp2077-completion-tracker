# Research: display, load-save screen, saves, hand-over, offline compile

Researched 4 Dec 2026 for design D4 and D5 (`docs/design.md`): counting in CET Lua, display in redscript, shown in the
journal screen header and on the load-save screen per save, through a sidecar file written at save time.
Evidence tags: **checked** = read in a file or page (cited); **inferred** = reasoned from checked facts, no source says it.
Nothing was run: no game launch, no binary, saves untouched, game folder read only.

Sources used (all text):
- The 2.5 script table `r6/cache/final.redscripts` read as strings: it confirms a name exists, not its signature.
- The 2.5 class dump `nativedb-2.5/classes.json` (rayshader/cp2077-nativedb, kept in the RE tools folder): field and method
  lists. Script classes appear there under wrong names (`gameuiSaveHandlingController` for several); they were identified by
  their fields.
- Vanilla source decompiled in 2021 (v1.x), `striderxfossility/NativeDB`, `public/adamsmasher/cyberpunk/UI/...`: old, so
  only the shape counts; 2.x differences come from the mods below.
- Mod sources: Named Saves (`djkovrik/CP77Mods`, `redscript/Named Saves`), New Game Plus (`alphanin9/CyberpunkNewGamePlus`,
  `scripting/Scenario`), Filter Saves (`rfuzzo/cyberpunk-nexus-script-dump`, mod 3400), `psiberx/cp2077-cet-kit`
  `GameSession.lua` (also installed in several CET mods, see Q2).

## Summary

| Q | Feasible | Route |
|---|----------|-------|
| 1 load-save rows | yes | `@wrapMethod(LoadListItem) SetMetadata` (what Named Saves does); the row gets a `SaveMetadataInfo` |
| 2 detect a save | yes for manual saves, **open** for quick and auto | CET `Observe('gameuiInGameMenuGameController','OnSavingComplete')` |
| 3 Lua to redscript | yes | a redscript service/system; Lua calls its methods; redscript does the file I/O |
| 4 CET files | yes | own mod folder only, relative paths; redscript cannot read it |
| 5 offline compile | yes, with a sandbox | `scc -compile` against a scratch copy of the tree, or `redscript-cli lint` |
| 6 journal header | partly | `questLogGameController`; the header widget needs the `.inkwidget` layout, not the scripts |

## Q1. The load-save screen in 2.x

**Controllers (checked, 2.5 table + dump):**
- `LoadGameMenuGameController` (the screen) and `SaveGameMenuGameController` (the in-game save screen, same row class):
  both names are in the 2.5 string table. Extra 2.x members seen in the dump on the load controller: `saveGroupInfos`
  (`SaveGroupInfo`), `playthroughIDs`, `saveWidgetsMap`, `saveGroupHeaderWidgets`, `buttonList` (array of `LoadListItem`),
  `isEp1Enabled`, `saves` (array of String). Methods: `CreateNewSaveGroup(SaveMetadataInfo)`, `CreateLoadItem(Int32)`,
  `SetupLoadItems(array<String>)`, `FindSaveWidget(Int32)`, `PopulateButtonList`, `UpdateSavesList`, `LoadGame(LoadListItem)`,
  `OnSaveMetadataReady`, `OnSavesForLoadReady`. Saves are grouped by playthrough in 2.x (new vs 2021).
- `LoadListItem`: one row. Also `LoadListGroup`, `LoadListExpandableGroup`, `LoadListItemPlaceholder` (strings).
- Flow (2021 source, `loadGameMenu.swift`, checked; unchanged in outline in 2.x): `OnInitialize` registers
  `OnSavesReady`/`OnSaveMetadataReady` on the system requests handler and calls `RequestSavesForLoad()`;
  `OnSavesReady(saves: array<String>)` builds rows; each `OnSaveMetadataReady(info)` finds the row whose `Index()` equals
  `info.saveIndex` and calls `row.SetMetadata(info)`, or `SetInvalid(info.internalName)` when `!info.isValid`.
- `SetMetadata` in 2.x (Named Saves `MenuChanges.reds`, NGPlus `NGPlusLoadListItem.reds`, checked):
  `SetMetadata(metadata: ref<SaveMetadataInfo>, isVisible: Bool, opt isEp1Enabled: Bool)`; the row keeps
  `this.m_metadata`; row widgets are `m_wrapper, m_label, m_labelDate, m_type, m_quest, m_playTime, m_characterLevel,
  m_characterLevelLabel, m_gameVersion, m_lifepath, m_lifePathText, m_cloudStatus, m_imageReplacement`.
  The row's `m_label` shows `trackedQuest`, `m_quest` shows `internalName`, `m_type` shows `locationName`.

**What a row knows (checked, `ink::SaveMetadataInfo` in RED4ext.SDK, plus mod use):** `saveIndex` (Int32, the list
index, not stable), `saveID` (uint32), `internalName` (String), `locationName`, `trackedQuest`, `gameVersion`, `lifePath`,
`saveType` (`inkSaveType`: ManualSave, QuickSave, AutoSave, PointOfNoReturn, EndGameSave), `saveStatus`, `timestamp`
(uint64), `playTime`, `playthroughTime`, `initialLoadingScreenID`, `level`, `isValid`, `isModded`, `platform`,
`additionalContentIds`, `playthroughID` (String), `fileSize`; method `IsEp1Save()`. The row's own `SaveIndex()`/`Index()`.

**Matching a sidecar (checked / inferred):**
- On disk a save is a folder `ManualSave-<N>`, `QuickSave-<N>`, `AutoSave-<N>`, `PointOfNoReturn`: the engine is
  called with the prefix, `HasFreeSaveSlot("ManualSave-")`, `ManualSave("ManualSave-")` (2021 `saveGameMenu.swift`, checked).
  The folder name itself is **not** a field of `SaveMetadataInfo`.
- Named Saves keys its notes by the number in `internalName`: `GetSaveIndexFromInternalName` does
  `StrAfterLast(internalName, GetLocalizedTextByKey(n"UI-Menus-Saving-ManualSave"))` then `StringToInt` (`Utils.reds`,
  checked). So for manual saves `internalName` = localized "Manual Save" prefix + N. Quick and auto saves: format not
  checked (inferred the same with their own prefixes); this ties to the language the game runs in.
- Candidate keys: (a) the number N from `internalName` plus `saveType`; (b) `timestamp` (see Q2); (c) `playthroughID` + `playTime`.
  `saveIndex` is not a key (it is the list position and moves when saves are added or deleted).

**Installed mods that touch save rows:** none. `r6/scripts` has no `LoadListItem` / `LoadGameMenuGameController` /
`SaveMetadataInfo` reference (grep, checked). Working examples to copy, not installed: Named Saves (adds a text widget to
each row, `@wrapMethod(LoadListItem) OnInitialize` building an `inkText` reparented under
`Not_Empty_Slot/inkHorizontalPanelWidget3`, and `@wrapMethod(LoadListItem) SetMetadata` filling it); Filter Saves and
Fresh Start wrap the same `SetMetadata`. Named Saves also wraps `SaveGameMenuGameController` and has a compat switch with
Filter Saves; two mods wrapping `SetMetadata` stack fine with `@wrapMethod` if each calls `wrappedMethod`.

## Q2. Detecting a save

- **Manual save (checked):** `SaveGameMenuGameController.OnSavingComplete(success: Bool, locks: array<gameSaveLock>)`
  (Named Saves wraps it; 2021 `saveGameMenu.swift` has it). From CET:
  `Observe('gameuiInGameMenuGameController', 'OnSavingComplete', function(_, success) ... end)` (the `success` argument
  can arrive as the first parameter: `GameSession.lua` handles `type(success) ~= 'boolean'`). This is the one hook
  `GameSession.lua` uses for its `Save` event; it ships inside installed mods (`AppearanceMenuMod`, `StealthRunner`,
  `ImmersiveFirstPerson`, `f80h_s_enc_nud_patch`, `QuestTrackingToggle` also observes it). The dump lists
  `OnSavingComplete` on a pause-menu controller and on the in-game menu controller too.
- **Quick save:** `HandleQuickSave` and `HandlePressToQuickSaveGame` exist on the in-game menu/hub controller (strings,
  checked as names). **Auto save:** `AutoSaveRequest`, `AutoSaveEvent`, `RequestAutoSave(Bool)`,
  `RequestAutoSaveWithDelay(Float, Int32, Bool)` on a script system, and native `gameIAutoSaveSystem.RequestCheckpoint`
  (dump). Whether `OnSavingComplete` also fires for quick and auto saves is **not established**: `GameSession.lua` treats
  it as "a save happened", but nothing says it covers auto saves. In-game check needed (open question 1).
- **The new save's name at that moment:** `OnSavingComplete` carries no name. `inkLatestSaveMetadataInfo`
  (`GetLatestSaveMetadata`, in the handler) has `locationName, trackedQuest, gameVersion, lifePath, playTime,
  playthroughTime, initialLoadingScreenID` but no name or timestamp (SDK header, checked). Ways to get it:
  1. After `OnSavingComplete`, call `RequestSavesForLoad()` on the handler (as the load screen does) and take the
     `SaveMetadataInfo` with the greatest `timestamp`: gives `internalName`, `saveType`, `timestamp`, `playthroughID`.
     Named Saves solves "newest save" in a native plugin instead (`TryAddCustomNoteToNewestSave`). Inferred; untested.
  2. Key by time: `GameSession.lua` names its per-save files by `os.time()` at `OnSavingComplete` and, on load, takes
     the number from `saveInfo.timestamp` ("Cannot be retrieved from save metadata" for its session key); that implies
     `timestamp` is Unix seconds close to `os.time()`, but whether it is equal or only close is **not checked**.
  3. Match later, by closeness: store the time and `playTime` in the sidecar; the load screen picks the entry nearest to
     the row's `timestamp`.
- Overwrites keep the slot: `OverrideSavedGame(saveId)` (2021) reuses the folder, so a key by name is replaced and a key
  by timestamp is not; the writer must drop the old entry (inferred).

## Q3. Lua to redscript, and files from redscript

- **Established way (checked in installed mods):** a redscript class `extends ScriptableSystem`, looked up from Lua by
  its full name: `Game.GetScriptableSystemsContainer():Get("AfterlifeExitSandbox.AESSystem")` (`AfterlifeExitSandbox/init.lua`,
  class at `r6/scripts/AfterlifeExitSandbox/AfterlifeExitSandbox.reds`, `module AfterlifeExitSandbox`); redscript looks it up
  by `GameInstance.GetScriptableSystemsContainer(game).Get(n"AfterlifeExitSandbox.AESSystem") as AESSystem`. Lua then
  calls its public methods and reads/sets public fields. The system needs `ScriptableSystem` boilerplate; wrap the Lua
  call in `pcall` (the mod does).
- **Main menu (checked by a mod comment, not measured by us):** the AES author writes in `init.lua` that the container
  returns the mod's system in the main menu too, "the system survives leaving the game", and keeps a separate
  "is a game running" test. Lua itself runs in the menu: `GameSession.lua` observes `LoadListItem.SetMetadata` and
  `LoadGameMenuGameController.LoadSaveInGame` from CET, and `inkMenuScenario:GetSystemRequestsHandler():IsPreGame()` is
  how mods ask "am I in the menu".
- **Codeware `ScriptableService`** (installed: Audioware's `class AudiowareService extends ScriptableService`,
  `r6/scripts/Audioware/Service.reds`) is the other holder; it is not tied to a loaded save (inferred from Codeware's
  design and how Audioware uses it for localisation at start-up).
- **Reading files from redscript:** `RedFileSystem` 0.16.0 (installed: `red4ext/plugins/RedFileSystem`,
  `r6/scripts/RedFileSystem/RedFileSystem.reds`; docs github.com/rayshader/cp2077-red-filesystem). API checked in the
  installed `.reds`: `FileSystem.GetStorage(name)`, `GetSharedStorage()`, storage `Exists/IsFile/GetFile/GetFiles/DeleteFile/
  GetAsyncFile`, file `ReadAsText/ReadAsLines/WriteText/WriteLines`, and `ReadAsJson/WriteJson` when `RedData` (installed,
  `RedData.Json.reds`) is present. Per the README: reads and writes only inside `r6/storages/<name>/`; the name is 3 to
  24 letters; **`GetStorage` may be called once per name** (later calls are denied), so keep the storage in one service.
  Real use: `r6/storages/` already holds folders of installed mods.
- **Consequence:** redscript can NOT read the CET mod folder (Q4). So the file I/O belongs to redscript: Lua computes the
  counts and calls `TrackerStore.Save(key, counts)` on the service; redscript writes `r6/storages/<Name>/...json`; the load
  screen wrapper reads it with the same service. Lua never touches the file, the load screen needs no Lua, and it does not
  matter whether CET is ready in the menu. (Lua calling RedFileSystem directly is not documented; the README gives no Lua
  example.)  The storage is never the saves folder.
- Alternative without any file: keep the table in the service only. It dies with the game; the load screen needs it
  before a save is loaded, so a file is required.

## Q4. CET file limits

- Checked in CET source (`maximegmd/CyberEngineTweaks`, `src/scripting/LuaSandbox.cpp`): `io.open/io.lines` are replaced
  by versions that resolve the path with `GetLuaPath(path, <mod root>, ...)`: the path must be **relative**
  (`assert(!aFilePath.is_absolute())`) and stay inside the mod's own folder, `bin/x64/plugins/cyber_engine_tweaks/mods/<mod>/`.
  `dir(path)` lists inside it; `os.rename` and `os.remove` are wrapped the same way. Each mod also gets a `db.sqlite3` and a
  `sqlite3` module. No size limit or format restriction is in the code; standard LuaJIT file I/O applies, so a JSON or Lua
  table text file of a few KB per save is no issue.
- GameSession shows the pattern for per-save Lua files in the mod's own folder (`sessionDataDir`).

## Q5. Offline compile check of redscript

The install has `engine/tools/scc.exe` + `scc_lib.dll`, driven by `r6/config/cybercmd/scc.toml` (`scriptsBlobPath =
{game_dir}\r6\cache\modded\final.redscripts`, task `InvokeScc`, `path = {game_dir}\r6\scripts`, `custom_cache_dir =
{game_dir}\r6\cache\modded`; checked). Current output is `r6/cache/final.redscripts.modded` (log `r6/logs/redscript_rCURRENT.log`).

**scc (source `crates/scc/cli/src/arguments.rs`, `main.rs`, `core/src/settings.rs`, `core/src/lib.rs` in
github.com/jac3km4/redscript, checked):**
`scc -compile <scripts dir> [-compile <more dirs>] [-compilePathsFile <file>] [-threads N] [-profile on|off] [-optimize]
[-Wnone] [-no-testonly] [-no-breakpoint] [-no-exec] [-no-debug] [<output cache file>]`.
- The root is the **parent of the first `-compile` dir** (it takes `r6/`'s parent); the baseline is
  `<root>/r6/cache/final.redscripts.bk` if it exists, else `<root>/r6/cache/final.redscripts` (the vanilla bundle, 19 MB here).
- The positional argument is the cache file it reads and writes (a missing one is first copied from the baseline); next to
  it scc writes `.redscripts.ts` and `.redscripts.bk` and may rename or remove them; logs go to `<root>/r6/logs`.
  The first scripts dir is also added as `<root>/r6/scripts` by default (`script_paths()`).
- So an offline check never touches the game folder if the root is a scratch tree:
  `<scratch>/r6/cache/final.redscripts` (copy of the vanilla bundle), `<scratch>/r6/scripts/<mod>/` (our .reds plus the
  .reds of every dependency: Codeware's, `RedFileSystem`, `RedData`), then
  `scc.exe -compile <scratch>/r6/scripts <scratch>/r6/cache/modded/final.redscripts`; scc.exe and scc_lib.dll copied
  next to each other into a scratch dir (the CLI loads the dll with `capi::load()`). Exit code and the log say pass or fail.
- **redscript-cli** (same repo, `crates/cli/src/main.rs`, checked): `redscript-cli lint -s <dir> [-s <dir>...] -b <bundle>
  [-W <warning>] [-L pedantic|warning] [--runtime-compatible]`, writes nothing; `compile -s ... -b <bundle> -o <out>`;
  `decompile -b <bundle> -o <file>` (would give the exact 2.5 vanilla source of every class in this file; `-v` includes
  implicit operations). Warnings: unused_locals, unreachable_code, constant_condition, duplicate_switch_case, empty_branch,
  no_op_statement, dead_store, missing_return, non_exhaustive_switch, unforwarded_wrap_method (useful: it flags a
  `@wrapMethod` that never calls `wrappedMethod`). Needs a download of the release; not installed here.
- **Sandbox:** both are third-party binaries (scc.exe ships in the game folder but is not ours; redscript-cli comes from
  the internet): run in the lab VM (`hyperv-sandbox`), with the scratch tree copied in. Nothing was run in this research.

## Q6. Journal screen header

- Controller (checked, 2.5 dump, and `KeepTrackedQuest` wraps it in `r6/scripts/KeepTrackedQuest/KeepTrackedQuestHooks.reds`):
  `questLogGameController extends gameuiMenuGameController`. Inkwidget refs: `virtualList`, `detailsPanel`, `buttonHints`,
  `filtersList`, `questList`. Methods: `OnInitialize`, `OnJournalReady`, `OnSetMenuEventDispatcher`, `OnUninitialize`,
  `BuildQuestList`, `DisplayQuestData(JournalQuest, Bool)`, `SetupFilterButtons`, `GetListedCategories`,
  `GetDisplayedCategory`, `UpdateTrackingInputHint`. Other widget classes: `QuestListHeaderController` (the
  per-category header rows with `m_title`, `m_arrow`, `m_root`), `QuestListItemController`, `QuestDetailsPanelController`.
  Also `QuestListGameController` (a smaller list, 2021 `questListGameController.swift`: `QuestUIUtils`).
- A CET mod already observes it: `QuestTrackingToggle/init.lua` uses `ObserveAfter('questLogGameController',
  'OnInitialize' | 'OnUninitialize' | 'OnJournalReady', ...)` (checked, lines 2416-2434), so the same hooks work from
  redscript as `@wrapMethod(questLogGameController) OnInitialize / OnJournalReady`.
- **Which widget is "the header" is not in the scripts.** `filtersList` is the top row (category filter buttons) and is the
  likely neighbour; the safe parent for a new `inkText` is `this.GetRootCompoundWidget()` (Named Saves reparents into
  `GetRootCompoundWidget()` children found by name, e.g. `holder`). The real names are in
  the layout resource of the journal screen (an `.inkwidget` in the game archives); reading it needs WolvenKit (a
  third-party binary, sandbox) or an in-game widget-tree dump (open question 3).
- Sequence advice: build the label in `OnInitialize` after `wrappedMethod()`, set the text in `OnJournalReady`
  (counts are ready then), and pull the numbers from the service, not from the controller.

## Design consequences (for `docs/design.md`)

- One redscript service (Codeware `ScriptableService`, or a `ScriptableSystem` as AES does) owns: the RedFileSystem
  storage handle, the in-memory counts of the loaded save, `Save(key, counts)` for Lua, and `Lookup(metadata)` for the load
  screen. Lua only counts and pushes. This keeps redscript thin, as D5 asks.
- Hard dependencies to declare: RED4ext, Codeware (if its service is used), RedFileSystem, RedData (JSON). All five are in the
  port install today.
- A save's sidecar can only be written when the game saves with the mod running (D4's consequence stands); an auto or quick
  save missed by the hook shows no figures (or the previous figures, wrongly, if matching is by closeness: prefer exact keys).

## Open questions for an in-game check

1. Does `gameuiInGameMenuGameController.OnSavingComplete` fire (with `success` true) for manual, quick and auto saves, and
   in which order against the new save appearing in `RequestSavesForLoad`? Log a line per call with `os.time()`.
2. `SaveMetadataInfo.timestamp` against `os.time()` at the save call: equal, or off by how many seconds? Also the exact
   `internalName` text for manual, quick, auto saves in the English UI, and whether `saveID` equals the N in `ManualSave-N`.
3. Dump the widget tree of the journal screen at `OnJournalReady` (names, parents, sizes) to pick the header parent; the
   same for a `LoadListItem` row in the load screen (2.5 names, e.g. is `Not_Empty_Slot/inkHorizontalPanelWidget3` still there).
4. From CET in the main menu: does `Game.GetScriptableSystemsContainer():Get("<Mod>.<System>")` return the object? (This
   design does not need it, but a cheap check removes doubt about the AES comment.)
5. Does `FileSystem.GetStorage` work from a `ScriptableService` created at start-up (before any save is loaded), and is a
   JSON read in `SetMetadata` fast enough for 100+ rows (read the file once per menu open, not per row)?
6. Is `SetMetadata`'s 2.5 signature exactly `(SaveMetadataInfo, Bool, opt Bool)` (offline compile will say so).
7. Failed/missed jobs (journal-api.md Q7) and the counting questions there are unchanged by this note.
