# The redscript side

Sources: `mod/r6/scripts/CompletionTracker/*.reds`, all `module CompletionTracker`. Nothing here has been compiled or run:
no `scc`, no game (`docs/design.md`: the compile check runs in a sandbox VM, the load test goes through the port session).
`tests/test_redscript_static.py` checks only what text can show (bridge methods and types, names, sidecar keys, paths).

## Files

| File | Holds |
|---|---|
| `Format.reds` | `CTBucket`, `CTFigures` (data) and `CompletionFormat`, pure static text functions: `PercentText` (nothing for -1, never a dash), `RowValueText`, `CountText`, `OfText`, `BarFraction`, `CategoryLabel`, `Pct10`. No game access. |
| `CompletionSystem.reds` | `CompletionSystem extends ScriptableSystem`: the methods of `docs/bridge.md` to the letter, plus `RequestRefresh`, `ShowInJournal`, `AttachJournal`, `UpdateJournal`. Pending figures become committed at `Commit()`, which tells the open journal screen to redraw its tab. |
| `SidecarStore.reds` | `SidecarStore extends ScriptableService`: owns the one RedFileSystem storage `CompletionTracker`, reads every `*.json` once per menu open into a cache, matches rows, writes the mod's sidecar. |
| `JournalTab.reds` | the `questLogGameController` hooks: the completion tab (the game's own `filterButton` item, in `m_filters`), the switch between the quest list and our rows (D34, D37). |
| `CategoryList.reds` | `CTCategoryList`: our category rows shown in the quest list's place while the tab is selected (D37). |
| `MissionList.reds` | `CTMissionList`: one category's missions, open on top and finished under, in a scrolling window of rows (`docs/mission-panels.md`). |
| `DetailsPanel.reds` | `CTStyle` (theme-bound widget helpers) and `CTDetailsView`, the framed panel of D36, used on the load screen and as the journal tab's pane. |
| `LoadScreen.reds` | the `LoadListItem` and `LoadGameMenuGameController` hooks, and the poll that rides a 0.25 s fade on the panel (`CTStartPoll`, `OnCTPoll`). |
| `Plugin.reds` | `CTPlugin`: the optional RED4ext plugin (D9 (b), `native/plugin/`), reached by name through Codeware's `Reflection.GetGlobalFunction`, never a `native func` declaration, so the mod loads the same without the DLL. `Available`, `Request(metadata) -> ticket`, `Take(ticket) -> JSON or ""`. |

## One sidecar format

The mod writes the scanner's shape (`docs/scanner.md`, `tracker/scan.py`): `ok`, `scanner_version` (`"mod"`), `catalogue_hash`
and `folder` (null), `key{...}`, `dlc_ep1`, `warnings`, `overall`, `categories` (eight names, `mods` last; a file without `mods` still reads), each `{done,total,failed,pct}`.
The loader reads both writers' files from the same folder; it recomputes the percentage from the counts and ignores
`scanner_version` and `catalogue_hash`. `count_rules` and `switches` (since 1.3.0) say which counting
rules and which count settings made the file (`CTPlugin.Switches`, e.g. `pl1-veh0-mod0-end0`; with each ending counted, the number of
remembered endings follows). With the plugin installed, a file that differs in either, or lacks them, is set aside and the save is read
again when its row rests (D131 (a)); every save the plugin counted is stored the same way (D132 (a), 1 Jan 2027); without the plugin its old figures stay. An `ok: false` file shows a dash.
Where the files are: `r6/storages/CompletionTracker/` (RedFileSystem). The scanner's `--out` must point there for the load
screen to see its files. The saves folder is never read or written.

Matching a row to a sidecar (three passes): `internalName` with `saveType`; then `timestamp`; then `playTime` (with
`playthroughID` when the sidecar has one). The mod's own file has only `playTime` and `gameVersion` in its key (that is all
`GetLatestSaveMetadata` gives without loading), so it matches in pass three and is named `save-<playTime seconds>.json`.

## Hooks

| Hook | Wraps | What it does |
|---|---|---|
| `@wrapMethod(questLogGameController) OnInitialize` | journal screen opens | registers the screen with the system, spawns the game's `filterButton` item into `m_filtersList` (callback `OnCTTabSpawned`), calls `RequestRefresh()` (the flag Lua's `TakeRefreshRequest` reads) |
| `OnCTTabSpawned` | the tab item arrived | puts it in `m_filters`, registers the game's `OnFilterReleased` on it, gives it the completed-quests icon and the `All` filter type (`CTTabListFilter`, the one place to change what the list does under the tab) |
| `@wrapMethod(questLogGameController) OnFilterReleased`, `NavigateCustomFilters` | a filter is clicked or cycled | after the game's own code: `CTSync` shows our rows and pane when the active filter is our tab, the game's list and pane otherwise |
| `@wrapMethod(questLogGameController) OnQuestListItemSelected`, `OnQuestlListItemDelayedHover` | the game selects a quest | `CTKeepPane`: our pane stays over the game's |
| `@wrapMethod(questLogGameController) OnJournalReady` | counts ready | `UpdateJournal()` |
| `@wrapMethod(LoadGameMenuGameController) OnInitialize` | load screen opens | `Reload()` the cache once, adds the details panel (460 wide, 40 from the right, centred), hides it when "show on load screen" is off |
| `@wrapMethod(LoadListItem) SetMetadata` | each row | builds once, then sets, a "Completion" label and value in the place name's own container, right after it (nothing when the save has no figures) |
| `@wrapMethod(LoadListItem) OnHoverOver` and `AnimatedListItemController.OnButtonStateChanged` | hover, keyboard or pad focus | the details panel shows that row's breakdown from the cache |

The RED4ext plugin's reads (entries with a `scanKey`) stay in the store across menu opens for the game session, so a reopened list shows their figures at once; a read answers only its own row and save-write time, and `SetSettings` drops all of them when a count switch changes. A highlighted row that is not a save (a lifepath group header, the Cross Progression button) empties the panel.

The show-on-load-screen setting reaches the store through `SetSettings`; in a main menu before any game was loaded it is
the default (true), since only the CET settings file holds the user's choice.

## Checked against sources (5 Dec 2026)

The game's 2.5 scripts as published in the `CDPR-Modding-Documentation/Cyberpunk-Scripts` GitHub repository (commit
"v2.5", 31 Oct 2026), and RedFileSystem 0.16.1 / RedData 0.11.1 from their GitHub repositories (`rayshader`); copies for
reading are in `out/ref-scripts/` and `out/dep-reds-gh/` (gitignored). Settled by them:
- `questLogGameController.OnJournalReady(entryHash: Uint32, className: CName, notifyOption: JournalNotifyOption,
  changeType: JournalChangeType)`, an event; `OnInitialize()` exists; `GetPlayerControlledObject()` returns `GameObject`.
- `LoadListItem extends AnimatedListItemController`; `SetMetadata(metadata, isVisible, optional isEp1Enabled)`,
  `OnHoverOver(e: inkPointerEvent)`, private `m_metadata: SaveMetadataInfo`; no `OnSelected`. Selection by keyboard or pad
  is taken from `AnimatedListItemController.OnButtonStateChanged(controller, oldState, newState)` turning `Hover`.
- `SaveMetadataInfo.timestamp: Uint64`, `playTime: Double`. `LatestSaveMetadataInfo` has `playTime` but no `gameVersion`.
- `GetSystemRequestsHandler()` is a menu-controller method (`inkIGameController`), so the store gets it from
  `gameuiInGameMenuGameController.OnSavingComplete(success: Bool, locks: array<gameSaveLock>)`.
- RedFileSystem: module `RedFileSystem`, `FileSystem.GetStorage(name) -> ref<FileSystemStorage>`, `GetFiles()`,
  `GetFile(path)`, `File.GetFilename()`, `ReadAsJson() -> ref<JsonVariant>`, `WriteText(text, opt mode) -> Bool`.
  RedData: module `RedData.Json`; `GetKey*`/`HasKey` are `JsonObject` methods.
- The port's install has RedFileSystem 0.16.0, RedData 0.11.0 and Codeware 1.21.5 (its `red4ext.log`; copies in
  `out/dep-reds/`); every name above is the same there. Codeware's own `ButtonHintsManager extends ScriptableService`
  is looked up with `GameInstance.GetScriptableServiceContainer().GetService(n"Module.Class")`, as `SidecarStore` is.

## Guessed (not in `docs/research/display-and-saves.md`, or only as a name)

1. `questLogGameController.OnJournalReady(entry: wref<JournalEntry>)`: the parameter list is a guess; the name is real.
   `OnInitialize() -> Bool` and `GetPlayerControlledObject().GetGame()` as the way to a `GameInstance` there.
2. `LoadListItem.OnHoverOver(evt: ref<inkPointerEvent>)` and `OnSelected(itemController: wref<inkListItemController>, discreteNav: Bool)`
   exist on `LoadListItem` (it extends a button/list item class); `this.m_metadata` is the field the research names.
3. `SetMetadata(metadata, isVisible, opt isEp1Enabled)` is from the research (two mods), not yet compiled.
4. Widget parenting: `this.GetRootCompoundWidget()` for both the row chip and the screen panel; the real container, margins,
   font family path, font size and colour are guesses (the research says the layout resource was not read).
5. Codeware `ScriptableService`: `OnLoad`, `GameInstance.GetScriptableServiceContainer().GetService(n"Module.Class")`.
   A service is used because the load screen also runs in the main menu where no game session (and so no `ScriptableSystem`)
   exists; the bridge's `CompletionSystem` stays a `ScriptableSystem` because Lua looks it up that way.
6. RedFileSystem: class name `FileSystemStorage`, `FileSystem.GetStorage(name)`, `GetFiles()`, `GetFile(name)`,
   `File.GetFilename()`, `ReadAsJson()`, `WriteText(text)`. The research lists the method names, not the types.
   RedData: `JsonVariant.IsObject/HasKey/GetKey/GetKeyBool/GetKeyInt64/GetKeyString`; what a JSON `null` reads as
   (the scanner writes nulls) is assumed to be an empty string or 0.
7. `GameInstance.GetSystemRequestsHandler().GetLatestSaveMetadata()` with a `playTime` convertible to `Int64` and a
   `gameVersion` String; whether it already describes the new save in `OnSavingComplete`'s aftermath, and whether its
   `playTime` equals the row's `SaveMetadataInfo.playTime`, is unmeasured (research Q2 open).
8. `EnumValueToString("inkSaveType", ...)` equals the scanner's `saveType` text (itself assumed, `docs/scanner.md`).
9. `HDRColor`, `inkMargin`, `Vector2` constructors, `inkText.SetFontStyle(n"Medium")`.
10. The source holds the UTF-8 characters `·` and the dash; if the compiler or font drops them, use ASCII.

## What a compile check must confirm (`scc`, in the sandbox VM, against a scratch copy of the game's scripts plus Codeware, RedFileSystem, RedData)

- every file compiles, and each `@wrapMethod` finds its target with exactly the signature written (items 1 to 3);
- the types and members of items 5 to 7 exist; `@addField` private fields are accepted;
- `redscript-cli lint` has no `unforwarded_wrap_method` (each wrapper calls `wrappedMethod`).

### Running the compile check

- **The reference compiler is redscript 0.5.32**, the version the port's install runs (its `scc.exe`, 5 Dec 2026). It is
  built from source in the VM (upstream ships no Linux binary): tag `v0.5.32`, commit `f73003ac`, in `~/redscript-0532`,
  `cargo build --release`; checkpoint `redscript-0532-built`. Third-party code runs only in the VM, never on the host.
- **redscript 1.0 is not the reference.** 1.0.4 (tag `v1.0.4`, commit `cbac780f`, `~/redscript`, checkpoint
  `redscript-built`) is stricter: on 7de5fdf it reported 34 errors, 25 of them in Codeware (which loads in the game) and
  the rest in forms 0.5.32 accepts (`new HDRColor(...)` struct construction, a `private` override of `OnAttach`).
  0.5.32 compiles the same inputs with no error.
- **0.5.32 exits 0 even when it reports errors**, so the script also fails on any `ERROR [` (or 1.0's `error[`) line
  in the log. Proved on a known-bad commit: bf9032e (13 errors in the game's log) gives 14 compile errors in the
  sandbox and exit 1; 7de5fdf gives 0 and exit 0 (5 Dec 2026).
- VM `ct-redscript` (Hyper-V, Ubuntu 24.04), checkpoints `clean` (bare OS), `redscript-built` (1.0.4) and
  `redscript-0532-built` (both CLIs built; the default for `-Restore`).
- Run: `pwsh -File scripts/sandbox_compile.ps1 -VMName ct-redscript -KeyPath <vm ssh key> -Bundle <final.redscripts> -ScriptDirs <mod scripts folder>,<dependency folders>`.
  The bundle is the game's `final.redscripts` (a copy; never the game folder). Dependency folders are the ones under
  `out/dep-reds` (RedFileSystem, RedData, Codeware). `-Restore` first reverts the VM to `redscript-0532-built`.
  Run with `&` from PowerShell (`& ./scripts/sandbox_compile.ps1 ...`): through `pwsh -File` a comma list reaches
  `-ScriptDirs` as one string.
- It copies the inputs into the VM, runs `redscript-cli compile` and `redscript-cli lint`, copies the log back,
  prints it, and exits 1 on any error (2 for a set-up problem).
- 0.5.32's flags: `compile -s <src...> -b <bundle> -o <output>`, `lint -s <src...> [-b <bundle>]`, `decompile`;
  nothing else. 1.0.4 adds `-W <warning>`, `-L`, `--runtime-compatible` (pass them with `-CompilerFlags`), so 0.5.32
  has no `unforwarded_wrap_method` lint: that stays a static test.

## Compile results

| Load test | Commit | Result |
|---|---|---|
| 1 (port, 5 Dec 2026, AutoSave-1) | 229e8b6 | one error, `INVALID_CONSTANT` at `Format.reds:10`: a field initialiser must be a literal and `-1` is an expression. The game then crashed while loading the save (a failed compile drops every redscript mod's scripts). Fixed by `CTBucket.Empty()`; a static test now holds every field initialiser to a literal |
| 2 (port, 5 Dec 2026, AutoSave-1) | bf9032e | 13 errors, crash on load as before: no `import RedFileSystem.*` / `import RedData.Json.*` (every type unresolved); RedData's key getters are on `JsonObject`, not `JsonVariant`; `OnJournalReady` has four parameters on 2.5; `LoadListItem` has no `OnSelected`; `Int64` compared with plain `0` and no `Int64ToString`. Fixed in 60e64f0 and the next commit from the 2.5 script sources; each has a static test |
| 3 (port, 5 Dec 2026, AutoSave-1, two launches) | 7de5fdf | 0 errors, no crash. The journal header shows above the level line: "Completion 21.2% · Main 26/46 · Side 40/113 · Gigs 7/73 · NCPD 3/46 · Cyberpsychos 6/17 · Phantom Liberty 0/53". No in-game save was made, so the sidecar write and the Load Game screen are untested. The sandbox compile (0.5.32) had predicted 0 errors |
| 4a (port, 5 Dec 2026, ManualSave-46) | 7de5fdf | 0 errors, no crash. Header "Completion 2.6% ... ", 10 done, as the journal's 10 completed. An autosave made the mod write `save-22654.json` (key: playTime only) |
| 4b (port, 5 Dec 2026, a copy of AutoSave-1) | 7de5fdf | 0 errors, no crash. Three new saves, three sidecars, each playTime equal to its row's. Save Game screen: a "21.2%" chip on the new row. Load Game screen (pause menu): "21.2%" chips on the three new rows, a dash on every older row, and the details panel at the right ("Completion 21.2% / 82 of 387 / Main 26/46 56.5% / ... / Other 0/39 0.0%"). **Bug:** the chip sits at the row's top-left, not its right (D7): the anchor is ignored there, so the chip now also sets its alignment (untested in game). Not checked: the main-menu Load Game screen, and whether the panel follows the hovered row |
| 5 (port, 5 Dec 2026, a copy of AutoSave-1; an install with 25 mod updates: Codeware 1.21.6, RedData 0.11.1, RedFileSystem 0.16.1) | ff8d0b1 | 0 errors, no crash. Header "Completion 23.4% · ... · Other 0/3" (82 of 351, no Mods part; D13, D15 defaults); journal tabs 83 completed = 82 + Lizzie's Braindances, now on the Mods line (1/27). Two new sidecars, 82/351, playTimes matching. Main-menu Load Game: chips on the new rows, dashes on the rest; the panel follows the selection ("Mods 1/27 3.7%" last; "No completion figures for this save" on a dash row). The chip now sits at the row's right edge, but near the top (under "Version 2.5"), not centred: the vertical alignment is not honoured there either (D17) |
| 6 (port, 5 Dec 2026, a copy of AutoSave-1, the same install as 5) | bc14064 | 0 errors, no crash. D16, D17 sizes: the chip ("23.4%", font 48) is about the date's size, right-aligned under "Version 2.5", clear of the date but its top covers the bottom of the version label; so the chip gets a 16-unit top margin (untested in game). The panel (font 42) is about the place name's size, its ten lines unclipped (x about 1090 to 1255 of 1280), and the dash-row message fits |
| 7 (port, 5 Dec 2026, a copy of AutoSave-1, the same install as 5) | 9f1a41a | 0 errors, no crash. The top margin is honoured: the chip sits about 3 px lower (at 1280x720), "Version 2.5" reads in full above it, and the date line is just below it, not overlapping. D17 done. The settings switches are still untested in game |
| 8 (port, 5 Dec 2026, a copy of AutoSave-1, a fresh install with no settings.json) | 9f1a41a | 0 errors, no crash. Default header as in 5. The settings page shows in Mod Configuration Menu 0.10.14 (it lists Native Settings UI pages) as "Completion Tracker" > "Display", five switches with the expected defaults. "Count mod quests in the total" on: settings.json is written at once, and the journal's next opening reads "Completion 22.0% ... · Other 0/3 · Mods 1/27" (83 of 378). Back off: settings.json back to the defaults. Not checked: the vehicle-offers switch in game (its counting is covered offline) |
| 9 (port, 5 Dec 2026, AutoSave-1 then ManualSave-46 from the pause menu's Load Game) | 9f1a41a | 0 errors, no crash. AutoSave-1's header as in 5; the Completed list screenshotted for a per-category count (T19). **Bug:** after the pause-menu load of ManualSave-46 the journal had no header. Cause: the CET collector's "in play" check measured game time from the first moment it saw play and reset that only in pre-game; a pause-menu load never goes through pre-game, and an earlier save's clock is behind (62 h to 7 h), so the check never passed again. Fixed in 95c6360: a missing player or a clock going backwards also starts a new session (two collector tests). The journal has no grouped view (Tab toggles Newest and Nearest only) |
| 10 (port, 5 Dec 2026, AutoSave-1, then ManualSave-46 and AutoSave-1 again from the pause menu) | 95c6360, then 45a60f1 | 0 errors, no crash, both builds. The pause-menu fix works: after loading the earlier ManualSave-46 the journal reads "Completion 2.8% ... (10 of 351)" on its first opening, and back on AutoSave-1 23.4%. An autosave made on that load showed its 2.8% chip in the Load list at once. 45a60f1 (D20): AutoSave-1 "Main 27/47 · Side 39/112 ...", ManualSave-46 "Main 6/47 · Side 2/112 ...", as expected |
| 11 (port, 5 Dec 2026, checklist items 7 and 8 below) | b90bc22 | Item 7, with the plugin: RED4ext logs it loaded (34 plugins), then the game crashes at start, twice, before redscript compiles (null read at `Cyberpunk2077.exe+0x20791d4`, main thread, our DLL not on the stack). Cause: the SDK headers (tag 1.0.0) had the 2.31 layouts of the function and RTTI types; fixed by pinning an SDK commit with 2.5 support (`docs/research/red4ext-plugin.md`). Item 8, the DLL removed: loads, 0 errors, rows without a sidecar show a dash and "No completion figures for this save" |
| 12 (port, 6 Dec 2026, checklist item 7 below, no sidecars in the install so every row a plugin read) | 3d57c23 | RED4ext logs it loaded (34 plugins), no warning, no message box, 0 redscript errors, the game reaches play. Every row read in under the 1-2 s a screenshot takes ("Reading this save..." never caught), none failed (about 20 rows). Fast scrolling by wheel (15-25 ms a notch) and keys: no stall, hitch or crash. ManualSave-58 (2.5): 23.9%, 82 of 343. ManualSave-32 (2.31, no EP1 tag): every category equal to its journal once loaded, but the panel's total was 80 of 290 against the journal's 80 of 343: the scan counted Phantom Liberty from the save, the journal from the running game. Fixed after the run: the request carries `IsEP1()` (`docs/research/red4ext-plugin.md`, Built). Clean exit not tested: the run ends the game with a hard kill, so Unload did not run; no crash report, no process left |
| 13 (port, 6 Dec 2026, checklist item 7 rerun) | 96f5055 | Loads (34 plugins), 0 redscript errors. ManualSave-32 (2.31) now reads 23.3%, 80 of 343, with Phantom Liberty 0/53, equal to its journal; ManualSave-31 (2.31) 22.7%, 78 of 343; ManualSave-58 (2.5) unchanged at 82 of 343. Graceful close (WM_CLOSE to the window): the game exits on its own in 50 s, RED4ext logs "CompletionTracker has been unloaded" with no warning, no process left, no crash report. Item 7 passes in full |
| 14 (port, 12 Dec 2026, native look, keyboard only) | c175397 | 0 errors. The completion tab shows in the filter row, native, 6.4%. Faults: no category rows (our widgets copied the game's placement), the quest list stayed empty after leaving the tab (it had been hidden, not restored), label overlap, focus frame left on the tab, no load-row text. Fixed in 0ea29fb, 15b9919 |
| 15 (port, 12 Dec 2026) | d53fa89 | 0 errors. The tab was missing: it was hidden until a count committed, and none did (see 17). Load-row text drawn over the place name (its parent is not a flow layout). Load panel passes. A tracked-quest change came from another installed mod, not this one |
| 16 (port, 12 Dec 2026) | 0a7c73c | 0 errors. The tab is always present; leaving it restores the list. No count still; no load-row text |
| 17 (port, 12 Dec 2026, diagnostic build) | 4f63f85 | The diagnostic log found both causes: counting waited for 30 seconds of game time, which menus freeze (tests 15 and 16 went straight into menus); the load row wrote `locationName`, a localization key ("LocKey#10959"), not the shown name. Fixed in f43cba9, 0215976 |
| 18 (port, 12 Dec 2026, straight into menus) | 8246311 | Passes: the tab shows 6.4% on the first journal opening (the count commits about 1 s after it opens), rows, pane and Down highlight work, leaving restores the list, tracking unchanged; visited load rows read "Arroyo   Completion 6.4%" on one line and keep it. With nothing selected, the first Down lands on row 1 (D37). The first Down on the Load Game screen goes to Cross Progression; the load screen code handles no input |
| 19 (port, 13 Dec 2026, release 1.1.0 smoke test) | aed5aa7 | Passes: RED4ext logs version 1.1.0, 0 errors, behaviour as 18. Its Load Game shot showed "Phantom Liberty" running into "0/53" in the panel: count and % labels created right-aligned rendered from their left edge, so 1.1.0 was not uploaded (D47 (a)) |
| 20 (port, 13 Dec 2026, release 1.1.1) | 564a76b | Passes: RED4ext logs version 1.1.1, 0 errors; counts and % placed by their right edge (`CTStyle.PlaceRight`), names clear of counts in both panels; release shots `v111-*.png` |

## What a load test must confirm (port session, one change per test)

1. The mod loads with no redscript error at start (a compile failure disables the whole script cache: check the log first).
2. Lua finds `CompletionTracker.CompletionSystem` (the "not found" line is gone from CET's log).
3. Journal open: no line at the top. A completion tab sits after the four quest filters (before the key hint), showing the
   overall % that matches the CET count after about a second; hidden when the setting is off. Selecting it (click, A/D) leaves
   the filters' own behaviour unchanged, shows one row per category in the list's place and the overall breakdown in the
   right-hand pane; hovering or clicking a row shows that category; any other filter restores the game's list and pane.
4. Make a manual save: `r6/storages/CompletionTracker/save-<n>.json` appears; its `playTime` equals the new row's.
   Quick and auto saves: check each.
5. Load screen from the main menu with no game loaded: each row with figures has "Completion" and the % in its info line
   after the place name, a row without figures shows nothing, the framed panel shows on hover and on pad or keyboard
   selection and clears the list's red rule, 100+ saves open without a stall (research open question 5), nothing logged.
6. Scanner files copied into the storage folder show the same way (and `ok: false` shows nothing on the row).
7. With the plugin (`red4ext/plugins/CompletionTracker/CompletionTracker.dll`): RED4ext's log says it loaded; a row with no
   sidecar shows "Reading this save..." with a fading panel, then its figures, matching the journal of that save once
   loaded, the total too on a save made before Phantom Liberty; scrolling fast through many rows neither stalls the
   menu nor crashes; a missed row's panel says why on the panel's second line (the name, playthrough and play time it
   looked for); closing the game's window after a scan (a graceful close, not a kill) exits cleanly.
8. With the DLL removed: no redscript error, rows without a sidecar show nothing and the panel says "No completion figures for this save".

## Diagnostic log (D43, D44)

One switch: `Diag.ENABLED` in `mod/completion_tracker/diag.lua`, off in a release (on for load tests 4 and 5, 12 Dec 2026; a test pins it off). False makes every call a no-op; the redscript ring then stays
undrained and bounded. Lua lines go to CET's console and log and are appended to
`ct_diag.log` in the mod's own folder, one open-write-close per line. The redscript side (`SidecarStore.Diag`) keeps a bounded
ring that Lua switches on and drains every frame into the same file as `[rs]` lines (an `FTLog` mirror reached no log in test 4
and was dropped). Lines start `[CT] hh:mm:ss f<frame>`.
