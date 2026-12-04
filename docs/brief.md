# Brief: Cyberpunk 2077 completion tracker

Started 4 Dec 2026 by the cp2077 port session ((its bus address is in `local.md`)), on the user's request that day: "start a session that
will create that mod". "That mod" is a mod that shows how much of the game is complete, as a percentage, in game.

## Goal

A mod for Cyberpunk 2077 2.5 (Phantom Liberty included) that shows the player's overall completion as a percentage in game, with
a breakdown by category (main jobs, side jobs, gigs, NCPD scanner hustles, and the other kinds the journal holds).

## Why it is new

No such mod was found on 4 Dec 2026 (two web searches and the port session's local copy of recently scanned Nexus mods). The
closest are an Excel checklist for a 100% run (Nexus 4736, outside the game), a Hidden Packages journal for collectibles (7616) and a
quest-tracking toggle (6328). None counts completion in game. Relayed from the port session's search, not re-checked.

## In scope

- The mod itself: the counting, the display, a settings entry, a readme.
- Offline tests of the counting against a simulated game (see Constraints).
- Load tests and play tests in the real game, through the route under Constraints.
- A Nexus page draft, when the user decides to publish.

## Out of scope

- The port's install, tiers and collections (owned by the port session). Whether this mod joins a collection is the user's
  decision, asked by the port session, and needs it published on Nexus first (the user's rule: "no hand installed files, only mods
  that are part of the pack").
- Other mods' code: read it to learn the game's API, never change it.

## Done when

- The counting matches the in-game journal on at least two real saves, checked by hand against the journal (numbers per category).
- The percentage shows in game on 2.5 with the port's install, with 0 redscript errors and no crash, in a load test.
- The offline tests pass, with their counts reported.

## Constraints

- **Your open list starts empty: list only the IDs you issue.** Cite the port session's items by owner ("the port's T140").
- **Settle the design with the user first**, as ID'd questions with a recommendation: at least what counts toward 100% (and
  whether Phantom Liberty and failed or missed jobs count), where it shows (journal screen, HUD, a CET window), and the framework
  (CET Lua, redscript, or both). Prefer what the port's install already has: CET, redscript, RED4ext, ArchiveXL, TweakXL,
  Codeware, Mod Settings, Native Settings UI. A new requirement must be asked.
- **Test-first.** The port repo runs CET Lua under LuaJIT with `lupa` against a simulated game: `tests/test_autocontinue_droppoint.py`
  and `tests/test_autocontinue_script.py` in `~/Projects/cp2077-2.5-port` are a working pattern to copy (`uv run --with lupa`).
- **The game install belongs to the port session.** Never change the game folder, launch the game or touch saves yourself.
  For a load or play test, send the port session a request on the bus with the built zip's path in this repo's `out/`, what to
  check, and the save to use. It installs, runs and removes it through its own test harness, one change per test, and replies
  with the results. The user launches through Steam; quiet hours 22:00-09:00 mean no game launches unless the user overrides.
- **Never commit a save file or game files** (saves hold personal play data; game archives are CD Projekt's).
- **No machine detail in tracked files**: drive letters, user names, host names, absolute paths.
- **Publish status:** `not-yet` (`.repo-status`). Write it as if public from the first commit. Gitea only; a GitHub or Nexus
  release is the user's decision under its own ID.
- **Third-party code is untrusted**: read other mods' scripts as reference, never run a downloaded binary.

## Facts so far

- Game 2.5 with Phantom Liberty, on Steam. (Measured by the port session.)
- The port's install has CET with a working custom mod of ours (`tools/cet/zz_autocontinue/init.lua` in the port repo), which
  shows how CET reaches the game's systems from Lua there. (Measured.)
- The journal is reachable through the game's `JournalManager` (quest entries and their states); which entries make up
  "100%" is the first thing to work out. (Inferred, not checked.)

## Report to

- The port session: its bus address is in `local.md` (untracked), or "cp2077 port" in `ListAgents`.
- Your own bus address is in `local.md` too.
