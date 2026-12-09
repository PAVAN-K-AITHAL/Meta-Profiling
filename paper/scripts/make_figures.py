#!/usr/bin/env python3
"""Regenerate every figure and number in paper/main.tex from a session.

  python paper/scripts/make_figures.py \
      [meta_profiling_deliverables/results/paper_20261128_232001]

Uses analyze_v2.build_windows, so every metric is defined exactly as in the
session's report.md. Writes paper/figures/*.pdf and paper/figures/numbers.txt
(every statistic quoted in the text, for checking).
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "meta_profiling_deliverables", "common"))
import analyze_v2 as A  # noqa: E402

SESSION = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    ROOT, "meta_profiling_deliverables", "results", "paper_20261128_232001")
OUT = os.path.join(HERE, "..", "figures")
os.makedirs(OUT, exist_ok=True)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Validated categorical order (dataviz palette); text stays in ink colours
BLUE, ORANGE, GREEN, YELLOW, PINK, DKGREEN, PURPLE = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2")
INK, MUTED = "#191919", "#6b6b6b"
plt.rcParams.update({
    "font.size": 7, "axes.labelsize": 7, "xtick.labelsize": 6.5, "ytick.labelsize": 6.5,
    "legend.fontsize": 6.5, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "lines.linewidth": 1.5, "lines.markersize": 4, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
COL_W = 3.45  # inches, IEEE column

NUM = []


def say(*a):
    line = " ".join(str(x) for x in a)
    NUM.append(line)
    print(line)


def ci(x, d=3):
    m, lo, hi = A.boot_ci(x)
    return f"{m:.{d}f} [{lo:.{d}f}, {hi:.{d}f}]"


def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p)
    plt.close(fig)
    say(f"  -> {name}")


# ---------------------------------------------------------------- data
csvs = [os.path.join(SESSION, f) for f in sorted(os.listdir(SESSION))
        if f.endswith(".csv") and not f.startswith(("goapi", "xcheck", "lifecycle"))]
df = A.load(csvs)
w = A.build_windows(df, 5.0)
w = w[~w.invalid]
say(f"Session {os.path.basename(SESSION)}: {len(w)} valid profiled windows from "
    f"{', '.join(os.path.basename(c) for c in csvs)}")
GHZ = (w.window_cycles / 5e9).median()
say(f"Clock (counted u+k cycles in baseline window / 5 s): {GHZ:.4f} GHz")

# ---------------------------------------------------------------- H1
say("\n== H1: perf record -g -c 100K on dummy_workload")
h1 = w[w.hypothesis == "H1"]
own = h1.t_cycles + h1.kernel_added + h1.uncounted
say(f"N = {len(h1)}")
say(f"slowdown % = {ci(h1.slowdown_pct)}")
say(f"time stolen % = {ci(h1.stolen_pct)};  IPC loss % = {ci(h1.ipc_loss_pct)}")
say(f"samples/s = {h1.samples.mean() / 5:.0f}")
say(f"perf record process cycles/window = {h1.t_cycles.mean()/1e6:.2f} M "
    f"({100*h1.t_cycles.mean()/h1.window_cycles.mean():.2f}% of a core by cycles, as in Table I; "
    f"{h1.tool_core_pct.mean():.2f}% by task-clock time)")
say(f"kernel counted on CPU6 = {h1.kernel_added.mean()/1e6:.1f} M; uncounted = {h1.uncounted.mean()/1e6:.1f} M")
say(f"perf own work total = {own.mean()/1e9:.3f} B cycles = {100*own.mean()/h1.window_cycles.mean():.2f}% of a core")
say(f"share seen by old method = {100*h1.t_cycles.mean()/own.mean():.2f}%  "
    f"(underestimate x{own.mean()/h1.t_cycles.mean():.0f})")
unc_share = 100 * h1.uncounted / h1.user_lost
say(f"uncounted share of lost user cycles = {ci(unc_share, 1)}%")
say(f"uncounted share of perf's own work = {100*h1.uncounted.mean()/own.mean():.1f}%")
say(f"cycles lost per sample = {h1.cyc_per_sample.mean():.0f}; perf process cycles/sample = "
    f"{h1.tool_cyc_per_sample.mean():.0f}")
say(f"per-sample cost in us at {GHZ:.2f} GHz = {h1.cyc_per_sample.mean()/GHZ/1e3:.2f} us")
for d in (1.0, 0.5):
    p, lo, hi = A.tost_one_sample(h1.slowdown_pct, d)
    say(f"H4 TOST dummy -c100K delta={d}: p={p:.3g}, 90% CI [{lo:.3f}, {hi:.3f}]")
cv = h1.drop_duplicates(A.KEY_BLOCK).b_instructions_u
say(f"baseline CV instructions:u = {100*cv.std()/cv.mean():.4f}%")
gap = (w.user_lost - w.kernel_added - w.uncounted).abs() / w.window_cycles * 100
say(f"conservation |lost-kernel-uncounted|/window: median {gap.median():.5f}%, max {gap.max():.4f}%")
same = w[(w.workload == "dummy_workload") & (w.config_g == "on") & (w.config_c == 100000)]
for hyp, g in same.groupby("hypothesis"):
    say(f"stability {hyp}: slowdown {g.slowdown_pct.mean():.3f}%  (N={len(g)})")
say(f"total windows (all phases, valid): {len(w)}; excluded {int(A.build_windows(df, 5.0).invalid.sum())}")

# ---------------------------------------------------------------- Fig: cost breakdown (H1W)
say("\n== H1W cross-workload, -g -c 100K")
h1w = w[w.hypothesis == "H1W"].copy()
order = ["dummy_workload", "synth_d1_s1", "synth_d1_s256", "synth_d16_s1", "synth_d64_s1",
         "synth_d120_s1", "synth_d120_s256"]
names = {"dummy_workload": "dummy loop", "synth_d1_s1": "depth 1, 1 MB",
         "synth_d1_s256": "depth 1, 256 MB", "synth_d16_s1": "depth 16, 1 MB",
         "synth_d64_s1": "depth 64, 1 MB", "synth_d120_s1": "depth 120, 1 MB",
         "synth_d120_s256": "depth 120, 256 MB"}
rows = []
for wl in order:
    g = h1w[h1w.workload == wl]
    if g.empty:
        continue
    core = g.window_cycles.mean() / 100
    rows.append(dict(wl=wl, proc=g.t_cycles.mean() / core, kern=g.kernel_added.mean() / core,
                     unc=g.uncounted.mean() / core, ipc=g.ipc_loss_pct.mean(),
                     slow=g.slowdown_pct.mean(), cps=g.cyc_per_sample.mean(),
                     tcs=g.tool_cyc_per_sample.mean(), unc_sh=(100 * g.uncounted / g.user_lost).mean()))
    say(f"{wl:16s} slowdown {g.slowdown_pct.mean():6.2f}%  cyc/sample {g.cyc_per_sample.mean():7.0f}  "
        f"tool cyc/sample {g.tool_cyc_per_sample.mean():6.0f}  uncounted share {rows[-1]['unc_sh']:.1f}%  "
        f"tool core {g.tool_core_pct.mean():.2f}%  IPC loss {g.ipc_loss_pct.mean():.2f}%")
r = pd.DataFrame(rows)
groups = [x.cyc_per_sample.dropna().values for _, x in h1w.groupby("workload")]
H, p = stats.kruskal(*groups)
say(f"Kruskal-Wallis cyc/sample across 7 workloads: H={H:.1f}, p={p:.3g}")
s1 = h1w[(h1w.size_mb == 1) & h1w.depth.notna()]
lr = stats.linregress(s1.depth, s1.cyc_per_sample)
q = stats.t.ppf(0.975, len(s1) - 2)
say(f"depth fit (1 MB): cyc/sample = {lr.intercept:.0f} + {lr.slope:.2f}*depth, slope CI "
    f"[{lr.slope-q*lr.stderr:.2f}, {lr.slope+q*lr.stderr:.2f}], R2={lr.rvalue**2:.4f}, p={lr.pvalue:.3g}, n={len(s1)}")
lt = stats.linregress(s1.depth, s1.tool_cyc_per_sample)
say(f"tool cyc/sample vs depth slope {lt.slope:.2f}, R2={lt.rvalue**2:.4f}")
say(f"per frame in ns: {lr.slope/GHZ:.1f} ns")

fig, ax = plt.subplots(figsize=(COL_W, 2.15))
y = np.arange(len(r))[::-1]
left = np.zeros(len(r))
segs = (("proc", "perf record process (CPU 7)", BLUE), ("kern", "perf kernel work, counted (CPU 6)", ORANGE),
        ("unc", "PMU handler, uncounted (CPU 6)", PURPLE), ("ipc", "workload IPC loss (pollution)", YELLOW))
for key, label, color in segs:
    vals = r[key].clip(lower=0).values
    ax.barh(y, vals, left=left, color=color, label=label, height=0.62,
            edgecolor="white", linewidth=0.8)
    left += vals
ax.set_yticks(y)
ax.set_yticklabels([names[x] for x in r.wl])
ax.set_xlabel("Cost at -g -c 100K (% of one core)")
ax.grid(axis="y", visible=False)
ax.legend(loc="upper center", bbox_to_anchor=(0.42, -0.22), ncol=2, frameon=False,
          handlelength=1.2, columnspacing=1.0)
save(fig, "fig_breakdown.pdf")

# ---------------------------------------------------------------- Fig: depth
fig, ax = plt.subplots(figsize=(COL_W, 1.9))
for size, color, mk in ((1, BLUE, "o"), (256, ORANGE, "s")):
    s = h1w[(h1w.size_mb == size) & h1w.depth.notna()]
    if s.empty:
        continue
    g = s.groupby("depth").cyc_per_sample.agg(["mean", "std"])
    ax.errorbar(g.index, g["mean"] / 1e3, yerr=g["std"] / 1e3, fmt=mk, color=color, capsize=2,
                label=f"{size} MB working set", zorder=3)
xs = np.array([0, 125])
ax.plot(xs, (lr.intercept + lr.slope * xs) / 1e3, color=MUTED, lw=1, ls="--", zorder=2,
        label=f"fit: {lr.intercept/1e3:.1f}K + {lr.slope:.1f} cycles/frame")
ax.set_xlabel("Call-stack depth (frames)")
ax.set_ylabel("Workload cycles lost\nper sample (K)")
ax.legend(frameon=False, loc="upper left")
save(fig, "fig_depth.pdf")

# ---------------------------------------------------------------- H2 + xcheck
say("\n== H2 sweep (dummy_workload, -g)")
h2 = w[(w.hypothesis == "H2") & (w.workload == "dummy_workload")]
g2 = h2.groupby("config_c").agg(rate=("samples", "mean"), slow=("slowdown_pct", "mean"),
                                stolen=("stolen_pct", "mean"), ipc=("ipc_loss_pct", "mean"),
                                tool=("tool_core_pct", "mean"), cps=("cyc_per_sample", "mean"),
                                unc=("uncounted", "mean"), lost=("user_lost", "mean"))
g2["rate"] /= 5
for c, x in g2.sort_values("rate").iterrows():
    say(f"-c {int(c):>9d}: {x.rate:9.1f} samples/s  slowdown {x.slow:7.3f}%  stolen {x.stolen:6.3f}%  "
        f"IPC loss {x.ipc:6.3f}%  tool core {x.tool:5.2f}%  cyc/sample {x.cps:7.0f}  unc share {100*x.unc/x.lost:5.1f}%")
fitm = h2[h2.config_c > 5000]
b = A.fit_power(fitm.samples.values, fitm.slowdown_pct.values)
say(f"power fit slowdown ~ samples^b (excl. -c 5K): b={b[0]:.3f} [{b[1]:.3f}, {b[2]:.3f}], R2={b[3]:.4f}")
bt = A.fit_power(fitm.samples.values, fitm.t_cycles.values)
say(f"power fit perf record cycles: b={bt[0]:.3f} [{bt[1]:.3f}, {bt[2]:.3f}], R2={bt[3]:.4f}")
xc = pd.read_csv(os.path.join(SESSION, "xcheck.csv"))
base = xc[xc.config_c == 0].set_index("rep").seconds
xpts = []
for c, g in xc[xc.config_c > 0].groupby("config_c"):
    imp = 100 * (1 - base.reindex(g.rep).values / g.seconds.values)
    say(f"xcheck -c {int(c)}: implied slowdown {ci(imp, 2)}%")
    xpts.append((c, imp.mean()))
sd1 = w[(w.hypothesis == "H1W") & (w.workload == "synth_d1_s1")].slowdown_pct
say(f"counter slowdown synth_d1_s1 (closest to xcheck synth d3 1MB) = {ci(sd1, 2)}%")

fig, ax = plt.subplots(figsize=(COL_W, 2.2))
g = g2.sort_values("rate")
ax.plot(g.rate, g.slow, "o-", color=BLUE, label="workload slowdown (CPU 6)", zorder=3)
ax.plot(g.rate, g.tool, "s-", color=ORANGE, label="perf record process, % of core (CPU 7)", zorder=3)
xr = [(2.1e9 / c, v) for c, v in xpts]
ax.plot([a for a, _ in xr], [v for _, v in xr], "x", color=INK, ms=6, mew=1.4,
        label="stopwatch (no counters), synth_wl", zorder=4)
offsets = {20_000_000: (4, -9), 1_000_000: (-14, 6), 500_000: (3, -10),
           100_000: (5, -9), 5_000: (-6, -14)}
for c, x in g.iterrows():
    if c in offsets:
        ax.annotate(f"-c {A.fmt(c).replace('.00', '')}", (x.rate, x.slow), xytext=offsets[c],
                    textcoords="offset points", fontsize=5.5, color=MUTED)
ax.axvspan(g.rate.iloc[-2] * 1.05, g.rate.max() * 1.6, color="#f2f2f2", zorder=0)
ax.text(g.rate.max() * 1.25, 0.04, "perf record\nsaturated", fontsize=5.5, color=MUTED, ha="right")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("Samples per second"); ax.set_ylabel("Cost (%)")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.22), ncol=1,
          handlelength=1.4)
save(fig, "fig_h2.pdf")

# ---------------------------------------------------------------- H3
say("\n== H3 call-graph modes (-c 100K)")
h3 = w[w.hypothesis == "H3"]
modes = ["off", "on", "lbr", "dwarf"]
mname = {"off": "none", "on": "FP", "lbr": "LBR", "dwarf": "DWARF"}
wls = [("dummy_workload", "dummy loop (shallow)", BLUE), ("synth_d64_s1", "depth 64", ORANGE)]
for wl, _, _ in wls:
    for m in modes:
        g = h3[(h3.workload == wl) & (h3.config_g == m)]
        say(f"{wl:15s} {m:5s}: slowdown {g.slowdown_pct.mean():6.2f}%  tool core {g.tool_core_pct.mean():5.2f}%  "
            f"tool cyc/sample {g.tool_cyc_per_sample.mean():6.0f}  unc share {(100*g.uncounted/g.user_lost).mean():5.1f}%  N={len(g)}")
fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.75))
xw = np.arange(len(modes))
for i, (wl, lab, color) in enumerate(wls):
    for ax, col in ((axes[0], "slowdown_pct"), (axes[1], "tool_core_pct")):
        vals = [h3[(h3.workload == wl) & (h3.config_g == m)][col].mean() for m in modes]
        ax.bar(xw + (i - 0.5) * 0.38, vals, 0.36, color=color, label=lab,
               edgecolor="white", linewidth=0.6)
for ax, t in ((axes[0], "Workload slowdown (%)"), (axes[1], "perf record, % of core")):
    ax.set_xticks(xw); ax.set_xticklabels([mname[m] for m in modes], rotation=0)
    ax.set_ylabel(t); ax.grid(axis="x", visible=False)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.07), ncol=2)
fig.tight_layout(w_pad=1.0)
save(fig, "fig_h3.pdf")

# ---------------------------------------------------------------- Go API
say("\n== Go API (1,000 POST requests per run)")
go = A.load([os.path.join(SESSION, "goapi.csv")])
j, nbad = A.goapi_pairs(go)
gb = go[(go.hypothesis == "H4") & (go.run_type == "baseline")]
say(f"excluded {nbad}; baseline CPU-time CV {100*gb.task_clock_ms.std()/gb.task_clock_ms.mean():.2f}% (N={len(gb)})")
gor = []
for c, x in sorted(j.groupby("config_c"), key=lambda kv: -kv[0]):
    cpu, wall, cyc = A.boot_ci(x.ov_cpu), A.boot_ci(x.ov_wall), A.boot_ci(x.ov_cyc)
    p1, lo1, hi1 = A.tost_one_sample(x.ov_cpu, 1.0)
    say(f"-c {int(c)}: CPU {cpu[0]:.2f}% [{cpu[1]:.2f}, {cpu[2]:.2f}] median {x.ov_cpu.median():.2f}  "
        f"wall {wall[0]:.2f}% [{wall[1]:.2f}, {wall[2]:.2f}]  cycles {cyc[0]:.2f}% [{cyc[1]:.2f}, {cyc[2]:.2f}]  "
        f"TOST(1%) p={p1:.3f} 90%CI [{lo1:.2f}, {hi1:.2f}]  cycles/CPU-time ratio {cyc[0]/cpu[0]:.2f}  N={len(x)}")
    gor.append((c, cpu, cyc, wall))
t = go[(go.hypothesis == "H1") & (go.run_type == "tool_overhead")]
say(f"perf record process per 1,000 requests: {t.cycles.mean()/1e6:.1f} M cycles, {t.task_clock_ms.mean():.1f} ms")

fig, ax = plt.subplots(figsize=(COL_W, 1.9))
labels = [f"-c {A.fmt(c).replace('.00', '')}\n(~{2.1e9/c:,.0f}/s)" for c, *_ in gor]
xg = np.arange(len(gor))
for k, (idx, lab, color, mk) in enumerate(((1, "CPU time (task-clock)", BLUE, "o"),
                                           (3, "wall time", GREEN, "s"),
                                           (2, "cycles (PMU)", ORANGE, "^"))):
    m = np.array([r_[idx][0] for r_ in gor]); lo = np.array([r_[idx][1] for r_ in gor])
    hi = np.array([r_[idx][2] for r_ in gor])
    ax.errorbar(xg + (k - 1) * 0.16, m, yerr=[m - lo, hi - m], fmt=mk, color=color, capsize=2,
                label=lab, zorder=3)
ax.axhline(1.0, ls="--", lw=0.8, color=INK)
ax.text(len(gor) - 0.55, 1.3, "1% budget", fontsize=5.5, color=INK, ha="right")
ax.set_xticks(xg); ax.set_xticklabels(labels)
ax.set_ylabel("Go API overhead (%)"); ax.grid(axis="x", visible=False)
ax.legend(frameon=False, loc="upper left")
save(fig, "fig_goapi.pdf")

with open(os.path.join(OUT, "numbers.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(NUM) + "\n")
print(f"\nnumbers -> {os.path.join(OUT, 'numbers.txt')}")
