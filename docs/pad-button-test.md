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
off every list, and leave it there until step 10. One screenshot after each step. A press lasts 90 ms, with 600 ms after it.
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

None yet.
