"""Compare a JournalManager node dump with the probe's journal_dump.tsv (v2 has a `hash` column, v1 does not).

    uv run python scripts/compare_save_journal.py <JournalManager.bin> <journal_dump.tsv>

A report only: exit code 0 always. A parse error is printed, not raised. Works on journal_dump.tsv and journal_tree.tsv."""

import csv
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.save_journal import JournalFormatError, parse_journal_node  # noqa: E402


def parse_hash(text):
    """Decimal (signed ones too: the tree TSV has negatives), 0x hex, with an optional U/L/ULL suffix (as Lua's tostring may give). None if not a number."""
    t = re.sub(r"(?i)[ul]+$", "", text.strip())
    try:
        return (int(t, 16) if t.lower().startswith("0x") else int(t)) & 0xFFFFFFFF
    except ValueError:
        return None


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return rows


def _load_node(node_path):
    """The parsed node, or None after printing why not."""
    with open(node_path, "rb") as f:
        raw = f.read()
    try:
        return parse_journal_node(raw)
    except JournalFormatError as e:
        print(f"node: cannot parse: {e}")
        return None


def _index_by_hash(rows):
    tsv = {}
    for r in rows:
        h = parse_hash(r.get("hash", ""))
        if h is not None:
            tsv[h] = r
    return tsv


def _state_matches(nodes, tsv, h):
    return nodes[h].state_name.lower() == tsv[h].get("state", "").strip().lower()


def _print_per_state(nodes, tsv, both):
    per_state, per_agree = Counter(), Counter()
    for h in both:
        s = tsv[h].get("state", "").strip()
        per_state[s] += 1
        per_agree[s] += nodes[h].state_name.lower() == s.lower()
    for s in sorted(per_state):
        print(f"  tsv state {s or '(blank)'}: {per_agree[s]} of {per_state[s]} agree")


def _print_differences(nodes, tsv, both):
    for h in both:
        if not _state_matches(nodes, tsv, h):
            print(f"  differ: hash {h} node={nodes[h].state_name} tsv={tsv[h].get('state', '')} id={tsv[h].get('id', '')}")


def _print_only(nodes, tsv, only_node, only_tsv):
    print(f"only in node: {len(only_node)}")
    for h in only_node:
        print(f"  {h} state={nodes[h].state_name}")
    print(f"only in tsv: {len(only_tsv)}")
    for h in only_tsv:
        print(f"  {h} state={tsv[h].get('state', '')} id={tsv[h].get('id', '')}")


def _print_match_report(node, rows):
    tsv = _index_by_hash(rows)
    unhashed = len(rows) - len(tsv)
    if unhashed:
        print(f"tsv rows without a usable hash: {unhashed}")
    nodes = node.by_hash()
    both = sorted(nodes.keys() & tsv.keys())
    only_node = sorted(nodes.keys() - tsv.keys())
    only_tsv = sorted(tsv.keys() - nodes.keys())
    print(f"matched by hash: {len(both)}")
    agree = sum(1 for h in both if _state_matches(nodes, tsv, h))
    print(f"state agree: {agree}, differ: {len(both) - agree}")
    _print_per_state(nodes, tsv, both)
    _print_differences(nodes, tsv, both)
    _print_only(nodes, tsv, only_node, only_tsv)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: compare_save_journal.py <JournalManager.bin> <journal_dump.tsv>")
        return 0
    node_path, tsv_path = argv
    node = _load_node(node_path)
    if node is None:
        return 0
    rows = read_tsv(tsv_path)
    print(f"entries in node: {len(node.entries)}")
    print(f"entries in tsv: {len(rows)}")
    print(f"node bytes after the tracked quest: {len(node.tail)}")
    if not rows or "hash" not in rows[0]:
        if rows:
            print("tsv has no hash column (probe v1): cannot match by hash; re-run the probe v2")
        return 0
    _print_match_report(node, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
