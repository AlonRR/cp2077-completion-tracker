# Journal API research (4 Dec 2026)

Read-only research for the completion tracker. Nothing was run in the game. Each claim is marked **checked** (seen in text of
the game's own script table or an installed mod's source on this machine) or **inferred** (reasoned, needs the in-game check at
the end). The web sources (NativeDB, CET wiki) could not be read: NativeDB is a script-rendered page and the CET wiki page for
JournalManager came back "not found" through the fetch tool, so the API shape below comes from the game's compiled script
string table (`r6/cache/final.redscripts`, the vanilla 25 Oct 2026 file, read as text) and from installed mods.
"The game folder" below means the port's install.

## 1. Enumerating quests and their states

**JournalManager** (redscript `GameInstance.GetJournalManager(game)`, CET `Game.GetJournalManager()`). Method names present in
the vanilla script table (checked, names only, not argument lists unless a mod shows one):
`GetQuests(ctx, out entries)`, `GetMetaQuests`, `GetChildren(parent, filter, out children)`, `GetParentEntry`, `GetEntry(hash)`,
`GetEntryByString(path, className)`, `GetEntryState(entry)`, `GetEntryTimestamp`, `IsEntryVisited`, `SetEntryVisited`,
`IsEp1Entry`, `GetEntryHash`, `GetTrackedEntry`, `IsEntryTracked`, `ChangeEntryState`, `GetQuestType`, `GetMetaQuestData`,
`GetDistrict`, `GetRecommendedLevel`, `CreateScriptedQuestFromTemplate` and friends (mod-made quests).
Also `GetTarots`, `GetContacts`, `GetCodexCategories`, `GetOnscreens`, `GetInternetSites`, `GetBriefings`, `GetConversations`
for the non-quest journal kinds.

**Request context** (checked): `JournalRequestContext` has a field `stateFilter` of type `JournalRequestStateFilter`, with four
Bool fields `inactive`, `active`, `succeeded`, `failed`. Evidence:
- redscript, `ctx.stateFilter.active = true; journal.GetQuests(ctx, quests);` in `Cyberbane/Core/SafeAreas.reds` (symbol
  `CBRefreshJobPins`), same in `Cyberbane/Rivals/Strongholds.reds`; `PreemTweaks/TarotRecount.reds` sets `.active` and `.succeeded`.
- CET Lua, `AutoLoot/modules/jmels.lua` builds
  `gameJournalRequestContext.new({ stateFilter = gameJournalRequestStateFilter.new({ inactive=true, active=true, succeeded=true, failed=true }) })`
  and calls `journalManager:GetQuests(ctx)`, which **returns the array** in Lua (the out-parameter becomes the return value).
  Another context in the same file sets `inactive=true, active=true, succeeded=false, failed=false` ("unfinished").
- A default-constructed `JournalRequestStateFilter` has all fields false (inferred from the redscript struct default; Cyberbane
  relies on setting `.active` only and getting only active quests).
- The tree below a quest is quest -> phase (`JournalQuestPhase`) -> objective (`JournalQuestObjective`); walk it with
  `GetChildren(entry, filter, out)` (`KeepTrackedQuest/KeepTrackedQuest.reds`, `FirstActiveObjective`).
  Optional objective test: `GetIsObjectiveOptional(JournalQuestObjectiveBase)`.

**States**: `gameJournalEntryState` values seen in mod code: `Undefined`, `Inactive`, `Active`, `Succeeded`, `Failed` (checked
as names; mods compare with `gameJournalEntryState.Active` etc.). `GetEntryState(entry)` returns one. A path that does not exist
gives a null entry (`GetEntryByString` returns null; `LetterOfTheLaw/LetterOfTheLaw.reds` `StateOf` maps null to `Undefined`).

**Can never-discovered quests be listed? Is a full denominator available?** Likely yes, **inferred**:
- The journal is a static resource tree loaded at game start with every entry present; discovery changes an entry's state from
  `Inactive` to `Active`, it does not create it. The existence of an `inactive` filter bit and of the state name `Inactive`
  points the same way, and `AutoLoot` asks for `inactive=true` to get "unfinished" quests including not-yet-started ones.
  Mods set a quest `Inactive` explicitly (`DedraLucyHangout.reds`: `SetEntry(LH.Quest(), "gameJournalQuest", gameJournalEntryState.Inactive, false)`),
  i.e. an `Inactive` quest is a normal state of an existing entry.
- Not proven: no installed mod lists inactive quests and prints a count. Whether the journal tree for a given save holds
  every quest or only the ones the save's quest system has loaded (streaming of phase-gated quest files) is **not checked**.
  Needs the in-game check (open question 1).
- Consequence for the design: the denominator, if available, is "all `JournalQuest` entries with any state", split by type. If
  it turns out to hold only discovered quests, fall back to a static list (the path list of the base game) shipped with the mod.
- Mods and cut/mod quests inflate such a count: any installed mod that adds journal quests (Dedra* hangout mods, minor-activity
  mods in this install) adds `JournalQuest` entries. Filter by path prefix or by a shipped allow-list (open question 3).

## 2. Quest type -> UI category

`gameJournalQuestType` member names (checked, string table + mod code): `MainQuest`, `SideQuest`, `MinorQuest`, `StreetStory`
(native members, names seen in mod code), `Contract`, `CyberPsycho`, `VehicleQuest`, `ApartmentQuest`, `CourierQuest`,
`CourierSideQuest` (the last six appear together in the script table's enum list). Numeric values not checked; use names.
`JournalQuest.GetType()` returns it (`Cyberbane/Reactions/Crew.reds`: `Equals(quest.GetType(), gameJournalQuestType.MainQuest)`;
`Cyberbane/Rivals/Strongholds.reds`: `...Contract`). A second route: `JournalManager.GetQuestType`.

How installed mods read the types:
- `NegotiableThirdPerson/NTP_FreeFlyHUD.reds` (tracked quest -> label): Main -> "story"; Side and Minor -> "side";
  CyberPsycho -> "psycho"; StreetStory and Contract -> "gig"; Vehicle -> "auto"; Apartment -> "home".
- `StealthRunner/journal.reds` (`SetCustomStealthRunnerData`): Contract -> its own style; StreetStory and CyberPsycho -> one
  "Gigs" style; Minor, Side, Main -> yellow.
- `StealthRunner/Data/map_quest_reward.reds`: the quest ids per type, **checked as data**: `MinorQuest` with `mq002`, `mq003`,
  `mq005`, `mq013`... (small side jobs); `StreetStory` with ids like `ma_wbr_jpn_07`, `ma_wat_lch_03`, `ma_wbr_nok_01`
  (these `ma_*` ids are the open-world "minor activity" quests, i.e. NCPD scanner hustles); `Contract` with ids like
  `ma_bls_ina_se1_02` (Dogtown, see below) and the normal gigs; `CyberPsycho` with `ma_bls_ina_se1_07/08`.
- Mod code counts by type (all of `r6/scripts`): Contract 197 uses, StreetStory 95, MainQuest 43, MinorQuest 43,
  CyberPsycho 16, SideQuest 15, ApartmentQuest 1, VehicleQuest 1 (mostly StealthRunner's data tables, so a weak signal).

**Proposed mapping (inferred, to verify by counting per type on a real save against the journal screen):**

| UI category | quest type | note |
|---|---|---|
| Main jobs | `MainQuest` | |
| Side jobs | `SideQuest` + `MinorQuest` | the journal tab shows both as side jobs (NTP and StealthRunner treat them alike) |
| Gigs | `Contract` | |
| NCPD scanner hustles | `StreetStory` | the `ma_*` ids; NTP lumps this with gigs, the game UI separates them |
| Cyberpsycho sightings | `CyberPsycho` | a UI sub-list of gigs in the base game |
| Other | `VehicleQuest`, `ApartmentQuest`, `CourierQuest`, `CourierSideQuest` | rare; count as "other" |

Uncertain: whether `Contract` also holds the base game's "street story" gigs (`sts_*`), and which type the Dogtown hustles
and gigs carry (`ep1`, below). Both resolved by dumping `type` per quest id in game.

**Phantom Liberty** (checked): quest paths of the expansion start with `ep1/`: `BrowserExtension/BrowserExtension.System.reds`
reads `journal.GetEntryByString("ep1/quests/main_quest/q307_tomorrow", "gameJournalQuest")`, against the base game's
`quests/main_quest/prologue/q000_corpo`; `StealthRunner/Data_ep1/ep1_quest_reward.reds` lists ep1 quests with types MainQuest 13,
StreetStory 10, MinorQuest 7, Contract 1, CyberPsycho 1, SideQuest 1. Other prefixes seen: `quests/minor_quest/<id>`,
`quests/side_quest/<id>`, `ep1/quests/street_stories/<id>`. Two ways to tell them apart: `JournalManager.IsEp1Entry(entry)`
(name in the script table, argument list not seen) or walk `GetParentEntry` up to the root and test the path starts with `ep1`
(mods use full paths with `GetEntryByString`, so the path is the id chain). Whether the game is PL-owned: global function
`IsEP1()` exists (script table, and `anygoodname_cp77_story_quest_fixes/init.lua` calls `IsEP1()` in CET Lua).
Entry id string of one entry is `entry:GetId()` (checked in `PreemTweaks/TarotRecount.reds`); full path assembly from parents is
inferred.

## 3. Entries that are not real quests

Nothing authoritative found (no source lists them). Candidates, all **inferred**:
- Mod-created quests (see section 1; `CreateScriptedQuestFromTemplate` makes scripted ones at runtime).
- Quests that are mutually exclusive, branch-failed or cut (a `Failed` state is normal, some are unreachable on one playthrough).
- Tutorial / prologue helpers and vehicle and apartment entries (type `VehicleQuest`/`ApartmentQuest`); the user's decision under
  the brief's "what counts toward 100%".
- Duplicate names for variants of one job (a job with two journal entries); detect by comparing titles in a dump.
- `GetEntryState == Undefined` (entry present, no state) should be skipped.
These need a one-time dump of every quest (path, type, state, ep1 flag, title) from a save, then a reviewed allow-list.

## 4. Installed mods that use the journal (game folder, `r6/scripts/**/*.reds`, CET `mods/**/*.lua`)

`JournalManager` or `GetJournalManager` appears in about 50 `.reds` files. The ones relevant to counting:

| Mod (path under `r6/scripts` unless noted) | What it does | Snippet |
|---|---|---|
| `Cyberbane/Core/SafeAreas.reds` | lists active quests, children | `ctx.stateFilter.active = true; journal.GetQuests(ctx, quests);` |
| `Cyberbane/Rivals/Strongholds.reds` | active `Contract` quests | `Equals(quest.GetType(), gameJournalQuestType.Contract)` |
| `Cyberbane/Reactions/Crew.reds` | main-quest check | `Equals(quest.GetType(), gameJournalQuestType.MainQuest)` |
| `NegotiableThirdPerson/NTP_FreeFlyHUD.reds` | type -> label, via `GetParentEntry(obj)` twice (objective -> phase -> quest) | see section 2 |
| `KeepTrackedQuest/KeepTrackedQuest.reds` | `GetTrackedEntry`, `GetParentEntry`, `GetChildren` | `let filter: JournalRequestStateFilter; filter.active = true;` |
| `StealthRunner/journal.reds`, `quest.reds` | type switch | `case gameJournalQuestType.StreetStory:` |
| `BrowserExtension/BrowserExtension.System.reds` | by-path lookup incl. `ep1/` | `journal.GetEntryByString(s"ep1/quests/main_quest/q307_tomorrow", "gameJournalQuest") as JournalQuest` |
| `LetterOfTheLaw/LetterOfTheLaw.reds` | state of a path | `journal.GetEntryState(entry)` |
| `BetchaNever/BetchaNeverPostTeleport.reds` | sets state | `jm.ChangeEntryState("quests/minor_quest/lost_on_you", "gameJournalQuest", gameJournalEntryState.Succeeded, JournalNotifyOption.Notify)` |
| `PreemTweaks/TarotRecount.reds` | `GetTarots(ctx, groups)` count of found cards (a model for a collectible count) | `ctx.stateFilter.succeeded = true` |
| `bin/x64/plugins/cyber_engine_tweaks/mods/AutoLoot/modules/jmels.lua` | Lua `GetQuests` with all four filter bits | see section 1 |
| `.../mods/anygoodname_cp77_story_quest_fixes/init.lua` | `journalManager = Game.GetJournalManager()` | |

`QuestListGameController`: the name exists in the vanilla script table; no installed mod hooks it. `QuestDetailsPanelController`:
the same (one wrap of `QuestDetailsObjectiveController` in `AfterlifeExitSandbox.reds`). No mod in the install iterates every
quest including `inactive` and counts by type (checked by search of `*.reds` and `*.lua`).

## 5. CET Lua

**(a) Reading the journal** (checked pattern, from `AutoLoot/modules/jmels.lua`):
```lua
local jm = Game.GetJournalManager()
local ctx = gameJournalRequestContext.new({ stateFilter = gameJournalRequestStateFilter.new({
  inactive = true, active = true, succeeded = true, failed = true }) })
local quests = jm:GetQuests(ctx)                -- array of wref<JournalEntry>
for _, e in ipairs(quests) do
  local qtype, state = e:GetType(), jm:GetEntryState(e)   -- e is a gameJournalQuest here (inferred); compare enums by name
end
```
`GetType()` on a `gameJournalQuest` object works in redscript; in Lua call it on the entry (CET downcasts to the runtime
class), enum results print as `gameJournalQuestType.X` (inferred). Get the PL flag with `jm:IsEp1Entry(e)` (inferred).
Query once on load and on `OnQuestEntry*` events, not per frame: a full walk is a few hundred entries.

**(b) Hooking the journal menu** (class and method names are **inferred** from the vanilla script table; no installed mod does it):
- `questLogGameController` (class lowercase q in the script table; the journal quest tab) has `OnQuestListItemSelected`,
  `DisplayQuestData(JournalQuest, Bool)`, `OnQuestlListItemDelayedHover`; `QuestListGameController` and
  `QuestListHeaderLogicController` / `QuestListItemData` exist as classes. `OnInitialize` of the controller is the natural
  place to build a widget.
- CET pattern to add a widget (checked pattern, used by other mods): `ObserveAfter("<Controller>", "OnInitialize", function(this) local root = this:GetRootCompoundWidget(); local t = inkText.new(); t:SetName("cct_text"); t:SetText("..."); t:SetFontSize(32); t:Reparent(root) end)`.
  Seen hooks on menus by installed mods: `ObserveAfter("PauseMenuGameController", "PopulateMenuItemList", ...)` in
  `ModConfigurationMenu/init.lua`; `Observe("QuestTrackerGameController", "OnInitialize", ...)` in `AppearanceCreatorMod/Core/Events.lua`.
  The exact controller for the journal screen on 2.5 and its widget tree need an in-game check (open question 4); alternatives:
  hook `QuestTrackerGameController` (HUD tracker) or draw a CET overlay (`registerForEvent("onDraw", ImGui...)`).

**(c) Native Settings UI entry** (checked, `nativeSettings/init.lua` and `AutoLoot/modules/ui_new.lua`):
```lua
local ns = GetMod("nativeSettings")           -- nil when absent: guard it
ns.addTab("/cct", "Completion tracker")
ns.addSubcategory("/cct/main", "Display")
ns.addSwitch("/cct/main", label, desc, current, default, function(state) ... end)
ns.addSelectorString(path, label, desc, {"a","b"}, selectedIdx, defaultIdx, callback)
ns.addRangeInt(path, label, desc, min, max, step, cur, default, callback)
ns.addButton(path, label, desc, buttonText, textSize, callback)
-- helpers: ns.pathExists(path), ns.removeSubcategory(path), ns.removeOption(opt)
```
Call it from `registerForEvent("onInit")` (some mods retry later; see `00_MCMNativeSettingsLifecycle/init.lua` in this install,
which wraps both `GetMod("nativeSettings")` and `GetMod("NativeSettings")`). Mod Settings (redscript, `ModSettings`) is the
alternative for a redscript mod.

## 6. Test pattern in the port repo

Files (port repo): `tests/test_autocontinue_droppoint.py`, `tests/test_autocontinue_script.py`,
`tools/cet/zz_autocontinue/init.lua` (1081 lines, the CET mod under test). Run: `uv run --no-project --with pytest --with lupa python -m pytest tests`.
- `pytest.importorskip("lupa.luajit21")`: LuaJIT 2.1, the CET Lua. `lua = lupa.LuaRuntime(); lua.execute("jit.off()")`.
- A string `PRELUDE` of Lua builds the simulated game before the mod loads: a global `SIM` table (clock, handlers, hooks, calls
  log); `os.clock`/`os.time` replaced by `SIM.now`; `print` silenced; `registerForEvent(name, fn)` stores `SIM.handlers[name]`;
  `Observe` / `ObserveAfter` store callbacks under `"before:Class.Method"` / `"after:..."` keys, and a `fire(cls, fn)` helper
  runs them; value types as plain tables (`Vector4.new`); `Game = {}` with functions returning small fake objects
  (`Game.GetPlayer`, `Game.GetTimeSystem`, ...), every call that changes state appends to `SIM.calls`.
- Scenario knobs (`sc.*`, a Lua table built from a Python dict `BASE | overrides`) make each test vary one fact (`metaReadyAt`,
  `menuPlayer`, `noWeather`...); a fake that should be absent raises an error or returns nil so the mod's `pcall` path is hit.
- `SIM.run(sc)` calls `SIM.handlers.onInit()`, then loops frames of 1/40 s advancing `SIM.now`, firing `onUpdate` with `dt`,
  until `maxT`. Tests then read `SIM.calls`, the files the mod wrote (the tests `monkeypatch.chdir(tmp_path)`), and assert.
- The mod is loaded with `lua.execute(open(HELPER).read())` after the prelude; a second test file imports the first with
  `importlib.util` and extends the prelude with an `EXTRA` string (`test_autocontinue_script.py`).
- For this repo: the fake would be `Game.GetJournalManager()` returning an object with `GetQuests(ctx)` (returns a Lua array
  of fake entries with `GetType()`, `GetId()`), `GetEntryState(e)`, `IsEp1Entry(e)`, plus globals `gameJournalRequestContext.new`,
  `gameJournalRequestStateFilter.new`, `gameJournalQuestType`/`gameJournalEntryState` as tables mapping names to themselves
  (the port's tests use `setmetatable({}, {__index = function(_, k) return k end})` for `gamedataEquipmentArea`), and a fake
  `GetMod("nativeSettings")` recording `addTab/addSwitch` calls. Keep counting logic in a pure Lua module taking plain data so
  the Python side can also test it without the simulated game.

## The CET Lua environment (measured)

- **No `coroutine` library** in CET 1.37 on 2.5: probe v3 (a9b5c1c) on a save, 5 Dec 2026, logged
  `attempt to index global 'coroutine' (a nil value)` on every frame and wrote nothing. Work spread over frames is an
  explicit state machine (a stack or index plus a phase, so many steps per `onUpdate`). The simulated game in the tests sets
  `coroutine = nil` (`tests/cet_sim.py`, `tests/test_journal_dump.py`), and tests check that no shipped Lua uses it.

## Open questions that need an in-game check

1. Does `GetQuests` with all four filter bits (`inactive` included) return every journal quest of the game, including those
   not yet discovered, on a fresh save and on a late-game save? (decides the denominator)
2. Count per `gameJournalQuestType` on a real save against the journal screen's own tab lists; are `SideQuest` and `MinorQuest`
   both under "Side jobs", `StreetStory` under "NCPD scanner hustles", `Contract` under "Gigs" (street stories `sts_*` too)?
3. Dump of every quest (path, type, state, ep1 flag, title) to build the skip list: tutorials, cut or duplicate entries, and
   mod-added quests in the port's install (how to tell them apart).
4. The journal screen's controller class and a safe widget parent on 2.5 (`questLogGameController`, `QuestListGameController`,
   or a pause-menu hub page); signature of `OnInitialize` and `DisplayQuestData` there.
5. `IsEp1Entry` argument form and whether quest `GetId()` is the leaf id only (full path built from the parent chain).
6. Are Dogtown hustles and gigs `StreetStory`/`Contract`, and does the base game's Dogtown count belong to "gigs" or "hustles"?
7. Does the state of a failed or missed job show as `Failed` (counts toward 100%?) - a design question for the user.
