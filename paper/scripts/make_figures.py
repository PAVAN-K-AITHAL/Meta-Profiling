#!/usr/bin/env python3
"""Regenerate every figure and number in paper/main.tex from the raw CSV.

Usage:
    python paper/scripts/make_figures.py \
        meta_profiling_deliverables/results/archive_bpftrace/hypotheses_dummy_20260715_161841.csv

Writes PDFs to paper/figures/ and a plain-text summary of every statistic
quoted in the paper to paper/figures/numbers.txt.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

CSV = sys.argv[1] if len(sys.argv) > 1 else (
    "meta_profiling_deliverables/results/archive_bpftrace/"
    "hypotheses_dummy_20260715_161841.csv")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(2026)

# Validated reference palette (dataviz skill, light mode)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.titlesize": 8,
    "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 1.5, "pdf.fonttype": 42, "savefig.bbox": "tight",
})

df = pd.read_csv(CSV)
tool = df[df.run_type == "tool_overhead"]
log = open(os.path.join(OUT, "numbers.txt"), "w")


def say(*a):
    print(*a)
    print(*a, file=log)


def boot(x, f=np.mean, B=10000):
    x = np.asarray(x, float)
    idx = rng.integers(0, len(x), (B, len(x)))
    return np.percentile(f(x[idx], axis=1), [2.5, 97.5])


# ---------------------------------------------------------------- H1 / H4
h1 = df[df.hypothesis == "H1"]
t1 = h1[h1.run_type == "tool_overhead"].set_index("iteration")
w1 = h1[h1.run_type == "workload_baseline"].set_index("iteration")
j = t1.join(w1, lsuffix="_t", rsuffix="_w", how="inner")
say(f"H1 paired windows: {len(j)}")
metrics = [("cycles", "Cycles"), ("branch_misses", "Branch misses"),
           ("cache_misses", "Cache misses (LLC)"),
           ("page_faults", "Page faults"),
           ("context_switches", "Context switches")]
for m, _ in metrics:
    x = t1[m].astype(float)
    lo, hi = boot(x)
    say(f"H1 tool {m}: mean={x.mean():.4g} CI95=[{lo:.4g},{hi:.4g}] "
        f"sd={x.std(ddof=1):.4g} cv={x.std(ddof=1)/x.mean():.3f} "
        f"median={x.median():.4g} p95={x.quantile(.95):.4g} "
        f"min={x.min():.4g} max={x.max():.4g}")
    w = w1[m].astype(float)
    say(f"H1 workload {m}: mean={w.mean():.4g} median={w.median():.4g} "
        f"cv={w.std(ddof=1)/w.mean():.3f}")

forest = []
for m, label in metrics:
    r = (j[m + "_t"] / j[m + "_w"] * 100).astype(float)
    n = len(r)
    se = r.std(ddof=1) / np.sqrt(n)
    tcrit = stats.t.ppf(0.95, n - 1)
    rom = j[m + "_t"].mean() / j[m + "_w"].mean() * 100
    idx = rng.integers(0, n, (10000, n))
    rom_b = j[m + "_t"].values[idx].mean(1) / j[m + "_w"].values[idx].mean(1) * 100
    rom_ci = np.percentile(rom_b, [5, 95])
    p_ni = stats.t.cdf((r.mean() - 1.0) / se, n - 1)
    forest.append((label, r.mean(), r.mean() - tcrit * se, r.mean() + tcrit * se,
                   rom, rom_ci[0], rom_ci[1], r.median(), r.quantile(.95)))
    say(f"H4 {m}: mean-of-ratios={r.mean():.4f}% 90%CI=[{r.mean()-tcrit*se:.4f},"
        f"{r.mean()+tcrit*se:.4f}] ratio-of-means={rom:.4f}% 90%CI=[{rom_ci[0]:.4f},"
        f"{rom_ci[1]:.4f}] median={r.median():.4f}% p95={r.quantile(.95):.4f}% "
        f"max={r.max():.4f}% NI(1%) p={p_ni:.3g}")

# Figure: H4 forest plot (log x)
fig, ax = plt.subplots(figsize=(3.4, 1.9))
ys = np.arange(len(forest))[::-1]
for y, (label, mr, lo, hi, rom, rlo, rhi, med, p95) in zip(ys, forest):
    ax.plot([lo, hi], [y + 0.14] * 2, color=BLUE, lw=2, solid_capstyle="round")
    ax.plot(mr, y + 0.14, "o", ms=4.5, color=BLUE, mec="white", mew=0.8)
    ax.plot([rlo, rhi], [y - 0.14] * 2, color=ORANGE, lw=2, solid_capstyle="round")
    ax.plot(rom, y - 0.14, "s", ms=4.5, color=ORANGE, mec="white", mew=0.8)
ax.axvline(1.0, color=INK, lw=1, ls="--")
ax.text(1.08, ys[0] + 0.45, r"$\Delta$ = 1%", color=INK, fontsize=7, va="center")
ax.set_xscale("log")
ax.set_yticks(ys)
ax.set_yticklabels([f[0] for f in forest])
ax.set_xlabel("perf record cost / workload cost (%), log scale")
ax.set_ylim(-0.6, len(forest) - 0.3)
ax.plot([], [], "o-", color=BLUE, label="Mean of per-window ratios (90% CI)")
ax.plot([], [], "s-", color=ORANGE, label="Ratio of means (90% bootstrap CI)")
ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=1, frameon=False, handlelength=1.6)
ax.grid(axis="y", visible=False)
fig.savefig(os.path.join(OUT, "fig_h4_forest.pdf"))
plt.close(fig)

# drift / stationarity
for m in ["cycles"]:
    rho, p = stats.spearmanr(t1.index, t1[m])
    say(f"H1 drift tool {m}: spearman rho={rho:.3f} p={p:.3g}")
say(f"H1 tool cycles lag-1 autocorr={pd.Series(t1.cycles.values).autocorr(1):.3f}")
say(f"Workload effective clock = {w1.cycles.mean()/5/1e9:.4f} GHz")

# ---------------------------------------------------------------- H2
h2 = tool[tool.hypothesis == "H2"]
g = h2.groupby("config_c")
summ = []
for c, s in g:
    lo, hi = boot(s.cycles)
    mlo, mhi = boot(s.cycles, np.median)
    clo, chi = boot(s.context_switches)
    summ.append((c, s.cycles.mean(), lo, hi, s.cycles.median(), mlo, mhi,
                 s.context_switches.mean(), clo, chi, len(s),
                 s.cycles.std(ddof=1), s.cache_misses.mean(),
                 s.branch_misses.mean(), s.page_faults.mean()))
    say(f"H2 c={c}: n={len(s)} mean={s.cycles.mean():.4g} CI=[{lo:.4g},{hi:.4g}] "
        f"sd={s.cycles.std(ddof=1):.4g} median={s.cycles.median():.4g} "
        f"cs={s.context_switches.mean():.3g} cm={s.cache_misses.mean():.4g} "
        f"bm={s.branch_misses.mean():.4g} pf={s.page_faults.mean():.4g}")
summ = np.array(summ, dtype=float)
x = 1.0 / h2.config_c.values.astype(float)
y = h2.cycles.values.astype(float)
lr = stats.linregress(x, y)
n = len(y)
k = g.ngroups
X1 = np.column_stack([np.ones_like(x), x])
b1, *_ = np.linalg.lstsq(X1, y, rcond=None)
rss1 = ((y - X1 @ b1) ** 2).sum()
sspe = sum(((s.cycles - s.cycles.mean()) ** 2).sum() for _, s in g)
F_lof = ((rss1 - sspe) / (k - 2)) / (sspe / (n - k))
say(f"H2 OLS cycles~1/c: R2={lr.rvalue**2:.3f} slope p={lr.pvalue:.3g}")
say(f"H2 lack-of-fit F({k-2},{n-k})={F_lof:.1f} p={stats.f.sf(F_lof, k-2, n-k):.3g}")
ll = stats.linregress(np.log10(1 / summ[:, 0]), np.log10(summ[:, 1]))
say(f"H2 log-log elasticity of mean cycles vs frequency={ll.slope:.3f} (R2={ll.rvalue**2:.3f})")
say(f"H2 spearman cycles vs frequency rho={stats.spearmanr(x, y)[0]:.3f}")
piv = h2.pivot_table(index="iteration", columns="config_c", values="cycles")
cs_sorted = sorted(piv.columns)
for a, b in zip(cs_sorted[:-1], cs_sorted[1:]):
    pp = piv[[a, b]].dropna()
    w = stats.wilcoxon(pp[a], pp[b])
    say(f"H2 adjacent {a} vs {b}: mean diff={np.mean(pp[a]-pp[b]):.4g} "
        f"median diff={np.median(pp[a]-pp[b]):.4g} wilcoxon p={w.pvalue:.3g}")
for nm, s in [("H2", h2)]:
    lrc = stats.linregress(s.context_switches, s.cycles)
    say(f"{nm} cycles~cs: R2={lrc.rvalue**2:.3f} slope={lrc.slope:.4g}")

fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.75), sharex=True)
cvals = summ[:, 0]
ax = axes[0]
ax.fill_between(cvals, summ[:, 2] / 1e6, summ[:, 3] / 1e6, color=BLUE, alpha=0.18, lw=0)
ax.plot(cvals, summ[:, 1] / 1e6, "o-", color=BLUE, ms=4, mec="white", mew=0.8, label="Mean (95% CI)")
ax.plot(cvals, summ[:, 4] / 1e6, "s--", color=ORANGE, ms=3.5, lw=1.2, mec="white", mew=0.6, label="Median")
ax.set_xscale("log")
ax.set_ylabel("Cycles (M) per 5 s")
ax.set_title("(a) Profiler CPU cost", loc="left")
ax.set_ylim(0, 4.3)
ax.legend(frameon=False, loc="lower left", handlelength=1.6)
ax = axes[1]
ax.fill_between(cvals, summ[:, 8], summ[:, 9], color=BLUE, alpha=0.18, lw=0)
ax.plot(cvals, summ[:, 7], "o-", color=BLUE, ms=4, mec="white", mew=0.8)
ax.set_xscale("log")
ax.set_ylabel("Context switches per 5 s")
ax.set_title("(b) Profiler wake-ups", loc="left")
ax.set_ylim(0, 66)
for a in axes:
    a.set_xticks([1e3, 1e4, 1e5, 1e6])
    a.set_xlabel("Sampling period -c")
fig.tight_layout(w_pad=1.0)
fig.savefig(os.path.join(OUT, "fig_h2_sweep.pdf"))
plt.close(fig)

# ---------------------------------------------------------------- H3
h3 = tool[tool.hypothesis == "H3"].sort_values("timestamp").copy()
h3["first"] = h3.groupby("iteration").cumcount() == 0
on = h3[h3.config_g == "on"].set_index("iteration")
off = h3[h3.config_g == "off"].set_index("iteration")
pj = on.join(off, lsuffix="_on", rsuffix="_off", how="inner")
say(f"H3 paired blocks: {len(pj)}")
for m, _ in metrics:
    a = pj[m + "_on"].astype(float)
    b = pj[m + "_off"].astype(float)
    d = a - b
    tt = stats.ttest_rel(a, b)
    wx = stats.wilcoxon(a, b)
    idx = rng.integers(0, len(a), (10000, len(a)))
    A = a.values[idx].mean(1)
    Bm = b.values[idx].mean(1)
    infl = np.percentile((A - Bm) / Bm * 100, [2.5, 97.5])
    attr = np.percentile((A - Bm) / A * 100, [2.5, 97.5])
    dlo, dhi = boot(d)
    say(f"H3 {m}: on={a.mean():.4g} off={b.mean():.4g} diff={d.mean():.4g} "
        f"CI=[{dlo:.4g},{dhi:.4g}] inflation={(a.mean()/b.mean()-1)*100:.1f}% "
        f"CI=[{infl[0]:.1f},{infl[1]:.1f}] share={(1-b.mean()/a.mean())*100:.1f}% "
        f"CI=[{attr[0]:.1f},{attr[1]:.1f}] median diff={d.median():.4g} "
        f"paired-t p={tt.pvalue:.3g} wilcoxon p={wx.pvalue:.3g} "
        f"dz={d.mean()/d.std(ddof=1):.3f} P(on>off)={(d>0).mean():.3f}")
for gname in ["on", "off"]:
    s = h3[h3.config_g == gname]
    p = stats.mannwhitneyu(s[s["first"]].cycles, s[~s["first"]].cycles).pvalue
    say(f"H3 order effect g={gname}: first={s[s['first']].cycles.mean():.4g} "
        f"second={s[~s['first']].cycles.mean():.4g} MWU p={p:.3g}")
for gname, s in [("on", on), ("off", off), ("H1", t1)]:
    lrc = stats.linregress(s.context_switches, s.cycles)
    say(f"wakeup model {gname}: cycles = {lrc.intercept:.4g} + {lrc.slope:.4g}*cs "
        f"R2={lrc.rvalue**2:.3f} spearman={stats.spearmanr(s.context_switches, s.cycles)[0]:.3f}")

# Figure: H3 ECDF of cycles, with/without -g
fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.75))
ax = axes[0]
for s, col, lab in [(on.cycles, BLUE, "with -g"), (off.cycles, ORANGE, "without -g")]:
    v = np.sort(s.values / 1e6)
    ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=col, lw=1.5, label=lab)
ax.set_xscale("log")
ax.set_xlabel("Cycles (M) per 5 s, log")
ax.set_ylabel("Fraction of windows")
ax.set_title("(a) ECDF of cost", loc="left")
ax.legend(frameon=False, loc="upper left", handlelength=1.4)
ax = axes[1]
rng2 = np.random.default_rng(7)
for s, col, lab in [(off, ORANGE, "without -g"), (on, BLUE, "with -g")]:
    jit = rng2.uniform(-0.3, 0.3, len(s))
    ax.scatter(s.context_switches + jit, s.cycles / 1e6, s=4, color=col,
               alpha=0.35, lw=0, label=lab)
for s, col in [(on, BLUE), (off, ORANGE)]:
    lrc = stats.linregress(s.context_switches, s.cycles)
    xs = np.array([5, 25])
    ax.plot(xs, (lrc.intercept + lrc.slope * xs) / 1e6, color=col, lw=1.2)
ax.set_xlabel("Context switches per 5 s")
ax.set_ylabel("Cycles (M)")
ax.set_title("(b) Cost vs. wake-ups", loc="left")
ax.set_ylim(0, 12.5)
fig.tight_layout(w_pad=1.0)
fig.savefig(os.path.join(OUT, "fig_h3_ablation.pdf"))
plt.close(fig)

# Cross-session consistency of the nominally identical -g -c 100K config
h2c = h2[h2.config_c == 100000].cycles
kw = stats.kruskal(t1.cycles, h2c, on.cycles)
say(f"Same-config sessions: H1={t1.cycles.mean():.4g} H2@100K={h2c.mean():.4g} "
    f"H3-on={on.cycles.mean():.4g} Kruskal p={kw.pvalue:.3g}")


def tost(a, b, frac):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = b.mean() - a.mean()
    delta = frac * a.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = np.sqrt(va + vb)
    dfw = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    p = max(stats.t.sf((d + delta) / se, dfw), stats.t.cdf((d - delta) / se, dfw))
    tc = stats.t.ppf(0.95, dfw)
    return p, (d - tc * se) / a.mean() * 100, (d + tc * se) / a.mean() * 100


for nm, b in [("H2@100K", h2c), ("H3-on", on.cycles)]:
    for f in (0.05, 0.10):
        p, lo, hi = tost(t1.cycles, b, f)
        say(f"TOST H1 vs {nm} margin={f:.0%}: p={p:.3g} 90%CI of diff=[{lo:.2f}%,{hi:.2f}%]")

# Quantisation audit
for m, q in [("cycles", 50000), ("cache_misses", 100), ("branch_misses", 100)]:
    say(f"Quantisation: {m} multiples of {q}: {(tool[m] % q == 0).mean():.3f}; "
        f"distinct values={tool[m].nunique()}")
for c in [500000, 1000000]:
    s = h2[h2.config_c == c].cycles
    say(f"H2 c={c}: share of windows at <=5 quanta (<=250K cycles) = {(s<=250000).mean():.3f}")
log.close()
