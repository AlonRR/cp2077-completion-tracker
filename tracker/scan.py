"""The outside-the-game save scanner (decision D9 (a)): per save, read the JournalManager node, join the quest states onto the
catalogue, count with count.lua, write one sidecar JSON. READ ONLY on the saves folder. See docs/scanner.md.

The counting rules live only in mod/completion_tracker/count.lua; this module runs that file through lupa and holds no copy.
"""

import hashlib
import json
import os
from pathlib import Path

from tracker.catalogue import read_catalogue
from tracker.save_container import read_node
from tracker.save_journal import parse_journal_node

SCANNER_VERSION = "1"
JOURNAL_NODE = "JournalManager"
COUNT_LUA = Path(__file__).resolve().parent.parent / "mod" / "completion_tracker" / "count.lua"
# The fields of the save's metadata the load screen can see (research/display-and-saves.md): copied as found, null if absent.
KEY_FIELDS = ["name", "internalName", "timestamp", "timestampString", "playthroughID", "saveType", "playTime", "level",
              "gameVersion"]


class ScanError(Exception):
    """The scan cannot start (bad catalogue, unsafe output folder). Per-save problems are error sidecars instead."""


def _lua():
    try:
        import lupa.luajit21 as lupa
    except ImportError:  # no LuaJIT build: count.lua is plain Lua 5.1
        import lupa.lua51 as lupa
    rt = lupa.LuaRuntime(unpack_returned_tuples=True)
    return rt, rt.execute(COUNT_LUA.read_text(encoding="utf-8"))


def count_records(records, dlc_installed):
    """records: dicts with hash, path, type, state (name), ep1. Returns {overall, categories, unclassified} as plain data."""
    rt, mod = _lua()
    recs = rt.table_from([rt.table_from(r) for r in records])
    res = mod.count(recs, rt.table_from({"dlc_installed": bool(dlc_installed)}))

    def bucket(b):
        return {"done": int(b.done), "total": int(b.total), "failed": int(b.failed),
                "pct": None if b.pct is None else float(b.pct)}

    return {"overall": bucket(res.overall),
            "categories": {name: bucket(res.categories[name]) for name in mod.CATEGORIES.values()},
            "unclassified": [str(p) for p in res.unclassified.values()]}


def read_metadata(folder):
    """(metadata dict or {}, warnings). Never raises: a missing or broken file is a warning."""
    files = sorted(Path(folder).glob("metadata.*.json"))
    if not files:
        return {}, ["no metadata json in the save folder"]
    try:
        with open(files[0], encoding="utf-8") as f:
            data = json.load(f)
        meta = data["Data"]["metadata"] if "Data" in data else data
        if not isinstance(meta, dict):
            raise ValueError("metadata is not an object")
        return meta, []
    except (OSError, ValueError, KeyError, TypeError) as e:
        return {}, [f"metadata unreadable ({files[0].name}): {e}"]


def _key(meta):
    return {k: meta.get(k) for k in KEY_FIELDS}


def scan_one(folder, rows, catalogue_hash):
    """The sidecar dict for one save folder. Any failure inside gives an error sidecar, never an exception."""
    folder = Path(folder)
    base = {"scanner_version": SCANNER_VERSION, "catalogue_hash": catalogue_hash, "folder": folder.name}
    meta, warnings = read_metadata(folder)
    base["key"] = _key(meta)
    try:
        payload = read_node(folder / "sav.dat", JOURNAL_NODE)
        journal = parse_journal_node(payload)
        states = {e.hash: e.state_name for e in journal.entries}
        records = [{"hash": r.hash, "path": r.path, "type": r.type, "state": states.get(r.hash, "Inactive"), "ep1": r.ep1}
                   for r in rows]
        # Phantom Liberty counts when the save says it has it, or when the save holds entries of the expansion.
        ep1_hashes = {r.hash for r in rows if r.ep1 or r.path.startswith("ep1/")}
        dlc = "EP1" in (meta.get("additionalContentIds") or []) or any(h in states for h in ep1_hashes)
        counted = count_records(records, dlc)
        in_catalogue = sum(1 for r in rows if r.hash in states)
        return {"ok": True, **base, "warnings": warnings, "dlc_ep1": dlc, **counted,
                "journal_entries": len(journal.entries), "catalogue_quests": len(rows),
                "missing_from_save": len(rows) - in_catalogue}
    except Exception as e:  # one bad save must not stop the scan
        return {"ok": False, **base, "warnings": warnings, "error": f"{type(e).__name__}: {e}"}


def _is_save_folder(p):
    return p.is_dir() and ((p / "sav.dat").exists() or any(p.glob("metadata.*.json")))


def _inside(child, parent):
    c, p = Path(os.path.abspath(child)), Path(os.path.abspath(parent))
    return c == p or p in c.parents


def scan_saves(saves_dir, catalogue_path, out_dir):
    """Scan every save folder under saves_dir, write <out_dir>/<folder>.json for each. Returns {saves, ok, errors}."""
    saves_dir, out_dir = Path(saves_dir), Path(out_dir)
    if _inside(out_dir, saves_dir):
        raise ScanError(f"output folder {out_dir} is inside the saves folder; the scanner never writes there")
    if not saves_dir.is_dir():
        raise ScanError(f"saves folder {saves_dir} not found")
    try:
        with open(catalogue_path, "rb") as f:
            catalogue_hash = hashlib.sha256(f.read()).hexdigest()
        rows = read_catalogue(catalogue_path)
    except (OSError, ValueError, KeyError) as e:
        raise ScanError(f"cannot read catalogue {catalogue_path}: {e}") from e
    out_dir.mkdir(parents=True, exist_ok=True)
    ok = errors = 0
    for folder in sorted(p for p in saves_dir.iterdir() if _is_save_folder(p)):
        result = scan_one(folder, rows, catalogue_hash)
        tmp = out_dir / f"{folder.name}.json.tmp"
        tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, out_dir / f"{folder.name}.json")
        ok, errors = ok + result["ok"], errors + (not result["ok"])
    return {"saves": ok + errors, "ok": ok, "errors": errors}
