"""The quest catalogue: every gameJournalQuest the journal tree knows, one row each (the denominator of the counts).

Built from the probe's journal_tree.tsv (columns depth, hash, id, path, class, state, type, ep1, err) and written as a small
TSV: hash (unsigned u32), path (no leading slash), type, ep1 (0/1). The sort is by path then hash, so the file is stable.
"""

import csv
import re
from pathlib import Path
from dataclasses import dataclass

QUEST_CLASS = "gameJournalQuest"
HEADER = ["hash", "path", "type", "ep1"]
_TRUE = {"true", "1", "yes"}


@dataclass(frozen=True)
class CatalogueRow:
    hash: int
    path: str
    type: str
    ep1: bool


def parse_hash(text):
    """Decimal (the tree prints it signed), 0x hex, optional U/L suffix -> unsigned u32. None if not a number."""
    t = re.sub(r"(?i)[ul]+$", "", text.strip())
    try:
        return (int(t, 16) if t.lower().startswith("0x") else int(t)) & 0xFFFFFFFF
    except ValueError:
        return None


def _read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def build_catalogue(tree_tsv):
    """Rows of the tree whose class is gameJournalQuest, deduplicated by hash (first wins), sorted by (path, hash)."""
    seen, out = set(), []
    for r in _read_rows(tree_tsv):
        if (r.get("class") or "").strip() != QUEST_CLASS:
            continue
        h = parse_hash(r.get("hash") or "")
        if h is None or h in seen:
            continue
        seen.add(h)
        out.append(CatalogueRow(h, (r.get("path") or "").lstrip("/"), (r.get("type") or "").strip(),
                                (r.get("ep1") or "").strip().lower() in _TRUE))
    out.sort(key=lambda c: (c.path, c.hash))
    return out


def write_catalogue(rows, out_path):
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(HEADER) + "\n")
        for r in rows:
            f.write(f"{r.hash}\t{r.path}\t{r.type}\t{int(r.ep1)}\n")


def read_catalogue(path):
    return [CatalogueRow(int(r["hash"]), r["path"], r["type"], r["ep1"] == "1") for r in _read_rows(path)]
