#!/usr/bin/env python3
"""Does one constant per service explain why services lose more than the model predicts?

    python3 scripts/service_calibration.py [results/addendum] [--model results/main]

EXPLORATORY: designed after the `scope` results were known. It needs no new runs.

For each service the model gets one extra parameter, Delta, in cycles per sample:

    loss(F) = model(F) + fixed cost of -F + F * Delta / f_cpu

Test 1  Delta is calibrated at 999 Hz and predicts the loss at 99 and 4,999 Hz.
Test 2  The same with 99 Hz and then 4,999 Hz as the calibration rate.
Test 3  One Delta for all: the mean over the other four services (at the rate
        being predicted) is applied to the fifth.
Test 4  Added after tests 1-3 were designed: two constants per service, a fixed
        loss and a cost per sample, set at two rates, predict the third.

Rules, fixed before this script was first run: at 4,999 and 999 Hz a prediction
passes within 10% (relative) of the measured loss; at 99 Hz, where the loss is
about 1%, within 0.3 percentage points.

Data: the `scope` runs at saturation with per-CPU profiling (-C). The model is
the published one, fitted on --model and not refitted to services. Intervals are
95%, from a bootstrap over groups (one per block) that keeps the three rates of
a group together. They cover the noise of one boot, not model uncertainty.

Both sessions are only read; the one file written is
<session>/service_calibration.md.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from metaprof.analysis import addendum  # noqa: E402
from metaprof.analysis.report import Report  # noqa: E402

RATES = (99, 999, 4999)
REL_MARGIN, ABS_MARGIN = 0.10, 0.003  # ABS_MARGIN applies at 99 Hz
DRAWS, SEED = 4000, 20261210


def load(session, base):
    """-> (f_cpu, {service: (losses per group [n, 3], predictions [3])}, model, fixed cost)"""
    r, b = Report(session), Report(base)
    b.fit_model(write=False)
    if not b.model:
        sys.exit(f"{base}: no `rate` and `depth` data to fit the model on")
    own = r._fixed_cost()
    r.base, r.model, r.fixed = b, b.model, b._fixed_cost() if own is None else own
    r.s.rates = {**b.s.rates, **r.s.rates}
    loss, pred = {}, {}
    for c in addendum.scope_cells(r):
        if c["scope"] == "cpu":
            loss.setdefault(c["svc"], {})[c["hz"]] = c["g"].set_index("gid").throughput_loss
            pred.setdefault(c["svc"], {})[c["hz"]] = c["pred"]
    if not loss:
        sys.exit(f"{session}: no `scope` data")
    out = {}
    for svc, by in loss.items():
        ids = sorted(set.intersection(*(set(by[h].dropna().index) for h in RATES)))
        out[svc] = (np.column_stack([by[h].loc[ids] for h in RATES]),
                    np.array([pred[svc][h] for h in RATES]))
    return r.model.ghz * 1e9, out, r.model, r.fixed


def judge(hz, predicted, measured):
    if hz == 99:
        return abs(predicted - measured) <= ABS_MARGIN
    return abs(predicted / measured - 1) <= REL_MARGIN


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", nargs="?", type=Path, default=ROOT / "results/addendum")
    ap.add_argument("--model", type=Path, default=ROOT / "results/main")
    a = ap.parse_args()
    f_cpu, data, model, fixed = load(a.session, a.model)
    h = np.array(RATES, float)
    rng = np.random.default_rng(SEED)
    # gap[svc]: (mean [3], bootstrap [DRAWS, 3]) of measured minus predicted loss
    gap = {}
    for svc, (loss, pred) in data.items():
        idx = rng.integers(0, len(loss), (DRAWS, len(loss)))
        gap[svc] = loss.mean(0) - pred, loss[idx].mean(1) - pred

    lines = ["# One calibration constant per service (exploratory)", "",
             f"Written by `scripts/service_calibration.py` from `{a.session.name}` (`scope`, `-C`); "
             f"model from `{a.model.name}`. The method and the pass rules are in the script's header.", ""]

    def table(head, rows):
        lines.extend(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
        lines.extend("| " + " | ".join(map(str, row)) + " |" for row in rows)
        lines.append("")

    def span(v, scale, fmt):
        return "[" + ", ".join(format(q * scale, fmt) for q in np.percentile(v, [2.5, 97.5])) + "]"

    def verdicts(title, predict):
        """predict(svc, target index, gap values) -> predicted gap, or None to skip."""
        rows, passed, errors, plain = [], 0, [], []
        for svc, (loss, pred) in data.items():
            mean, boot = gap[svc]
            for j, hz in enumerate(RATES):
                guess = predict(svc, j, lambda s: gap[s][0])
                if guess is None:
                    continue
                measured, predicted = loss.mean(0)[j], pred[j] + guess
                diff = predict(svc, j, lambda s: gap[s][1]) - boot[:, j]
                ok = judge(hz, predicted, measured)
                passed += ok
                errors.append(abs(predicted - measured))
                plain.append(abs(pred[j] - measured))
                rows.append([svc, f"{hz:,}", f"{measured:.2%}", f"{pred[j]:.2%}", f"{predicted:.2%}",
                             f"{100 * (predicted - measured):+.2f} {span(diff, 100, '+.2f')}",
                             f"{predicted / measured - 1:+.0%}", "pass" if ok else "**fail**"])
        lines.extend([f"### {title}", "", f"**{passed} of {len(rows)} pass.** Mean absolute error "
                      f"{100 * np.mean(errors):.2f} points; the model alone {100 * np.mean(plain):.2f}.", ""])
        table(["Service", "Hz", "Measured loss", "Model alone", "Calibrated", "Error (points)",
               "Relative", "Verdict"], rows)

    lines.extend(["## Delta at each rate", "", "Extra cycles per sample. A constant cost per sample "
                  "gives the same Delta at every rate. *Model*: cycles per sample the model gives the "
                  "service at 4,999 Hz, without the fixed cost of `-F`.", ""])
    table(["Service", "Groups", *(f"Delta at {x:,} Hz" for x in RATES), "Model"],
          [[svc, len(data[svc][0]),
            *(f"{m[i] * f_cpu / h[i]:,.0f} {span(bt[:, i] * f_cpu / h[i], 1, ',.0f')}" for i in range(3)),
            f"{(data[svc][1][2] - fixed) * f_cpu / h[2]:,.0f}"] for svc, (m, bt) in gap.items()])
    warm = model.k0 + model.x0
    lines.extend([f"For scale: a synthetic program 4 frames deep costs {warm + 4 * model.m:,.0f} (warm "
                  f"handler) to {warm + model.k1 + model.x1 + 4 * model.m:,.0f} (cold) cycles per sample.", ""])

    for n, i in ((1, 1), (2, 0), (2, 2)):
        verdicts(f"Test {n}: Delta calibrated at {RATES[i]:,} Hz",
                 lambda s, j, g, i=i: None if j == i else g(s)[..., i] * h[j] / h[i])
    verdicts("Test 3: one Delta for all, from the other four services",
             lambda s, j, g: np.mean([g(o)[..., j] for o in data if o != s], axis=0))

    def two(s, j, g):
        p, q = (i for i in range(3) if i != j)
        return g(s)[..., p] + (g(s)[..., q] - g(s)[..., p]) * (h[j] - h[p]) / (h[q] - h[p])
    verdicts("Test 4: two constants per service (fixed loss and cost per sample), from the other two rates", two)

    lines.extend(["### The two constants of test 4", "", "From the gaps at 99 and 4,999 Hz.", ""])
    rows = []
    for svc, (m, bt) in gap.items():
        s0, sb = ((v[..., 2] - v[..., 0]) / (h[2] - h[0]) for v in (m, bt))
        rows.append([svc, f"{100 * (m[0] - s0 * h[0]):.2f} {span(bt[:, 0] - sb * h[0], 100, '.2f')}",
                     f"{s0 * f_cpu:,.0f} {span(sb * f_cpu, 1, ',.0f')}"])
    table(["Service", "Extra fixed loss (points)", "Extra cycles per sample"], rows)

    text = "\n".join(lines)
    out = a.session / "service_calibration.md"
    out.write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    print(f"Written: {out}")


if __name__ == "__main__":
    main()
