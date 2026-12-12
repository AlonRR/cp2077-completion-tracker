# Design: decisions

The design is settled with the user before any code (`docs/brief.md`, Constraints). Each decision has an ID; the answer is
recorded here with its date.

| ID | Decision | Answer |
|----|----------|--------|
| D1 | Which journal kinds count toward 100% | (a) every quest kind the journal lists: main, side, gigs, NCPD hustles, cyberpsychos, vehicle and apartment offers (4 Dec). Quests added by other mods are left out. |
| D2 | Phantom Liberty | (a) counted when the DLC is installed, also shown as its own line (4 Dec) |
| D3 | Failed or missed jobs | (a) count as resolved (they cannot be redone), with a separate "failed" figure (4 Dec) |
| D4 | Where it shows in game | (a) the journal screen header, and also on the load-save screen, for each save (4 Dec). Board: D4 artboards. |
| D7 | How a save row on the load-save screen shows it | (a) a percentage chip at the row's right, plus a details panel at the screen's right with the full breakdown for the selected save (4 Dec) |
| D9 | Reading an old save's progress without loading it | (a) first: figures written at save time plus a scanner outside the game that reads each save's JournalManager node; (b) is the goal: a RED4ext plugin that reads the selected save on hover, with a checking animation, reusing (a)'s parser (4 Dec) |
| D10 | Compile check of the redscript | (a) the port session's load test (its redscript.log) is the check; if compile errors become numerous, move to (b), the compiler in the sandbox VM against a copy of the game's scripts (4 Dec) |
| D14 | Other in the journal line | (a) shown, like every category with quests, so the parts add up to the total the percentage is of (5 Dec) |
| D13 | Vehicle offers (the 36 `quests/vehicle_metaquest` quests, which never complete even with every car owned) | (c) left out of the count by default; (a) counting them (under Other) is a setting (5 Dec). Amends D1 for vehicle offers. |
| D15 | Quests added by other mods | (b) by default: left out of the %, detected as any quest not in the shipped vanilla list, shown as their own "Mods x/y" line in the details panel; a setting includes them in the % total (5 Dec) |
| D16 | Details panel text size on the load-save screen | (b) larger, about a row's place name ("The Glen"), still at the right (5 Dec) |
| D17 | Where the % chip sits on a load-save row | (a) where load test 5 put it, at the row's right under "Version 2.5", larger: about the date's size (5 Dec). Amends D7's "at the row's right" |
| D20 | Tapeworm (`quests/side_quest/sq032_tapeworm`, typed MainQuest) | (a) counted as Main, as the game types it (5 Dec) |
| D5 | Framework | (c) both: CET Lua for the counting, redscript for the display (4 Dec) |
| D34 | How the journal shows the completion | (c) a counter in the journal's quest filter row, after the completed-quests filter, in the filter buttons' own shape: a ring icon and the overall % (12 Dec). Replaces D4's journal header line; the per-category figures leave the journal and stay on the load screen panel. Chosen as the only option that looks part of the interface. Amended the same day: it acts as a tab, in the A/D cycle and selectable; selected, the details pane shows the completion breakdown (what the list shows then: D37). |
| D35 | How each load-save row shows its % | (a) "Completion" and the % in the row's info line after the place name, in the row's own label and value colours; a save without figures shows nothing (12 Dec). Amends D7's chip and D17. |
| D36 | The load-save details panel | (a) a panel framed like the save group header (thin blue frame, faint blue fill), a red COMPLETION title, the % large with "x of y", then aligned label, done/total and % columns with a thin bar per category, clear of the list's scroll rule (12 Dec). Amends D7's panel and D16. |
| D37 | What the journal list shows while the completion tab is selected | (b) one row per category (Main 27/41, Side 39/110, ...), in the load-screen panel's categories and order; the selected row's figures show in the details pane, the overall breakdown when none is selected; any other tab restores the quest list (12 Dec). |
| D39 | Keyboard and pad on the journal tab's category rows | (a) added after the load test of the mouse-only build: the tester's report of what up/down does there finds the game's list-navigation input to hook (12 Dec). The six static tests of the old look were removed with the user's approval (A38, 12 Dec). |
| D41 | Journal tab placement across screen shapes | (a) fixed places for 16:9 first; following other aspect ratios (ultrawide, 16:10) is a later round (12 Dec). |
| D42 | Load panel text size | (a) 34 on one line per category, not D16's place-name size of 42, which does not fit "Phantom Liberty", its count and % beside the list (12 Dec). Amends D16. |
| D43 | The live count never arriving (load tests 2 and 3; test 1 got it with the same counting code) | (a) a diagnostic build that logs each counting step, to find where it stops before fixing (12 Dec). |
| D44 | The load-row text after three failed rounds (nothing shown, then drawn over the place name, then nothing) | (c) keep trying, no round limit (12 Dec). |
| | Colours for D34-D36 | bound to the game's theme (`main_colors.inkstyle`, `MainColors.*`) instead of a fixed colour, as the game's own load screen binds its frames (12 Dec). |

## Consequences of the answers

- **The load-save screen cannot read a save's journal** without loading it: the list has only each save's metadata. So the
  mod writes each save's figures to its own sidecar file when the game saves, keyed by the save's name, inside the mod's
  folder (never the saves folder), and the load screen reads it. A save made before the mod was installed has no figures
  until it is loaded and saved again.
- **Testing under D5 (c):** the counting (Lua) is tested offline with lupa against a simulated game, as in the port repo.
  The redscript display is checked offline by compiling it (the install ships the redscript compiler, `scc`); its behaviour
  is checked only in game, in the port session's load tests. So the redscript part is kept thin: it draws what Lua hands it.

## Facts the answers rest on

The journal API research is `docs/research/journal-api.md`. The probe `probe/journal_dump` measures the open in-game questions
listed at its end.
