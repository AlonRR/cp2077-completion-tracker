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
| 3a | `quests/street_stories/<district>/*_reward` | excluded | inferred: one reward entry per district, not a gig |
| 3b | `quests/street_stories/e3_vm_hack_v2/*` | excluded | inferred: a developer test leftover |
| 5 | `ep1/*`, or the record's `ep1` flag | Phantom Liberty | measured |
| 6 | `quests/main_quest/*` (act_01, prologue, epilogues, ...) | main jobs | measured; the prologue holds MinorQuest-typed entries, still main by path |
| 6a | `quests/arman3_quest/*`, `quests/minor_quest/dedra_*`, and the names listed under "Mod-added quests" | excluded | mod-added: `arman3_quest/lizzies_bds` is Lizzie's Braindances (its welcome popup is on the port's load-test screenshots, 4 Dec); `dedra_*` inferred from the name. A vanilla-profile tree is asked of the port session to replace name rules with a list |
| 7 | `quests/side_quest/*` | side jobs | measured (`sq032` is typed MainQuest but is a side job by path) |
| 8 | `quests/minor_quest/mq*` | side jobs | measured |
| 9 | `quests/minor_quest/ma_*` | cyberpsycho | measured |
| 9a | `quests/minor_quest/mws_*`, `ue_*` | other | inferred (named after a world-state and a metro start, not jobs) |
| 9b | any other `quests/minor_quest/*` (named side jobs) | side jobs | inferred: MinorQuest-typed |
| 10 | `quests/street_stories/<district>/<giver>/sts_*` (any depth) | gigs | measured |
| 11 | `quests/minor_activities/<district>/<sub>/*` | NCPD hustles | measured: 46 Contract-typed quests, so per quest |
| 12 | `quests/vehicle_metaquest*`, `quests/apartment*` | other | inferred (D1 lists them; not yet seen on a save) |
| - | anything else | other, and listed in `unclassified` | - |

**Probe v3** (5 Dec 2026, both saves, the same tree): 453 quests, 56 under `ep1/` (all with the ep1 flag). With Phantom
Liberty installed, 387 count: main 46, side 113, gigs 73, NCPD 46, cyberpsycho 17, Phantom Liberty 53, other 39, and
`unclassified` empty. v3 added three exclusions: `ep1/quests/street_stories/combat_zone_reward` (the reward rule now takes
any depth), `ep1/quests/sandbox_activities/courier_test`, and the mod quest `ep1/quests/minor_quest/nq_cali_hotel`
(`hotel_cali`). The v3 tree lists the base tree twice (from `/quests` and from `quests`); paths are compared without the
leading "/", so each quest is one record.

Paths in the journal tree start with a leading "/"; the core strips it. Rows were first checked against two real probe v2 trees
(397 quest records each; 37 excluded, 360 counted; per category main 60, side 125, gigs 73, NCPD 46, cyberpsycho 17,
other 39, ep1 0 because that probe had no ep1 flag set) with `unclassified` empty. Folder prefixes in those trees
(record counts, before exclusions):

| Prefix | Records |
|---|---|
| `quests/main_quest/` | 48 |
| `quests/arman3_quest/` | 12 |
| `quests/side_quest/` | 47 |
| `quests/minor_quest/` | 99 |
| `quests/minor_activities/` | 46 |
| `quests/street_stories/` | 81 |
| `quests/vehicle_metaquest/` | 36 |
| `quests/meta/` | 11 |
| `quests/game_version_tracking/` | 16 |
| `quests/templates/` | 2 |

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

- **NCPD unit.** Settled by probe v2: the 46 hustles are quests under `<district>/<sub>/`, so unit "quest" is the default.
  Objective mode stays available per category.
- **Mod-added quests** are excluded by name until a vanilla list replaces the name rules (see below).
- **Vehicle offers (Other, D13 and D14 open, 5 Dec 2026).** Other holds 39 quests: 35 `VehicleQuest` under
  `quests/vehicle_metaquest/` and 4 `MinorQuest` (`mws_se5_07`, `mws_wat_08_trauma_drama`, `ue_metro_start`, and one vehicle
  offer typed MinorQuest). The game's quest log lists `VehicleQuest` (`questLogGameController.GetListedCategories`, 2.5
  sources), so D1 (a) counts them. But every one of their 512 journal nodes is Inactive on both probe saves, the level-41
  one included, so it is not known that any of them can complete. The journal line also hides Other while its 39 sit in the
  total, so the shown parts add to 348 and the percentage is of 387 (D14 (a), 5 Dec: the line now shows Other).
- **A public completionist save (5 Dec 2026, read offline, kept out of git under `out/nexus-saves/`).** Nexus mod 14809,
  "Iconic Endgame Netrunner": game version 2.2, level 60, Phantom Liberty, `isModded` true, and by its description every
  ownable vehicle and every purchasable apartment owned. What the scanner reads:
  - **Vehicle offers:** not one of the 36 `vehicle_metaquest` quests has any journal entry in the save, though every
    vehicle is owned. Buying a car does not complete its offer quest. Other is 1/39 (the 1 is `mws_se5_07`).
  - **Overall 207/387 = 53.5%**: "completionist" here means iconic weapons and vehicles, not every job. NCPD 6/46,
    cyberpsychos 4/17, main 26/46 (all endings unlocked, the last mission not played).
  - **The save's metadata has `finishedQuests`**, the game's own list of finished quest names (196 here). Its names are
    not all the journal's leaf names (`q000`, `mq001`, `sq004`, `sa_ep1_30` match no catalogue path), so it is a
    cross-check, not a source. Against it, 10 NCPD hustles it lists as finished are absent from the save's journal (9)
    or Active (1): see `docs/scanner.md`.
  - **Mod-added quests:** every name in `finishedQuests` is a vanilla one, so the mods in this save added no finished
    quest. The journal node holds 8,303 entries (objectives and other nodes as well as quests); a hash does not name its
    path, so the scanner cannot tell a mod's entry from a vanilla non-quest node.

## Checked against the journal

- **AutoSave-1 (late save), load test 3, 5 Dec 2026.** The journal's tabs read 20 active and 83 completed; the probe dump of
  the same save has 20 Active and 83 Succeeded. The mod shows 82 done: the 83 less Lizzie's Braindances
  (`quests/arman3_quest/`, a mod's quest, D1). So the done count matches on this save. The journal shows no total, so
  the 387 cannot be checked against it; the per-category figures are not yet checked by hand.
- **ManualSave-46 (early save), load test 4a, 5 Dec 2026, 7de5fdf.** The journal's tabs read 6 active and 10 completed;
  the header reads "Completion 2.6% · Main 6/46 · Side 2/113 · Gigs 1/73 · NCPD 1/46 · Cyberpsychos 0/17 · Phantom
  Liberty 0/53", 10 done, as the probe dump predicted. So the done count matches on both saves. 0 redscript errors, no
  crash. An autosave during the run made the mod write its sidecar (`save-22654.json`, 10/387): the in-game writer
  fills only `playTime` in its key, so a load-screen row matches it on play time alone (`docs/scanner.md`).

## Mod-added quests

The port's install has 34 ArchiveXL `.xl` files with a `journal:` key; their `.journal` resource names (copied to
`out/journal-xl/`, gitignored, 5 Dec 2026) match these tree paths, which are excluded (inferred from the name match; the
entry ids inside each `.journal` have not been read):

| Tree path | `.journal` it matches |
|---|---|
| `quests/arman3_quest/lizzies_bds/*` | `lizzies_bds` (also measured: its popup on the load-test screenshots) |
| `quests/minor_quest/dedra_*` | `dedra_lp2s2`, `dedra_lp2s3`, `dedra_lucy_hangout`, `dedra_lucy_p2` |
| `quests/minor_quest/betcha_never`, `false_alarm`, `heres_brendan` | the same names |
| `quests/minor_quest/sompar_peralez` | `sompar` |
| `quests/minor_quest/nccab_fare`, `ncpizza_delivery`, `nctrauma_objective` | Night City Cab `fare`, Pizza `delivery`, Trauma `objective` |
| `quests/minor_quest/imm_fix_quest` | `ImmersiveFixers` |
| `quests/main_quest/prologue/nq_californication`, `re_californication` | `californication` |

**Still counted, origin not known** (no vanilla naming, no clear `.journal` match): `quests/minor_quest/build_the_fire`,
`quests/minor_quest/lost_on_you`, `quests/main_quest/prologue/living_in_pleasure`, `nq_panam_sex`, `re_panam_sex`,
`nq_rita_rom`, `nq_ncpd_judy`, `re_ncpd_judy`. Likely candidates are `panam_continued`, `rita_romanced`, `hotfuzz`,
`hotel_cali` and `NegotiableAffection`; reading the entry ids in those `.journal` files settles it. Vanilla prologue
entries are named `q00*`.

A mod that adds a quest under another name, or a user with other mods, is not covered by name rules: the shipped answer is
a vanilla list (every vanilla quest path), with anything outside it treated as mod-added.
- **`quests/meta/*`.** Excluded as containers by inference only; confirm on a save.
- **Vehicle and apartment paths** are inferred; they fall to "other" either way, but a fixed path may be listed as
  unclassified until the rows are corrected.
- **Undiscovered quests.** `GetQuests` lists only quests the player has met, so the total grows during play; a full
  denominator needs another source (probe-run-1, "Next check").
