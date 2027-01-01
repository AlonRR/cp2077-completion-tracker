# Cyberpunk 2077 completion tracker

A mod for Cyberpunk 2077 2.51 (Phantom Liberty included) that shows how much of the game you have completed, as a percentage,
with a breakdown by category: main jobs, side jobs, gigs, NCPD scanner hustles, cyberpsychos, Phantom Liberty and the rest.

- **In the journal:** a completion tab after the quest filters, showing the overall percentage. Select it (click, or the
  filter keys) and the list shows one row per category (`Main 27/28`, `Side 37/110`, ...). Pick a category to see its missions,
  open ones on top and finished ones under them, and a mission to open its journal page.
- **On the Load Game screen:** each save row gets "Completion" and the percentage in its info line, and the selected save
  gets a framed details panel with the full breakdown and a bar per category.

## What counts

- Every quest the journal lists counts toward 100%: main jobs, side jobs, gigs, NCPD hustles, cyberpsychos, apartment offers
  and the rest (shown as Other).
- **NCPD** counts the 46 hustles that have a journal entry, such as "Reported Crime: ...". The journal has no entry for an
  "Assault in Progress" on the map, so those are not counted.
- **Failed or missed jobs count as resolved**, since they cannot be redone. The panel shows how many failed.
- **Phantom Liberty** counts when your game has the DLC, and has its own line. A setting takes it out of the overall figure.
- **Vehicle offers** (one per car, about 36) are left out by default: the game never completes them, even with every car
  bought. A setting counts them under Other.
- **Quests added by other mods** are left out of the percentage by default and shown on their own Mods line in the details
  panel. A setting counts them in.

## Requirements

- Cyberpunk 2077 **2.51** (the RED4ext plugin is built for game 2.51 only; see below). For game 2.5, use version 1.1.4.
- [Cyber Engine Tweaks](https://www.nexusmods.com/cyberpunk2077/mods/107) (the counting)
- [redscript](https://www.nexusmods.com/cyberpunk2077/mods/1511) (the display)
- [RED4ext](https://www.nexusmods.com/cyberpunk2077/mods/2380)
- [Codeware](https://www.nexusmods.com/cyberpunk2077/mods/7780)
- [RedFileSystem](https://www.nexusmods.com/cyberpunk2077/mods/13378) and
  [RedData](https://www.nexusmods.com/cyberpunk2077/mods/14139) (the per-save figures the Load Game screen reads)
- Optional: [Native Settings UI](https://www.nexusmods.com/cyberpunk2077/mods/3518), for the settings page. Without it the
  defaults apply.

## Install

Extract the zip into the game folder (the one holding `bin`, `r6` and `red4ext`), or install it with a mod manager. It
adds:

- `bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/` (Cyber Engine Tweaks scripts)
- `r6/scripts/CompletionTracker/` (redscript files)
- `red4ext/plugins/CompletionTracker/` (the optional plugin, below)

**Uninstall:** delete those three folders, and `r6/storages/CompletionTracker/` (the per-save figures the mod wrote).

## Saves made before installing

When the game saves, the mod writes that save's figures to a small file in `r6/storages/CompletionTracker/`; the Load Game
screen reads it. It never writes to the saves folder, and leaves nothing of its own inside the saves the game makes.

A save made before the mod was installed has no such file. The RED4ext plugin
(`red4ext/plugins/CompletionTracker/CompletionTracker.dll`) reads that save itself, read only, when you select its row, in
well under a second. Without the plugin such a row shows nothing until the save is loaded and saved again.

The plugin is built for game 2.51. After a game patch RED4ext skips it with a warning in its log until an updated build is
out; the rest of the mod keeps working.

## Settings

With Native Settings UI: Settings > Mods > Completion Tracker.

| Setting | Default |
|---|---|
| Show in journal | on |
| Show on load screen | on |
| Count Phantom Liberty in the total | on |
| Count vehicle offers in the total | off |
| Count mod quests in the total | off |
| Count each ending separately | off |

The 12 ending missions count as one Main mission, done once you have finished any ending. The game goes back to before the
ending after the credits, so the mod looks for the token an ending leaves you. "Count each ending separately" counts all 12: the
mod remembers the ones it saw finished in `endings.json` in its own folder, for all saves of that playthrough.

## The mod.io edition

`modio/CompletionTracker/` holds a smaller, script-only edition for mod.io, written in the game's own `.script` language
and needing no other mod. It has the journal tab only: no Load Game figures and no settings (the defaults above are fixed).
It is not published yet. It has been tested in the game on PC with mouse, keyboard and controller, not on a console;
`docs/research/modio-spike.md` has the tests. On PC, use one edition or the other, not both.

## Development

- **Tests:** `uv run pytest`. The Lua counting runs under LuaJIT through `lupa` against a simulated game; the C++ save reader
  is checked against the Python one (`tracker/`) on generated and fuzzed saves; the redscript is checked statically.
  Compiling the redscript and the plugin needs a Windows host (MSVC); in-game behaviour was checked by load tests on games
  2.5 and 2.51 (`docs/redscript.md`).
- **The plugin:** `scripts/build_plugin.ps1` (PowerShell 7, Visual Studio with the C++ x64 tools), against a clone of
  [RED4ext.SDK](https://github.com/wopss/RED4ext.SDK) at the commit the script pins, in `out/third_party/red4ext-sdk`.
- **The release zip:** `uv run python scripts/build_mod.py --plugin` writes `out/completion_tracker_cet.zip`.
- **Design and research:** `docs/design.md` (the decisions), `docs/counting.md` (the rules), `docs/scanner.md` and
  `docs/save-journal.md` (reading a save), `docs/research/` (how the game was measured).

## Licence

MIT (`LICENSE`). The RED4ext plugin is compiled against RED4ext.SDK (MIT); its notice ships beside the DLL in the release
zip.

_Parts of this repository were drafted with the help of an LLM agent; reviewed and verified locally._
