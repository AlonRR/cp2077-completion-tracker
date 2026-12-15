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
