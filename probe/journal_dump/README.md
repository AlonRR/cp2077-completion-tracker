# journal_dump (CET probe)

A research probe for the completion tracker, not the mod. Once a save is loaded and in play, it asks the journal manager for
every quest (all four state filters), then once per single state filter, and writes three files **into its own folder**:

- `journal_dump.tsv`: one row per quest: `id`, `path` (built from the parent chain), `type`, `state`, `ep1`, `title`, `err`.
  `?` in `ep1` means the call failed; `err` holds the error text of any call that failed for that row.
- `journal_summary.txt`: total rows, counts per state filter, counts per type and state, game version, time taken.
- `journal_dump.done`: written last; `ok`, or the error that stopped the dump.

It is read-only: it only reads the journal, never changes a quest state, tracks, or marks anything visited. It writes nothing
outside its folder and runs once per game start.

Install: build the zip with `uv run python scripts/build_probe.py` and unpack `out/journal_dump_probe.zip` into the game root.

Remove: delete the `journal_dump` folder under `bin/x64/plugins/cyber_engine_tweaks/mods/`.
