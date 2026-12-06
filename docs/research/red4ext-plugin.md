# D9 (b): a RED4ext plugin that reads the selected save on hover (research and plan, 5 Dec 2026)

Research only: no code, no VM touched, no game folder or save read, no third-party binary run. Facts are tagged **read**
(text of a source seen this session, URL given), **measured** (seen in this repo's own tests or data), **inferred**
(reasoned, not verified). Game 2.5; the port's install runs RED4ext with RedFileSystem 0.16.x, RedData 0.11.x, Codeware
1.21.x (the RED4ext version itself is not known here: see D-A).

## 1. RED4ext plugin basics

- **Versions (read, GitHub releases pages).** RED4ext 1.28.0 added patch 2.3, 1.29.0 patch 2.31+, 1.30.0 (Mar 2026) API v1 and
  removed the SDK max-version check, **1.31.0 made patch 2.5 the minimum**, 1.31.1 is latest seen
  (https://github.com/WopsS/RED4ext/releases). RED4ext.SDK has one release, **1.0.0 (9 Mar 2026)**: types moved to the `v1`
  namespace, macros renamed (https://github.com/WopsS/RED4ext.SDK/releases). Older (pre-v1) SDK examples do not compile
  against it. Plan: pin the SDK by git tag/commit, and check on 2.5 with the port session which RED4ext build it runs.
- **Entry points (read, https://docs.red4ext.com/mod-developers/creating-a-plugin).** Three exports:
  `Supports()` returns `RED4EXT_API_VERSION_1`; `Query(PluginInfo*)` fills name, author, `RED4EXT_V1_SEMVER`, `runtime`
  (`RED4EXT_V1_RUNTIME_VERSION_LATEST`, or a pinned version to refuse other patches), `sdk` (no hooks or allocation here);
  `Main(handle, EMainReason::Load|Unload, const v1::Sdk*)` returns true on success. Allocators are not initialised in
  `Main`: no game memory there; RTTI-dependent work waits for the RTTI callbacks or a custom game state. Install path
  `<game>/red4ext/plugins/<name>/<name>.dll`. `Sdk` has `runtime, logger, hooking, gameStates, scripts` (read, SDK
  `Api/v1/Sdk.hpp`). Logging: https://docs.red4ext.com/mod-developers/logging.md (page not read; the logger is `sdk->logger`).
- **Native function callable from redscript (read, `examples/function_registration`, `examples/native_class_redscript`,
  https://docs.red4ext.com/mod-developers/adding-a-native-function.md).** In `Main(Load)`:
  `CRTTISystem::Get()->AddRegisterCallback(RegisterTypes)` and `AddPostRegisterCallback(PostRegisterTypes)`. In
  `PostRegisterTypes`: `CGlobalFunction::Create("Name","Name",&fn)`, `SetReturnType("String")`, `AddParam("String","key")`,
  `rtti->RegisterFunction(f)`; or a class `struct X : IScriptable` + `TTypedClass<X> cls("X")`, `RegisterType`, parent
  `IScriptable`, `CClassFunction::Create`, `cls.RegisterFunction`. Callback signature
  `void fn(IScriptable* ctx, CStackFrame* frame, T* out, int64_t a4)`: read each argument with
  `GetParameter(frame, &var)` in order, then `frame->code++` (skip ParamEnd), then write `*out`. Redscript side: a body-less
  `public native func GetNumber(...) -> Float;` (class: `public native class X extends IScriptable`). The page says that when
  the redscript declaration exists, the C++ return/param types are optional (the declaration wins). Strings and arrays are
  not covered by the docs pages; read the SDK examples and `RED4ext/Scripting`, `CString`, `DynArray` headers (read: the
  examples dir has `accessing_properties`, `execute_functions`, `variant`, `native_globals_redscript`).
- **Plugin missing at run time (inferred, test needed).** A `native func` with no registered implementation should log an
  error when called and return a default value, not crash. The port's install already needs RED4ext (RedFileSystem needs it), so
  the dependency is not new; but "mod works with no plugin" is a property to test (phase 3).
- **Off the main thread (read + inferred).** The SDK has `JobQueue`/`JobHandle` (`include/RED4ext/JobQueue.hpp`: sequential jobs
  per queue, `Dispatch`, `Capture`, `Wait`) which are the engine's own job system (undocumented; header has no thread-safety
  text). Custom game states (`sdk->gameStates->Add(handle, EGameStateType::..., &state)`; `OnUpdate` every frame;
  https://docs.red4ext.com/mod-developers/custom-game-states.md) give a per-frame hook, but the docs do not say it runs on
  the main thread. **Recommended and simplest (inferred):** a plain `std::thread` worker that touches no game object and
  no RTTI (file read, LZ4, parse, count into plain structs under a mutex), plus a redscript-callable `native func
  PollResult(key) -> ...` that the UI polls from the main thread (a `DelaySystem` callback every ~0.1 s while the spinner
  shows). No engine call ever crosses threads. No game state hook and no engine job API needed.
- **Crashes and guards (inferred, from the above).** A plugin crash takes the game down. Guards: (1) no C++ exception may
  escape a native callback or the worker (`try{...}catch(...)` at each entry; build with `/EHsc`, catch at the boundary); (2)
  every read of the file is bounds-checked (the save is untrusted bytes: a bad size must give an error code, never an
  overread); (3) cap the file size read and the decompressed size; (4) no engine calls from the worker; (5) static CRT
  (`/MT`) so a missing VC redistributable cannot crash the game (the docs warn about this); (6) the plugin returns
  `{ok:false, reason}` records rather than failing, so the UI shows a dash. Crash logs: RED4ext's own log under
  `red4ext/logs` (read, RED4ext docs name a `logs` dir; not verified here) and the game's crash dump; ask the port session.

## 2. Build toolchain

What the build needs (read): C++20 compiler; CMake >= 3.21; the SDK is **header-only when `RED4EXT_HEADER_ONLY=ON`**
(INTERFACE target, include dirs only) and otherwise a static library built from `include` and `src`; its CMakeLists has
**no FetchContent, no find_package, no MSVC-only check** (only `/W4` vs `-Wall`); vendored `vendor/D3D12MemAlloc` headers
(https://github.com/WopsS/RED4ext.SDK/blob/master/CMakeLists.txt). The official instructions only describe Visual Studio 2022
(README); the RED4ext docs say any build system or toolchain works if the output is x86-64 with the `__fastcall` convention
(docs "Creating a Plugin"). **No source I found builds the SDK with mingw or clang or from Linux** (web search: none;
red4ext-rs states cross-compilation is unsupported, https://github.com/jac3km4/red4ext-rs).

| Option | Satisfies "third-party code only in the sandbox"? | Risks | Verdict |
|---|---|---|---|
| (a1) clang-cl + lld-link in the Linux VM, MSVC CRT/SDK headers via **xwin**, `x86_64-pc-windows-msvc` target | yes: every download and compile happens in the VM; only the finished DLL leaves it | SDK never reported building under clang-cl (it relies on MSVC layouts; clang-cl implements the MSVC ABI so vtables and `std` layouts should match: **inferred**); the DLL runs untested until the port session loads it | **recommended** |
| (a2) mingw-w64 (`x86_64-w64-mingw32-g++`) | yes | **Itanium C++ ABI**: vtable layout and name mangling differ from the MSVC ABI the game's classes (`IScriptable`, `CRTTISystem`, `CClass`, virtual calls) use, so calls into the engine would be wrong (**inferred, high confidence**). A function-only plugin still calls virtual `CRTTISystem` methods | rejected |
| (b) MSVC on the host, SDK headers only | partly: building runs MSVC (Microsoft's, not third-party) on the host; the SDK would be included as source; `RED4EXT_HEADER_ONLY=ON` and a hand-written CMake/cl command mean no SDK build script runs (the SDK's CMakeLists is a *script* CMake executes: configuring it is "running third-party build script"; using the headers by `/I` is not). Needs Visual Studio Build Tools on the host (not known to be installed: unchecked) | Compiling untrusted headers is not code execution, but a plugin written by us on the host side is our code; the question is only the SDK's CMake and `vendor/` content | acceptable fallback if (a1) fails, with `/I` include and no SDK CMake |
| (c) red4ext-rs (Rust, MIT) | no: README says MSVC target, Windows-only builds, and its build needs libclang/CMake; our parser would be rewritten in Rust (the VM has Rust) | cross-compile "unsupported"; adds a Rust binding layer to the trust base | not recommended |

- **Downloaded in (a1), all inside the VM:** apt packages `clang`, `lld`, `llvm`, `cmake`, `ninja-build` (Ubuntu 24.04 archive);
  **xwin** (`cargo install xwin` from crates.io, Apache-2.0 or MIT; https://github.com/Jake-Shadle/xwin) which downloads the
  Microsoft CRT and Windows SDK from Microsoft's servers and needs `--accept-license` (a Microsoft licence acceptance: the
  user's decision, D-B); the SDK itself by `git clone` at a pinned tag/commit (https://github.com/WopsS/RED4ext.SDK);
  nothing else (we write our own LZ4 decoder, section 4; the C++ test runner is a plain `main()` or a header-only test lib).
  Take a VM checkpoint after the toolchain is installed (as for `redscript-0532-built`), and make the build a script run via
  the same pattern as `scripts/sandbox_compile.ps1` (copy sources in, build, copy the DLL back; the DLL is then data, never run on
  the host).
- **Risk to settle first (phase 0):** compile the SDK's `native_class_redscript` and `function_registration` examples with
  clang-cl in the VM (compile and link only). If that fails, fall back to (b).

## 3. Finding the save at run time

- **What a row knows (read, `docs/research/display-and-saves.md`, from the SDK's `ink::SaveMetadataInfo`):** `saveID`,
  `internalName`, `saveType`, `timestamp` (u64), `playTime`, `playthroughID`, `level`, `fileSize`, `gameVersion`,
  `locationName`, `trackedQuest`... **not the folder name.** `internalName` for manual saves is the localised "Manual
  Save" prefix plus N; whether `saveID` equals N is open (display-and-saves Q-list).
- **Do the same match the sidecar loader does (measured design, `docs/scanner.md`):** the plugin lists the subfolders of the
  saves folder that hold `sav.dat` (and `metadata.*.json`), reads each `metadata.*.json` once per menu open into a small
  map folder -> key, and matches the row's fields `internalName`+`saveType`, then `timestamp`, then `playthroughID`+`playTime`.
  The native call takes those fields (strings and integers, no engine object), so the C++ never touches
  `SaveMetadataInfo` (whose memory layout is the SDK's to get right). The JSON key names (`internalName`, `timestamp`...) were
  assumed, partly seen in a public 2.2 save (docs/scanner.md "Measured on a public 2.2 save"): phase 2 checks them on a real
  save through the port session.
- **Saved Games location on Windows (read from Windows API docs knowledge; not re-fetched, mark inferred):**
  `SHGetKnownFolderPath(FOLDERID_SavedGames, KF_FLAG_DEFAULT, nullptr, &p)` then `CD Projekt Red\Cyberpunk 2077` under it.
  This follows folder redirection (OneDrive), unlike `%USERPROFILE%\Saved Games`. The load screen is the only caller, so it is
  resolved once per process and cached; no path is stored in a tracked file. The plugin also allows a config override path
  (file next to the DLL) for the test harness and for the port session's test saves.
- **Read only (same promise as `docs/scanner.md`):** open `sav.dat` and `metadata*.json` with read access and
  `FILE_SHARE_READ|FILE_SHARE_WRITE` (the game may be writing an auto save: a file mid-write must give `ok:false` and a
  retry later, not a crash); never write, rename, delete. A test checks the plugin source has no write-mode open (like
  the scanner's tests do).

## 4. Porting the parser

What must exist in C++ (read from `tracker/save_container.py`, `tracker/save_journal.py`):

1. container: `ENOD` trailer, node-table offset (u32), `EDON` table: packed count, per node packed name (negative = ASCII,
   positive = UTF-16 units), four int32; `FZLC` chunk table of (file offset, compressed size, decompressed size); each chunk
   `4ZLX` + u32 + LZ4 block; node `offset` is an address relative to the first chunk's file offset; find `JournalManager`.
   (Python `_data` decodes **all** chunks to get one node; the C++ can decode only the chunks the node overlaps: an
   optimisation, not required in phase 1; a real save is large, so measure time first.)
2. journal node (`save_journal.py`): u32 node id, u32 count, `count` x 15-byte entries (`<II7s`: hash, state, 7 bytes),
   u32 tracked quest; states 1..4 only, duplicates are errors; the tail is ignored. Measured on two 2.5 saves
   (`docs/save-journal.md`).
3. the join with `data/quest_catalogue.tsv` (453 quests, hash -> path, ep1 flag) and the vanilla list
   (`vanilla_quests.lua`), exactly as `tracker/scan.py` does it (absent from the save = Inactive; mod quests only when the
   save holds them; Phantom Liberty from `additionalContentIds` or an ep1 entry).

- **LZ4 decoder:** **write our own (about 40 lines)** rather than vendor `lz4.c`. The block format is a public spec;
  the library `lib/` is BSD-2-Clause (read: https://github.com/lz4/lz4/blob/dev/lib/LICENSE, a BSD-style text, copyright
  Yann Collet), so vendoring is allowed, but a readme/licence line to ship and 2,000+ lines of third-party C in the DLL are
  more than the task needs. A decoder with an explicit output limit and every length checked is easy to make safe. Parity
  test: the Python test generates blocks with the real `lz4.block.compress` (random data, long matches, overlapping copies,
  incompressible, empty) and the C++ decoder must reproduce them byte for byte; plus corrupt blocks must return an error and
  never read or write out of range (fuzz in the VM with the clang sanitizers: ASan and UBSan).
- **One source of truth and parity:** layout constants stay in the Python files (they are the measured ones). A generator
  `scripts/gen_layout_header.py` (uv, test-first) writes `plugin/generated/layout.hpp` from `save_container.py` /
  `save_journal.py` constants (magics, formats, valid states) and a test fails if the committed header is stale. The same
  synthetic fixtures `tests/synth_save.py` produces are written to `plugin/tests/fixtures/*.bin` with a JSON of the
  expected parse (by running the Python parser), and the C++ test (built and run in the VM) must produce the same JSON.
  A Python test checks the fixtures are current. This is a golden-file design: the two parsers can only drift if the
  golden files are not regenerated, and a CI-style check script compares them.
- Parts of the Python (`list_nodes`, `_data`, `find_node`, the journal parser) are about 130 + 83 lines: the C++ is of the same
  size.

## 5. Counting: where the rules live

The rules exist only in `mod/completion_tracker/count.lua` (`M.count(records, opts)`; 28 `RULES` rows; Lua patterns, plus
`opts.vanilla`, `units`, `count_vehicle_offers`...); `tracker/scan.py` runs it by lupa and holds no copy. Options:

| Option | Source of truth | Cost | Notes |
|---|---|---|---|
| 1. Plugin returns raw `{hash,state}`; CET counts through the bridge | count.lua | CET must run at the main menu and poll; `docs/bridge.md` has CET poll only while a save is in play, and redscript cannot call Lua; hover latency = poll period; the data has to cross redscript as an array of structs | not recommended |
| 2. C++ port of count.lua | duplicated (28 rules in Lua patterns) | Lua patterns need a matcher or a regex translation; drift risk | only with a golden test generated from count.lua |
| 3. Plugin emits JSON, CET consumes it | count.lua | as 1, plus the file | no |
| 4. **Embed Lua 5.1 in the plugin and run `count.lua` verbatim** on the joined records | count.lua, unchanged | vendor Lua 5.1 (MIT, about 30 C files; compiled in the VM with clang-cl) and ship it in the DLL; the same file is then run by lupa (scan.py), CET and the plugin | **recommended** |

Recommendation: option 4 (inferred: the Lua core is "pure Lua, no Game calls" per its header, so it should run under stock
Lua 5.1 as scan.py's fallback `lupa.lua51` already shows it can). Fallback if embedding Lua is refused (D-D): option 2 with
a golden file made from count.lua by scan.py's runtime, checked in a Python test, so the one place the rules change is
still `count.lua`. The plugin returns the finished figures (overall + 8 categories as `done,total,failed,pct10`), the same
shape `CompletionSystem.SetCurrent/SetCategory` already uses, so `Format.reds` and the panel need no new data model.

## 6. UI flow in `LoadScreen.reds`

Today: `SetMetadata` fills the chip from the sidecar (`SidecarStore.Lookup(metadata)`), and hover (`OnHoverOver`, and the
`AnimatedListItemController.OnButtonStateChanged` wrap for pad/keyboard) call `store.ShowFor(metadata)`. Both already go
through `ShowFor`, so **the hook is `SidecarStore.ShowFor`** and nothing else in the file needs a new wrap:

1. `ShowFor(meta)`: cache hit (key = the same match key as the sidecar: internalName+saveType, timestamp) -> show it.
   Else if a sidecar exists, show it at once and also request a plugin check only when the sidecar is stale
   (`catalogue_hash`/`scanner_version`) (so the plugin complements sidecars: D-C).
2. Otherwise `CTRequest(meta fields)`: native call, returns immediately (a ticket id), the panel text becomes the "checking"
   state: `Checking` + a 3-frame dots animation driven by the same `DelayCallback` that polls (`PollResult(ticket)` every
   0.1 s; no `inkAnimation` asset needed; `inkText.SetText` only, as the existing chip does).
3. Result `ok` -> store in the per-menu cache (`save key -> figures`), update the panel and the row's chip; `ok:false` -> dash,
   reason into the panel's second line. A newer hover cancels the display (not the work) of an older one: the result is
   still cached, only shown if its key is the selected one.
4. The cache lives on `SidecarStore` (a `ScriptableService`, alive in the main menu); cleared when the menu opens
   (`OnInitialize` already calls `Reload`). Work per save: one file read plus parse; to avoid queueing many on fast scrolling,
   the worker runs one request at a time and drops queued requests for rows no longer selected.
- Constraints from `docs/redscript.md` / load tests apply: no `ref`-to-struct games; rows are pooled, so the cache key is
  the metadata, not the row.

## 7. Phased plan (each a small testable increment)

| # | Increment | Verified by |
|---|---|---|
| 0 | Toolchain in the VM: apt + xwin + SDK at a tag; build the SDK `function_registration` example to a DLL, a trivial `Add2` | offline, VM: DLL produced; `llvm-readobj`/`objdump` shows x64, imports only `KERNEL32`, no VC runtime DLL; **no run** |
| 1 | Portable core (`plugin/core/`, no RED4ext include): LZ4, container, journal parser, join, JSON out; C++ tests + golden fixtures from `tests/synth_save.py`; ASan/UBSan fuzz of the decoder | offline, VM: C++ tests with counts; Python test that goldens are current |
| 2 | Real-save check: same core run by the port session (or the user) on two real saves, figures equal `scripts/scan_saves.py` output (the existing two-saves-match proof) | port session runs the test CLI built in the VM; no game launch |
| 3 | Embed Lua 5.1 + `count.lua` (D-D); parity test: C++ result == `scan.py` result on all fixtures and mutated records | offline, VM |
| 4 | Plugin shell: `Query/Supports/Main`, one `native func CTCheckSave(...)` + `CTPoll(...)` with worker thread and mutex, guarded boundaries; redscript declaration file; the `.reds` compile check (`sandbox_compile.ps1`) still passes with the declaration | offline: DLL builds, redscript compiles; **in game (port session):** plugin loads (RED4ext log line), call returns a canned value, **and the mod with the DLL removed** logs an error but does not crash |
| 5 | Saves-folder lookup + metadata match (section 3), reading a real save in game | in game, port session: load test on the load screen with the real saves; compare with sidecars |
| 6 | UI: checking animation, cache, hover/pad selection (section 6) | in game, port session: one change per test; `docs/research` load-test log format; measure hover latency, scrolling stress, crash-free for N openings |
| 7 | Packaging: zip layout (`red4ext/plugins/<name>/`), readme, the settings switch "check saves on hover" | offline `tests/test_build_mod.py` extension; port session install test |

## DECISIONS for the user

- **D-A, plugin at all (D9 b) and its pin.** (a) go, as approved 5 Dec, pinned to a specific RED4ext/SDK pair that the port
  session reports (recommended); (b) stay on sidecars only. Needs the RED4ext version of the install (ask the port session).
- **D-B, toolchain.** (a) clang-cl + xwin in the VM (recommended; accepts Microsoft's SDK licence inside the VM, downloads from
  Microsoft); (b) MSVC on the host, SDK by `/I` only (needs Build Tools installed); (c) Rust binding. Plus: **accepting the
  Microsoft licence via `xwin --accept-license`** is yours to say.
- **D-C, plugin vs sidecars.** (a) complements: sidecars stay (instant, written at save time), the plugin fills the gaps
  and refreshes stale ones (recommended: the mod works with no plugin installed); (b) plugin replaces the sidecar and the
  scanner path (simpler UI, but a hard dependency on a native DLL and no result if it fails).
- **D-D, counting.** (a) embed Lua 5.1 and run `count.lua` verbatim (recommended); (b) C++ port with a golden test;
  (c) CET counts through the bridge. Also whether a vendored Lua (MIT) in a Nexus-published DLL is acceptable.
- **D-E, distribution.** (a) the plugin ships inside the mod's zip under `red4ext/plugins/`, with source in this repo and
  a built-in-VM DLL (recommended); (b) a separate download. Note Nexus and the user's rule "only mods that are part of the
  pack": the port session decides collection membership. A user-facing note that it reads (never writes) the saves folder
  belongs in the readme.
- **D-F, trust.** Shipping a native DLL that reads the user's saves: (a) acceptable with read-only, bounds-checked code and
  the tests above (recommended); (b) not, stop at sidecars.

## Sources

RED4ext releases https://github.com/WopsS/RED4ext/releases; SDK https://github.com/WopsS/RED4ext.SDK (CMakeLists, `examples/`,
`include/RED4ext/JobQueue.hpp`, `Api/v1/*`); docs https://docs.red4ext.com (creating-a-plugin, adding-a-native-function,
creating-a-custom-native-class, custom-game-states); red4ext-rs https://github.com/jac3km4/red4ext-rs; xwin
https://github.com/Jake-Shadle/xwin; lz4 https://github.com/lz4/lz4. Repo files: `docs/design.md` D9, `docs/scanner.md`,
`docs/bridge.md`, `docs/save-journal.md`, `docs/research/save-progress-without-loading.md` (option D),
`docs/research/display-and-saves.md`, `tracker/*.py`, `tests/synth_save.py`, `mod/completion_tracker/count.lua`,
`mod/r6/scripts/CompletionTracker/LoadScreen.reds`, `scripts/sandbox_compile.ps1`.

## Decisions taken (5 Dec 2026, by the session under A21 (5 Dec), the user's "do it" and "continue until the goal is complete")

- **D-A:** go; pin to the RED4ext version the port session reports (asked on the bus).
- **D-B:** (b) MSVC on the host (Visual Studio 2022, MSVC 14.44, measured installed), the SDK used as headers only by `/I`
  with `RED4EXT_HEADER_ONLY`, no SDK CMake run. Chosen over (a1) because (a1) needs a Microsoft licence acceptance in the VM
  (xwin) and has never been shown to build the SDK, while MSVC is the SDK's own documented compiler. Nothing third-party is
  executed: the SDK's headers are compiled into our DLL, which only ever runs in the port session's game.
- **D-C:** (a) complements sidecars.
- **D-D:** neither embedded Lua nor a hand port: `count.lua` itself classifies every catalogue row at build time (through
  lupa, as `tracker/scan.py` already runs it), into a generated header of `hash -> class` (main, side, gigs, ncpd,
  cyberpsycho, ep1, other, vehicle offer, mod, excluded); a test fails if the header is stale. The plugin only adds up
  states per class with the switches read from the CET mod's `settings.json`. The rules keep one source and no
  third-party code enters the DLL.
- **D-E:** (a) inside the mod zip under `red4ext/plugins/CompletionTracker/`.
- **D-F:** (a) read-only, bounds-checked, fuzzed (the parser: `native/savereader/`, `tests/test_native_savereader.py`).
- **Result shape:** the plugin returns the sidecar JSON (`docs/scanner.md`) as a string, so the load screen parses it with
  the sidecar code it already has.

## Built (5 Dec 2026)

- **Loader facts** (port session, bus, from its files, no launch): RED4ext 1.31.1 on game 2.50 (file version
  3.0.88.46235), addresses from `bin/x64/cyberpunk2077_addresses.json`; 33 plugins load, Codeware among them.
- **SDK commit, not tag 1.0.0 (load test 7, 5 Dec 2026).** Built on tag 1.0.0 (March 2026, layouts up to game 2.31) the
  plugin loaded and then the game crashed at start, twice: a null read at `Cyberpunk2077.exe+0x20791d4` on the main thread,
  0.4 s after RED4ext started, before redscript compiled; without the DLL the game ran (test 8). The SDK's changelog for
  patch 2.5 (commit 0f5eba4, 22 Oct 2026) moves `CBaseFunction` and its derived types by 0x40 and changes the
  `CRTTISystem` vtable: exactly the `func->flags` write and the `RegisterFunction` call the plugin makes at start. The
  build now pins SDK master at a34f0ad (13 Nov 2026), which defines 2.50 as 3.0.88.46235, the port's game build.
  A missing address hash would have shown a message box; a moved layout gives no warning, only the crash.
- **Runtime: pinned to 2.50.** The loader skips a plugin whose declared runtime is not the running game's, unless it
  declares `RED4EXT_V1_RUNTIME_VERSION_INDEPENDENT` (RED4ext `src/dll/Systems/PluginSystem.cpp`, read 5 Dec 2026; Codeware
  declares independent). Tag 1.0.0 had no 2.50 entry, so the first build declared independent. With 2.50 headers the plugin
  now declares 2.50: after a game patch the loader skips it and the mod falls back to sidecars (test 8 shows that path),
  instead of running on layouts that may have moved. `tests/test_plugin_build.py` holds the SDK's 2.50 entry to the game
  build and the plugin to that pin.
- **Files:** `native/plugin/Main.cpp` (entry points, three natives, one worker thread, every boundary in try/catch),
  `native/plugin/scan_queue.*` (tickets, at most 4 waiting, take-once results, 256 kept; no RED4ext, tested through
  `savereader_cli --queue`), `native/savereader/scan.*` (`FindSaveFolder`: the metadata `name` equal to the row's
  `internalName`, else playthrough and whole seconds of play time, else one second off when only one save is that close;
  `ReadSwitches` from the CET mod's `settings.json`).
- **Paths at run time:** the saves folder from `SHGetKnownFolderPath(FOLDERID_SavedGames)` + `CD Projekt Red\Cyberpunk 2077`;
  the game root four levels up from the DLL (`<game>/red4ext/plugins/CompletionTracker/`), for the CET settings.
- **Build:** `scripts/build_plugin.ps1` (MSVC 14.44, `/std:c++20 /MT /O2`, SDK headers only, from a clean
  clone at the pinned commit, whose `Version.hpp` is tracked). `tests/test_plugin_build.py` reads the DLL's tables: the RED4ext entry points exported, only
  system DLLs imported (a `/MD` build fails it, checked), no warning in the build log.
- **Script side:** `Plugin.reds` and the flow in `SidecarStore.ShowFor` / `Poll` (section 6's plan, polled from a fade's
  `OnFinish` instead of a timer; a 10 s cap; a row tried once per menu open; a result shown only while its row is still
  selected). Sandbox compile (redscript 0.5.32): 0 errors, no warning in our files.
- **Switches read:** `count_vehicle_offers`, `count_mod_quests` and `count_phantom_liberty` from the CET mod's
  `settings.json`. Phantom Liberty off takes the ep1 bucket out of the overall figure, as `bridge.lua` `M.build` does for
  the journal and so for the mod's own sidecars.
- **Shutdown:** the worker thread is detached; `Main(Unload)` stops it and waits at most 2 s. RED4ext calls Unload from
  `App::Shutdown` (its comment: from the game's main function, not DLL unload; the App destructor's path was not read),
  so a bounded wait cannot hang the exit even if that ever ran under the loader lock.
- **A failed row says why:** the panel shows "No completion figures for this save" and, under it, the reason from the
  plugin's JSON (for a miss: the name, playthrough and play time it looked for), once per row per menu open.
- **Packaging:** `uv run python scripts/build_mod.py --plugin` adds the DLL at `red4ext/plugins/CompletionTracker/`.
- **Phantom Liberty follows the running game (6 Dec 2026).** `scan.py`'s rule (`docs/scanner.md`) decides from the save:
  its `EP1` tag or an ep1 entry. The live journal decides from the game (`collector.lua`: ep1 quests in the journal, or
  `IsEP1()`), so a save made before the DLC, loaded in a game that has it, counts the 53 Phantom Liberty entries as not
  done. Load test 12 showed the gap on a 2.31 save: panel 80 of 290, journal 80 of 343, every category equal. The
  request now carries the game's `IsEP1()` (a fourth native parameter, `Bool`), and the scan counts Phantom Liberty
  when the save or the game has it (`Switches::gameHasPhantomLiberty`; `savereader_cli --game-pl` in the tests).
- **The Mods line** the panel shows and the journal header leaves out is by design (`Format.reds`, D15): the journal
  shows Mods only when they are in the total; the details panel always does.
- **Confirmed in game:** load tests 11 (item 8, no DLL), 12 (item 7, 3d57c23) and 13 (item 7 rerun, 96f5055: the
  Phantom Liberty total equal to the journal on 2.31 saves, and a graceful close with Unload logged, no warning) in
  `docs/redscript.md`. D9 (b) is done.
