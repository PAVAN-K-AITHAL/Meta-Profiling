#!/usr/bin/env python3
"""Check every number in the paper's text against its source and write TRACEABILITY.md.

    python3 scripts/check_numbers.py            (from Paper/, or anywhere)

scripts/claims.txt lists, per section file, the source of each number:

    @ 07_results.tex
    0.343, 0.069 | results/main-reanalysis/report.md | ^\\| -F 99 \\| 99 .*|^\\| -c 21,000,000

that is: numbers as printed | source file | regular expression for the source lines.
A number passes if it is on a matching line, or if a number there rounds to it.
A leading ~ means a plain transformation, stated in a fourth field and not
checked by machine. A number in the text without a claim is an error, as is a claim whose
number is no longer in the text.
"""
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
ROOT = PAPER.parent
NUM = re.compile(r"(?<![A-Za-z\\\d.,])\d[\d,]*(?:\.\d+)*")


def clean(tex):
    """The text a reader sees, without commands that carry other numbers."""
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    tex = re.sub(r"\\(label|ref|eqref|cite|input|includegraphics)(\[[^\]]*\])?\{[^}]*\}", " ", tex)
    tex = re.sub(r"\\(renewcommand|setcounter|addlinespace|vspace|begin\{minipage\})[^\n]*", " ", tex)
    tex = re.sub(r"\\begin\{equation\}.*?\\end\{equation\}", " ", tex, flags=re.S)
    tex = tex.replace("{,}", ",").replace("$-$", "").replace("~", " ")
    tex = re.sub(r"[a-zA-Z]_\{?\d\}?", " ", tex)   # symbols: k_0, b_1
    return tex


def numbers(text):
    return [n.rstrip(",.") for n in NUM.findall(text)]


def value(n):
    try:
        return float(n.replace(",", ""))
    except ValueError:
        return None  # a version such as 6.8.12


def supports(n, line):
    found = numbers(line)
    if n in found or re.search(rf"(?<![\d.]){re.escape(n)}(?![\d])", line):
        return True
    v = value(n)
    if v is None:
        return False
    digits = len(n.split(".")[1]) if "." in n else 0
    return any(value(f) is not None and abs(round(value(f) + 1e-9, digits) - v) < 1e-9 for f in found)


def main():
    claims, section = {}, None
    for line in (PAPER / "scripts/claims.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("@"):
            section = line[1:].strip()
            claims[section] = []
        elif line.strip() and not line.startswith("#"):
            part = [f.strip() for f in line.split(" | ")]
            claims[section].append((re.split(r",\s+", part[0]), part[1], part[2], part[3] if len(part) > 3 else ""))
    errors, out, total = [], [], 0
    for path in sorted((PAPER / "sections").glob("*.tex")):
        have = set(numbers(clean(path.read_text(encoding="utf-8"))))
        covered = set()
        rows = []
        for nums, src, pattern, note in claims.get(path.name, []):
            for n in (x.lstrip("~") for x in nums):
                covered.add(n)
                if n not in have:
                    errors.append(f"{path.name}: {n} is claimed but not in the text")
            hits = [l for l in (ROOT / src).read_text(encoding="utf-8").splitlines() if re.search(pattern, l)]
            if not hits:
                errors.append(f"{path.name}: no line of {src} matches {pattern}")
            for n in nums:
                if not n.startswith("~") and not any(supports(n, l) for l in hits):
                    errors.append(f"{path.name}: {n} not on the lines of {src} matching {pattern}")
            mark = "by hand: " if any(n.startswith("~") for n in nums) else ""
            rows.append(f"| {'; '.join(n.lstrip('~') for n in nums)} | [{src}](../{src}) | `{pattern.replace('|', chr(92) + '|')}` | {mark}{note} |")
            total += len(nums)
        errors += [f"{path.name}: {n} has no source in claims.txt" for n in sorted(have - covered)]
        if rows:
            out += [f"## sections/{path.name}", "", "| Numbers | Source | Lines | Note |", "|---|---|---|---|", *rows, ""]
    if errors:
        print("\n".join(errors))
        sys.exit(f"{len(errors)} problems; TRACEABILITY.md not written")
    head = (PAPER / "scripts/traceability_head.md").read_text(encoding="utf-8")
    derived = [l.split(" | ") for l in (PAPER / "tables/derived_numbers.txt").read_text(encoding="utf-8").splitlines() if l]
    out += ["## Derived numbers", "", "Computed by `scripts/make_tables.py`.", "", "| Quantity | Value | Computed from |", "|---|---|---|",
            *("| " + " | ".join(d) + " |" for d in derived), ""]
    (PAPER / "TRACEABILITY.md").write_text(head + "\n" + "\n".join(out), encoding="utf-8")
    print(f"ok: {total} numbers in the text traced to their sources")


if __name__ == "__main__":
    main()
