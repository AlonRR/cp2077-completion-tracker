"""Compare a JournalManager node dump with the probe's journal_dump.tsv (v2 has a `hash` column, v1 does not).

    uv run python scripts/compare_save_journal.py <JournalManager.bin> <journal_dump.tsv>

A report only: exit code 0 always. The node is parsed with allow_trailing (the real node has further lists after the
tracked quest); a parse error is printed, not raised."""

import csv
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.save_journal import JournalFormatError, parse_journal_node  # noqa: E402


def parse_hash(text):
    """Decimal, 0x hex, with an optional U/L/ULL suffix (as Lua's tostring may give). None if not a number."""
    t = re.sub(r"(?i)[ul]+$", "", text.strip())
    try:
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except ValueError:
        return None


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: compare_save_journal.py <JournalManager.bin> <journal_dump.tsv>")
        return 0
    node_path, tsv_path = argv
    with open(node_path, "rb") as f:
        raw = f.read()
    try:
        node = parse_journal_node(raw, allow_trailing=True)
    except JournalFormatError as e:
        print(f"node: cannot parse: {e}")
        return 0
    rows = read_tsv(tsv_path)
    print(f"entries in node: {len(node.entries)}")
    print(f"entries in tsv: {len(rows)}")
    print(f"node bytes after the tracked quest: {len(node.tail)}")
    if not rows or "hash" not in rows[0]:
        if rows:
            print("tsv has no hash column (probe v1): cannot match by hash; re-run the probe v2")
        return 0
    tsv = {}
    for r in rows:
        h = parse_hash(r.get("hash", ""))
        if h is not None:
            tsv[h] = r
    unhashed = len(rows) - len(tsv)
    if unhashed:
        print(f"tsv rows without a usable hash: {unhashed}")
    nodes = node.by_hash()
    both = sorted(nodes.keys() & tsv.keys())
    only_node = sorted(nodes.keys() - tsv.keys())
    only_tsv = sorted(tsv.keys() - nodes.keys())
    print(f"matched by hash: {len(both)}")
    agree = sum(1 for h in both if nodes[h].state_name.lower() == tsv[h].get("state", "").strip().lower())
    print(f"state agree: {agree}, differ: {len(both) - agree}")
    per_state, per_agree = Counter(), Counter()
    for h in both:
        s = tsv[h].get("state", "").strip()
        per_state[s] += 1
        per_agree[s] += nodes[h].state_name.lower() == s.lower()
    for s in sorted(per_state):
        print(f"  tsv state {s or '(blank)'}: {per_agree[s]} of {per_state[s]} agree")
    for h in both:
        if nodes[h].state_name.lower() != tsv[h].get("state", "").strip().lower():
            print(f"  differ: hash {h} node={nodes[h].state_name} tsv={tsv[h].get('state', '')} id={tsv[h].get('id', '')}")
    print(f"only in node: {len(only_node)}")
    for h in only_node:
        print(f"  {h} state={nodes[h].state_name}")
    print(f"only in tsv: {len(only_tsv)}")
    for h in only_tsv:
        print(f"  {h} state={tsv[h].get('state', '')} id={tsv[h].get('id', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
