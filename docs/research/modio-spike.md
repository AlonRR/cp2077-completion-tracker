# mod.io edition: feasibility spike (13 Dec 2026, D50 (a))

Question: can the journal tab be rebuilt as script only, so that CDPR's official script pipeline (REDmod
`validate-mod-scripts`, then mod.io's cloud build) takes it? Rules found today are in `game-2.51-and-modio.md`.
Answer so far: it is written and compiles under redscript 0.5.32 with no dependency folders; whether the official
compiler accepts it is **not known** until REDmod runs it (the port session has the game).

## What it is

`modio/CompletionTracker/` mirrors a REDmod mod: `info.json` and `r6/scripts/CompletionTrackerLite/*.reds`.

| File | Job |
|---|---|
| `Count.reds` | Walks the journal's `quests` and `ep1/quests` folders with `GameInstance.GetJournalManager`, classifies each quest by path with `count.lua`'s rules, in the same order, and adds it up. |
| `Vanilla.reds` | The 418 vanilla quest paths as string arrays (generated from `vanilla_quests.lua` by `scripts/build_modio_vanilla.py`). |
| `Format.reds` | Figures and text (percent, `done/total`, "x of y (n failed)"), cut down from the Nexus edition. |
| `View.reds` | Category rows and one pane, from vanilla `ink*` widgets bound to the game's colour theme. |
| `Tab.reds` | The hooks on `questLogGameController` and `QuestListFilterButtonController` (the game's own scripts): the tab in the filter row, A/D and click selection, mouse hover, up/down. |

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
