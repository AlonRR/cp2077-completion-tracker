# Test with controller buttons only

Asked for on 31 Dec 2026: the Completion tab driven by controller buttons instead of mouse and keys, without the sticks.

The game reads controllers through one import, `XINPUT9_1_0!XInputGetState`. `native/padfeed` (CtPadFeed.dll, a RED4ext plugin,
test only, never in a release zip) stands in for it, and `scripts/pad_press.ps1` presses the buttons from outside the game. Build:
`& ./scripts/build_plugin.ps1 -Out out/padfeed -PadFeed`. Tests: `tests/test_padfeed.py`. Windows' own gamepad injection was tried
first: XInput does not see it.

What it does not show: the sticks, what Steam Input makes of a Steam Controller, and how a real controller feels.

## Buttons in the journal (the game's `inputUserMappings.xml`)

A select, B back, X track, Y open map, D-pad up and down move, LT and RT previous and next filter.

## Steps

Set-up: all controllers off. Load the save and open the journal by keyboard. Put the mouse pointer on an empty part of the screen,
off every list, and leave it there until step 10. One screenshot after each step. A press lasts 150 ms, with 600 ms after it.
"Row" is the marked row.

| # | Press | Expected |
|---|---|---|
| 0 | none (`pad_press.ps1` alone) | It says the game asks for the controller and the import is in place (1) |
| 1 | Down, once, on the game's own list | The button hints change to controller pictures. **If they don't, stop: nothing after this counts** |
| 2 | LT or RT, one at a time, until Completion is the filter | Our tab opens at the categories. Note how many presses |
| 3 | Down, Down | Each press moves the mark one row; the missions at the right follow |
| 4 | X, then Y | Nothing: the tracked quest stays, no map opens |
| 5 | Up or Down to Side, then A | The missions slide in, the first is marked and its page shows |
| 6 | Down, Down, Up | One mission each; the page follows (second mission at the end) |
| 7 | A | The page is framed, the list dims; hints offer Track (or Untrack) and Open map |
| 8 | X, then X again | Tracks this mission, the hint turns to Untrack; then the reverse. List and page stay |
| 9 | B, B | Back to the missions with the same one marked, then to the categories with Side marked |
| 10 | Rest the mouse on the first category. Down, Down, A | The marked category opens, not the one under the mouse |
| 11 | Down, Down, A, with the mouse still there | The marked mission opens, not one under the mouse |
| 12 | B, then Down to the last mission (gaps of 150 ms) | The list scrolls to the last line; the failed mission is last, marked "Failed" |
| 13 | A on the failed mission, then X | Its page opens with no Track or Open map hint; X changes nothing |
| 14 | B, B, then Down to a category with no missions, A | It is not entered |
| 15 | RT, then LT | The game's own list and page come back; then our tab, at the categories |
| 16 | On an open mission's page: Y | The map opens at that mission. B closes it |
| 17 | From the categories: B | The journal closes |
| 18 | `pad_press.ps1 -Off` | Says off. After the game closes, `CtPadFeed.log` names the import before, after and at the end |

A step passes only when `pad_press.ps1` says each press was seen and the screenshot shows the result. Record the diagnostic log's
`click:` and `track request:` lines beside them.

mod.io edition: the same steps, as a run of its own. It needs RED4ext for this plugin alone, so it is not the plain mod.io set-up.
Step 7 there: up and down don't scroll the page (`docs/mission-panels.md`).

## Results

**pad1** (31 Dec 2026, test9, Nexus edition, a save with one failed Side mission; 92 presses, no crash). The import stayed in place
and the hints became controller buttons, so the presses came in as a controller's. Steps 0 to 11, 13 to 15, 17 and 18 pass. Faults:

- **Select did nothing on the marked mission** until up or down had been pressed (3 presses), and at the categories with none
  marked (2 presses), though the hint said "Select". Cause: only a move by buttons made select mean the marked row; before one it
  meant what is under the cursor, which was nothing. Fixed for test10 in both editions: with nothing of ours under the cursor, a
  controller's select means the marked row, and marks the first when there is none. A mouse click on an empty place still does nothing.
- **Two marks:** the game's own frame went to a filter button at each up or down while our mark was on a row. Changed for test10:
  the frame is put round our marked row, by the call the game's own menus use, for a controller only.
- **20 presses down, 150 ms apart, moved 13 rows**, though each was read by the game. At 600 ms none was lost. Cause not known. Test10
  asks whether the game's own list loses them too.
- On entry the row under the resting cursor is marked. That is the cursor's own rule, as with a mouse, and is kept.
- The plugin's log has no line for the end: the game doesn't call the plugin when it closes.

**pad2** (31 Dec 2026, test10, Nexus edition): no result. The game crashed while starting, before the save loaded, at
`Cyberpunk2077.exe+0x28c48f5`. The tracker's CET part had not started and no module of ours is on the crash record's list. The same
set-up started normally in pad3. Cause not known.

**pad3** (31 Dec 2026, test10, Nexus edition, 144 presses, none missed, no crash): steps A to F, 5 to 9 and 16 pass. Select opens
the marked row without a move first, and the frame is round it after each move and slide. The game's own finished list loses fast
presses as ours does (20 presses at 150 ms: 11 rows there, 14 here), so that is the game's. Three looks were left:

- Back from another filter, the frame was round the whole list until the next press. Fixed for test11: our tab leaves the cursor on
  the game's list as it closes, and the row that is under it on the way back now gets the frame.
- After Back from a page the frame stayed on the page. Fixed for test11: every step taken on a controller puts it on the mark.
- After Back from the map, one select shows a small square cursor on the marked row instead of the frame, until the next press.
  Left as it is: the right row is marked.

**pad4** (31 Dec 2026, test11, Nexus edition, 46 presses, none missed, no crash): steps A, B, G, H, I and J pass. The frame is
round the marked row after a filter switch and after Back from a page. The start-up crash of pad2 did not repeat: test11 has
started once, test10 twice with one crash. The first presses went to the game world under an open message, so the results are
from after a checkpoint reload. Seen besides the steps, and kept:

- On entry the marked row is the one nearest the game's own cursor, so it can be a low one, and not the row marked before (Gigs,
  then Cyberpsychos). It is the rule kept in pad1.
- When that row is a category with nothing found (Mods in this save), select does nothing, though the hint says "Select". Such a
  category has no missions to open, with a mouse either.
- At the first mouse move after buttons, the game's frame can stay in an empty place for a moment (seen 0.8 s after the move, gone
  at 2.5 s in a second try).

**modpad1** (31 Dec 2026, test11, mod.io edition with RED4ext for the test plugin alone, a save at 83 of 330, no crash): steps 0, 2, 4
to 11, 14, 16 to 18, A to D, F, G and J pass. The end of a slide is seen here too, so the frame sits on the marked row after A and
after B. Up and down on a page do nothing, as expected. Not done: step 1's Down in the game's own list; steps 12 and 13 with a failed
mission (the save has none; the end of a list was checked in Gigs). After B closes the map the journal starts again at its first
filter. That is the game's own rule, read in its scripts: closing the map opens the journal anew (`hubMenuGameController.script`,
`OnBackActionCallback`), and a new journal selects the tracked quest (`questLog.script`, `OnAllElementsSpawned`). The tracker has no
code for the map.

**The pad2 crash, from its dump:** a read at address 0 on a thread whose stack holds return addresses of the game and Windows only,
none of CompletionTracker.dll or CtPadFeed.dll (both were loaded). None of the 35 older crash records with a dump has this address.
That makes a fault of ours unlikely but does not rule it out. Next check: ten starts of test11 as it would be released, without
CtPadFeed. If one start in three crashed, ten clean ones would come up about 2 times in 100.

**Ten plain starts** (1 Jan 2027, test11, Nexus edition, no CtPadFeed, each open 270 s or more): 0 crashes, 0 freezes. The Completion
page was photographed in 8 of them, with the same figures each time; in the first, other mods' messages kept the journal from opening,
and the second has no picture of the page. All starts with the test builds since 29 Dec: 35, of which 3 crashed while starting, all
before test11. Two were the game's 120 s watchdog, which this PC's set-up also had on 24 Dec, before these builds. The third is the pad2
crash above: cause not known, not seen again. At a true rate of 1 in 10, ten clean starts would still come up about 1 time in 3.

## Extra steps for test10

| # | Press | Expected |
|---|---|---|
| A | Cursor off all lists. LT or RT to our tab, then A | The first category is marked, with the game's frame round it. A again opens it |
| B | From the categories with the cursor on Cyberpsychos: A, A, Y | It opens, the first mission's page opens, the map opens |
| C | Down, Down in the categories, then in a category's missions | The frame is round the marked row each time, on no filter button |
| D | A into a category after a Down; B back | After the slide the frame is round the first mission; after Back round the category |
| E | Down x 20 at 150 ms gaps in Side, then the same in the game's own first list | Rows moved in each. If both lose presses, it is the game's |
| F | Mouse: click on an empty place at the categories and at the missions | Nothing happens |

## Extra steps for test11

| # | Press | Expected |
|---|---|---|
| G | In the categories with a row marked: RT, LT | A row is marked and the frame is round that row, not round the whole list |
| H | A from there, A again, then B | Frame round the first mission; then on the page; then round the same mission |
| I | B, then B | The frame is round the category; then the journal closes |
| J | Mouse afterwards: hover two categories, click one, click a mission, Escape | As before the change: the mark follows the mouse |
