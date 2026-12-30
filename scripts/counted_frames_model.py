#!/usr/bin/env python3
"""Exploratory: the cost model with a counted cost per stack frame.

    .venv/bin/python scripts/counted_frames_model.py machine2 [main-reanalysis]

The planned model (metaprof/analysis/model.py) puts the cost of a frame into
the uncounted part, x = x0 + x1 g + m d, as measured on machine 1. On machine 2
the counters keep running in perf's interrupt handler, so frames are counted.
This variant adds one term, k = k0 + k1 g + mk d, and changes nothing else. The
rival with a constant cost per sample gets the same term, to be fair to it.

It was designed after the results of machine 2 had been seen. It replaces no
planned result: report.md and model.json of the session are only read, and the
result goes to results/<session>/counted_frames_model.md.
"""
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from metaprof.analysis import model as M  # noqa: E402
from metaprof.analysis.report import Report  # noqa: E402


@dataclass
class CountedFrames(M.CostModel):
    mk: float = 0.0  # counted cycles per frame

    def kx(self, period, depth, rate=0.0):
        k, x = super().kx(period, depth, rate)
        return k + self.mk * depth, x

    def bounds(self, depth, freq):
        more = freq * self.mk * depth / (self.ghz * 1e9)
        return tuple(min(b + more, 1.0) for b in super().bounds(depth, freq))


def fit(points, ghz, cov=None):
    """model.fit with the depth in k as well as in x."""
    c, d, k, x, r = M._arrays(points, cov)
    if cov and not np.isfinite(r).all():
        return None
    best = None
    for r0 in (M.R0_GRID if cov else [1.0]):
        g = c * (r + r0) / (c * (r + r0) + M.H_GRID[:, None])
        a = np.stack([np.ones_like(g), g, np.broadcast_to(d, g.shape)], -1)
        (pk, ek), (px, ex) = M._lstsq(a, k), M._lstsq(a, x)
        i = int(np.argmin(ek + ex))
        if best is None or ek[i] + ex[i] < best[0]:
            best = (ek[i] + ex[i], M.H_GRID[i], r0, pk[i], px[i])
    _, h, r0, pk, px = best
    return CountedFrames(*map(float, pk[:2]), *map(float, px), float(h), float(r0), cov or "", ghz, float(pk[2]))


def constant(points, ghz):
    d = np.array([p["depth"] for p in points], float)
    a = np.column_stack([np.ones_like(d), d])
    bk, bx = (np.linalg.lstsq(a, np.array([p[v] for p in points], float), rcond=None)[0] for v in "kx")
    return CountedFrames(bk[0], 0.0, bx[0], 0.0, bx[1], 1.0, 1.0, "", ghz, bk[1])


def part(text, start, stop="\n## "):
    """The report's text from `start` up to the next `stop`."""
    if start not in text:
        return ""
    i = text.index(start)
    j = text.find(stop, i + len(start))
    return text[i:j if j > 0 else None].rstrip()


def main(session):
    M.fit = fit
    M.RIVALS["constant per-sample cost"] = constant
    M.PARAMETERS = ("k0", "k1", "mk", "x0", "x1", "m", "h", "r0")
    src = ROOT / "results" / session
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / session
        shutil.copytree(src, work, ignore=shutil.ignore_patterns("figures", "*.log"))
        rep = Report(work)
        rep.build()
        text = (work / "report.md").read_text(encoding="utf-8")
        m = rep.model
    checks = [ln.replace("**Confirmed**", "yes").replace("Not confirmed", "no")
              for ln in part(text, "## Confirmatory checks").splitlines() if "Model predicts" in ln]
    out = [f"# Exploratory model with a counted cost per frame: {session}", "",
           "Written by `scripts/counted_frames_model.py`; do not edit. Designed **after** the data had been seen, so "
           "nothing here is confirmatory. The planned model and its verdicts are in `report.md` and stand.", "",
           "## Fitted model", "",
           f"- k = {m.k0:,.0f} + {m.k1:,.0f} g + {m.mk:.1f} per frame",
           f"- x = {m.x0:,.0f} + {m.x1:,.0f} g + {m.m:.1f} per frame",
           f"- h = {m.h:,.0f}, r0 = {m.r0:g}, event: {m.covariate or 'none'}", "",
           "## Leaving programs out", "", part(text, "**Leave-one-program-out", "**Leave-one-family-out"), "",
           part(text, "**Leave-one-family-out", "**How well"), "",
           part(text, "**How well", "Correlations"), "",
           "## Checks of the model, repeated with this variant (not confirmatory)", "",
           "| Check | Estimate | p | Within the margin |", "|---|---|---|---|", *checks, "",
           part(text, "## 7."), "", part(text, "## 11."), "", part(text, "## 12.", "**Where"), "",
           part(text, "**Context switches as a covariate.**"), "", part(text, "## 20."), ""]
    path = src / "counted_frames_model.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["machine2"]:
        main(name)
