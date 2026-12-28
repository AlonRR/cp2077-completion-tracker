# mod.io edition: feasibility spike (13 Dec 2026, D50 (a))

Question: can the journal tab be rebuilt as script only, so that CDPR's official script pipeline (REDmod
`validate-mod-scripts`, then mod.io's cloud build) takes it? Rules found today are in `game-2.51-and-modio.md`.
Answer so far: it is written and compiles under redscript 0.5.32 with no dependency folders; whether the official
compiler accepts it is **not known** until REDmod runs it (the port session has the game).

## What it is

`modio/CompletionTracker/` mirrors a REDmod mod: `info.json` and `r6/scripts/CompletionTrackerLite/*.script` (written first as `.reds`, ported to the game's own `.script` syntax on 16 Dec 2026: see the last section).

| File | Job |
|---|---|
| `Count.script` | Walks the journal's `quests` and `ep1/quests` folders with `GameInstance.GetJournalManager`, classifies each quest by path with `count.lua`'s rules, in the same order, and adds it up. |
| `Vanilla.script` | The 418 vanilla quest paths as strings of paths between "|" bars (generated from `vanilla_quests.lua` by `scripts/build_modio_vanilla.py`). |
| `Format.script` | Figures and text (percent, `done/total`, "x of y (n failed)"), cut down from the Nexus edition. |
| `View.script` | Category rows and one pane, from vanilla `ink*` widgets bound to the game's colour theme. |
| `Missions.script` | One category's missions in a scrolling window of rows, for the three panels (`docs/mission-panels.md`). |
| `Tab.script` | The hooks on `questLogGameController` and `QuestListFilterButtonController` (the game's own scripts): the tab in the filter row, A/D and click selection, mouse hover, up/down. |

Nothing is stored: no settings file, sidecar, storage or JSON. The count is taken when the tab is spawned and each
time it is selected.

## Codeware in the current journal tab

`JournalTab.reds`, `CategoryList.reds` and `CompletionSystem.reds` use **no** Codeware call: the tab was already
vanilla redscript on the game's own journal classes. What does need a framework in the Nexus mod:

| Where | Call | Replaced by |
|---|---|---|
| `DetailsPanel.reds` | `inkText.SetOverflowPolicy` (not in the game's scripts: the sandbox compile without Codeware rejects it) | dropped; the pane's texts have fixed boxes and short strings |
| `Plugin.reds`, `LoadScreen.reds` | `Reflection.GetGlobalFunction`, `ToVariant`, `FromVariant` (to reach the RED4ext plugin) | nothing: the Load Game panel is not in this edition |
| `SidecarStore.reds` | RedFileSystem storage, RedData JSON | nothing: no files |
| `CompletionSystem.reds` | the object the CET Lua side calls | the count runs in the tab (`CTLCount.Run`) |

So a native journal tab **is** reachable without Codeware, as far as the compiler's type check goes; whether the
official compiler accepts the hooks is the open question below.

## Counting rules: what is ported

All 20 rows of `count.lua`'s `M.RULES`, in order (container exclusions, vehicle offers out, a path outside the vanilla
list is Mods, Phantom Liberty by `ep1/` or `IsEp1Entry`, then main, Tapeworm, side, `mq`, `ma_`, gigs, NCPD,
`mws_`/`ue_`, other minor quests, vehicle, apartment, other). Defaults are the Nexus defaults: vehicle offers and
mod quests are out of the overall total; the Mods row still shows when it has quests. Done is Succeeded or Failed,
failed is also counted apart, Inactive and Active count in the total. Static tests tie the category names, every
literal of every rule and the 418-path list to the Lua files; the rule logic itself has no test (see below).

## Lost or approximated against the Nexus edition

- **Load Game panel and per-save figures** (needs the plugin and sidecars): gone.
- **All settings** (show in journal, count Phantom Liberty, count mod quests, count vehicle offers): fixed at the
  defaults, since there is nowhere to keep them.
- **No live update.** The Nexus edition recounted on journal events and on a request from Lua; here the count is taken
  on spawn and on each selection of the tab.
- **One-frame walk.** CET's frame-by-frame state machine is gone; the walk is one loop (capped at 50000 steps). A few
  hundred entries, but never timed in game.
- **No Phantom Liberty switch.** Without the DLC there are no `ep1/` records, so nothing differs, except that the
  Nexus edition dropped a mod quest flagged ep1 when the DLC was off; here it counts under Mods.
- **Folder test dropped.** `JournalFolderEntry` is not a type in the game's scripts, so every non-quest entry is asked
  for its children (the Lua checked the class name for "Folder").
- **Not ported:** objective-unit mode (unused by default), the `unclassified` list, the `GetQuests` ancestor fallback
  for a missing root, the diagnostic ring.
- **Pane:** shows the overall figures or one category (title, %, "x of y", one bar); the per-category bars and the
  "n failed" line of the Nexus pane are gone, the rows on the left carry the counts.

## Calls that might be on the blacklist (unknown until REDmod runs)

Journal: `GameInstance.GetJournalManager`, `JournalManager.GetEntryByString`, `GetChildren`, `GetEntryState`,
`IsEp1Entry`, `JournalEntry.GetId`. Strings and arrays: `StrBeginsWith`, `StrEndsWith`, `StrContains`,
`StrFindFirst`, `StrMid`, `StrLen`, `ArrayPop`, `ArrayContains`, `ArrayFindFirst`. UI: `AsyncSpawnFromLocal`,
`RegisterToCallback`, `BindProperty`, `SetStyle` (with a `r"..."` resource literal), `Reparent`, `SetFontFamily`,
`inkWidgetRef.*`, `GetPlayerControlledObject`. Language: `@wrapMethod` on a `private func` and `protected cb func`
(`NavigateCustomFilters`, `OnInitialize`), `@addField` with `private let`, `cb func` added by `@addMethod`, `as`
casts, ternary `?:`, no `module` line (class names carry a `CTL` prefix instead).

The edition uses none of `IsInRange`, `RoundMath`, `s"..."`. The compile gate is redscript 0.5.32 in the sandbox VM
(`scripts/sandbox_compile.ps1`, no dependency folders): **0 errors, lint ok**. It is not the official compiler and
accepts things that compiler may refuse.

## `info.json`

`name`, `version` (x.y.z) and `description` are what REDmod's mod folders use as far as I know; checked only against
the REDmod documentation as remembered, not against the tool. REDmod's own checks, and mod.io's packing, may want more
or generate it.

## Command for the port session

Work on a copy, not inside the game folder: the compile writes to the mod folder's `r6/cache`.

    copy modio/CompletionTracker to a scratch folder, e.g. <scratch>/CompletionTracker
    <game>/tools/redmod/bin/redMod.exe validate-mod-scripts -root=<game root> -compile -directory=<scratch>/CompletionTracker

Read the output for "illegal use of function" (the blacklist) and for syntax errors, then send them back. Each blacklist
hit needs a replacement call, or a smaller feature. If it compiles: a load test needs the folder under the game's
`mods` folder as a REDmod mod (the port session's call), with the Nexus edition's CET and redscript parts removed so the
two tabs do not both appear.

## REDmod check (port session, 13-14 Dec 2026)

REDmod 2.5.0.0's `validate-mod-scripts` proves nothing here. Its options take space-separated values
(`-root "<game>" -compile -directory "<mod>"`); with the `-x=value` form it ignores `-root`. With the correct form it
exits 0 and prints "Validate mod scripts success!" for this edition, and also for a deliberately broken copy, under
both `r6/scripts/` and `scripts/` layouts. It writes no `r6/cache` and no log beyond those lines, so it compiled
nothing. The install's `engine/tools/scc.exe` sits beside `scc_lib.dll`, redscript's replacement, so running it would
only repeat the redscript check. The only remaining check of the official compiler is mod.io's cloud compile on upload.
The game folder was unchanged (file lists and mtimes compared before and after).

## mod.io cloud cook (D52, uploaded 14 Dec 2026, read 16 Dec 2026)

The edition went up as a private test mod, "Completion Tracker (test build)", source file
`completiontracker-modio-test-0-laun.zip` (0.1.0, 13.79 KB). Cloud Cooking reported "Successful" on all five
platforms (Windows, Mac, PlayStation 5, XBOX Series X/S, Nintendo Switch 2), each with a cook time of 1-2 s and a
total job time of 8-11 s. "View details" shows only timings: no compiler output, warnings or log. The cooks had finished
by 15 Dec; the admin page's "5 platforms pending" next to "Mod status: Pending" is the mod's review state, not the cook,
and the hourly check read it as "still queued" for a day until a mod.io notification ("processed 5 times") showed
otherwise.

What it proves is open: REDmod's local `validate-mod-scripts` also reported success on a deliberately broken copy, and a
1 s cook with no output does not show that the scripts were compiled. Only a control can tell: the same upload with a
deliberate compile error, which should fail if the cloud compiles scripts.

Decided (D94 (b), 16 Dec 2026): the "Successful" cook is taken as it stands, with the compile unproven; no control
upload. Next: a PC load test of the cooked build, installed from the private test mod through the game's Mods menu,
with the Nexus edition's tab out of the way (the port session's call), queued behind the port session's own hold on
launches.

PC load test, first try (port session, 16 Dec 2026): blocked before the mod loaded. The game signs in to mod.io
through the CD PROJEKT RED account, a different mod.io account from the one that uploaded the test build (signed in by
email), and the test build is private, so the game's sync updated the user's other mods but never received it. Ways
on: one account (mod.io support can merge two on a ticket naming both), or giving the game's account access to the
private mod. The user's call.

Accounts merged by the user (16 Dec 2026): one mod.io account now holds the CD PROJEKT RED login and the test build.
The next block is approval: subscribing on the website fails with error 15020 ("no modfile has been published yet");
all five platform files (0.1.0) show "Pending approval", virus scans passed, Publish is greyed out. mod.io's docs say
only the game's admins change a mod's status, so an in-game test of the cooked build waits for CD PROJEKT RED's
approval (measured by the port session, signed in as the owner).

REDmod compiles only `.script` files (port session, 16 Dec 2026). With `validate-mod-scripts`, a `.reds` mod, good or
broken, exits 0 with nothing compiled. Renamed to `.script`, both copies fail with 10 errors from REDmod's own compiler
(REDscript Compiler v1.2.2): `ref<...>` types, `public static func`, `@addField` followed by `private let`. Two
published mod.io mods compile clean and write `r6/cache/final.redscripts` and `.h64`. Their syntax is the game's own
(`function`, `let x: weak<T>;` under `@addField`, `@wrapMethod(Class) function Name( a : T )`), as in
`tools/redmod/scripts`. So the uploaded 0.1.0 (only `.reds`) most likely compiled nothing, and its approval would
install nothing that runs: the edition needs a port to `.script` syntax first. A compiled port can be load tested
without approval (the official guide: compiled files in `<game>/r6/c77`, game started with `-LoadScriptMods`).

## The port to `.script` (16 Dec 2026)

The five files are now `.script` and compile with REDmod's own compiler (REDscript Compiler v1.2.2) to exit 0, 0 errors,
writing `r6/cache/final.redscripts` and `final.redscripts.h64` in the mod folder; the same folder with one stray `}`
exits 32 with a syntax error (the control, run after every compile). What this does **not** show is in "Not shown" below.

### How it was compiled, with no game folder

A copy of the game's REDmod tools (`<tools>/redmod/{bin,scripts,tweaks}`, the game's own `.script` sources under
`scripts/`) in a fake root, `<root>/tools/redmod/...`, is not enough: with it `validate-mod-scripts` prints "No Base Game
blobs found within root path or Executable directory", **fails the compile and still exits 0**. It needs a base blob at
`<root>/r6/cache/final.redscripts`. One was built with the same tools from the shipped sources, in a scratch copy:

    <root>/tools/redmod/bin/scc.exe -compile <scratch>/scripts <root>/r6/cache/final.redscripts

The shipped sources do not compile as they are (5 errors in three files, none of them ours: `tarot_main.script` line 175
and `inventoryItemMode.script` line 733 call `inkCompoundRef.Get`, which does not exist; `minimapMappins.script` line 618
has no final `return`). In the scratch copy the two calls were replaced by `= NULL;` and a `return 'Civilian';` was added.
Then, from any directory but the repository's (REDmod writes `REDmodLog.txt` and `modioErrorLog.json` into the current
directory):

    <root>/tools/redmod/bin/redMod.exe validate-mod-scripts -root "<root>" -compile -directory "<scratch>/CompletionTracker"

Space-separated values, as before. The blob is a stand-in: it carries the types and functions of the shipped sources, not
the retail blob's native-only functions or flags (see "Not shown").

### Syntax rules learnt (`.reds` to `.script`)

| `.reds` (redscript) | `.script` (game's own) |
|---|---|
| `public static func F(a: Int32) -> Bool {` | `public static function F( a : Int32 ) : Bool` then `{` on its own line |
| `let x = 1;` anywhere | `var x : Int32;` at the top of the function, then `x = 1;` (`let` only for a field under `@addField`) |
| `ref<T>` field, `array<ref<T>>` | the plain class name (`T`, `array< T >`); a **widget** field must be `weak< inkCanvas >`: a strong handle to an `inkWidget` is an error, so the widget needs a parent that holds it (reparent where it is made) |
| `[a, b]` array literal | none: build it with `PushBack`, or keep one string of paths between `\|` bars and use `StrContains` (the vanilla list) |
| `ArrayPush(a, x)`, `ArraySize(a)`, `ArrayPop(a)`, `ArrayContains`, `ArrayFindFirst` | `a.PushBack( x )`, `a.Size()`, `a.PopBack()`, `a.Contains( x )`, `a.FindFirst( x )`, `a.Clear()` |
| `IsDefined(x)` | not a function here: `if( x )`, `!( x )`, `x && y` |
| `Equals(a, b)` | `a == b` (strings, enums, names) |
| `x as T`, `Cast<Float>(i)` | `( ( T )( x ) )`, `( ( Float )( i ) )` |
| `n"name"`, `r"path"` | `'name'`, `R"path"` (forward slashes in `R"..."`, as the game writes it) |
| `"base\\gameplay\\x"` | `"base\gameplay\x"`: a string has no escapes, a backslash is a backslash |
| `new T(a, b)` for a struct, `new inkMargin(a, b, c, d)` | `inkMargin( a, b, c, d )`, `Vector2( x, y )`; a class is `new T;` |
| `c ? a : b` | the game's sources use `( c ) ? ( a ) : ( b )`; not tried here, `if` / `else` was used |
| `@wrapMethod(C) protected cb func OnX(e: T) -> Bool { let r = wrappedMethod(e); ... }` | `@wrapMethod( C )` then `event OnX( e : T )` **with no `private`/`protected`**, and `OnX( e );` for the original (there is no `wrappedMethod`) |
| `@addMethod(C) private func F()` and `protected cb func OnX` | `@addMethod( C )` then `private function F()` / `protected event OnX( e : T )`: modifiers are accepted here |
| `@addField(C) private let m_x: T;` | `@addField( C )` then `let m_x : T;` (no `private`) |
| a field of the class used bare in a wrapper | `this.m_x` in a `@wrapMethod` body (a bare private field is "Invalid identifier in global scope"); bare names work in `@addMethod` bodies and for fields the mod added |
| a parameter or local named `quest` or `name` | a syntax error (both are keywords or types): `questEntry`, `widgetName` |
| `public abstract class X {` | `class X` then `{` on its own line (`abstract` dropped) |
| `module CompletionTrackerLite` | none (names carry a `CTL` prefix) |

An event added or wrapped returns nothing visible (it is `Bool` implicitly), so the `-> Bool` and `return result` of the
`.reds` hooks are gone.

### Blacklist hits

**None seen, and none could be seen.** The "illegal use of function" message is in neither `redMod.exe` nor `scc.exe`;
the list apparently lives in the game's own blob, which the copy does not have and which was not read. So the list of
possibly blacklisted calls above (journal manager, string functions, `AsyncSpawnFromLocal`, `RegisterToCallback`,
`BindProperty`, `SetStyle`, `Reparent`, `SetFontFamily`, `inkWidgetRef.*`, `GetPlayerControlledObject`) stays open: the
same compile has to be run once against the real install (the port session) before it counts as passed.

### Changes against the `.reds` edition (nothing else changed in behaviour)

- Vanilla list: 7 string chunks and `StrContains` on `|path|` instead of 7 arrays and `ArrayContains` (same 418 paths,
  same test); `scripts/build_modio_vanilla.py` writes it.
- `abstract` dropped; the helpers that were `private static` (`Ep1`, `Other`, `Mods`, `IsGig`, `Add`) are public.
- The hook events return nothing (see above); a handle test replaces `IsDefined`.
- The two root canvases are weak fields, reparented to the screen's root inside `Create` (the strong handle was refused).
- `kids` is cleared per folder (it was a fresh local per iteration).
- Added fields are no longer `private`.

### Not shown

- **Whether the wrapper reaches the original.** The compiler accepts `OnX( e );` inside `@wrapMethod` and the decompiled
  output keeps it as a plain call; nothing shows that the game runs the original there rather than re-entering the
  wrapper (which would recurse the moment the journal opens). Strings in the compiler (`Only Wrap Methods allowed here`,
  beside the prefix and postfix checks) suggest the runtime handles a wrapped call apart, but that is a reading, not a
  measurement. First thing to see in the load test. Fallback, not switched to: `@prefix( C )` and `@postfix( C )` also
  parse (probe), and all six hooks are pure "before" or "after" code.
- **The blacklist** (above), and **behaviour in game**: nothing was loaded; the compile only shows that the syntax and
  the types hold against the shipped sources.
- The compiled blob passed `scc.exe -CheckBlob` against the stand-in base ("Blob Is Valid and usable"); that does not
  involve the retail blob either.

### Lost against the Nexus edition

Unchanged by the port: the Load Game panel, the settings, the live update, the per-category bars and the failed line
(see "Lost or approximated" above). Added by the port: nothing is lost; `private` on added fields and `abstract` on
helper classes are gone, which only widens what other mods could reach.

Real-install compile (port session, 16 Dec 2026): fe195bd compiles clean against the 2.51 install's own blob with
`validate-mod-scripts` (exit 0, no "illegal use of function", no errors or warnings; final.redscripts 61103 bytes,
sha256 e1da5bc0...19d7). The control with a stray `}}}` in Count.script exits 32. `wrappedMethod(...)` does not
compile ("Could not find valid function 'wrappedMethod'"), and published mod.io mods call the original by the method's
own name inside `@wrapMethod`, as this edition does; that it runs the original is still to be seen in game. Open for
the load test: whether `-LoadScriptMods` works (the string is not in the exe in plain text), and how a patch compiled
against the game's blob behaves on an install running redscript's modded blob.

Local load test 1 (port session, 16 Dec 2026, one launch): the two compiled files in `r6/c77`, the Nexus edition set
aside, `-skipStartScreen -LoadScriptMods`. No crash, but no Completion tab either: the journal showed the game's four
filters only, so nothing shows the patch was loaded, and the wrapper question stays open. The 2.51 exe holds
`skipStartScreen` and `scriptsBlobPath` in plain text but not `LoadScriptMods` or a `c77` path; it does hold a loader
for mod.io script blobs. Two candidates, not yet separated: 2.51 ignores the option, or the patch is dropped because
RED4ext points the game at redscript's modded blob. Next: one launch without the mod loaders.

Local load tests 2 to 5 (port session, 18 Dec 2026; none showed a Completion tab, only the game's four filters):

| Run | Setup | Result |
|-----|-------|--------|
| ct-native36 | RED4ext 1.32.1, the two compiled files in `r6/c77`, `-LoadScriptMods` | no tab; `CompletionTrackerLite` occurs 0 times in the game's memory, so the build was never loaded |
| ct-native37 | the same plus `about.json` | no tab |
| ct-native38 | RED4ext, CET and redscript's loader files set aside, a modded save | crash while loading; says nothing about the build |
| ct-native39 | all script loaders and mod archives set aside, `about.json`, an unmodded save | no crash, no tab |

So RED4ext 1.32.0 alone was not the cause (an earlier guess). The edition cannot run as a REDmod either: `redMod
deploy` ignores `r6/scripts`, and with the files under `scripts/` its compiler stops at `@addField`. Inferred by the port
session: only mod.io's own delivery can show the `.script` build running. A 1.0.0 source zip built from 1cde767 waits for
the user's approval there; nothing on mod.io has changed.

## Landed on main as 1.0.0 (25 Dec 2026)

The branch was merged into `main` and `info.json` went from 0.1.0 to 1.0.0 for the upload the user asked for (the port
session's D295, 25 Dec 2026: "create the upload as those it will be published not a test version. Test it then upload
it."). The scripts are the ones of 1cde767. Still not seen: the Completion tab in the game. None of the four local runs
had a known-good mod.io mod as a control, so they cannot tell "never loaded" from "loaded and did nothing"; the next run
switches on a published mod.io script mod first. Never run on a console.

## Load test modio-ctl-2: loaded, tab unfilled (port session, 25 Dec 2026)

**How to load a local build:** the game reads `EnabledMods.json` in its saves folder. An entry whose `modPath` is a local
folder holding `about.json` and `r6/cache/final.redscripts` is loaded, but only once the game has signed in to the CD
PROJEKT RED account, 2 to 3 minutes after launch. No subscription or approval is needed. This replaces the `r6/c77`
route, which never loaded anything. A published mod, switched on first, was the control.

**Seen (ca64766, game 2.51, other loaders set aside):** the edition's names are in memory after sign-in and not before;
the journal opens with no hang or crash, so a wrapped event does reach the game's original. A fifth filter button is
there, dim, with the layout's own icon and "??", and the filter keys pass it by: `OnCTLTabSpawned`, an event the edition
had added with `@addMethod`, did not do its work. Likeliest, the engine never found it by name; not proven apart from a
failed controller cast.

**Fix:** no event is added any more. The button is spawned with the game's own `OnFilterButtonSpawned` (told apart by
the type `Count`, which no filter of the game uses), and the rows report to `OnQuestListPanelEnter` and
`OnQuestListLeave`, all three wrapped, each calling the original first. Tests hold every callback name to a wrapped event
of the game. Also fixed: a category with no quests left a dark, empty row. It compiles against the stand-in base (exit
0; the broken copy exits 32). Seen working in modio-ctl-5, below.

## Load test modio-ctl-5: the tab works, two faults left (port session, 25 Dec 2026)

8d4594b on game 2.51, unmodded copy of ManualSave-60, mouse and keyboard: the tab fills in, the filter keys and a click
reach it, 24.2 % and 83 of 343 with every row as `scan_saves.py` counts that save, hover and the down key move through
the rows, the quest list comes back, and it survives reopening the journal. So the cause above was right: an event added
with `@addMethod` is not found by name. No Mods row there: that count comes from the journal of a game running without
its mods, where the save's two mod quests are not listed.

Left, and changed after it (f68c13a, seen working in modio-ctl-11, below):

- **A click on a row did nothing.** Its `OnRelease` was registered on the row with the same event as the hover. Why it
  never arrived is not known. The click is now read in `OnReleaseInput`, the journal's global release handler, where the
  game's own menus read theirs and which delivered our keys.
- **The percentage ran over the tick icon**, as in the Nexus edition before D62 (a): same width and text start now.
- The pane now ends 40 below its bar, as the Nexus edition's pane for one category; it had an empty lower half.

Not tried in that run: the up key, a controller, touch.

## Load test modio-ctl-11: passes (port session, 25 Dec 2026)

f68c13a on game 2.51, same save, mouse and keyboard, the Nexus loaders and archives set aside. All six checks passed:

- The percentage is clear of the tick, and the D hint sits to its right.
- A click on a row selects it and it stays selected with the mouse away; a click on another row moves the selection; a
  second click on the same row clears it, back to 24.2 % and 83 of 343. One click toggles once.
- Clicking our tab, with the mouse coming from the right, selects no row.
- The up key with nothing selected goes to the last row (pressed once only).
- With a row selected, the first filter brings the quest list back, and its quests open as usual.

The "x of y" text beside the big percentage is small; it is about the same share of the screen as in the Nexus edition's
screenshots. Not tried in that run: a controller, touch, a console.

## Controller try-out modio-ctl-16: passes (the user, 25 Dec 2026)

f68c13a on game 2.51 with a Steam Controller; Steam's log says the layout uses XInput and the hints on screen were controller
buttons, so this was real controller input. The user reports all five steps working: reaching the tab and leaving it, up and
down over the rows, selecting and clearing a row with the cursor, the quest list coming back, and reopening the journal. The
port session's pictures show the tab, three rows kept with the cursor away, the cleared state and the quest lists; one row
per press and the reopening rest on the user's word. Not tried: touch, a console.

## Zipping for mod.io: `info.json` at the top (port session, 25 Dec 2026)

mod.io refused the first 1.0.0 upload on every platform because the zip held a `CompletionTracker/` folder. `info.json` and
`r6/` must be at the top of the zip; the site's "zip the base folder" text misleads. With the extra folder REDmod compiles
nothing, reports no error and then crashes. `validate-mod-scripts` does not catch it; the port repo's
`scripts/modio-cloud-check.sh <zip> <game folder>` runs REDmod's `cloud-validation` on the zip and does. The scripts themselves
were not at fault: the corrected zip holds the same ones and passes for all five platforms.

## Page images (28 Dec 2026)

The gallery was empty; it now holds three shots of f68c13a, in this order: the tab with the overall figure (modio-ctl-16,
controller hints), a selected category and the quest list with our button (both modio-ctl-11). The listing image is
modio-ctl-11's row click shot, unchanged. Never use the Nexus gallery here: it shows the Load Game panel, which this edition
does not have. Copies are in the main clone's untracked `out/modio-shots/`. On that day the five platform files were
pending: the page says a file must be approved before the mod can go live.

## Could the Load Game panel work on consoles? (read from the game's scripts, 28 Dec 2026, nothing run)

`SaveMetadataInfo` (what the Load Game screen knows of each save) has no quest progress, and the game scripts read here have no
call that reads a save's content or a file. So the figures of a save made without the mod cannot be shown from scripts alone.
Two places might carry a figure forward for saves made with the mod; neither has been tried:

- **The manual save's name.** The save menu calls `ManualSave( "ManualSave-" )` (`saveGameMenu.script`), and the list shows
  `metadata.internalName`. A mod could pass a name holding the figure. Unknown: whether the engine accepts another name,
  still finds, sorts and syncs the save, and still counts the free slots. Manual saves only: `QuickSave()` takes no name
  and autosaves are not started from here. It changes the names of the player's save files.
- **The photo gallery's favorites.** `RequestSaveFavorites( array< Uint32 > )` and `RequestLoadFavorites()` keep a list of numbers
  between sessions. It belongs to the gallery, so figures kept there could be lost or disturb the player's favorites.

**Decided: D108 (a), 28 Dec 2026.** The mod.io edition stays without Load Game figures; the save name route is not tried.
