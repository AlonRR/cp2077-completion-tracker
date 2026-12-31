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
| 6c | `q000_corpo`, `q000_nomad`, `q000_street_kid` in the prologue | main jobs, the three together as one | decided: D120 (a), 30 Dec 2026 (`M.ONE_OF`): one character plays one; the one that got furthest counts |
| 6d | the 12 of `M.ENDINGS` (`q113*` to `q116*`, `q201*` to `q204*`) | main jobs, together as one; one by one with `count_each_ending` | decided: D119 (a), with (b) as a setting, 30 Dec 2026 (below) |
| 3c | `quests/vehicle_metaquest*` | excluded unless `count_vehicle_offers` | D13 (5 Dec): the 36 vehicle offers; with the setting on they are "other" (row 12) |
| 3d | any path not in the vanilla list (`opts.vanilla`) | Mods | D15 (5 Dec): see "Mod-added quests"; in the overall total only with `count_mod_quests`. With no list given nothing is told apart |
| 6b | `quests/side_quest/sq032_tapeworm` | main jobs | decided: D20 (a), 5 Dec 2026; the game types it MainQuest (Johnny's relic line) |
| 7 | `quests/side_quest/*` | side jobs | measured |
| 8 | `quests/minor_quest/mq*` | side jobs | measured |
| 9 | `quests/minor_quest/ma_*` | cyberpsycho | measured |
| 9a | `quests/minor_quest/mws_*`, `ue_*` | other | inferred (named after a world-state and a metro start, not jobs) |
| 9b | any other `quests/minor_quest/*` (named side jobs) | side jobs | inferred: MinorQuest-typed |
| 10 | `quests/street_stories/<district>/<giver>/sts_*` (any depth) | gigs | measured |
| 11 | `quests/minor_activities/<district>/<sub>/*` | NCPD hustles | measured: 46 Contract-typed quests, so per quest |
| 12 | `quests/vehicle_metaquest*` (only with `count_vehicle_offers`), `quests/apartment*` | other | inferred (D1 lists them; not yet seen on a save) |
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
The order inside `count.lua`'s `classify`: the container exclusions; the vehicle offers (their setting); a path outside
`opts.vanilla` is Mods; then the category rules. Paths are compared without the leading `/` and with their `ep1/` prefix.
`opts.mod_added` (marking paths by hand) is gone: the vanilla list does that job.

Options of `count.count(records, opts)`: `dlc_installed`, `vanilla` (set of vanilla paths), `count_vehicle_offers` (default
false), `count_mod_quests` (default false), `units`, `objectives`. The result's categories are `CATEGORIES`: main, side, gigs,
ncpd, cyberpsycho, ep1, other, mods (`mods` last).

**Default figures on the probe v3 catalogue with Phantom Liberty (5 Dec 2026, computed by `tests/test_quest_catalogue.py`):**
main 41, side 110 (Tapeworm moved to main, D20; 8 mod quests out, below), gigs 73, NCPD 46, cyberpsychos 17, Phantom
Liberty 53, other 3, total 343; Mods 35 on their own line. With `count_vehicle_offers` the other line is 39 and the total
379. With `count_mod_quests` the total is 343 + 35 = 378 (414 with both). The Mods 35 are catalogue rows of the author's
install; a user's own count lists only what the journal holds.

## States and totals

Per D3, Succeeded and Failed are done; Failed is also counted in `failed`. Inactive and Active are not done, but count in the
total (the total is every quest of the category the journal lists). `pct` is `done / total` rounded to one decimal; with
total 0 it is `nil`.

Phantom Liberty (D2): with `opts.dlc_installed` its records get their own line and also count in the overall total; without
it they are ignored entirely, a mod's quest flagged ep1 included (it is dropped, not counted under Mods).

## Units

`opts.units = {ncpd = "objective"}` switches a category to count child objectives instead of quests. Objective mode takes
`opts.objectives = { {parent_hash, state}, ... }`; each child counts under the category of its parent record, and the parent
itself is not counted. Default is "quest" for every category.

## Open checks

- **NCPD unit.** Settled by probe v2: the 46 hustles are quests under `<district>/<sub>/`, so unit "quest" is the default.
  Objective mode stays available per category.
- **NCPD scope (19 Dec 2026, after a Nexus comment: 1.1.4 on game 2.5 shows 0/46 with hustles done).** The four finished
  entries in our two journal dumps are all titled "Reported Crime: ...", and the dumps hold no entry for an "Assault in
  Progress". A 2020 guide (PowerPyx) counts 156 hustles: 112 assaults, 27 reported crimes, 17 organized crimes; the last two
  make 44, near our 46. Inferred: the 46 are the reported and organized crimes. Counting does work on both
  versions (3/46 on 2.5, 1/46 on 2.51), so the likely reading is that the player did assaults only; not confirmed until
  they say which kind they finished.
- **What the mod leaves in a save: nothing found (measured 19 Dec 2026).** The 12 newest saves on the test machine were
  decompressed (10.9 to 11.5 MB each) and searched for `CompletionTracker` as ASCII and UTF-16, and for the system's
  name hash: 0 hits in 12 of 12. Control: another mod's script system is found in 12 of 12. The mod was running: its own
  figure files carry the same times as the five saves compared.
- **Mod-added quests (D15, 5 Dec 2026)** are told apart by the vanilla list (see below): the name rules are gone from
  `count.lua`. Not yet checked in game: that the journal's paths equal the list's paths for every vanilla quest (a path that
  differs would show a vanilla quest under Mods); the port session's load test shows it as a Mods line far from 27.
- **Vehicle offers (D13 decided 5 Dec 2026: left out by default, `count_vehicle_offers` counts them under Other).** Before D13
  Other held 39 quests: 35 `VehicleQuest` under
  `quests/vehicle_metaquest/` and 4 `MinorQuest` (`mws_se5_07`, `mws_wat_08_trauma_drama`, `ue_metro_start`, and one vehicle
  offer typed MinorQuest). The game's quest log lists `VehicleQuest` (`questLogGameController.GetListedCategories`, 2.5
  sources), but every one of their 512 journal nodes is Inactive on both probe saves, the level-41 one included, and the
  public completionist save (below) shows buying a car does not complete its offer. Hence D13. D14 (a): the journal line shows
  Other, so its parts add up to the total the percentage is of.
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
- **Per category, both saves, load test 9, 5 Dec 2026 (T19).** The journal has no grouped view, so its Completed list was
  screenshotted page by page and every title read: AutoSave-1's 83 titles match the dump's 83 Succeeded rows one to one,
  and per category the list gives main 26, side 40, gigs 7, NCPD 3, cyberpsychos 6, Phantom Liberty 0, other 0, plus
  Lizzie's Braindances on the Mods line: the header's figures exactly. ManualSave-46's 10 give main 6 (The Pickup, The
  Information, The Ride, The Ripperdoc, The Rescue, The Streetkid), side 2 (The Gun, The Gift), gigs 1, NCPD 1: as its
  header in load test 4a. Limits: gigs, NCPD and cyberpsychos are told apart by the game's own title prefixes ("GIG:",
  "CYBERPSYCHO SIGHTING:", ...), but main against side rests on the journal paths (the game shows no type), so that split
  checks the rule's application, not the rule. Tapeworm (`sq032`, typed MainQuest) counted as side by path then; since D20 (a) it counts as main.
  "Psycho Killer" (`mq043_cyberpsychos`, Active on both saves) would count as side when done, not cyberpsychos.

## Mod-added quests

**How a mod's quest is told apart (D15, 5 Dec 2026).** `mod/completion_tracker/vanilla_quests.lua` is a set of every quest
path of the vanilla game (418 paths, with their `ep1/` prefix and the vanilla container entries), generated by
`scripts/build_vanilla.py` from `data/quest_catalogue.tsv` (`tracker/vanilla.py`). A quest whose path is not in it is a mod's
and is the Mods category: the details panel shows it as its own "Mods x/y" line, and the overall percentage includes it only
with `count_mod_quests`; the journal line then shows Mods too, so its parts add up (D14), and otherwise leaves it out.
`tests/test_vanilla.py` holds that the shipped file is what the script produces. `init.lua` loads it (a missing file is logged
once and nothing is told apart); the scanner loads the same file.

The catalogue was probed on the port's install, which has mods, so the script leaves out the 35 rows that match the name
rules below (the rules that used to be in `count.lua`; they now live only in `tracker/vanilla.py`, and a catalogue probed on a
vanilla install would need none). The port's install has 34 ArchiveXL `.xl` files with a `journal:` key; their `.journal`
resource names (copied to `out/journal-xl/`, gitignored, 5 Dec 2026) match these tree paths (inferred from the name match;
the entry ids inside each `.journal` have not been read):

| Tree path | `.journal` it matches |
|---|---|
| `quests/arman3_quest/lizzies_bds/*` | `lizzies_bds` (also measured: its popup on the load-test screenshots) |
| `quests/minor_quest/dedra_*` | `dedra_lp2s2`, `dedra_lp2s3`, `dedra_lucy_hangout`, `dedra_lucy_p2` |
| `quests/minor_quest/betcha_never`, `false_alarm`, `heres_brendan` | the same names |
| `quests/minor_quest/sompar_peralez` | `sompar` |
| `quests/minor_quest/nccab_fare`, `ncpizza_delivery`, `nctrauma_objective` | Night City Cab `fare`, Pizza `delivery`, Trauma `objective` |
| `quests/minor_quest/imm_fix_quest` | `ImmersiveFixers` |
| `quests/main_quest/prologue/nq_californication`, `re_californication` | `californication` |
| `quests/main_quest/prologue/living_in_pleasure` | AfterlifeExitSandbox |
| `quests/main_quest/prologue/nq_ncpd_judy`, `re_ncpd_judy` | HotFuzz |
| `quests/main_quest/prologue/nq_panam_sex`, `re_panam_sex` | Encore (`panam_continued`) |
| `quests/main_quest/prologue/nq_rita_rom` | RitaRomanced |
| `quests/minor_quest/build_the_fire`, `lost_on_you` | Lucy Romanced |

The last five rows are measured, not inferred (5 Dec 2026, port session, bus 20261205T193623821-000263033): a read-only
search of every resource of the install's 323 mod archives found each name in exactly one mod archive, and the same search
of the base game's and Phantom Liberty's archives found none of them, while it found the control `q005_heist` in 91
base-game resources. All 8 were Inactive on both probe saves, so the measured done counts did not change. A user's own
mods are covered whatever their names: anything outside the list is a mod's.

The scanner (`tracker/scan.py`) counts a catalogue row outside the vanilla list only when the save's journal holds it, since
the catalogue's mod rows are those of the author's install; vanilla rows missing from a save still count as Inactive.
Sidecars written before this change have no `mods` entry and are read with an empty Mods line; their figures are the old
ones (vehicle offers in the total) until the save is re-saved with the mod or rescanned.

- **`quests/meta/*`.** Excluded as containers by inference; one is confirmed on a save (below).

## What an ending does to the counts (30 Dec 2026)

One ending (The Devil) played from a level 60 save to the credits and back to the world, read from four saves with
`tracker/`. Only this ending was played; that the others behave the same is inferred.

| Save | Main | `quests/meta/02_sickness` (Nocturne Op55N1) | `q113_corpo`, `q113_rescuing_hanako`, `q201_heir` |
|---|---|---|---|
| before | 26 of 41 | Active | not started |
| the game's own save at the end | 29 of 41 | Succeeded | Succeeded |
| first save back in the world | 26 of 41 | Active | not started |

- The game goes back to the state before the ending, so nothing finished in the ending stays in the journal.
- 12 of the 41 main missions are endings and epilogues (`q113*`, `q114*`, `q115*`, `q116`, `q201` to `q204`), so a save back
  in the world never has them. Two more (`q000_nomad`, `q000_street_kid`) belong to the other life paths. A 15th,
  `q000_tutorial`, was not started on this save.
- During the ending the game marks open side jobs, gigs and hustles as failed. Failed counts as done (D3), so the figures
  jump until the game is back in the world.
- **Vehicle and apartment paths** are inferred; they fall to "other" either way (vehicle offers only with
  `count_vehicle_offers`), but a fixed path may be listed as unclassified until the rows are corrected.
- **Undiscovered quests.** `GetQuests` lists only quests the player has met, so the total grows during play; a full
  denominator needs another source (probe-run-1, "Next check").

### What stays behind after an ending

Compared: the game's save at the point of no return, its save at the end, and the first save back in the world.

- **An item stays:** `Keycards.q116_smasher_keycard` (Adam Smasher's access token), with Yukimura Kiji, Strong Arms and Berserk
  records. It is in 6 of the author's 113 saves, all from the playthrough that played the ending and all later than the
  fight; the control (`Items.money`) is in all 113. It arrives at the fight, before the ending is over, and doesn't say
  which ending. The game has separate reward lists for `Q113`, `Q114` and `Q115` (`Items.SmasherReward_*`), so the other
  routes with that fight should leave it too (inferred). An ending without the fight should not.
- **No quest fact is added:** the main fact table has the same 9,826 entries before and after; 7 values differ, and none is
  known to mean "ending seen".
- **The save's own metadata** says `debugString: after_credits`, but that is the last checkpoint's name and changes later in
  play (inferred from the other saves' labels).
- Item names come from a front-coded name table: a prefix length byte, a packed length (the save format's), then the rest.
  An item id is the crc32 of the name and its length.

### How an ending counts (D119)

- **Done** when one of the four epilogues is finished in the save's journal, or when the item is there and no ending
  mission is met (it arrives before the ending is over). **Under way** when any of the 12 is met. We assume every
  ending leaves the item (D124 (b), 31 Dec 2026, the author's decision; seen only for The Devil).
- **Remembered** in `endings.json` in the mod's folder (Nexus edition): each finished ending mission, per playthrough. Used only
  with `count_each_ending`, so in the normal count a save from before the ending keeps its figures (D124 (b)). The
  mod.io edition can keep no file and goes by the item.
- **Listed** as Nocturne Op55N1 (`quests/meta/02_sickness`), the quest every ending starts from (D114 (a)): open until an
  ending is done, then finished, whatever the journal says after the credits. It is not a mission of its own in the totals.
- **Telling playthroughs apart:** the finish times of four missions (`M.ENDING_MARKS`), read with `GetEntryTimestamp`. No
  playthrough id reaches scripts in a running game. Measured on 113 saves of 4 playthroughs: each time is the same in every
  save of a playthrough that has it, and differs between playthroughs. The save keeps it as the u32 after the state.
- **Seen in the game (31 Dec 2026, test8):** `GetEntryTimestamp` gives the numbers the save holds, the item check finds the
  item, and loading the save at the end of an ending writes `endings.json` (`docs/mission-panels.md`, results of checks 28 to 33).
