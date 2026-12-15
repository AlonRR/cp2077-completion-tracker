# Game 2.51 and mod.io (read 13 Dec 2026)

Two questions: what it takes to run on game patch 2.51, and whether the mod can ship through mod.io (the game's
in-game Mods menu). Sources were read on 13 Dec 2026; release facts come from each project's GitHub releases API.

## Game 2.51

- Patch 2.51 came out on 8 Dec 2026 (PC, Mac, PS5, Xbox Series X|S, Switch 2), per third-party patch-note summaries;
  the official notes were not read. They list quest, UI-text and weapon fixes and "unmodded saves wrongly flagged as
  modded"; nothing about journal, save layout or scripts.
- Requirements, from their GitHub releases:

  | Requirement | Latest release | 2.51 |
  |---|---|---|
  | RED4ext | v1.31.1, 11 Nov | not yet: master has "Add support for patch 2.51" and "Bump the minimum support game patch to 2.51" (9 Dec), unreleased |
  | RED4ext.SDK | 1.1.0, 9 Dec | no `RED4EXT_V1_RUNTIME_VERSION_2_51`; `LATEST` is 2_50 (`FILEVER(3, 0, 88, 46235)`) |
  | CET | v1.39.0, 10 Dec | yes |
  | redscript | v1.0.5, 6 Dec | no statement |
  | Codeware | v1.21.6, 27 Nov; v1.22.0-beta.1, 11 Dec | no statement |
  | RedFileSystem, RedData | not checked (Nexus refused the fetch) | follow RED4ext |

- Until RED4ext releases for 2.51, no RED4ext mod loads on 2.51: Codeware, RedFileSystem, RedData and our plugin.
  The redscript then fails to compile (it uses Codeware, RedData's JSON and RedFileSystem), so the mod does not work on
  2.51 today, and nothing on our side can change that.
- Our side: `native/plugin/Main.cpp` `Query()` sets `aInfo->runtime = RED4EXT_V1_RUNTIME_VERSION_2_50`, so RED4ext
  skips the plugin on any other exe. The plugin uses no addresses or hooks, only SDK class layouts (`CRTTISystem`);
  an SDK/game layout mismatch crashed the game once before (`docs/research/red4ext-plugin.md`). A 2.51 build needs the
  2.51 exe's file version (from the port session) or an SDK release with the constant, then a load test.
- The port's install (read by the port session, 13 Dec): game 2.5, exe FileVersion 3.0.88.46235, pinned to the Steam
  branch `2_5_old`, so it will not move to 2.51 by itself. Its rule is to stay there until RED4ext releases 2.51
  support; moving is then Alon's decision. REDmod 2.5.0.0 is installed, so `validate-mod-scripts` can be run there.
- One DLL declares one runtime, so one release cannot carry the plugin for both 2.5 and 2.51 safely; and RED4ext's
  own 2.51 release drops 2.5. So: 1.1.1 stays the 2.5 release, and a 2.51 release follows the upstream releases.

## mod.io

Read from the official guides on the Cyberpunk 2077 hub on mod.io (`modding-faq`, `mod-content-available-in-
cross-platform-mod-support`, `how-to-create-mods-for-cross-platform-mod-support`,
`creation-guidelines-cross-platform-mod-support`, under `mod.io/g/cyberpunk-2077/r/`).

- Update 2.5 (22 Oct 2026) added an in-game Mods menu on PC, Mac, Xbox Series X|S, PS5 and Switch 2, through
  mod.io, with a mod.io account linked to a CD PROJEKT RED account. A creator can choose which platforms a mod goes to.
- Accepted content: archive resource types (a listed set, some PC only), TweakXL-style TweakDB YAML, a subset of
  ArchiveXL syntax, and scripts. No DLLs, CET Lua or other script extenders are listed; "Mods containing unsupported
  file formats" are rejected in QA.
- Scripts are compiled by CDPR's official compiler (REDmod `validate-mod-scripts`, then again in mod.io's cloud),
  not redscript. It takes redscript-like syntax: `@wrapMethod`, `@addMethod`, `@replaceMethod`, `@addField`; no
  string interpolation; some math functions missing; annotations only on script-exposed classes; and a blacklist of
  engine functions refused with "illegal use of function".
- Dependencies are not in the game yet; the advice is to name them in the description.
- Upload: a mod.io page (title, description, tags, cover image), the mod packed by REDmod; mods for consoles go
  through CDPR QA (no crash, works, content rules). Creators keep ownership and grant CDPR and mod.io licences.

What of this mod fits:

| Part | Today | Under mod.io |
|---|---|---|
| Counting (`mod/completion_tracker/*.lua`, CET) | CET Lua writes sidecar files | not allowed; would have to be rewritten as script reading the journal |
| Sidecars, settings (`SidecarStore.reds`) | RedFileSystem, RedData JSON | not available |
| Journal tab, rows (`JournalTab.reds`, `DetailsPanel.reds`) | redscript with Codeware | possible only without Codeware and if the hooks pass the blacklist |
| Load Game panel (`LoadScreen.reds` + plugin) | needs the sidecars or the DLL to read saves not loaded | lost |

So a mod.io edition is a new, smaller mod (the journal tab only, counting the loaded save), not a repackaging.
Whether its scripts compile under the official compiler can only be learned by running REDmod's
`validate-mod-scripts` on them.

## How 2.51 support ships (D65 (a), D67 (a), 15 Dec 2026)

- Separate files on the Nexus page: the 2.51 build (1.2.0) becomes the main file, and 1.1.2 stays as an optional file
  for 2.5. Each is load tested on its own game version.
- Rejected: one download with a version-independent loader plugin that loads a per-build plugin (the pattern AudioXL,
  Mod Configuration Menu and others use, measured on the port session's install). It works, but adds a second plugin
  and a version check of our own.
- Blocker: RedData 0.11.1 and RedFileSystem 0.16.1 declare the 2.5 exe (3.0.88.46235), so RED4ext 1.32.0 refuses
  them, and `SidecarStore.reds` imports both. RED4ext's 2.51 release is from 14 Dec 2026; both dependencies last
  released on 4 Dec. If they stall, the plugin could take over the sidecar reads and writes instead.

## Load test 24: the 2.51 plugin ends the game at startup (15 Dec 2026)

1.2.0 (b54789a, branch `release-1.2.0`) loaded on 2.51 with RedData 0.12.0 and RedFileSystem 0.17.0, then the game
closed before the menu: "CompletionTracker: Address Resolver - Failed to find the address for the hash (4201325776)".
Measured by the port session:

- The hash is `CGlobalFunction_ctor` (0xFA6B24D0) from the RED4ext.SDK's `AddressHashes.hpp` at our pin a34f0ad
  (13 Nov). It is in 2.5's `bin/x64/cyberpunk2077_addresses.json` and not in 2.51's. Two more SDK hashes in the DLL are
  gone too: the memory-free function at hash 0x33421332 and `Memory_PoolStorage_OOM` (0xD54F163A). None comes from our code.
- SDK main (73092eaa, 1.1.0) and the head of PR 246 still lack them. PR 241 (open), commit b7dcc740, has all 126 hashes
  present in 2.51's file; RedData 0.12.0 was built on it. It also changes JobQueue, DynArray, CString, Handle and the
  allocators, and is an unmerged outside contribution, so its diff is read before building on it.
- Not yet known: whether the save structures the plugin reads changed in 2.51.

Lesson: declaring the new runtime is not enough. Before a plugin build goes to a load test, every SDK address hash that
occurs in the DLL must be a key in the target game's `cyberpunk2077_addresses.json`.

## Plugin 1.2.1: rebuilt on RED4ext.SDK PR 241 (15 Dec 2026)

What changed, and why:

- **SDK pin** (`scripts/build_plugin.ps1`): from a34f0ad to `b7dcc7406965258dcf65539e6a753c4b910b94e6`, the head of
  RED4ext.SDK pull request 241 ("Initial Patch 2.51 compatibility"). That commit has none of the three hashes 2.51
  lacks (`CGlobalFunction_ctor` 0xFA6B24D0, the memory-free function at 0x33421332, `Memory_PoolStorage_OOM`
  0xD54F163A); its replacements are built from hashes the game's 2.51 list holds (per the port session's measurement
  of the PR's 126 hashes; the plugin's own list is checked below).
- **Open state of the PR** as read on 15 Dec 2026: OPEN, unmerged, changes requested by the maintainer, and the
  maintainer asked whether to revert the new handler signature to `int64_t`. The commit is therefore pinned, never the PR
  or a branch; a later head can differ. The diff was read before use (no network, process or file
  additions).
- **Handler signature**: at the pin, `ScriptingFunction_t` is a deprecated alias of `NativeFunction<T>`, whose last
  parameter is `const rtti::IType*` (it was `int64_t`). The three natives and `Register` in `native/plugin/Main.cpp`
  follow; the bodies are unchanged and the fourth parameter was never used.
- **Runtime** stays the literal file version 3.0.88.65183 (patch 2.51), as in 1.2.0; the SDK defines the same value as
  `RED4EXT_V1_RUNTIME_VERSION_2_51`, which `tests/test_plugin_build.py` compares.
- **Hash check** (lesson of load test 24): `tests/plugin_address_hashes.txt` names every SDK address hash the plugin needs;
  `tests/test_plugin_address_hashes.py` checks the names against `AddressHashes.hpp`, `tests/test_plugin_build.py` checks
  that every hash constant found in the built DLL is listed, and with `CT_ADDRESSES_JSON` set to the 2.51 game's
  `cyberpunk2077_addresses.json` the test checks each hash against it. That last check is skipped when the variable is
  unset, so it has not yet run on a real list: the load test of 1.2.1 on 2.51 is still needed.
- **Not known until then**: whether the game's 2.51 dispatch honours the handler index the SDK now registers (the
  PR writes the handler into the game's handler table), and whether the save structures the plugin reads are unchanged.
