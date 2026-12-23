"""Turns a session into report.md, model.json and figures/.

One section per reviewer concern. A confirmatory check states its margin, which
is fixed here and in README.md before the data are collected; all confirmatory
p-values are corrected together (Holm).
"""
import json
import math

import numpy as np

from ..experiments import ADDENDUM, DEEP, EXPERIMENTS, REF, SERVICES
from . import addendum
from . import model as M
from . import stats as S
from .data import Session

# Equivalence margins. Changing one after seeing the data invalidates the test.
MARGIN = {
    "handler": 0.10,      # slope of handler time on uncounted time, vs 1
    "stopwatch": 0.005,   # counter vs clock slowdown, absolute
    "ruler": 0.005,       # slowdown caused by the ruler
    "timer": 0.05,        # uncounted share for timer-driven profilers
    "memory": 0.10,       # predicted vs measured cost per sample, relative
    "service": 0.01,      # throughput lost at 99 Hz
    "heldout_fp": 0.10,   # measured vs predicted CPU taken at 100K, relative (addendum)
}
FIT_MAX_PERIOD = 5_000_000  # below ~400 samples/s, per-sample cost is mostly noise
MODEL_MAX_ERROR = 10.0      # %: the model's decision rule
DEFAULT = "default"         # boots with mitigations and GHES as shipped
SERVICE_CPUS = {"redis": 1}  # single-threaded; the others use both service CPUs


def pct(v, digits=2):
    return "n/a" if v is None or not np.isfinite(v) else f"{100 * v:.{digits}f}%"


def num(v, digits=0):
    return "n/a" if v is None or not np.isfinite(v) else f"{v:,.{digits}f}"


class Report:
    def __init__(self, path, base=None):
        """base: another session to take the cost model from. It is only read."""
        self.s = Session(path)
        self.lines, self.checks, self.model, self.fixed = [], [], None, None
        self.base = Report(base) if base else None
        skipped = self.s.dir / "skipped.json"
        self.skipped = json.loads(skipped.read_text()) if skipped.exists() else {}
        # Cache events mean other things on AMD; the CPU model is in every boot's state file
        self.amd = any("AMD" in ln for p in self.s.dir.glob("state_*.json")
                       for ln in json.loads(p.read_text()).get("lscpu", []) if ln.startswith("Model name"))

    def cov(self, c):
        return M.covariate_label(c, self.amd)

    # -- helpers -------------------------------------------------------------

    def add(self, *lines):
        self.lines += lines

    def table(self, head, rows):
        self.add("| " + " | ".join(head) + " |", "|" + "---|" * len(head))
        self.add(*("| " + " | ".join(map(str, r)) + " |" for r in rows), "")

    def section(self, title, *experiments):
        """Start a section; False (and a note) if its data are missing."""
        self.add("", f"## {title}", "")
        missing = [e for e in experiments if self.s.get(e).empty]
        skipped = [(e, c, why) for e in experiments for c, why in self.skipped.get(e, {}).items()]
        for e, c, why in skipped:
            self.add(f"*Skipped on this machine: `{e}`{'' if c == '*' else f', `{c}`'}: {why}.*", "")
        if missing and not any(c == "*" for _, c, _ in skipped):
            self.add(f"*Not run yet: `{'`, `'.join(missing)}`.*")
        return not missing

    @staticmethod
    def ci(df, col, fmt=pct):
        m, lo, hi = S.ci(df[col], df.boot_id)
        return f"{fmt(m)} [{fmt(lo)}, {fmt(hi)}]"

    def check(self, label, p, estimate):
        self.checks.append((label, p, estimate))

    def rate(self, workload):
        """The workload's rate of the model's covariate event, per cycle (0 if none)."""
        if not self.model or not self.model.covariate:
            return 0.0
        return self.s.rates.get(workload, {}).get(self.model.covariate, math.nan)

    # -- sections --------------------------------------------------------------

    def quality(self):
        self.add("## Data quality", "")
        rows, reasons = [], {}
        for name, df in self.s.raw.items():
            bad = df[df.valid == 0]
            for r in bad.reason:
                key = r.split(" (")[0].split(":")[0][:60]
                reasons[(name, key)] = reasons.get((name, key), 0) + 1
            final = df.sort_values("attempt").drop_duplicates(["gid", "config"], keep="last")
            rows.append([f"`{name}`", df.boot_id.nunique(), df.gid.nunique(), len(df), len(bad),
                         int((final.valid == 0).sum())])
        self.table(["Experiment", "Boots", "Groups", "Attempts", "Invalid attempts",
                    "Cells lost after retries"], rows)
        if reasons:
            self.add("Invalid attempts by reason (all are kept in the CSVs):", "")
            self.add(*(f"- `{e}`: {n} x {r}" for (e, r), n in sorted(reasons.items())), "")
        for e, n in self.s.dropped.items():
            self.add(f"- `{e}`: {n} valid runs left out, under 80% of their config's usual sample rate", "")
        boots = max((df.boot_id.nunique() for df in self.s.raw.values()), default=0)
        if boots < S.MIN_BOOTS:
            self.add(f"**Intervals below are within-boot only** (most boots in any experiment: "
                     f"{boots}; {S.MIN_BOOTS} are needed). Run `scripts/reboot_campaign.sh`.", "")

    def placebo(self):
        self.add("", "## 1. Placebo: what does \"no difference\" look like?", "",
                 "Two unprofiled runs per group, compared as if one were profiled. The interval "
                 "should contain 0 in about 95% of rows; its width is the smallest effect this "
                 "set-up can resolve.", "")
        rows = []
        for name in self.s.paired:
            df = self.s.get(name, config="none2")
            if df.empty:
                continue
            for label, d, col in self._effects(name, df):
                m, lo, hi = S.ci(d[col], d.boot_id)
                verdict = ("too few runs" if len(d) < 3 or not np.isfinite(lo)
                           else "yes" if lo <= 0 <= hi else "**no**")
                rows.append([f"`{name}`", label, pct(m, 3), f"[{pct(lo, 3)}, {pct(hi, 3)}]",
                             verdict, pct(d[col].std(), 3), len(d)])
        if rows:
            self.table(["Experiment", "Effect", "Mean", "95% CI", "Contains 0", "SD", "n"], rows)

    @staticmethod
    def _effects(name, df):
        if "throughput_loss" in df:
            for w, d in df[df.load == "sat"].groupby("workload"):
                yield f"{w} throughput", d, "throughput_loss"
        else:
            yield "slowdown", df, "slowdown"

    def blind_spot(self):
        if not self.section("2. Is the uncounted time really the interrupt handler?", "nmi"):
            return
        self.add("*Uncounted*: cycles missing from every counter on the profiled CPU, per sample. "
                 "*Handler*: time in perf's NMI handler per sample, by the kernel clock. If the "
                 "uncounted time is the handler, the handler time rises one-for-one with it as "
                 "depth and period change (slope 1). Part of the handler runs before the counters "
                 "stop, so a fixed offset is expected (the intercept).", "")
        rows = []
        everything = self.s.get("nmi")
        df = everything[everything.handler.notna()].assign(x_ns=lambda d: d.x / d.ghz)
        for (w, c), d in df.groupby(["workload", "config"]):
            d = d.assign(rel=d.handler / d.uncounted - 1)
            rows.append([w, c, self.ci(d, "x_ns", num), self.ci(d, "nmi_ns_mean", num),
                         self.ci(d, "rel"), num(d.nmi_other_ns_mean.mean()),
                         num(d.irq_work_per_nmi.mean(), 2)])
        self.table(["Workload", "Config", "Uncounted (ns/sample)", "Handler (ns/sample)",
                    "Relative difference", "Other NMI handlers (ns/sample)", "irq_work per NMI"], rows)
        fits = []  # one line per block: all traced cells of both workloads
        for (boot, _), d in df.groupby(["boot_id", "block"]):
            if d.x_ns.nunique() >= 3:
                slope, icpt = np.polyfit(d.x_ns, d.nmi_ns_mean, 1)
                fits.append((boot, slope, icpt))
        if fits:
            boots, slope, icpt = (np.array(v) for v in zip(*fits))
            m, lo, hi = S.ci(slope, boots)
            p, _ = S.tost(slope - 1, boots, MARGIN["handler"])
            self.check("Handler time rises one-for-one with uncounted time (slope 1 +/- 0.1)", p,
                       f"slope {m:.3f}")
            mi, loi, hii = S.ci(icpt, boots)
            self.add(f"Slope: **{m:.3f}** [{lo:.3f}, {hi:.3f}]; offset: **{mi:,.0f} ns** "
                     f"[{loi:,.0f}, {hii:,.0f}] per sample, from {len(fits)} blocks.", "")
        a, b = (everything[everything.config == c].slowdown.mean() for c in ("c100K_traced", "c100K"))
        self.add(f"Tracing itself changes the slowdown by {pct(a - b, 3)}.", "")

    def stopwatch(self):
        if not self.section("3. Do the counters agree with a plain clock?", "stopwatch"):
            return
        rows = []
        pool = ("rate", "replicate", "nmi")
        for w in (REF.name, DEEP.name):
            for c in ("c20M", "c2M", "c1M", "c500K", "c100K"):
                sw = self.s.get("stopwatch", workload=w, config=c)
                cw = [self.s.get(e, workload=w, config=c, variant=DEFAULT) for e in pool]
                cw = [d.slowdown for d in cw if not d.empty]
                if sw.empty or not cw:
                    continue
                cw = np.concatenate(cw)
                d, p = S.tost_two(sw.slowdown, cw, MARGIN["stopwatch"])
                rows.append([w, c, self.ci(sw, "slowdown"), pct(cw.mean()), pct(d, 3)])
                self.check(f"Clock = counters ({w}, {c})", p, f"differ by {pct(d, 3)}")
        self.table(["Workload", "Period", "Slowdown by clock", "by counters", "Difference"], rows)
        for w in (REF.name, DEEP.name):
            d = self.s.get("stopwatch", workload=w, config="ruler_only")
            if d.empty:
                continue
            p, _ = S.tost(d.slowdown, d.boot_id, MARGIN["ruler"])
            self.check(f"The ruler costs nothing ({w})", p, pct(d.slowdown.mean(), 3))
            self.add(f"- Slowdown caused by the ruler alone ({w}): {self.ci(d, 'slowdown')}")

    def fit_model(self, write=True):
        """Fit on the sweep and the depth experiment; everything else is a test."""
        pts = []
        for exp, sub in (("rate", self.s.get("rate", variant=DEFAULT)),
                         ("depth", self.s.get("depth", pad=0, config="c100K", variant=DEFAULT))):
            if sub.empty:
                continue
            for (w, c), g in sub.groupby(["workload", "period"]):
                if c <= FIT_MAX_PERIOD:
                    pts.append(dict(program=w, period=c, depth=g.depth.iloc[0], k=g.k.mean(),
                                    x=g.x.mean(), stolen=g.stolen.mean(), exp=exp,
                                    rates=self.s.rates.get(w, {}),
                                    blocks={f"{b}/{n}": (k, x) for b, n, k, x in
                                            zip(g.boot_id, g.block, g.k, g.x)}))
        if (len({p["program"] for p in pts}) < 3 or len({p["period"] for p in pts}) < 4
                or len({p["depth"] for p in pts}) < 3):
            return
        ghz = float(self.s.get("rate").ghz.mean())
        self.points = pts
        self.model, self.scores = M.select(pts, ghz)
        if not write:
            return
        out = {**self.model.as_dict(), "simulated": self.s.simulated,
               "machine": next(iter(self.s.raw.values())).machine.iloc[0]}
        (self.s.dir / "model.json").write_text(json.dumps(out, indent=1))

    def scaling(self):
        if not self.section("4. Cost versus sampling rate, and the model", "rate"):
            return
        for w, dw in self.s.get("rate").groupby("workload"):
            self.add(f"**{w}**", "")
            rows = []
            for (c, cfg), d in dw[dw.period.notna()].groupby(["period", "config"]):
                pred = (self.model.stolen(d.depth.iloc[0], period=c, rate=self.rate(w))
                        if self.model else math.nan)
                rows.append([cfg, num(d.hz.mean()), self.ci(d, "slowdown"), self.ci(d, "stolen"),
                             pct(pred), pct(d.ipc_loss.mean()), pct(d.tool_core.mean()),
                             num(d.k.mean()), num(d.x.mean())])
            self.table(["Period", "Samples/s", "Slowdown", "CPU taken", "Predicted",
                        "IPC loss", "Profiler's own core", "k", "x"], rows)
        if not self.model:
            self.add("*The model needs `rate` and `depth`.*")
            return
        m = self.model
        rates = "".join(f"\n  - {w}: " + ", ".join(f"{self.cov(c)} {1e3 * v:.3g}" for c, v in r.items())
                        for w, r in sorted(self.s.rates.items()) if w in {p["program"] for p in self.points})
        g = (f"c (r + {m.r0:.2g}) / (c (r + {m.r0:.2g}) + {m.h:,.0f}), r = {self.cov(m.covariate)} "
             "per cycle" if m.covariate else f"c / (c + {m.h:,.0f})")
        self.add("**Fitted model** (cycles per sample)", "",
                 f"- k = {m.k0:,.0f} + {m.k1:,.0f} g, x = {m.x0:,.0f} + {m.x1:,.0f} g "
                 f"+ {m.m:.1f} per frame, g = {g}",
                 "- Covariate chosen by leave-one-program-out error: " + ", ".join(
                     f"{self.cov(c)} {100 * v:.1f}%" for c, v in self.scores.items()),
                 "- Events per 1,000 cycles without a profiler:" + rates, "",
                 f"**Leave-one-program-out prediction error.** Each program is predicted by a model "
                 f"fitted without it. Decision rule: the proposed model's mean error is at most "
                 f"{MODEL_MAX_ERROR:g}% and lower than every rival's.", "")
        cv = M.cross_validate(self.points, m.ghz)
        self.table(["Model", "Mean relative error", "Mean absolute error (points)",
                    "Worst program"],
                   [[n, f"{a:.1f}%", f"{b:.2f}", f"{w:.1f}%"] for n, (a, b, w) in cv.items()])
        own = cv[M.PROPOSED][0]
        passed = own <= MODEL_MAX_ERROR and all(own < cv[r][0] for r in M.RIVALS if r in cv)
        self.add(f"Decision rule: **{'met' if passed else 'NOT met'}**.", "")
        self._families()
        self._uncertainty()

    def _families(self):
        """Exploratory: the same validation, leaving out whole families of programs."""
        families = {M.family(p) for p in self.points}
        programs = {p["program"] for p in self.points}
        if len(families) < 3 or len(families) == len(programs):
            return
        self.add(f"**Leave-one-family-out prediction error (exploratory).** {len(programs)} programs, but "
                 f"only {len(families)} families: programs that differ only in stack depth run the same loop "
                 "on the same memory, so above, a program left out still has its twins in the training set. "
                 "Here the whole family is left out.", "")
        cv = M.cross_validate(self.points, self.model.ghz, M.family)
        self.table(["Model", "Mean relative error", "Mean absolute error (points)", "Worst family"],
                   [[n, f"{a:.1f}%", f"{b:.2f}", f"{w:.1f}%"] for n, (a, b, w) in cv.items()
                    if n == M.PROPOSED or n in M.RIVALS])
        self.table(["Family left out", "Cells", "Error", "Cells at depths the others cover", "Their error"],
                   [[f, n, pct(e, 1), k, pct(i, 1)] for f, n, e, k, i in
                    M.family_errors(self.points, self.model.ghz)])
        self.add("If the remaining families all have one stack depth, the cost per frame cannot be "
                 "estimated from them; the last column leaves out the depths they do not cover.", "")

    def _uncertainty(self):
        draws = M.bootstrap(self.points, self.model.ghz, self.model.covariate or None)
        if len(draws) < 50:
            return
        self.add(f"**How well the data fix the parameters (exploratory).** {len(draws)} bootstrap samples of "
                 "blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so "
                 "their intervals are grid points.", "")

        def show(v):
            return "n/a" if not np.isfinite(v) else f"{v:,.0f}" if abs(v) >= 100 else f"{v:.3g}"
        lo, hi = np.quantile(draws, [0.025, 0.975], axis=0)
        self.table(["Parameter", "Estimate", "95% interval"],
                   [[n, show(getattr(self.model, n)), f"[{show(a)}, {show(b)}]"]
                    for n, a, b in zip(M.PARAMETERS, lo, hi)])
        cor = M.correlations(draws)
        self.add("Correlations between the estimates (h and r0 as logarithms; n/a: never moved). Near "
                 "+1 or -1, only the combination of two parameters is known, not each one.", "")
        self.table(["", *M.PARAMETERS], [[n, *(num(v, 2) for v in row)] for n, row in zip(M.PARAMETERS, cor)])

    def selfsample(self):
        if not self.section("5. Is the cliff the profiler sampling itself?", "selfsample"):
            return
        self.add("`cycles` also counts the profiler's kernel work; `cycles:u` does not. If that is "
                 "the cause, only `cycles` runs away at short periods. k and x come from the "
                 "`cycles` runs; the `cycles:u` column is a prediction.", "")
        df, rows = self.s.get("selfsample"), []
        for c in sorted(df.period.dropna().unique()):
            uk, u = (df[(df.period == c) & (df.event == e)] for e in ("cycles", "cycles:u"))
            if uk.empty or u.empty:
                continue
            k, x = uk.k.mean(), uk.x.mean()
            rows.append([num(c), self.ci(uk, "stolen"), self.ci(u, "stolen"), pct((k + x) / (c + k + x)),
                         pct(uk.tool_core.mean()), pct(u.tool_core.mean())])
        self.table(["Period", "CPU taken, cycles", "CPU taken, cycles:u", "cycles:u predicted",
                    "Profiler core, cycles", "Profiler core, cycles:u"], rows)

    def depth(self):
        if not self.section("6. Cost per stack frame", "depth"):
            return
        rows = []
        for pad, dp in self.s.get("depth", config="c100K").groupby("pad"):
            for d, g in dp.groupby("depth"):
                rows.append([int(pad), int(d), self.ci(g, "slowdown"), num(g.k.mean()),
                             num(g.x.mean()), pct((g.uncounted / g.stolen).mean(), 1)])
            b, a = np.polyfit(dp.depth, dp.x, 1)
            self.add(f"- {'Compact' if pad == 0 else 'Spread-out'} frames (pad {int(pad)} B): "
                     f"x = {a:,.0f} + **{b:.1f} cycles per frame**")
        self.add("")
        self.table(["Pad (B)", "Depth", "Slowdown", "k", "x", "Uncounted share"], rows)

    def memory(self):
        if not self.section("7. Does the working set matter?", "memory"):
            return
        self.add("Per-sample cost does depend on the working set: a program that evicts the "
                 "handler from the caches makes each sample dearer. The question is whether the "
                 "model's covariate captures it, for working sets it was not fitted on.", "")
        df, rows = self.s.get("memory", config="c100K"), []
        fitted = {p["program"] for p in getattr(self, "points", [])}
        for w, g in df.groupby("workload", sort=False):
            g = g.copy()
            ref = df[(df.workload == f"chase_d{int(g.depth.iloc[0])}_1024k")].cost.mean()
            g["rel"] = g.cost / ref - 1
            pred, err = math.nan, "n/a"
            if self.model and np.isfinite(self.rate(w)):
                k, x = self.model.kx(100_000, g.depth.iloc[0], self.rate(w))
                g["err"] = g.cost / (k + x) - 1
                pred, err = k + x, self.ci(g, "err")
                if g["mode"].iloc[0] == "chase" and w not in fitted:
                    p, _ = S.tost(g.err, g.boot_id, MARGIN["memory"])
                    self.check(f"Model predicts the per-sample cost ({w})", p, pct(g.err.mean(), 1))
            rows.append([w + ("" if w not in fitted else " (fitted)"), self.ci(g, "slowdown"),
                         num(g.cost.mean()), num(pred), err, self.ci(g, "rel"), pct(g.ipc_loss.mean())])
        self.table(["Workload", "Slowdown", "Cycles per sample", "Predicted", "Measured vs predicted",
                    "Cost vs 1 MB", "IPC loss"], sorted(rows))

    def callgraph(self):
        if not self.section("8. Unwinding methods", "callgraph"):
            return
        rows = []
        for (w, c, cg), g in self.s.get("callgraph").query("period > 0").groupby(
                ["workload", "period", "callgraph"]):
            rows.append([w, num(c), cg, self.ci(g, "slowdown"), pct(g.tool_core.mean()),
                         pct((g.uncounted / g.stolen).mean(), 1)])
        self.table(["Workload", "Period", "Mode", "Slowdown", "Profiler's own core",
                    "Uncounted share"], rows)

    def mechanism(self):
        if not self.section("9. Timer-driven and eBPF profilers", "mechanism"):
            return
        rows = []
        for (hz, t, e), g in self.s.get("mechanism").query("freq > 0").groupby(
                ["freq", "tool", "event"]):
            g = g.assign(share=g.uncounted / g.stolen)
            name = f"perf {e}" if t == "perf" else t
            rows.append([name, int(hz), self.ci(g, "slowdown", lambda v: pct(v, 3)),
                         num(g.cost.mean()), self.ci(g, "share", lambda v: pct(v, 0)),
                         pct(g.tool_core.mean(), 3)])
            if hz == 4999 and not (t == "perf" and e == "cycles"):
                p, _ = S.tost(g.share, g.boot_id, MARGIN["timer"])
                self.check(f"No blind spot: {name} at {int(hz)} Hz", p, pct(g.share.mean(), 1))
        self.table(["Profiler", "Hz", "Slowdown", "Cycles per sample", "Uncounted share",
                    "Own core"], rows)

    def uncore(self):
        if not self.section("10. The 1M/500K inversion and the uncore clock", "uncore"):
            return
        df, rows = self.s.get("uncore").query("period > 0"), []
        for c, g in df.groupby("period"):
            rows.append([num(c)] + [f for u in ("pinned", "auto") for f in (
                self.ci(g[g.uncore == u], "slowdown"), pct(g[g.uncore == u].ipc_loss.mean()))])
        self.table(["Period", "Slowdown, pinned", "IPC loss, pinned", "Slowdown, auto",
                    "IPC loss, auto"], rows)
        for u in ("pinned", "auto"):
            m = df[df.uncore == u].groupby("period").slowdown.mean().sort_index()
            bad = [f"{num(a)} < {num(b)}" for a, b in zip(m.index, m.index[1:]) if m[a] < m[b]]
            self.add(f"- {u}: " + (f"shorter period cheaper at {', '.join(bad)}" if bad
                                   else "cost falls steadily with the period"))

    def frame_offset(self):
        """Frames perf records beyond synth's DEPTH argument (main, libc...)."""
        if self.base:
            return self.base.frame_offset()
        df = self.s.get("stopwatch")
        if df.empty or df.mean_depth.notna().sum() == 0:
            return 3.0
        return float((df.mean_depth - df.depth).mean())

    def heldout(self):
        if not self.section("11. Predicting programs the model never saw", "heldout"):
            return
        if not self.model:
            self.add("*Needs the model (`rate` and `depth`).*")
            return
        df = self.s.get("heldout").query("period > 0")
        if "stolen" not in df:
            self.add("*These runs were made without counters; re-run `heldout`.*")
            return
        current = {w.name for w in EXPERIMENTS["heldout"].workloads}
        rows, errs, rel, got_all, old = [], [], [], [], {"err": [], "got": []}
        off = self.frame_offset()
        for (w, c), g in df.groupby(["workload", "period"]):
            depth = max(0.0, g.mean_depth.mean() - off)
            pred = self.model.stolen(depth, period=c, rate=self.rate(w))
            got = g.stolen.mean()
            if w in current:
                errs.append(abs(pred - got))
                got_all.append(got)
                rel.append(abs(pred / got - 1))
            else:  # replaced (see experiments.py); shown, not counted
                old["err"].append(abs(pred - got))
                old["got"].append(got)
            name = w if w in current else f"{w} (replaced)"
            rows.append([name, num(c), num(depth, 1), self.ci(g, "slowdown"), self.ci(g, "stolen"),
                         pct(pred), pct(pred - got), pct(pred / got - 1, 1)])
        self.table(["Program", "Period", "Stack depth (frames)", "Slowdown", "CPU taken",
                    "Predicted", "Error (points)", "Relative error"], rows)
        # Headline: error weighted by size. A plain mean of relative errors is
        # dominated by the longest period, where the CPU taken (~0.5%) is about
        # one block's noise, so a tiny absolute miss reads as hundreds of percent.
        self.add(f"Prediction error, weighted by size: **{pct(np.sum(errs) / np.sum(got_all), 1)}** "
                 f"(total error / total CPU taken). Mean error: {pct(np.mean(errs))} points; "
                 f"unweighted mean relative error: {pct(np.mean(rel), 1)}, dominated by the cells "
                 "with the least CPU taken. "
                 "*Slowdown* also includes cache pollution, which the model does not predict. "
                 "These programs are built without frame pointers, so perf records only a few "
                 "frames: they test the per-sample cost, not the cost per frame.")
        if old["got"]:
            all_err, all_got = np.sum(errs) + np.sum(old["err"]), np.sum(got_all) + np.sum(old["got"])
            self.add("", "*(replaced)*: the first `xz` runs took 1.6 s, and at 2M measured less CPU "
                     "taken than any program can lose per sample; `xz_long` (the same work, four "
                     "times over) replaced them after the main run. Counting the replaced rows too, "
                     f"the weighted error is {pct(all_err / all_got, 1)}.")

    def services(self):
        if not self.section("12. Real services", "services"):
            return
        df = self.s.get("services")
        off, rows, queue, power, split = self.frame_offset(), [], [], [], []
        raw = self.s.raw["services"]
        for svc in SERVICES:
            d = df[df.workload == svc]
            if d.empty:
                continue
            frames = d.mean_depth.mean() - off
            cpus = SERVICE_CPUS.get(svc, 2)
            base = raw[(raw.workload == svc) & (raw.load == "sat") & (raw.config == "none")]
            # Busy CPUs at saturation: if low, the generator is the bottleneck
            busy = (base.cpu_s / base.requests * base.rps).mean() / cpus
            for cfg in ("perf_99", "perf_999", "perf_4999", "bpftrace_99"):
                g = d[d.config == cfg]
                sat = g[g.load == "sat"]
                if sat.empty:
                    continue
                pred = math.nan
                if self.model and np.isfinite(frames) and cfg.startswith("perf"):
                    hz, r = float(sat.freq.iloc[0]), self.rate(svc)
                    pred = (self.model.stolen(max(frames, 0), freq=hz, rate=r) if np.isfinite(r)
                            else self.model.bounds(max(frames, 0), hz)[1])
                hi = g[g.load == "80"]
                counted = sat.dropna(subset=["loss_user"]) if "loss_user" in sat else sat.iloc[:0]
                if not counted.empty:
                    split.append([svc, cfg, self.ci(counted, "throughput_loss"),
                                  self.ci(counted, "loss_user"), self.ci(counted, "loss_kernel"),
                                  self.ci(counted, "loss_uncounted"), pct(pred),
                                  self.ci(counted, "ipc_loss"), self.ci(counted, "instr_increase")])
                fixed = []
                if self.fixed is not None:  # perf_* run in frequency mode
                    fixed = [pct(pred + self.fixed if cfg.startswith("perf") else math.nan)]
                rows.append([svc, cfg, self.ci(sat, "throughput_loss"), pct(pred), *fixed,
                             self.ci(sat, "cpu_increase"),
                             "n/a" if hi.empty else self.ci(hi, "lat_p50_ratio", lambda v: num(v, 3)),
                             "n/a" if hi.empty else self.ci(hi, "lat_p99_ratio", lambda v: num(v, 3))])
                if cfg.endswith("_99"):
                    p, _ = S.tost(sat.throughput_loss, sat.boot_id, MARGIN["service"])
                    self.check(f"{svc}: {cfg} costs < 1% throughput", p, pct(sat.throughput_loss.mean()))
                for load in ("50", "80"):
                    lo = g[g.load == load]
                    if cfg == "perf_4999" and not lo.empty:
                        loss = float(np.clip(sat.throughput_loss.mean(), 0, 0.95))
                        queue.append([svc, f"{load}%", self.ci(lo, "lat_mean_ratio", lambda v: num(v, 3)),
                                      *self._queue(svc, load, loss)])
            placebo = d[(d.config == "none2") & (d.load == "sat")].throughput_loss
            power.append([svc, pct(busy, 0) + ("" if not busy < 0.8 else " **(generator-bound?)**"),
                          pct(placebo.std()), num(S.blocks_needed(placebo.std(), MARGIN["service"]))])
        self.add("*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios "
                 "are at 80% of capacity, from intended arrival times (1 = no change).", "")
        if self.fixed is not None:
            self.add("*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode "
                     f"({pct(self.fixed, 3)} of each CPU, section 14; exploratory).", "")
        self.table(["Service", "Profiler", "Throughput loss", "Predicted"]
                   + (["Predicted + fixed"] if self.fixed is not None else [])
                   + ["CPU per request", "p50 ratio", "p99 ratio"], rows)
        if split:
            self.add("**Where the throughput goes.** Shares of the service CPUs at saturation, from "
                     "counters on those CPUs in every run. *Slower service code*: user cycles beyond "
                     "what the work needed without a profiler. *Extra kernel work*: kernel cycles "
                     "the counters saw, the interrupt handler's counted part included. *Uncounted*: "
                     "cycles no counter saw, mostly the handler's blind spot (idle time would land "
                     "here too). The three add up to the loss in the first column. The model "
                     "predicts the handler's time (kernel + uncounted) but not slower service code. "
                     "*Instructions per request*: if this rises, the service did more work rather "
                     "than the same work more slowly.", "")
            self.table(["Service", "Profiler", "Throughput loss", "Slower service code",
                        "Extra kernel work", "Uncounted", "Predicted", "IPC loss",
                        "Instructions per request"], split)
        self.add("**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose "
                 "capacity shrinks by the measured throughput loss. " + self.QUEUE_NOTE, "")
        self.table(["Service", "Load", "Measured ratio", *self.QUEUE_COLUMNS], queue)
        self.add("**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. "
                 "`Blocks` is how many are needed for an 80% chance of confirming < 1% if the true "
                 "cost is 0.", "")
        self.table(["Service", "Busy", "Placebo SD", "Blocks"], power)

    QUEUE_COLUMNS = ("True load", "M/M/c", "Service-time SCV", "M/G/c")
    QUEUE_NOTE = ("*True load*: the offered rate over the mean saturated throughput of the unprofiled runs. "
                  "The nominal load divides by one calibration run instead, which can be off. *M/M/c* "
                  "assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation "
                  "(exploratory): it uses the squared coefficient of variation (SCV) of the service time, "
                  "estimated from unprofiled latencies at the lowest load.")

    def true_load(self, svc, load):
        """Offered rate / mean saturated throughput without a profiler; nominal if unknown."""
        sat, offered = [], []
        for e in ("services", "loadcurve"):
            df = self.s.raw.get(e)
            if df is None:
                continue
            b = df[(df.valid == 1) & (df.workload == svc) & df.config.isin(["none", "none2"])]
            sat += list(b[b.load == "sat"].rps.dropna())
            offered += list(b[b.load == str(load)].offered_rps.dropna())
        return float(np.mean(offered) / np.mean(sat)) if sat and offered else int(load) / 100

    def service_scv(self, svc):
        """Squared coefficient of variation of the service time, from unprofiled runs at the
        lowest load, where requests hardly queue. The recorded SD if there is one; older data
        have only quantiles, from which a lognormal gives it. NaN if there are no such runs."""
        parts = [df[(df.valid == 1) & (df.workload == svc) & df.config.isin(["none", "none2"])
                    & (df.load != "sat")]
                 for e, df in self.s.raw.items() if e in ("services", "loadcurve")]
        parts = [p for p in parts if len(p)]
        if not parts:
            return math.nan
        low = str(min(int(v) for p in parts for v in p.load))
        v = []
        for p in parts:
            for _, row in p[p.load == low].iterrows():
                sd = row.get("lat_sd_ms", math.nan)
                v.append((sd / row.lat_mean_ms) ** 2 if np.isfinite(sd)
                         else M.lognormal_scv(row.lat_p50_ms, row.lat_p90_ms))
        return float(np.median(v))

    def _queue(self, svc, load, loss):
        """Table cells: true load, M/M/c, SCV and M/G/c predictions of the mean-latency ratio."""
        if not np.isfinite(loss):
            return ["n/a"] * 4
        loss, cpus = float(np.clip(loss, 0, 0.95)), SERVICE_CPUS.get(svc, 2)
        rho, scv = self.true_load(svc, load), self.service_scv(svc)
        return [pct(rho, 1), num(M.latency_inflation(loss, rho, cpus), 3), num(scv, 2),
                num(M.latency_inflation(loss, rho, cpus, scv), 3) if np.isfinite(scv) else "n/a"]

    def replicate(self):
        if not self.section("13. Across reboots, without mitigations, and without GHES", "replicate"):
            return
        self.add("*default*: as shipped. *mitigations-off*: CPU security mitigations disabled. "
                 "*ghes-off*: the platform GHES NMI handler disabled (`ghes.disable=1`). It polls "
                 "for hardware errors reported by the platform, and on our server it runs on every "
                 "NMI, adding 1.5-2 us per sample.", "")
        df, rows = self.s.get("replicate"), []
        for (w, c, v), x in df[df.config != "none2"].groupby(["workload", "config", "variant"]):
            rows.append([w, c, v, x.boot_id.nunique(), self.ci(x, "slowdown"), num(x.k.mean()),
                         num(x.x.mean())])
        self.table(["Workload", "Config", "Boot variant", "Boots", "Slowdown", "k", "x"], rows)
        g = df[(df.config == "c100K") & (df.workload == REF.name) & (df.variant == DEFAULT)]
        if g.boot_id.nunique() > 1:
            means = g.groupby("boot_id").slowdown.mean()
            self.add(f"Between-boot SD of the slowdown at c100K: {pct(means.std(), 3)}; within-boot: "
                     f"{pct(g.groupby('boot_id').slowdown.std().mean(), 3)}.")
        a = df[(df.config == "attach") & (df.variant == DEFAULT)]
        if not a.empty:
            self.add(f"Cost of an attached profiler that never samples: {self.ci(a, 'slowdown')}.")

    # -- follow-ups to the main run (exploratory) ------------------------------

    FREQ_PAIRS = (("perf_99", "c21M"), ("perf_999", "c2100K"), ("perf_4999", "c420K"))

    def _freq_estimates(self):
        """Per group: CPU taken by -F beyond what its samples cost at a fixed period.

        For each -F rate, the matched fixed-period run of the same group gives
        the cost per sample; scaled to the -F run's sample rate, the remainder is
        the fixed part. -F 10 takes so few samples that it is nearly all fixed.
        """
        return addendum.beyond(self.s.get("freqmode"), self.FREQ_PAIRS + (("perf_10", "c21M"),))

    def _fixed_cost(self):
        est = self._freq_estimates().get("perf_10")
        return None if est is None else float(np.mean(est[0]))

    def freqmode(self):
        if not self.section("14. The fixed cost of perf's frequency mode (exploratory)", "freqmode"):
            return
        self.add("Added after the main run, whose services lost 0.5-1.2% at 99 Hz against "
                 "0.1% predicted. `-F` asks the kernel to keep a sample rate, so it re-tunes the "
                 "period as it runs; `-c` keeps a fixed period. Each `-F` rate is paired with the "
                 "fixed period giving about the same samples/s.", "")
        df, rows = self.s.get("freqmode"), []
        for cfg, g in df.groupby("config"):
            if cfg == "none2":
                continue
            g = g.assign(share=g.uncounted / g.stolen)
            mode = f"-F {int(g.freq.iloc[0])}" if g.freq.notna().all() else f"-c {num(g.period.iloc[0])}"
            rows.append([mode, num(g.hz.mean()), self.ci(g, "stolen", lambda v: pct(v, 3)),
                         num(g.cost.mean()), pct(g.share.mean(), 0)])
        order = lambda r: (not r[0].startswith("-F"), -float(r[1].replace(",", "").replace("n/a", "0")))  # noqa: E731
        self.table(["Mode", "Samples/s", "CPU taken", "Cycles per sample", "Uncounted share"],
                   sorted(rows, key=order))
        est, rows = self._freq_estimates(), []
        for f, (v, boots) in est.items():
            m, lo, hi = S.ci(v, boots)
            rows.append([f"-F {f.split('_')[1]}", f"{pct(m, 3)} [{pct(lo, 3)}, {pct(hi, 3)}]", len(v)])
        self.add("**CPU taken beyond the samples.** `-F` run minus its fixed-period partner of the "
                 "same group, scaled to the `-F` run's sample rate. If `-F` costs only its samples, "
                 "this is 0; a fixed cost shows as the same value at every rate.", "")
        self.table(["Mode", "Beyond the samples", "Groups"], rows)
        if self.fixed is not None:
            self.add(f"Fixed cost of `-F`, from `-F 10`: **{pct(self.fixed, 3)}** of the CPU. "
                     "Section 12 adds it to the services' predictions.")

    def gaps(self):
        """Runs with too few samples: did sampling pause, or start late / end early?"""
        parts = [df.assign(experiment=n) for n, df in self.s.raw.items()
                 if EXPERIMENTS[n].kind == "window" and "span_s" in df]
        if not parts:
            return
        import pandas as pd
        df = pd.concat(parts)
        df = df[(df.tool == "perf") & df.span_s.notna() & df.rec_s.notna()]
        if not self.section("15. Runs that recorded too few samples (exploratory)", "gaps") or df.empty:
            return
        df = df.assign(cover=df.span_s / df.rec_s, gap=df.max_gap_s / df.rec_s,
                       gap_pos=df.gap_at_s / df.rec_s)
        # A pause: one gap longer than a tenth of the run. A short span with no
        # long gap: sampling began late or ended early.
        df["kind"] = np.select([df.gap > 0.1, df.cover < 0.9], ["paused", "late start or early end"],
                               "ran throughout")
        rows = []
        for (valid, kind), g in df.groupby(["valid", "kind"]):
            rows.append(["valid" if valid == 1 else "**rejected**", kind, len(g),
                         num(g.sample_ratio.median(), 2), pct(g.cover.median(), 0),
                         num(g.max_gap_s.median(), 3), pct(g.gap_pos.median(), 0)])
        self.add("Every profiled window records when its samples ran: from the first to the last "
                 "(as a share of the time perf was enabled) and its longest gap. All experiments "
                 "with these columns are pooled; `gaps` repeats the shortest periods of `rate`.", "")
        self.table(["Run", "Pattern", "Runs", "Sample ratio (median)", "Span / enabled time",
                    "Longest gap (s)", "Gap starts at"], rows)
        bad = df[df.valid == 0]
        if len(bad):
            share = bad.groupby("config").size() / df.groupby("config").size()
            self.add("Rejected share by period: " + ", ".join(
                f"{c} {pct(v, 1)}" for c, v in share.dropna().sort_values(ascending=False).items()))
        addendum.diagnostics(self, df)

    def loadcurve(self):
        if not self.section("16. Latency across load (exploratory)", "loadcurve"):
            return
        sat = self.s.get("services", load="sat", config="perf_4999")
        parts = [self.s.get("services", config="perf_4999"), self.s.get("loadcurve", config="perf_4999")]
        import pandas as pd
        df = pd.concat([p for p in parts if not p.empty])
        df = df[df.load != "sat"]
        rows = []
        for svc in SERVICES:
            loss = sat[sat.workload == svc].throughput_loss.mean() if not sat.empty else math.nan
            for load, g in sorted(df[df.workload == svc].groupby("load"), key=lambda kv: int(kv[0])):
                rows.append([svc, f"{load}%", self.ci(g, "lat_mean_ratio", lambda v: num(v, 3)),
                             *self._queue(svc, load, loss), self.ci(g, "lat_p99_ratio", lambda v: num(v, 3)), len(g)])
        self.add("Mean latency at 4,999 Hz over unprofiled, at each load, against the queues "
                 "of section 12 (capacity shrunk by the measured saturation loss). 50% and 80% come "
                 "from `services`, the rest from `loadcurve`.", "")
        self.table(["Service", "Load", "Mean latency ratio", *self.QUEUE_COLUMNS, "p99 ratio", "Runs"], rows)

    def confirmatory(self):
        self.add("", "## Confirmatory checks (Holm-corrected)", "",
                 "Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to "
                 "lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the "
                 "estimate and interval in its section.", "")
        sig = S.holm([p for _, p, _ in self.checks])
        self.table(["Check", "Estimate", "p", "Verdict"],
                   [[label, est, f"{p:.2g}", "**Confirmed**" if ok else "Not confirmed"]
                    for (label, p, est), ok in zip(self.checks, sig)])

    def build(self):
        if not self.s.raw:
            raise SystemExit(f"no data in {self.s.dir}")
        self.fit_model()
        self.fixed = self._fixed_cost()
        if self.base:
            self.base.fit_model(write=False)
            if not self.base.model:
                raise SystemExit(f"{self.base.s.dir} has no `rate` and `depth` data to fit the model on")
            self.model, self.points = self.base.model, self.base.points
            self.fixed = self.base._fixed_cost() if self.fixed is None else self.fixed
            self.s.rates = {**self.base.s.rates, **self.s.rates}
        self.add(f"# Report: {self.s.dir.name}", "")
        if self.s.simulated:
            self.add("> **SIMULATED DATA.** For testing the pipeline. Not results.", "")
        follow = [self.freqmode, self.gaps, self.loadcurve]
        if not any(n in self.s.raw for n in ("freqmode", "gaps", "loadcurve")):
            follow = []  # a session without the follow-ups gets no empty sections for them
        if self.base:
            self.add("Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from "
                     f"session `{self.base.s.dir.name}`.", "")
        core = (self.blind_spot, self.stopwatch, self.scaling, self.selfsample, self.depth, self.memory,
                self.callgraph, self.mechanism, self.uncore, self.heldout, self.services, self.replicate)
        if set(self.s.raw) <= {*ADDENDUM, "gaps"}:
            core = ()  # a session for the addendum alone: no page of empty sections
            follow = [self.gaps] if "gaps" in self.s.raw else []
        added = [lambda f=f: f(self) for e, f in addendum.SECTIONS.items()
                 if e in self.s.raw or e in self.skipped]
        for part in (self.quality, self.placebo, *core, *follow, *added, self.confirmatory):
            part()
        path = self.s.dir / "report.md"
        path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")
        from .figures import draw
        draw(self)
        return path
