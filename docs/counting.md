# Counting rules

`mod/completion_tracker/count.lua` turns a list of quest records `{hash, path, type, state, ep1}` into counts. It is pure
Lua. The rules live in one ordered table, `M.RULES`: the first row that matches the journal path wins, so a correction is
one line. Categories come from the path, not the quest type (`docs/research/probe-run-1.md`).

## Rules, in order

| # | Path pattern | Result | Basis |
|---|---|---|---|
| 1 | `quests/game_version_tracking/*` | excluded | measured (a container entry on every save) |
| 2 | `quests/templates/*` | excluded | measured |
| 3 | `generic_sts_quest` anywhere | excluded | measured (the generic street-story container) |
| 4 | `quests/meta/*` | excluded | inferred: treated as containers, entries seen with both quest types |
| 5 | `ep1/*`, or the record's `ep1` flag | Phantom Liberty | measured |
| 6 | `quests/main_quest/*` | main jobs | measured |
| 7 | `quests/side_quest/*` | side jobs | measured (`sq032` is typed MainQuest but is a side job by path) |
| 8 | `quests/minor_quest/mq*` | side jobs | measured |
| 9 | `quests/minor_quest/ma_*` | cyberpsycho | measured |
| 10 | `quests/street_stories/<district>/sts_*` | gigs | measured |
| 11 | `quests/minor_activities/*` | NCPD hustles | measured as containers, one per district |
| 12 | `quests/vehicle_metaquest*`, `quests/apartment*` | other | inferred (D1 lists them; not yet seen on a save) |
| - | anything else | other, and listed in `unclassified` | - |

Exclusions are matched with a leading `ep1/` removed, so the Phantom Liberty copies of excluded folders are excluded too.
A caller can also mark paths (or hashes) as mod-added with `opts.mod_added = {[path] = true}`; they are dropped first (D1).

## States and totals

Per D3, Succeeded and Failed are done; Failed is also counted in `failed`. Inactive and Active are not done, but count in the
total (the total is every quest of the category the journal lists). `pct` is `done / total` rounded to one decimal; with
total 0 it is `nil`.

Phantom Liberty (D2): with `opts.dlc_installed` its records get their own line and also count in the overall total; without
it they are ignored entirely.

## Units

`opts.units = {ncpd = "objective"}` switches a category to count child objectives instead of quests. Objective mode takes
`opts.objectives = { {parent_hash, state}, ... }`; each child counts under the category of its parent record, and the parent
itself is not counted. Default is "quest" for every category.

## Open checks

- **NCPD unit.** The district entries look like containers, so a hustle may be a child objective of one. Until probe v3
  reads the children, NCPD counts one per district (unit "quest"); flip `DEFAULT_UNITS.ncpd` if the check says objectives.
- **`quests/meta/*`.** Excluded as containers by inference only; confirm on a save.
- **Vehicle and apartment paths** are inferred; they fall to "other" either way, but a fixed path may be listed as
  unclassified until the rows are corrected.
- **Undiscovered quests.** `GetQuests` lists only quests the player has met, so the total grows during play; a full
  denominator needs another source (probe-run-1, "Next check").
