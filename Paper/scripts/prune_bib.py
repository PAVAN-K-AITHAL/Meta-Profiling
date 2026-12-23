#!/usr/bin/env python3
"""Keep in references.bib only the entries that the paper cites.

    python3 scripts/prune_bib.py            (from Paper/, or anywhere)

Reads every \\cite{...} in sections/*.tex, writes references.bib back with the
cited entries in their original order, and prints the keys it removed.
"""
import re
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
cited = set()
for tex in (PAPER / "sections").glob("*.tex"):
    for keys in re.findall(r"\\cite\{([^}]*)\}", tex.read_text(encoding="utf-8")):
        cited.update(k.strip() for k in keys.split(","))

bib = (PAPER / "references.bib").read_text(encoding="utf-8")
head, *entries = re.split(r"(?m)^(?=@)", bib)
kept, removed = [], []
for e in entries:
    key = re.match(r"@\w+\{([^,]+),", e).group(1).strip()
    (kept if key in cited else removed).append((key, e))

missing = cited - {k for k, _ in kept}
if missing:
    raise SystemExit(f"cited but not in references.bib: {sorted(missing)}")
(PAPER / "references.bib").write_text(head + "".join(e for _, e in kept), encoding="utf-8")
print(f"kept {len(kept)} entries; removed {len(removed)}: {', '.join(k for k, _ in removed)}")
