"""Report sections of the second addendum (ANALYSIS_PLAN_ADDENDUM.md).

Each function takes the Report and adds one section. Everything is exploratory
except the four checks of `heldout_fp`.
"""
import math

import numpy as np

from ..experiments import HELDOUT_FP, SERVICES
from . import stats as S

KINDS = ("default", "ghes-off", "mitigations-off")
TICK_PAIRS = (("perf_10", "c210M"), ("perf_99", "c21M"), ("perf_999", "c2100K"))


def beyond(df, pairs):
    """Per group: CPU taken by -F beyond what its samples cost at a fixed period.

    For each -F run, the matched fixed-period run of the same group gives the
    cost per sample; scaled to the -F run's sample rate, the rest is fixed.
    -> {-F config: (values, boots)}
    """
    if df.empty:
        return {}
    by = df.pivot_table(index=["gid", "boot_id"], columns="config", values=["stolen", "hz"])
    out = {}
    for f, c in pairs:
        if ("stolen", f) in by and ("stolen", c) in by:
            est = (by["stolen", f] - by["stolen", c] * by["hz", f] / by["hz", c]).dropna()
            if len(est):
                out[f] = (est.values, est.index.get_level_values("boot_id"))
    return out


def _interval(m, lo, hi, fmt):
    return f"{fmt(m)} [{fmt(lo)}, {fmt(hi)}]"


# -- 17. GHES and mitigations -------------------------------------------------

def mitigations(r):
    from .report import num, pct
    if not r.section("17. What GHES and security mitigations add to each sample (exploratory)",
                     "mitigations"):
        return
    df = r.s.get("mitigations")
    df = df[df.config != "none2"]
    boots = df.groupby("variant").boot_id.nunique()
    r.add("The same two programs on boots of three kinds: as shipped, GHES off (`ghes.disable=1`) and "
          "CPU security mitigations off (`mitigations=off`). k is counted, x uncounted, in cycles per "
          "sample. Boots: " + ", ".join(f"{k} {n}" for k, n in boots.items()) + ". Intervals resample "
          f"boots, then blocks (at least {S.MIN_BOOTS} boots of a kind are needed; with fewer they "
          "cover one boot's noise only).", "")
    rows, diffs = [], []
    for (w, c), cell in df.groupby(["workload", "config"]):
        base = cell[cell.variant == "default"]
        for v, g in sorted(cell.groupby("variant"), key=lambda kv: (kv[0] != "default", kv[0])):
            rows.append([w, c, v, r.ci(g, "k", num), r.ci(g, "x", num), r.ci(g, "stolen")])
            if v != "default" and len(base):
                d = [S.ci_diff(g[col], g.boot_id, base[col], base.boot_id) for col in ("k", "x")]
                diffs.append([w, c, v] + [_interval(*i, num) for i in d]
                             + [pct((d[0][0] + d[1][0]) / base.cost.mean(), 1)])
    r.table(["Workload", "Config", "Boot kind", "k", "x", "CPU taken"], rows)
    if diffs:
        r.add("**Difference from the boots as shipped** (negative: cheaper)", "")
        r.table(["Workload", "Config", "Boot kind", "Change in k", "Change in x",
                 "Change in cost per sample"], diffs)
    t = df[df.nmi_ns_mean.notna()]
    if len(t):
        t = t.assign(outside=t.x / t.ghz - t.nmi_ns_mean)
        r.add("**Inside and outside the handler** (ns per sample). *Handler*: time in perf's NMI handler by "
              "the kernel clock. *Uncounted minus handler*: uncounted time that is not inside it "
              "(negative: part of the handler is counted). "
              "*Other NMI handlers* includes the platform's GHES handler.", "")
        r.table(["Workload", "Boot kind", "Handler", "Uncounted minus handler", "Other NMI handlers"],
                [[w, v, r.ci(g, "nmi_ns_mean", num), r.ci(g, "outside", num),
                  r.ci(g, "nmi_other_ns_mean", num)]
                 for (w, v), g in t.groupby(["workload", "variant"])])


# -- 18. Context switches and the services' gap -------------------------------

def scope_cells(r):
    """One dict per service, rate and scope: loss, prediction, gap, switches/s per CPU."""
    from .report import SERVICE_CPUS
    df, out = r.s.get("scope"), []
    if df.empty:
        return out
    raw = r.s.raw["scope"]
    for svc in SERVICES:
        d = df[df.workload == svc]
        if d.empty:
            continue
        cpus = SERVICE_CPUS.get(svc, 2)
        base = raw[(raw.workload == svc) & (raw.config == "none") & (raw.valid == 1)]
        frames = d.mean_depth.mean() - r.frame_offset()
        for (hz, kind), g in d[d.freq > 0].groupby(["freq", "scope"]):
            pred = math.nan
            if r.model and np.isfinite(frames) and np.isfinite(r.rate(svc)):
                pred = r.model.stolen(max(frames, 0), freq=hz, rate=r.rate(svc)) + (r.fixed or 0)
            out.append(dict(svc=svc, hz=int(hz), scope=kind, g=g, pred=pred, cpus=cpus,
                            loss=g.throughput_loss.mean(), gap=g.throughput_loss.mean() - pred,
                            switches=base.ctx_switches.mean() / cpus))
    return out


def covariate_test(cells):
    """Does a cost per context switch, learned on the other services, explain the gap?

    -> (mean |gap| without it, mean |gap| with it, share of a CPU per switch/s)
    """
    cells = [c for c in cells if np.isfinite(c["gap"]) and np.isfinite(c["switches"])]
    if len({c["svc"] for c in cells}) < 3:
        return None

    def slope(cs):
        s, g = (np.array([c[k] for c in cs]) for k in ("switches", "gap"))
        return float(s @ g / (s @ s))
    with_it = [abs(c["gap"] - slope([o for o in cells if o["svc"] != c["svc"]]) * c["switches"])
               for c in cells]
    return float(np.mean([abs(c["gap"]) for c in cells])), float(np.mean(with_it)), slope(cells)


def scope(r):
    from .report import num, pct
    if not r.section("18. Do context switches explain the services' extra loss? (exploratory)", "scope"):
        return
    cells = scope_cells(r)
    r.add("Each service at saturation, profiled per CPU (`-C`, as in section 12) and per task (`-p`, "
          "children inherited). Per-task events are switched in and out with the task, so if switches "
          "cost something, `-p` should lose more, and most where the service switches most. "
          "*Predicted* is the model plus the fixed cost of `-F`. *Bookkeeping* counts perf's MMAP, COMM, "
          "FORK and EXIT records per run.", "")
    rows = []
    for c in cells:
        g = c["g"]
        rows.append([c["svc"], c["hz"], "-C" if c["scope"] == "cpu" else "-p", r.ci(g, "throughput_loss"),
                     pct(c["pred"]), pct(c["gap"]), num(c["switches"]),
                     num(g.ctx_switches.mean() / c["cpus"]), num(g.migrations.mean(), 1),
                     num((g.side_mmap + g.side_comm + g.side_fork).mean())])
    r.table(["Service", "Hz", "Scope", "Throughput loss", "Predicted", "Gap",
             "Switches/s per CPU, unprofiled", "Switches/s per CPU, profiled", "Migrations/s",
             "Bookkeeping"], rows)
    df, rows = r.s.get("scope"), []
    for (svc, hz), d in df[df.freq > 0].groupby(["workload", "freq"]):
        by = d.pivot_table(index=["gid", "boot_id"], columns="scope", values="throughput_loss").dropna()
        if {"cpu", "task"} <= set(by):
            extra = by["task"] - by["cpu"]
            rows.append([svc, int(hz), _interval(*S.ci(extra, by.index.get_level_values("boot_id")), pct),
                         len(by)])
    r.add("**Per task minus per CPU**, same group (positive: `-p` costs more)", "")
    r.table(["Service", "Hz", "Extra loss", "Groups"], rows)
    if not r.model:
        r.add("*The covariate test needs the model: analyse with `--model SESSION`.*")
        return
    rows = []
    for kind in ("cpu", "task"):
        res = covariate_test([c for c in cells if c["scope"] == kind])
        if res:
            before, after, b = res
            rows.append(["-C" if kind == "cpu" else "-p", pct(before), pct(after),
                         num(b * r.model.ghz * 1e9), "**yes**" if after <= before / 2 else "no"])
    r.add("**Context switches as a covariate.** The gap is modelled as a fixed cost per context switch, "
          "estimated on four services and applied to the fifth. Rule set in the addendum: the covariate "
          "closes the gap if it at least halves the mean absolute gap.", "")
    r.table(["Scope", "Mean gap without it (points)", "With it (points)", "Cycles per switch",
             "Closes the gap"], rows)


# -- 19. The scheduler tick ---------------------------------------------------

def tick(r):
    from .report import num, pct
    if not r.section("19. Is the fixed cost of -F paid at every scheduler tick? (exploratory)", "tick"):
        return
    df, raw = r.s.get("tick"), r.s.raw["tick"]
    raw = raw[raw.valid == 1]
    hz = ", ".join(sorted({str(v).split(".")[0] for v in raw.config_hz.dropna()})) or "unknown"
    r.add(f"CONFIG_HZ: {hz}. Each `-F` run is paired with the fixed period of about the same sample "
          "rate, as in section 14. In the kernel source (6.8), any `-F` event forbids the tick to stop, "
          "so on `nohz-full` boots `-F` is expected to bring the tick back, and its fixed cost to stay "
          "or grow.", "")
    rows = []
    for v, d in df.groupby("variant"):
        for f, (est, boots) in beyond(d, TICK_PAIRS).items():
            rows.append([v, f"-F {f.split('_')[1]}", _interval(*S.ci(est, boots), lambda x: pct(x, 3)),
                         len(np.unique(boots)), len(est)])
    r.add("**Fixed cost of -F** (CPU taken beyond its samples)", "")
    r.table(["Boot kind", "Mode", "Fixed cost", "Boots", "Groups"], rows)
    if raw.timer_irq_hz.notna().any():
        r.add("**Scheduler ticks per second** on the workload's CPU", "")
        pv = raw[~raw.config.str.endswith("_traced")].pivot_table(index="config", columns="variant",
                                                                  values="timer_irq_hz")
        r.table(["Config", *pv.columns], [[c, *(num(x) for x in row)] for c, row in zip(pv.index, pv.values)])
    t = raw[raw.tick_fn_hz.notna()]
    if len(t):
        rows = []
        for (v, c), g in t.groupby(["variant", "config"]):
            share = (g.tick_fn_hz * g.tick_fn_ns * 1e-9).mean()
            rows.append([v, c, num(g.tick_fn_hz.mean()), num(g.tick_fn_ns.mean()),
                         num(g.adjust_fn_hz.mean()), num(g.adjust_fn_ns.mean()), pct(share, 3)])
        r.add("**Time in the tick's perf code**, by the kernel's function profiler (which slows what it "
              "times, so these runs are not used above). *Outer* is the first function of `[tick]` in the "
              "testbed file, *inner* the second; n/a: not traceable on this kernel, usually because the "
              "compiler inlined it. If the last column matches the fixed cost, the tick explains it.", "")
        r.table(["Boot kind", "Config", "Outer calls/s", "ns per call", "Inner calls/s", "ns per call",
                 "CPU in outer"], rows)


# -- 20. Held-out programs with frame pointers --------------------------------

def heldout_fp_cells(r):
    """One dict per program and period; `flat` is the prediction without the per-frame term."""
    df, out = r.s.get("heldout_fp"), []
    if df.empty or "stolen" not in df:
        return out
    for (w, c), g in df[df.period > 0].groupby(["workload", "period"]):
        depth = max(0.0, g.mean_depth.mean() - r.frame_offset())
        pred = flat = math.nan
        if r.model and np.isfinite(r.rate(w)):
            pred, flat = (r.model.stolen(d, period=c, rate=r.rate(w)) for d in (depth, 0))
        out.append(dict(program=w, period=c, depth=depth, g=g, got=g.stolen.mean(), pred=pred, flat=flat))
    return out


def heldout_fp(r):
    from .report import MARGIN, num, pct
    if not r.section("20. Held-out programs with frame pointers", "heldout_fp"):
        return
    cells = heldout_fp_cells(r)
    r.add("The programs of section 11 rebuilt with frame pointers, so perf records their whole stacks and "
          "the per-frame term m is tested on real programs. *Without m*: the same model with the stack "
          "depth set to 0. The check at 100K per program is confirmatory; the rest is exploratory.", "")
    r.table(["Program", "Period", "Stack depth (frames)", "CPU taken", "Predicted", "Relative error",
             "Without m"],
            [[c["program"], num(c["period"]), num(c["depth"], 1), r.ci(c["g"], "stolen"), pct(c["pred"]),
              pct(c["pred"] / c["got"] - 1, 1), pct(c["flat"] / c["got"] - 1, 1)] for c in cells])
    if not r.model:
        r.add("*Predictions need the model: analyse with `--model SESSION`.*")
        return
    got = sum(c["got"] for c in cells)
    err, flat = (sum(abs(c[k] - c["got"]) for c in cells) / got for k in ("pred", "flat"))
    r.add(f"Prediction error, weighted by size: **{pct(err, 1)}**; without the per-frame term "
          f"{pct(flat, 1)}. The larger the difference, the more these programs say about m.")
    for name in HELDOUT_FP:
        for c in cells:
            if c["program"] == name and c["period"] == 100_000 and np.isfinite(c["pred"]):
                rel = c["g"].stolen / c["pred"] - 1
                p, _ = S.tost(rel, c["g"].boot_id, MARGIN["heldout_fp"])
                r.check(f"Model predicts the CPU taken ({name}, 100K)", p, pct(rel.mean(), 1))


# -- 15, continued: diagnostics of the rejected runs --------------------------

def diagnostics(r, df):
    """What the kernel and perf said during the windows of `gaps`."""
    from .report import num, pct
    if "dmesg_too_long" not in df or df.dmesg_too_long.notna().sum() == 0:
        return
    d = df[df.dmesg_too_long.notna()]
    d = d.assign(lowered=d.perf_rate_after.astype(float) < d.perf_rate_before.astype(float),
                 warned=d.dmesg_too_long > 0, wakes_hz=d.wakeups / d.rec_s, own=d.tool_cpu_s / d.rec_s)
    hardened = (d.perf_cpu_pct.astype(float) == 0).all()
    r.add("", "**Diagnostics** (runs since analysis-plan-v1.1). *Warned*: the kernel logged \"interrupt "
              "took too long\" during the window. *Limit lowered*: `perf_event_max_sample_rate` was lower "
              "after it. New kernel messages are kept in `kernel.log`."
              + (" These runs were hardened with `perf_cpu_time_max_percent` = 0, and then the kernel "
                 "neither logs this message nor lowers the limit: both columns must be 0%, and this "
                 "mechanism cannot be why a run stopped." if hardened else ""), "")
    r.table(["Run", "Runs", "Warned", "Limit lowered", "perf_cpu_time_max_percent", "perf record's CPU",
             "Buffer wake-ups/s"],
            [["valid" if v == 1 else "**rejected**", len(g), pct(g.warned.mean(), 0),
              pct(g.lowered.mean(), 0), ", ".join(sorted({num(float(x)) for x in g.perf_cpu_pct.dropna()})),
              pct(g.own.mean()), num(g.wakes_hz.mean(), 1)] for v, g in d.groupby("valid")])


SECTIONS = {"mitigations": mitigations, "scope": scope, "tick": tick, "heldout_fp": heldout_fp}
