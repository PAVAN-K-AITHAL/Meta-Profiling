#!/usr/bin/env python3
"""Checks of the manuscript that need no TeX: limits, order of citation, references, log.

    python3 scripts/check_paper.py
"""
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
bad = []


def expect(ok, text):
    print(("ok    " if ok else "FAIL  ") + text)
    if not ok:
        bad.append(text)


def inline(path):
    text = re.sub(r"(?<!\\)%.*", "", path.read_text(encoding="utf-8"))
    return re.sub(r"\\input\{([^}]*)\}", lambda m: inline(PAPER / (m[1] + ".tex")), text)


tex = inline(PAPER / "main.tex")
app = inline(PAPER / "appendix.tex")   # the appendix is a separate document, linked by xr-hyper
abstract = re.sub(r"\\,|~", " ", (PAPER / "sections/00_abstract.tex").read_text(encoding="utf-8"))
n = len(abstract.split())
expect(n <= 250 and r"\cite" not in abstract, f"abstract: {n} words (at most 250), no references")
keys = re.search(r"\\begin\{keyword\}(.*?)\\end", tex, re.S)[1].split(r"\sep")
expect(1 <= len(keys) <= 7 and not re.search(r"\b(and|of)\b", " ".join(keys)), f"keywords: {len(keys)} (1 to 7), none joined by 'and' or 'of'")
lines = (PAPER / "submission/highlights.txt").read_text(encoding="utf-8").splitlines()
expect(3 <= len(lines) <= 5 and max(map(len, lines)) <= 85, f"highlights: {len(lines)} (3 to 5), longest {max(map(len, lines))} characters (at most 85)")

for name, body in (("paper", tex), ("appendix", app[app.index(r"\appendix"):])):
  for kind in ("fig", "tab"):
    # floats by position; first mention outside captions
    labels = [l for l in re.findall(rf"\\label\{{({kind}:[^}}]*)\}}", body)]
    text = re.sub(r"\\begin\{(figure\*?|table)\}.*?\\end\{\1\}", "", body, flags=re.S)
    first = [m for m in dict.fromkeys(re.findall(rf"\\ref\{{({kind}:[^}}]*)\}}", text)) if m in labels]
    expect(first == labels, f"{name}: {len(labels)} {kind} floats, all cited and in order")
both = tex + app
refs, labels = set(re.findall(r"\\(?:eq)?ref\{([^}]*)\}", both)), re.findall(r"\\label\{([^}]*)\}", both)
expect(refs <= set(labels) and len(labels) == len(set(labels)), f"{len(refs)} cross-references resolve across paper and appendix, labels are unique")
captions = both.count(r"\caption{")
expect(captions == len(re.findall(r"\\begin\{(?:figure\*?|table)\}", both)), f"{captions} floats have a caption")
expect("|" not in "".join(re.findall(r"\\begin\{tabular\}\{([^\n]*)", both)) and r"\hline" not in both, "tables without vertical rules")
expect(r"\cite" not in app, "appendix cites nothing (its bibliography is the paper's)")

cited = list(dict.fromkeys(k.strip() for c in re.findall(r"\\cite\{([^}]*)\}", tex) for k in c.split(",")))
bib = (PAPER / "references.bib").read_text(encoding="utf-8")
entries = {m[1]: m[0] for m in re.finditer(r"@\w+\{(\w+),.*?(?=\n@|\n% ---|\Z)", bib, re.S)}
expect(set(cited) <= set(entries), f"{len(cited)} works cited, all in references.bib")
expect(set(entries) == set(cited), f"references.bib holds only cited works ({len(entries)})")
web = [k for k in cited if "DOI=" not in entries.get(k, "")]
expect("url=" not in bib, f"{len(cited) - len(web)} with DOI; without: {', '.join(web)}; no URLs")

todo = re.findall(r"\[?MISSING[^\]}]*", tex)
listed = (PAPER / "MISSING.md").read_text(encoding="utf-8") if (PAPER / "MISSING.md").exists() else ""
expect(all(t.strip("[") in listed for t in set(todo)), f"{len(todo)} placeholders, all listed in MISSING.md")
british = re.findall(r"\b(?:behaviour|colour|optimi[sz]ed|modell\w+|organis\w+|randomis\w+|analyse[dr]?|utilis\w+|characteris\w+|summaris\w+|grey)\b", re.sub(r"\\cite\{[^}]*\}", "", both), re.I)
british = [w for w in british if "optimiz" not in w]
expect(not british, f"American spelling {british or ''}")
log = "".join((PAPER / f).read_text(encoding="utf-8", errors="replace") for f in ("main.log", "appendix.log"))
wide = [float(w) for w in re.findall(r"Overfull \\hbox \(([\d.]+)pt", log)]
expect("undefined" not in log.lower().replace("undefinedfonterror", "") and not re.search(r"^! ", log, re.M), "LaTeX logs: no error, no undefined reference or citation")
expect(max(wide, default=0) < 5, f"widest overfull line {max(wide, default=0):.1f} pt")
sys.exit(1 if bad else 0)
