#!/usr/bin/env python3
"""Build submission/: one flat folder, since the journal's system takes no subfolders.

    python3 scripts/package.py     after main.tex and appendix.tex have been compiled (needs main.bbl, main.pdf, appendix.pdf)

Figures are renamed Figure_1.pdf, Figure_4a.pdf, ... in order of appearance; the
contents of sections/ and tables/ are copied with their names; paths are adjusted.
elsarticle.cls and elsarticle-num.bst are copied if kpsewhich finds them, and otherwise kept as they are.
"""
import re
import shutil
import subprocess
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
OUT = PAPER / "submission"
OUT.mkdir(exist_ok=True)
for old in OUT.iterdir():
    if old.name not in ("highlights.txt", "elsarticle.cls", "elsarticle-num.bst"):
        old.unlink()

names, n = {}, 0
for path in sorted((PAPER / "sections").glob("*.tex")):
    for fig in re.findall(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", path.read_text(encoding="utf-8"), re.S):
        n += 1
        files = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", fig)
        for i, f in enumerate(files):
            names[f] = f"Figure_{n}" + ("ab"[i] if len(files) > 1 else "")

for path in [PAPER / "main.tex", PAPER / "appendix.tex", *(PAPER / "sections").glob("*.tex"), *(PAPER / "tables").glob("*.tex")]:
    s = path.read_text(encoding="utf-8")
    s = re.sub(r"\\input\{(?:sections|tables)/", r"\\input{", s)
    s = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?)\{([^}]*)\}", lambda m: f"{m[1]}{{{names[m[2]]}}}", s)
    s = s.replace("\\graphicspath{{figures/}}\n", "")
    (OUT / path.name).write_text(s, encoding="utf-8", newline="\n")
for old, new in names.items():
    shutil.copy(PAPER / "figures" / f"{old}.pdf", OUT / f"{new}.pdf")
for f in ("main.pdf", "main.bbl", "appendix.pdf", "references.bib"):
    shutil.copy(PAPER / f, OUT / f)
if shutil.which("kpsewhich"):
    for f in ("elsarticle.cls", "elsarticle-num.bst"):
        found = subprocess.run(["kpsewhich", f], capture_output=True, text=True).stdout.strip()
        if found:
            shutil.copy(found, OUT / f)
print(f"{n} figures, {len(list(OUT.iterdir()))} files in {OUT}")
