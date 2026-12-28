# Bridge: CET Lua to the redscript `CompletionSystem`

The CET side (`mod/completion_tracker/`) counts; the redscript side draws what it is handed and writes the per-save sidecar
(`docs/design.md`, D5). This file is the interface between them. The redscript side is built against it.

## The system

A redscript class `CompletionTracker.CompletionSystem` (`module CompletionTracker`, `extends ScriptableSystem`), looked up
from Lua by its full name, the pattern of the installed AfterlifeExitSandbox mod (`docs/research/display-and-saves.md`, Q3):

    Game.GetScriptableSystemsContainer():Get("CompletionTracker.CompletionSystem")

Lua looks it up on every push (never cached) and wraps every call in `pcall`. When it is missing (redscript not compiled in,
or no game session yet) Lua logs one line, `[CompletionTracker] CompletionTracker.CompletionSystem not found ...`, and
carries on; nothing is retried per frame beyond the normal triggers below.

## Methods Lua calls (all public, plain values; none returns anything Lua reads except `TakeRefreshRequest`)

| Method | Arguments |
|---|---|
| `SetSettings` | `showInJournal: Bool, showOnLoadScreen: Bool, countPhantomLiberty: Bool, countModQuests: Bool, countVehicleOffers: Bool` |
| `SetCurrent` | `overallDone: Int32, overallTotal: Int32, overallFailed: Int32, pctTimes10: Int32` |
| `SetCategory` | `name: String, done: Int32, total: Int32, failed: Int32, pctTimes10: Int32` |
| `Commit` | none |
| `WriteSaveSidecar` | none |
| `TakeRefreshRequest` | none; returns `Bool` |

- `pctTimes10` is the percentage times ten, rounded to an integer: 62.5 % is `625`. It is `-1` when `total` is 0 (nothing to
  show; draw nothing).
- `done` counts Succeeded and Failed (D3); `failed` is the Failed part of `done`; `total` is every quest of the category the
  journal listed (`docs/counting.md`).
- `SetCurrent`'s figures are the overall line. With `countPhantomLiberty` false the overall figures already leave the
  Phantom Liberty quests out; the `ep1` category line is unchanged. The setting is sent so the display can say so.
- `countModQuests` (D15) tells the redscript side whether the overall figures include the `mods` category: the journal line
  shows a Mods part only then, so its parts add up to the total the percentage is of (D14). The details panel always shows
  the Mods line. The vehicle-offer setting (D13) is not sent: those quests are left out of, or counted in, `other` by Lua.
- Category `name` is one of, always all eight, in this order: `main`, `side`, `gigs`, `ncpd`, `cyberpsycho`, `ep1`, `other`,
  `mods` (the keys of `count.lua`'s `CATEGORIES`; new ones only go last, `Commit` reads `ep1` by position). Without Phantom
  Liberty `ep1` arrives as `0, 0, 0, -1`. `mods` is quests whose path is not in the vanilla list (`docs/counting.md`); it is
  sent whether or not it counts in the overall figures.
- Lua passes Lua numbers and booleans; they arrive as the declared types (CET converts). Names are exact, case sensitive.

## The mission lists

`SetMissions(name: String, open: String, finished: String, failed: String)`, once per category after the last `SetCategory` and
before `Commit`: the missions of that category the player has met (`docs/mission-panels.md`), as comma-separated journal hashes
(`GetEntryHash`, signed) in journal order, an empty string for none. They come out of `count.lua`'s one pass, so
`open + finished + failed` plus the missions not found yet is the category's `total`, and `failed` is as long as the figure of
that name. The script side reads each name from the journal when it shows it. The lists are an extra: when the method is
missing or refuses, Lua still sends `Commit` and the figures show.

## Call order

One count is always this sequence, from one Lua call, and nothing else is sent between its calls:

1. `SetSettings(...)`
2. `SetCurrent(...)`
3. `SetCategory(...)` eight times, in the order above
4. `SetMissions(...)` eight times, in the same order
5. `Commit()`

The redscript side should keep the values from steps 1 to 4 as pending and publish them (update the screen, keep them for
the sidecar) at `Commit()`. If a call other than `SetMissions` fails (a redscript error), Lua stops the sequence, logs the method name once, and
sends no `Commit`; the previous committed figures stay.

After a save completes, once the new count's `Commit()` has been sent, Lua calls `WriteSaveSidecar()`: redscript writes the
sidecar for the save that just finished, from the last committed figures, through RedFileSystem (`docs/scanner.md` has the
sidecar's shape). Lua never writes save data and never touches the saves folder. `WriteSaveSidecar` is sent only after a
count taken after the save completed, never after an older one.

## When Lua sends a count

| Trigger | Sends |
|---|---|
| a save comes into play (after 30 game seconds out of the pre-game menu) | the sequence |
| a save completes (`Observe("gameuiInGameMenuGameController", "OnSavingComplete", ...)`, `success` is not false) | the sequence, then `WriteSaveSidecar()` |
| a setting changed in Native Settings UI | the sequence (SetSettings carries the new value) |
| the journal screen opened and the redscript side asked | the sequence |

A walk of the journal takes a few frames (at most 300 entries per frame); a trigger during a walk is merged into one more
walk afterwards. No count is sent while the journal holds no quests or a read failed (the previous figures stay).

## Asking for a fresh count (journal screen opened)

Redscript cannot call Lua. So the system keeps a flag: the journal screen's wrapper (`questLogGameController`) calls a
redscript-internal `RequestRefresh()` on the system, which sets it. Lua polls `TakeRefreshRequest()` every 0.5 s while a
save is in play; the method returns the flag and clears it (read-and-clear, so one open gives one count). The first screen
draw uses the last committed figures; the fresh count follows within a second.

## Settings

The five switches live in the CET mod's `settings.json` (Native Settings UI tab "Completion Tracker"): show in journal, show
on load screen, count Phantom Liberty in the total, count vehicle offers in the total (D13), count mod quests in the total
(D15). Redscript gets four of them through `SetSettings`, plus the vehicle-offers switch, since the totals the RED4ext plugin returns depend on it (the store keeps those reads across menu opens and drops them when a count switch changes). Defaults, when there is no file or no Native Settings UI: the first
three true, the last two false. An older `settings.json` without the new keys keeps those defaults.

## Not assumed by this file

The redscript methods above are the contract, not code that exists yet. Names of the CET hooks and of `IsEP1` are
unmeasured in game (`docs/research/display-and-saves.md`, open questions 1 and 4).
