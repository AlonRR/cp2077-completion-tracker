# Journal tab: categories, missions, mission page

Decided D109 (c) and D110 (a), 28-29 Dec 2026, from clickable mockups. For both editions (`mod/` and `modio/`). Releasing either
one needs its own yes; the mod.io 1.0.0 files awaiting approval stay as they are.

## What it does

Three panels, two on screen at a time.

1. **Categories left, missions right.** Hovering a category, or moving to it with up and down, shows its missions at once, under a compact header
   (name, percentage, "x of y", bar). With no category picked, the overall figure shows as before.
2. **Select a category** (click, or the select button): the categories slide off to the left, the missions take their place and
   the game's own mission page shows on the right. Hovering or moving over the missions changes the page. A category with
   no open or finished mission is not entered.
3. **Select a mission:** the focus goes to the mission page; the missions stay on the left, dimmed. For an open mission Track and
   Open map work there; a finished one offers neither.

Back (Esc, or B on a pad) goes back one panel; from the categories it closes the journal as before. Choosing another filter,
or reopening the journal, starts again at the categories.

## The mission list

- "OPEN n" on top, then "FINISHED n". Failed missions are under finished, marked "Failed".
- Last line: "n not found yet" (D110 (a)). Never the names: they spoil the story, and include endings and life paths that
  save can't play. The three numbers add up to the category's total.
- The names come from the same walk and the same rules as the figures, so list and figures can't disagree.
- Longest list measured in one real save: 14 open and 40 finished (Side), so the list scrolls: wheel, up and down, and the pad.

## How it is built

| | Nexus edition | mod.io edition |
|---|---|---|
| The lists | `count.lua`, in the pass that counts; sent by `bridge.lua` as hashes (`docs/bridge.md`) | `Count.script`, in the walk that counts |
| The list on screen | `MissionList.reds` | `Missions.script` |
| Steps, Back, scrolling, page | `JournalTab.reds` | `Tab.script` |

- The list draws a window of 12 rows; scrolling changes which lines they show. Only rows on screen ask for a name.
- The page is filled by the game's own `DisplayQuestData`, which calls the page's `Setup` and makes the mission the one the game's
  Track key acts on. The mod itself makes no tracking request. The game's own quest is put back when our page goes.
- Until an open mission's page has the focus, the mod refuses the game's tracking requests: an objective tracks itself when
  clicked, whatever lies over it (test 1). The click then only goes to the page. One mouse press reaches the journal's release
  handler once for each action bound to it, and the objective's request comes after them all. So only click, tap and track decide
  whether it is refused: another action of the same press would find step 3 already and allow it (test 2).
- The mission rows touch. In a gap between two rows the last one stays marked, and a click there does nothing (test 2).
- A click goes by what the hover events last reported. At step 2 the target of the game's release event was none of our widgets.
- After up or down, select means the marked row even if the game's focus frame sits on a filter button, until the mouse or the
  left stick moves.
- "Open map" on the page shows only for an open mission at step 3. The map key itself still opens the map from anywhere in the
  journal: that is the hub's own key. Our tab only stops it from acting on a quest that is not on screen.
- Up and down on the page scroll it in the Nexus edition only: the mod.io compiler keeps the page's scroll controller private.
  The wheel and the right stick there are the game's own in both.

- A click on a category with no mission met yet keeps it picked (A116, 29 Dec 2026). Before, a second click cleared the pick, and as
  pointing at a row picks it, the first click already did.
- The wheel ends the keys' turn, and the mission that comes under a still mouse becomes the marked one.
- "n not found yet" shows only when the lists match the figures; a list that never arrived would make it untrue.
- The categories slide to 2100 left of the canvas and turn transparent, as a very wide screen shows what is beside it.

## Play tests

**Test 1** (ct-panels1-A1, 29 Dec 2026, commit 0a5215c, Nexus edition, game 2.51, mouse and keys): layout, slide, Back, wheel,
page place and smoothness pass. Faults, all at step 2 or after keys: a click on a mission did nothing (5 of 5) until an arrow key
had been pressed; a click on an objective changed the tracked quest; after arrow keys, select pressed a filter button (1 of 2).
"Open map" showed on a finished mission. Not tried: any pad item, a failed mission's page, the right stick, the keys down to the
last line, a save with figures in the Load Game panel, the mod.io edition.

**Test 2** (ct-panels2-A1, 29 Dec 2026, commit 86790b9, Nexus edition, game 2.51, mouse and keys): select and filter clicks after
keys, "Open map", Track, the map key, Back, the keys down to the last mission and the Load Game panel with figures pass. Two
faults: an objective clicked at step 2 opened the page and also changed what is tracked (2 of 2), and 2 of 21 mission clicks near
a row's edge did nothing. A picture clicked at step 2 opens the game's database entry, and Escape returns to step 3. Not tried:
any pad item, the right stick, a failed mission's page, the mod.io edition.

**Test 2, failed mission** (ct-panels2-A2, 29 Dec 2026, same build, a save with one failed Side mission): it is listed last under
"FINISHED", marked "Failed"; its page is filled and offers neither Track nor "Open map". Open question: twice the journal ran at
2 frames a second after our tab was opened, on the game's own filters too, until it was closed. The next openings ran at 50 to 57,
and the run before never slowed. Cause not known (test 3 below).

**Test 3** (ct-panels3-A2, 29 Dec 2026, commit 338b2bb, Nexus edition, the same save): both faults of test 2 are gone. An objective
clicked at step 2 opens the page and leaves the tracking as it was (6 of 6), at step 3 it is tracked, and clicks on the line
between two missions opened one each time (5 of 5). The slow journal did not come back (0 of 3 openings of our tab), but the first
opening came after the game's own filters, not directly as in the slow run. Explained by test 5.

**Test 5** (ct-panels5-A2, 29 to 30 Dec 2026, commit 1f1cfde, Nexus edition, the same save): the arrow key then wheel case (24,
1 of 1), the categories coming back after two Backs (2 of 2) and the empty category that stays marked (26, 1 of 1) pass. The
objective and between-row clicks of test 3 were not repeated on this build. Check 25 (a 21:9 window) is still unseen.

**The slow journal is the game's frame generation, not this tab.** It came back at 2 frames a second, about 25 seconds after our
tab was opened, and also on the game's own menu page and journal page with our tab closed, until the menus were left. Stack
snapshots of the slow spells show the presenting thread or its worker waiting in the game's frame generation library. The same
stalls were measured in this install's menus on 2 Nov 2026, a month before this mod existed: 4 of 4 map openings of 5 seconds
or more with frame generation on, none of at least 4 with it off. Not tested: this tab with frame generation off.

**Test 5, mod.io edition** (modio-ctl-19, 30 Dec 2026, commit 1f1cfde, a level 41 save, every other mod set aside, mouse and
keys): opening, going back, clicks between rows (4 of 4), clicks on the page and its objectives (3 of 3 left the tracking alone),
Track on the page, a finished mission's page, the game's filters after a key (4 of 4), the wheel after a key and an empty category
all pass. A picture link clicked at step 2 (22) opens the game's database entry, and Back leads to the mission's page. One fault: with
the category opened by keys, the list slid under the mouse left beside it and the third mission was marked, not the first. Since then
a row that slides under a resting mouse is marked only once the mouse moves (check 27). The finished "Epistrophy: Coastview" shows
only its title, as it does on the game's own filter (seen in test 6). Without a sign-in to the CD PROJEKT RED account the game loads no mod.io mods.

**Test 6, Nexus edition** (ct-panels6-A2, 30 Dec 2026, commit df71c56, a copy of the save of test 2): check 27 passes. With the mouse
resting level with the third mission, the first was marked; moving the mouse marked the one under it (2 of 2). After Back the same
category stayed marked until the mouse moved. Hovering and clicking with the mouse only work as before.

**Test 6, mod.io edition** (modio-ctl-20, 30 Dec 2026, commit df71c56, a level 41 save, every other mod set aside): the same three
checks pass, and the check of the zip for all five platforms passes. With no category picked, its card shows only the overall figure
and one bar, where the Nexus edition lists every category: as in 1.0.0, on purpose (`docs/research/modio-spike.md`, "Pane").
Still to do in both editions: the checks on a pad.

## To be seen in the game, not provable here

Run each with mouse and keys, then with a pad, in both editions.

1. Hovering a category, or moving to it with up and down, shows its missions at the right; none picked shows the overall figure.
2. The mouse can cross from a category to its missions without losing them.
3. Click or the select button slides the categories out and the missions in, in about a quarter of a second, and nothing is left
   behind at the left edge. The pad's select button arrives as `click` wherever its cursor is.
4. A category with no open or finished mission is not entered.
5. In the missions, hovering or moving changes the page; the page's place and size match the frame drawn round it at step 3.
6. The page of a finished and of a failed mission is filled, and offers neither Track nor Open map.
7. Selecting a mission dims the list and frames the page. Track works there, its hint turns to Untrack, and it tracks the
   mission on screen, also with the cursor over the dimmed list. Open map goes to that mission.
8. At steps 1 and 2 the track and map keys, and clicks on the page, do nothing to the tracked quest.
9. Back at step 3, then 2, goes back one panel each time; at step 1 it closes the journal. The hint says so.
10. The longest list (Side) scrolls to its last line by wheel, by up and down, and by right stick, at a usable speed and in the
    expected direction. The wheel moves three lines, not six (its event might reach the handler twice).
11. Another filter from step 3 brings the game's list and page back with the quest it had, and its Track key acts on that one.
    Coming back to our tab, or reopening the journal, starts at the categories.
12. The fresh count that lands about a second after the journal opens doesn't move the list or change the page (Nexus edition).
13. The names are the ones the game's own list shows, in the game's language; none says "Unnamed mission".
14. Opening the journal and changing category cause no visible hitch.
15. The Load Game panel is unchanged (Nexus edition).
16. On a pad with the cursor left on one row, up and down mark another: select opens the marked one, for a category and for a
    mission, also when the slide has brought a row under the cursor.
17. Sweeping the mouse over the missions stays smooth: each hover fills the page at once, where the game's list waits 0.2 s.
18. A long mission name stays clear of "Failed" in the mod.io edition, which can't shrink it.
19. After Track at step 3 the list and the page stay as they were.
20. After an arrow key, moving the mouse and clicking each of the game's filters still selects it.
21. A click on the page's text at step 2 goes to the page; so does one on an objective, and the tracked quest stays.
22. A click on a picture link (place, person) of the page at step 2: note what it does.
23. A click on the line between two missions opens one of them.
24. Arrow key, then the wheel with the mouse still, then a click: the mission under the mouse opens, and its page was already shown.
25. On a 21:9 window nothing of the categories is left at the left edge in steps 2 and 3; Back brings them back in full.
26. Arrow keys to a category with no mission met, select, then Down: the next category is marked, not the first.
27. The mouse rests to the right of the categories; arrow key to one, select: its first mission is marked, not the one the list
    brought under the mouse. Move the mouse: the mission under it is marked. Back by key with the mouse still: the same category.
28. Nexus: a save made while the game clock stands still (an ending mission, or right after the credits) gets its figures: the log
    shows `walk started (save)` and `WriteSaveSidecar ok` within seconds, and its Load Game row shows the percentage.
29. On a save after the credits (The Devil played): Main 27 of 28, overall 207 of 330 (62.7 %), in the journal and, on a save with
    no stored figures, on the Load Game row (the plugin). The log says `endings: item true`.
30. The Main list shows Nocturne Op55N1 under FINISHED on that save and under OPEN on a save before the ending. Its page opens, and
    Track works. The last line's "not found yet" plus the listed missions make 28.
31. Finishing an ending writes `endings.json` in the mod's folder at the game's own save at the end; after the credits the log says
    `seen` with a number above 0. The key's four numbers are the finish times the save holds.
32. "Count each ending separately" on: Main is out of 39 in the journal and on such a Load Game row, and Nocturne is not listed.
33. mod.io edition: 27 of 28 on the save after the credits, with Nocturne under FINISHED.

### Result of checks 28 to 33 (test8, 31 Dec 2026, Nexus edition, game 2.51, copies of saves)

- **28 passed:** saved with the clock standing still; counted and stored within one frame, and the new row in the Save Game list
  shows 62.7 %.
- **29 passed in the journal** (27 of 28, 62.7 %, `item true`). **Not seen:** the Load Game row of a save with no stored figures, so
  the rebuilt plugin has started in the game (4 launches, no crash) but its figures there are unseen.
- **30 passed:** Nocturne under FINISHED after the credits and under OPEN before the ending (26 of 28); its page opens; 27 listed and
  "1 not found yet". Track was not tried.
- **31 passed, on the save made at the ending's end:** loading it writes one key with three missions (`item false, seen 3`), and the
  save after the credits then says `seen 3`. The key equals the finish times the scanner reads in all three saves. Not seen: a
  live run through an ending with the mod in.
- **32 passed in the journal:** with three endings remembered 29 of 39, 61.3 %, no Nocturne, "10 not found yet". Not seen: the
  Load Game row, and the journal after switching it off again.
- **33 not run yet** (mod.io edition).

**Second run the same morning (Load Game list, no save loaded):** the rebuilt plugin counted both saves that had no stored figures:
62.7 %, 27 of 28 after the credits and 62.4 %, 26 of 28 before the ending; with each ending counted and three remembered, 61.3 %,
29 of 39. So 29 and 32 are now seen on the Load Game row too. Not measured: how long the first count takes; a pad.

**D124, answered (b) on 31 Dec 2026:** the normal count now goes by the save itself (`docs/counting.md`), so it no longer does what
this run found: a remembered ending belongs to the playthrough, so the save from *before* the ending also reads as after it (29 of 39
in the game; 27 of 28 in the normal count, by the reader outside the game). A save with stored figures keeps its old number.

**Test9, 31 Dec 2026 (D124 (b)), both checks passed** with three endings remembered and the default settings: on the Load Game list
62.7 %, 27 of 28 after the credits and 62.4 %, 26 of 28 before the ending; the save from before the ending, loaded, reads 26 of 28
with Nocturne under OPEN (`item false, seen 3`). Seen beside it: Mods 1 of 1 on the Load Game list and 1 of 35 in the journal for the
same save. That is the rule of `docs/counting.md` (Mod-added quests): the journal lists every installed mod's quests, the save
reader counts those the save holds. Left to run: check 33, the mod.io edition.

**1.3.0 rc1 load test, 1 Jan 2027 (port session): passed, then held under D47.** Plugin 1.3.0 loads, 0 errors, no crash; both saves,
the separate-endings setting and a new save after the credits give the expected figures. Held because every stored figures file
(197 of 197 in the author's install) counts out of 343, and the list showed them beside recounted rows: a later save 68.5 %, an earlier
one 70.6 %. D131 (a): such a file is set aside when the plugin can count the save again (`docs/redscript.md`).

**1.3.0 rc2 load test, 1 Jan 2027: the recount works.** 343 rows start empty, get 70.6 % (233 of 330) when rested on, and keep it after a
restart; untouched files stay byte-identical; 0 errors. Not measured yet: a 343 row without the plugin. A save that never had a file was
empty again after the restart, so since D132 (a) every counted save is stored. That made stored figures outlive a changed setting, so each
file also names its count settings.

**1.3.0 rc3 load test, 1 Jan 2027: all seven checks passed** (zip sha256 a166696e...43df, built at 35273e8). The loading icon turns and is gone
with the figures, 0.57 s after the row was reached; a save without a file is stored and shows its figure after a restart; "Count each ending
separately" on gives 234 and 235 of 341, off again 233 of 330; without the plugin the old rows keep 68.5 % and no file changes; 0 errors.
The game's own spinner at the first opening: 3.3 to 3.5 s with the plugin, 2.8 to 3.0 s without (one run each; about 5 s on 1.2.0).
`switches` ends in `end1.0` with that setting on: on, and the number of endings remembered.
