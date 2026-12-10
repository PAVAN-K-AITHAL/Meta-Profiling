"""Turns a session into report.md, model.json and figures/.

One section per reviewer concern. A confirmatory check states its margin, which
is fixed here and in README.md before the data are collected; all confirmatory
p-values are corrected together (Holm).
"""
import json
import math

import numpy as np

from ..experiments import DEEP, REF, SERVICES
from . import model as M
from . import stats as S
from .data import Session

# Equivalence margins. Changing one after seeing the data invalidates the test.
MARGIN = {
    "handler": 0.10,      # handler time vs uncounted time, relative
    "stopwatch": 0.005,   # counter vs clock slowdown, absolute
    "ruler": 0.005,       # slowdown caused by the ruler
    "timer": 0.05,        # uncounted share for timer-driven profilers
    "memory": 0.10,       # cost per sample vs the 1 MB workload, relative
    "service": 0.01,      # throughput lost at 99 Hz
}
FIT_MAX_PERIOD = 5_000_000  # below ~400 samples/s, per-sample cost is mostly noise
SERVICE_CPUS = {"redis": 1}  # single-threaded; the others use both service CPUs


def pct(v, digits=2):
    return "n/a" if v is None or not np.isfinite(v) else f"{100 * v:.{digits}f}%"


def num(v, digits=0):
    return "n/a" if v is None or not np.isfinite(v) else f"{v:,.{digits}f}"


class Report:
    def __init__(self, path):
        self.s = Session(path)
        self.lines, self.checks, self.model = [], [], None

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
        if missing:
            self.add(f"*Not run yet: `{'`, `'.join(missing)}`.*")
        return not missing

    @staticmethod
    def ci(df, col, fmt=pct):
        m, lo, hi = S.ci(df[col], df.boot_id)
        return f"{fmt(m)} [{fmt(lo)}, {fmt(hi)}]"

    def check(self, label, p, estimate):
        self.checks.append((label, p, estimate))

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
                rows.append([f"`{name}`", label, pct(m, 3), f"[{pct(lo, 3)}, {pct(hi, 3)}]",
                             "yes" if lo <= 0 <= hi else "**no**", pct(d[col].std(), 3), len(d)])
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
        self.add("*Uncounted*: cycles missing from every counter on the profiled CPU. *Handler*: "
                 "time in perf's NMI handler by the kernel clock. If the claim holds, they agree.", "")
        rows = []
        df = self.s.get("nmi")
        for (w, c), d in df[df.handler.notna()].groupby(["workload", "config"]):
            d = d.assign(rel=d.handler / d.uncounted - 1)
            p, n = S.tost(d.rel, d.boot_id, MARGIN["handler"])
            rows.append([w, c, self.ci(d, "uncounted"), self.ci(d, "handler"),
                         self.ci(d, "rel"), num(d.nmi_other_ns_mean.mean()),
                         num(d.irq_work_per_nmi.mean(), 2)])
            self.check(f"Handler time = uncounted time ({w}, {c})", p, f"differs by {pct(d.rel.mean(), 1)}")
        self.table(["Workload", "Config", "Uncounted", "Handler", "Relative difference",
                    "Other NMI handlers (ns)", "irq_work per NMI"], rows)
        a, b = (df[df.config == c].slowdown.mean() for c in ("c100K_traced", "c100K"))
        self.add(f"Tracing itself changes the slowdown by {pct(a - b, 3)}.", "")

    def stopwatch(self):
        if not self.section("3. Do the counters agree with a plain clock?", "stopwatch"):
            return
        rows = []
        pool = ("rate", "replicate", "nmi")
        for w in (REF.name, DEEP.name):
            for c in ("c20M", "c2M", "c1M", "c500K", "c100K"):
                sw = self.s.get("stopwatch", workload=w, config=c)
                cw = [self.s.get(e, workload=w, config=c, mitigations="on") for e in pool]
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

    def fit_model(self):
        """Fit on the sweep and the depth experiment; everything else is a test."""
        pts = []
        for exp, sub in (("rate", self.s.get("rate", workload=REF.name)),
                         ("depth", self.s.get("depth", pad=0, config="c100K"))):
            if sub.empty:
                continue
            for (c, d), g in sub.groupby(["period", "depth"]):
                if c <= FIT_MAX_PERIOD:
                    pts.append(dict(period=c, depth=d, k=g.k.mean(), x=g.x.mean(),
                                    stolen=g.stolen.mean(), exp=exp))
        if len(pts) < 6 or len({p["period"] for p in pts}) < 4 or len({p["depth"] for p in pts}) < 3:
            return
        ghz = float(self.s.get("rate").ghz.mean())
        self.points, self.model = pts, M.fit(pts, ghz)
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
                pred = self.model.stolen(d.depth.iloc[0], period=c) if self.model else math.nan
                rows.append([cfg, num(d.hz.mean()), self.ci(d, "slowdown"), self.ci(d, "stolen"),
                             pct(pred), pct(d.ipc_loss.mean()), pct(d.tool_core.mean()),
                             num(d.k.mean()), num(d.x.mean())])
            self.table(["Period", "Samples/s", "Slowdown", "CPU taken", "Predicted",
                        "IPC loss", "Profiler's own core", "k", "x"], rows)
        if not self.model:
            self.add("*The model needs `rate` and `depth`.*")
            return
        m = self.model
        self.add("**Fitted model** (cycles, per sample)", "",
                 f"- k = {m.k0:,.0f} + {m.k1:,.0f} g(c), x = {m.x0:,.0f} + {m.x1:,.0f} g(c) "
                 f"+ {m.m:.1f} per frame, g(c) = c / (c + {m.h:,.0f})", "",
                 "**Leave-one-out prediction error.** The proposed model must beat all others:", "")
        cv = M.cross_validate(self.points, m.ghz)
        self.table(["Model", "Mean relative error", "Mean absolute error (points)"],
                   [[n, f"{a:.1f}%", f"{b:.2f}"] for n, (a, b) in cv.items()])
        own = cv["proposed (warm/cold)"][0]
        passed = own <= 10 and own == min(a for a, _ in cv.values())
        self.add(f"Decision rule (error at most 10% and the lowest): **{'met' if passed else 'NOT met'}**.")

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
        df, rows = self.s.get("memory", config="c100K"), []
        for w, g in df.groupby("workload", sort=False):
            g = g.copy()
            ref = df[(df.workload == f"chase_d{int(g.depth.iloc[0])}_1024k")].cost.mean()
            g["rel"] = g.cost / ref - 1
            rows.append([w, self.ci(g, "slowdown"), num(g.cost.mean()), pct(g.ipc_loss.mean()),
                         self.ci(g, "rel")])
            if g["mode"].iloc[0] == "chase" and g.kb.iloc[0] != 1024:
                p, _ = S.tost(g.rel, g.boot_id, MARGIN["memory"])
                self.check(f"Per-sample cost as at 1 MB ({w})", p, pct(g.rel.mean(), 1))
        self.table(["Workload", "Slowdown", "Cycles per sample", "IPC loss", "Cost vs 1 MB"],
                   sorted(rows))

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

    def _frame_offset(self):
        """Frames perf records beyond synth's DEPTH argument (main, libc...)."""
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
        rows, errs = [], []
        off = self._frame_offset()
        for (w, c), g in self.s.get("heldout").query("period > 0").groupby(["workload", "period"]):
            depth = max(0.0, g.mean_depth.mean() - off)
            pred = self.model.stolen(depth, period=c)
            got = g.slowdown.mean()
            errs.append(abs(pred - got))
            rows.append([w, num(c), num(depth, 1), self.ci(g, "slowdown"), pct(pred), pct(pred - got)])
        self.table(["Program", "Period", "Mean stack depth", "Measured slowdown",
                    "Predicted CPU taken", "Error (points)"], rows)
        self.add(f"Mean absolute error: **{pct(np.mean(errs))}**. The model predicts CPU time taken; "
                 "cache pollution comes on top, so a small underestimate is expected.")

    def services(self):
        if not self.section("12. Real services", "services"):
            return
        df = self.s.get("services")
        off, rows, queue, power = self._frame_offset(), [], [], []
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
                    pred = self.model.stolen(max(frames, 0), freq=float(sat.freq.iloc[0]))
                hi = g[g.load == "80"]
                rows.append([svc, cfg, self.ci(sat, "throughput_loss"), pct(pred),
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
                                      num(M.latency_inflation(loss, int(load) / 100, cpus), 3)])
            placebo = d[(d.config == "none2") & (d.load == "sat")].throughput_loss
            power.append([svc, pct(busy, 0) + ("" if not busy < 0.8 else " **(generator-bound?)**"),
                          pct(placebo.std()), num(S.blocks_needed(placebo.std(), MARGIN["service"]))])
        self.add("*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios "
                 "are at 80% of capacity, from intended arrival times (1 = no change).", "")
        self.table(["Service", "Profiler", "Throughput loss", "Predicted", "CPU per request",
                    "p50 ratio", "p99 ratio"], rows)
        self.add("**From CPU time to latency.** Mean latency at 4,999 Hz, against an M/M/c queue whose "
                 "capacity shrinks by the measured throughput loss:", "")
        self.table(["Service", "Load", "Measured ratio", "Predicted ratio"], queue)
        self.add("**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. "
                 "`Blocks` is how many are needed for an 80% chance of confirming < 1% if the true "
                 "cost is 0.", "")
        self.table(["Service", "Busy", "Placebo SD", "Blocks"], power)

    def replicate(self):
        if not self.section("13. Across reboots, and without security mitigations", "replicate"):
            return
        df, rows = self.s.get("replicate"), []
        for (w, c), g in df[df.config != "none2"].groupby(["workload", "config"]):
            cells = []
            for mit in ("on", "off"):
                x = g[g.mitigations == mit]
                cells += [x.boot_id.nunique(), self.ci(x, "slowdown") if len(x) else "n/a",
                          num(x.k.mean()) if len(x) else "n/a", num(x.x.mean()) if len(x) else "n/a"]
            rows.append([w, c, *cells])
        self.table(["Workload", "Config", "Boots (on)", "Slowdown (on)", "k", "x",
                    "Boots (off)", "Slowdown (off)", "k", "x"], rows)
        g = df[(df.config == "c100K") & (df.workload == REF.name) & (df.mitigations == "on")]
        if g.boot_id.nunique() > 1:
            means = g.groupby("boot_id").slowdown.mean()
            self.add(f"Between-boot SD of the slowdown at c100K: {pct(means.std(), 3)}; within-boot: "
                     f"{pct(g.groupby('boot_id').slowdown.std().mean(), 3)}.")
        a = df[(df.config == "attach") & (df.mitigations == "on")]
        if not a.empty:
            self.add(f"Cost of an attached profiler that never samples: {self.ci(a, 'slowdown')}.")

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
        self.add(f"# Report: {self.s.dir.name}", "")
        if self.s.simulated:
            self.add("> **SIMULATED DATA.** For testing the pipeline. Not results.", "")
        for part in (self.quality, self.placebo, self.blind_spot, self.stopwatch, self.scaling,
                     self.selfsample, self.depth, self.memory, self.callgraph, self.mechanism,
                     self.uncore, self.heldout, self.services, self.replicate, self.confirmatory):
            part()
        path = self.s.dir / "report.md"
        path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")
        from .figures import draw
        draw(self)
        return path
