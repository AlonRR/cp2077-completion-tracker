# Load Game list slow with the plugin (1.2.1 load test, 15 Dec 2026)

Symptoms: the spinner ran about 73 s after the list appeared (about 5 s on 1.2.0, no plugin); held keys kept moving after release;
scrolling over unread saves crawled (about 7 rows in 8 s); the cursor brackets ran 2 rows ahead. One read takes about 1.1 s.

## Diagnosis (code as of plugin-2.51-rc2, d7f7bab)

1. **Reads are not on the game thread.** `RequestScan` only queues a job (`native/plugin/Main.cpp` 126-150) and a detached worker
   runs it (`WorkerLoop`, Main.cpp 74-101; `Work`, 60-72). The game thread pays only a mutex, a push and a poll.
2. **Nothing reads at list open beyond the highlighted row.** `OnInitialize` only calls `Reload` (a sidecar-folder read,
   `LoadScreen.reds` 17-34) and `SetPanel` calls `ShowFor(null, null)`, which returns before any request
   (`SidecarStore.reds` ShowFor, `!IsDefined(metadata)`). Row fill (`SetMetadata`, `LoadScreen.reds` 109-113) only looks up the cache.
   The first request comes from the first Hover / button-state event (`LoadScreen.reds` 151-179), i.e. the row the list highlights
   at open, and any row the cursor passes.
3. **Every highlighted row asked for a read at once.** `ShowFor` called `CTPlugin.Request` on the first event of each row, with no
   delay. Scrolling past 10 unread rows made 10 requests.
4. **Stale reads were not dropped.** The script kept one `m_ticket` and, on a new row, simply overwrote it: the old job stayed in the
   plugin. The plugin kept the newest 4 waiting jobs and ran the **oldest first** (`scan_queue.cpp` 45-63, `kMaxQueued = 4`), so the
   row at rest waited behind up to 3 stale reads plus the running one (about 4-5 s), and the 10 s poll cap (`m_polls > 40`) could
   mark it "did not answer" for the rest of the menu open.
5. **Each read is heavy.** `Work` calls `FindSaveFolder` (`native/savereader/scan.cpp` 322-340), which opens every save folder's
   metadata (one file read per save) to find the row's folder, then reads and decompresses the save itself. With many saves that is
   many small disk reads per request, run while the game is loading the list's own thumbnails and metadata. Running at normal
   priority it competes with that loading; this is the most likely reason the spinner (which was already on before any key) lasted
   so long. This part is inferred from the code and from the tester's timings, not measured.
6. The extra input lag is consistent with the same contention (the highlight is driven by the UI's queued input) plus a
   backlog of stale reads; a key-held scroll fired a read for every row passed.

## Fix (branch `loadgame-debounce`)

- `ShowFor` no longer requests; it records the wanted row and `Poll` (a 0.1 s fade chain, `LoadScreen.reds` CTStartPoll) counts 4
  ticks without a new row (300-400 ms of rest) before the single `CTPlugin.Request`. A hit in sidecars or the cache cancels the wait.
- Moving to another row while a read is in flight forgets its ticket; the plugin keeps only the newest waiting request
  (`kMaxQueued = 1`), so at most one stale read (the running one) can delay the row at rest.
- The worker thread runs at background priority (`THREAD_MODE_BACKGROUND_BEGIN`: lower CPU and I/O priority).
- Poll cap stays 10 s (100 ticks of 0.1 s).

Not changed: `FindSaveFolder` still scans every save's metadata per read (a folder index cached in the plugin would remove that cost;
left for a later change as it needs a refresh rule when saves are added or deleted).

## Only a load test can confirm

Spinner time at first open with many saves; no read at all before a key is pressed; held Down moves at the speed of 1.2.0; the
panel shows figures about 0.3-0.4 s plus one read after the highlight rests; the worker's background mode does not starve the read.

## Second pass: what the game thread runs, and what can block or multiply it (branch `loadgame-diag`, 15 Dec 2026)

The first pass (above) is partly disproved by the load tests of `loadgame-debounce`: 4 of 17 opens with the plugin build were
slow (30 s to 2 min 45 s, spinner on, blank placeholders, the whole menu UI lagging, the pause menu too) against 0 of 12 on
1.2.0; the plugin worker had used 0 s of CPU during a slow open, disk I/O was low, and rows with sidecars (no read at all)
scrolled just as slowly. So the save read is not the cost. This pass lists every path into our code on the game thread.
"Checked" means read in the code at the lines given; "inferred" means a reading of how the engine behaves, not shown.

### Paths the game thread takes into our code on the Load Game screen

| Path | Where | Cost | Status |
|---|---|---|---|
| menu open: `OnInitialize` wrap: `Reload`, panel build, `SetPanel` | `LoadScreen.reds` 16-39; `SidecarStore.reds` `Reload` 207-: reads every sidecar file (up to 400) with `ReadAsJson` | one burst per open, same in 1.2.0 | checked |
| row fill: `SetMetadata` wrap -> `CTUpdateRow` | `LoadScreen.reds` 44-79, 109-114: `Lookup` (3 passes over the sidecars), 1-2 `Diag` string builds, `CTDumpOnce` | per row fill, same in 1.2.0 | checked |
| Hover and button state -> `ShowFor` | `LoadScreen.reds` 173-205; `SidecarStore.reds` `ShowFor` 340-: `Lookup` again, panel text | per highlight event, same in 1.2.0 except the request | checked |
| the 0.1 s fade chain: `CTStartPoll` / `OnCTPoll` -> `PollTick` -> `Poll` | `LoadScreen.reds` 120-160; `SidecarStore.reds` `Poll` 416- | exists only while a read is wanted or in flight | checked |
| `CTPlugin.Request`, `.Take` (via `Reflection.GetGlobalFunction` + `Call`) | `Plugin.reds`; called from `Poll` only (`SidecarStore.reds` 430, 445) | a script-to-native hop each | checked |
| natives `RequestScan`, `TakeResult`, `PluginVersion` | `native/plugin/Main.cpp` 188-245 | see below | checked |

### Natives: no lock held across a read, no wait on the game thread (checked)

- `gMutex` (`Main.cpp` 42) guards the queue only. The worker takes it twice per job and for microseconds: to pop (136-143) and
  to store the result (163-165). The read itself, `Work` (116-128) and the `FindSaveFolder` / decompress inside it, runs with the
  lock released. `RequestScan` (213) and `TakeResult` (238) take it for a push or a map lookup. So a native can wait on the
  worker for at most the length of one pop or finish; a worker that is idle (0 s of CPU) holds nothing.
- `gWake` is waited on in two places only: the worker's own idle wait (137) and `Unload`'s 2 s `wait_for` (354). Nothing on the
  game thread waits on it; `Unload` runs at game exit, not at menu open. The 2 s wait is not in the slow-open path.
- One cost on the game thread, once per session: the first `RequestScan` starts the worker (217) while holding `gMutex`.
  Starting a thread makes Windows call every loaded DLL's thread-attach entry under the loader lock. Inferred: if the engine or
  an anti-virus filter holds that lock, that one call waits. It happens only at the first request, so it cannot explain a slow
  open that follows 8 fast ones.
- `THREAD_MODE_BACKGROUND_BEGIN` (132) affects the worker thread only (its CPU, I/O and memory priority); the CRT is static, so
  the worker's allocations use the plugin's own heap, not the game's.

### What exists only in the slow build (`git diff v1.2.0 loadgame-debounce -- mod native`)

- **In 1.2.0 without the DLL, the fade chain never ran.** `CTPlugin.Request` returned 0 at once, and `ShowFor` returned before
  `CTStartPoll` (v1.2.0 `SidecarStore.reds` 306-318). With the DLL, every first highlighted row without a sidecar starts a chain
  of `inkAnimProxy` fades on the panel, registered with `RegisterToCallback(... OnFinish ...)`, one every 0.1 s for as long as a
  read is wanted or in flight (at most about 10.5 s per row). So the 0/12 group is also the group with no per-0.1 s UI animation
  from us. Checked as code; whether those fades cost the menu is inferred.
- The plugin DLL is loaded: three registered natives, an RTTI registration pass at start, three `Reflection` lookups per call.
  Inferred: the UI lag of a slow open is global (the pause menu lags too), which fits a UI or engine cost more than a script
  cost of ours, but nothing here shows which.
- Rows with sidecars never request and never start a chain (`ShowFor` 348-355 returns first). That slow opens still happen with
  such rows means either the chain of an earlier unread row was still running (at most 10.5 s of the 30 s - 2:45) or the cause
  is not the chain. Inferred.

### Stacking paths found

1. **A closed menu's chain could tick the shared store beside the new menu's chain (fixed in `e13c137`).** `Reload` (every open)
   sets `m_polling = false` (`SidecarStore.reds` 211). If the old menu's fade was still in flight, the next `ShowFor` started a
   second chain; both called `PollTick` on the one store, and whichever ended cleared `m_polling` under the other, so a third could
   start. Checked in the code; not shown to happen in a load test (it needs the engine to deliver `OnFinish` to a controller
   after the menu closed, which is unknown). The fix: `OnCTPoll` ends the chain unless `store.IsCurrentMenu(this)`.
2. **The diagnostic ring is built and shifted on every row fill even when nobody reads it.** `Diag` (`SidecarStore.reds` 75-81)
   builds its string in the caller (`CTUpdateRow`, `LoadScreen.reds` 70-73, about ten concatenations) and, once the 300-line ring
   is full, `ArrayErase(this.m_diag, 0)` shifts all 300 strings on every call. In a release nothing drains the ring, so it is
   always full. Checked; it is the same in 1.2.0 (0/12 slow), so it is a cost, not the difference. Left as is: a change here
   needs its own load test.
3. Nothing else multiplies per open: `Reload` clears the cache and the tried lists (207-), the panel is built once per open and
   dies with the menu, and a ticket is dropped when the highlight moves (`ShowFor` 372-378).

### Not found

No concrete blocking bug in the natives and no path that stacks work per open beyond item 1. The cause of the slow opens is not
identified by reading; the diagnostics below are to tell the suspects apart in one load test.

### Diagnostic build (off in every commit)

Switches: `scripts/build_mod.py --diag` writes `diag.lua` with `M.ENABLED = true` into the zip only (the file in git stays
`false`), and `scripts/build_plugin.ps1 -Diag` defines `CT_PLUGIN_DIAG` for the DLL (`kDiag`, `Main.cpp`). A normal build has
neither: tests check the committed defaults and that a release DLL holds no diagnostic string.

Where the lines land (paths relative to the game folder):

- **CET side, `bin/x64/plugins/cyber_engine_tweaks/mods/completion_tracker/ct_diag.log`**: the existing log, with the redscript
  lines drained into it as `[CT] hh:mm:ss f<frame> [rs] #<n> <text>`. New lines, only while the Load Game screen is open or on
  its open and close:
  - `[rs] #n screen open #<open>, chains <live>` and `[rs] #n screen close #<open>, chains <live>`
  - `[rs] #n tick open <open>, chains live <c>, chains started <s>, showfor calls <n>, row fills <n>, request calls <n>, take calls <n>, wanted '<key>', ticket <t>, polling <bool>, entries <n>, diag lines kept <n>`, once a second.
    `chains live` is the number of fades started minus fades finished (a chain that never ends, or two chains, shows as 2 or
    more, or a count that does not return to 0 after the screen closes).
- **Plugin side, `red4ext/plugins/CompletionTracker/ct_plugin_diag.log`**: one line per `open`, `close` and `tick` (the same
  once-a-second trigger, so the two logs line up by time):
  `[CTP] hh:mm:ss.mmm <kind> open=<n> queued=<q> running=<0|1> results=<r> jobs=<j> worker_busy_us=<us> worker_max_us=<us> | RequestScan calls=<n> max_us=<us> win_max_us=<us> total_us=<us> lock_max_us=<us> lock_total_us=<us> | TakeResult ... | PluginVersion ... | log_us=<us>`.
  `calls`, `max_us`, `total_us` and `lock_*` are totals since the game started; `win_max_us` is the longest call since the
  previous line; `lock_*` is the part of a call spent waiting for `gMutex`; `queued` and `running` are the waiting and running
  scan jobs; `results` is finished jobs not yet taken.

Reading it: slow open with `win_max_us` small and `running=0`, `queued=0`, `jobs` flat: not our natives or worker. `chains live`
above 1, or not 0 after `screen close`: chains stack. `showfor calls` / `row fills` jumping by thousands a second: our per-event
work. No `tick` lines at all while the screen is open: the CET frame loop (and so the game's script thread) is not running, which
points at the engine.

## Load test 29: the slow opens were not ours (15 Dec 2026)

The diagnostic build (diag1, branch `loadgame-diag` at 1e797ed) ran 27 opens in two sessions. Session 21: 24 opens, 0
slow; chains live never above 1 and 0 after each close; the longest native call 781 us, the longest lock wait 1 us.
Session 22: opens 2 and 3 were slow, because the whole game had dropped from about 130 to 2 fps 22 s into open 1,
with no key pressed, and stayed there until it closed. Every one of that session's 194 plugin log lines shows 0
RequestScan calls, 0 jobs, 0 queued and 0 worker time, and chains live stays at 0 (checked in the trimmed logs). The
test install's own frame log has spells of 2 fps lasting 30 s or more on 15 days back to 27 Oct, before the plugin
existed (5 Dec), and in exactly today's slow sessions. So the slow list of load tests 27 and 28 was the install's
older whole-game slowdown, cause unknown, not the plugin or the scripts. The settle delay, the dropping of stale reads
and the poll chain ending with its menu stay in 1.2.1: each stops real extra work, though none was the cause here.
