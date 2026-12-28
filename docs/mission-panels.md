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
  Track key acts on. The mod itself names no tracking call. The game's own quest is put back when our page goes.
- Until the page has the focus an invisible sheet over it takes the clicks, so its objectives and links can't be used from step 2.
- The map key does nothing under our tab except on an open mission's page. Before, it opened the map on a quest not on screen.
- Up and down on the page scroll it in the Nexus edition only: the mod.io compiler keeps the page's scroll controller private.
  The wheel and the right stick there are the game's own in both.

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
