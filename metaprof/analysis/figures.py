"""Figures: PDF (vector) for the paper, PNG for the README. Single-column width, colour-blind-safe."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ..experiments import DEEP, EXPERIMENTS, REF, SERVICES  # noqa: E402
from . import addendum as A  # noqa: E402
from . import model as M  # noqa: E402
from . import stats as S  # noqa: E402

BLUE, ORANGE, GREEN, PURPLE, GREY = "#0072B2", "#D55E00", "#009E73", "#8A4F9E", "#666666"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False, "pdf.fonttype": 42, "lines.markersize": 4})


def _points(df, x, y):
    """Mean and 95% CI of y at each x, as (x, mean, [below, above])."""
    xs, ms, es = [], [], []
    for v, g in df.groupby(x):
        m, lo, hi = S.ci(g[y], g.boot_id, draws=1000)
        xs.append(v)
        ms.append(m)
        es.append((m - lo, hi - m))
    return np.array(xs), np.array(ms), np.array(es).T


def rate(r, ax):
    df = r.s.get("rate", workload=REF.name)
    df = df if df.empty else df[df.period.notna()]
    if df.empty:
        return False
    x, y, e = _points(df, "period", "stolen")
    ax.errorbar(x, 100 * y, 100 * e, fmt="o", color=BLUE, label="measured")
    if r.model:
        c = np.geomspace(5000, 2.5e7, 300)
        rate = r.rate(REF.name)
        ax.plot(c, [100 * r.model.stolen(REF.depth, period=p, rate=rate) for p in c], color=ORANGE,
                label="model", zorder=0)
    ax.set(xscale="log", yscale="log", xlabel="Sampling period (cycles)",
           ylabel="CPU taken from the program (%)")
    ax.legend()


def depth(r, ax):
    df = r.s.get("depth", config="c100K")
    if df.empty:
        return False
    for pad, colour, mark in ((0, BLUE, "o"), (512, ORANGE, "s")):
        d = df[df["pad"] == pad]
        if len(d):
            x, y, e = _points(d, "depth", "x")
            ax.errorbar(x, y, e, fmt=mark, color=colour, label=f"{pad} B between frames")
    ax.set(xlabel="Stack depth (frames)", ylabel="Uncounted cycles per sample", ylim=(0, None))
    ax.legend()


def breakdown(r, ax):
    df = r.s.get("depth", config="c100K", pad=0)
    if df.empty:
        return False
    g = df.groupby("depth")[["tool_core", "counted", "uncounted"]].mean() * 100
    left = np.zeros(len(g))
    for col, colour, label in (("tool_core", BLUE, "profiler process"),
                               ("counted", GREEN, "kernel work, counted"),
                               ("uncounted", PURPLE, "interrupt handler, uncounted")):
        ax.barh([str(int(d)) for d in g.index], g[col], left=left, color=colour, label=label)
        left += g[col].to_numpy()
    ax.set(xlabel="Cost (% of a core)", ylabel="Stack depth")
    ax.legend(fontsize=6.5, ncol=2, loc="lower center", bbox_to_anchor=(0.45, 1.0))


def handler(r, ax):
    df = r.s.get("nmi")
    if df.empty or df.handler.notna().sum() == 0:
        return False
    d = df[df.handler.notna()]
    ax.scatter(100 * d.uncounted, 100 * d.handler, s=10, color=PURPLE)
    top = 110 * max(d.uncounted.max(), d.handler.max())
    ax.plot([0, top], [0, top], color=GREY, lw=0.8, ls="--")
    ax.set(xlabel="Uncounted time (% of window)", ylabel="Time in NMI handler (%)")


def services(r, ax):
    df = r.s.get("services", load="sat")
    if df.empty:
        return False
    for i, (cfg, colour, label) in enumerate((("perf_99", BLUE, "99 Hz"), ("perf_999", GREEN, "999 Hz"),
                                              ("perf_4999", ORANGE, "4,999 Hz"),
                                              ("bpftrace_99", PURPLE, "eBPF, 99 Hz"))):
        for j, svc in enumerate(SERVICES):
            g = df[(df.workload == svc) & (df.config == cfg)]
            if len(g):
                m, lo, hi = S.ci(g.throughput_loss, g.boot_id, draws=1000)
                ax.errorbar(j + 0.17 * (i - 1.5), 100 * m, [[100 * (m - lo)], [100 * (hi - m)]],
                            fmt="o", color=colour, label=label if j == 0 else None)
    ax.axhspan(-1, 1, color=GREY, alpha=0.15, lw=0)
    ax.axhline(0, color=GREY, lw=0.6)
    ax.set(ylabel="Throughput loss (%)", xticks=range(len(SERVICES)))
    ax.set_xticklabels(SERVICES)
    ax.legend(fontsize=7, ncol=2)


def selfsample(r, ax):
    """`cycles` runs away at short periods; `cycles:u`, which skips the profiler's own work, does not."""
    df = r.s.get("selfsample")
    df = df if df.empty else df[df.period.notna()]
    if df.empty:
        return False
    cyc = df[df.event == "cycles"].groupby("period")[["k", "x"]].mean()
    for event, colour, mark, label in (("cycles", ORANGE, "o", "cycles (counts perf's own work)"),
                                       ("cycles:u", BLUE, "s", "cycles:u (does not)")):
        x, y, e = _points(df[df.event == event], "period", "stolen")
        ax.errorbar(x, 100 * y, 100 * e, fmt=mark + "-", lw=1, color=colour, label=label)
    c = cyc.index.to_numpy()
    cost = (cyc.k + cyc.x).to_numpy()
    ax.plot(c, 100 * cost / (c + cost), color=GREY, ls="--", lw=1, label="cycles:u, predicted", zorder=3)
    ax.set(xscale="log", xlabel="Sampling period (cycles)", ylabel="CPU taken (%)", ylim=(0, 100))
    ax.legend(fontsize=7)


def heldout(r, ax):
    """Predicted against measured, for the programs the model was not fitted on."""
    df = r.s.get("heldout")
    if df.empty or not r.model or "stolen" not in df:
        return False
    off, top = r.frame_offset(), 0
    names = [w.name for w in EXPERIMENTS["heldout"].workloads]
    for name, colour, mark in zip(names, (BLUE, ORANGE, GREEN, PURPLE), "osD^"):
        pts = [(100 * g.stolen.mean(),
                100 * r.model.stolen(max(0.0, g.mean_depth.mean() - off), period=c, rate=r.rate(name)))
               for c, g in df[(df.workload == name) & (df.period > 0)].groupby("period")]
        if pts:
            ax.plot(*zip(*pts), mark, color=colour, label=name)
            top = max(top, *map(max, pts))
    ax.plot([0.3, 1.2 * top], [0.3, 1.2 * top], color=GREY, lw=0.8, ls="--", zorder=0)
    ax.set(xscale="log", yscale="log", xlabel="CPU taken, measured (%)",
           ylabel="CPU taken, predicted (%)")
    ax.legend()


def service_split(r, ax):
    """Where each service's lost throughput went at 4,999 Hz, and what the model predicts."""
    df = r.s.get("services", load="sat", config="perf_4999")
    if df.empty or "loss_user" not in df:
        return False
    df = df.dropna(subset=["loss_user"])
    names = [s for s in SERVICES if (df.workload == s).any()]
    left = np.zeros(len(names))
    for col, colour, label in (("loss_user", BLUE, "slower service code"),
                               ("loss_kernel", GREEN, "extra kernel work"),
                               ("loss_uncounted", PURPLE, "uncounted")):
        v = np.array([100 * df[df.workload == s][col].mean() for s in names])
        ax.barh(names, v, left=left, height=0.6, color=colour, edgecolor="white", lw=1, label=label)
        left += v
    if r.model:
        off, every, label = r.frame_offset(), r.s.get("services"), "model + fixed cost"
        for i, s in enumerate(names):
            frames = every[every.workload == s].mean_depth.mean() - off
            rate = r.rate(s)
            if np.isfinite(frames) and np.isfinite(rate):
                p = 100 * (r.model.stolen(max(frames, 0), freq=4999, rate=rate) + (r.fixed or 0))
                ax.plot([p, p], [i - 0.38, i + 0.38], color="black", lw=1.6, label=label)
                label = None
    ax.invert_yaxis()
    ax.set(xlabel="Throughput lost at 4,999 Hz (%)")
    ax.legend(fontsize=6.5, ncol=2, loc="lower center", bbox_to_anchor=(0.45, 1.0))


def ghes(r, ax):
    """Cycles per sample with the platform GHES NMI handler on and off, over the reboots."""
    df = r.s.get("replicate")
    if df.empty or df.variant.nunique() < 2:
        return False
    cells = [(w, c, f"{w.depth} frames\n{c[1:]}") for w in (REF, DEEP) for c in ("c100K", "c500K")]
    width = 0.36
    for i, (variant, hatch) in enumerate((("default", None), ("ghes-off", "////"))):
        d = df[df.variant == variant]
        pos = np.arange(len(cells)) + (i - 0.5) * (width + 0.04)
        k, x = (np.array([d[(d.workload == w.name) & (d.config == c)][col].mean() for w, c, _ in cells])
                for col in ("k", "x"))
        ax.bar(pos, k, width, color=GREEN, edgecolor="white", hatch=hatch, lw=0,
               label="counted, platform GHES\nNMI handler " + ("off" if hatch else "on"))
        ax.bar(pos, x, width, bottom=k, color=PURPLE, edgecolor="white", hatch=hatch, lw=0,
               label="uncounted, platform GHES\nNMI handler " + ("off" if hatch else "on"))
    ax.set(ylabel="Cycles per sample", xticks=range(len(cells)))
    ax.set_xticklabels([label for *_, label in cells])
    ax.legend(fontsize=6.5, ncol=2, loc="lower center", bbox_to_anchor=(0.45, 1.0))


def freqmode(r, ax):
    """-F levels off at a fixed cost where -c keeps falling with the sampling rate."""
    df = r.s.get("freqmode")
    if df.empty:
        return False
    df = df[df.config != "none2"]
    for by, colour, mark, label in (("freq", ORANGE, "o", "perf -F (frequency)"),
                                    ("period", BLUE, "s", "perf -c (fixed period)")):
        d = df[df[by].notna()]
        _, y, e = _points(d, by, "stolen")
        hz = d.groupby(by).hz.mean().to_numpy()
        o = np.argsort(hz)
        ax.errorbar(hz[o], 100 * y[o], 100 * e[:, o], fmt=mark + "-", lw=1, color=colour, label=label)
    ax.set(xscale="log", yscale="log", xlabel="Samples per second", ylabel="CPU taken (%)")
    ax.legend()


def latency(r, fig):
    """Mean latency at 4,999 Hz over unprofiled, per service and load, against the queueing model."""
    import pandas as pd
    sat = r.s.get("services", load="sat", config="perf_4999")
    parts = [p for p in (r.s.get(e, config="perf_4999") for e in ("services", "loadcurve")) if not p.empty]
    if sat.empty or len(parts) < 2:
        return False
    df = pd.concat(parts)
    df = df[df.load != "sat"].assign(pct=lambda d: d.load.astype(int))
    from .report import SERVICE_CPUS
    axes = fig.subplots(1, len(SERVICES), sharey=True)
    for ax, svc in zip(axes, SERVICES):
        x, y, e = _points(df[df.workload == svc], "pct", "lat_mean_ratio")
        ax.errorbar(x, y, e, fmt="o", color=BLUE, label="measured")
        loss = sat[sat.workload == svc].throughput_loss.mean()
        # x is the nominal load; the queues use the true one (Report.true_load)
        rho = np.linspace(30, 90, 61)
        real = np.interp(rho, x, [r.true_load(svc, int(p)) for p in x])
        cpus, scv = SERVICE_CPUS.get(svc, 2), r.service_scv(svc)
        ax.plot(rho, [M.latency_inflation(loss, p, cpus) for p in real],
                color=ORANGE, label="M/M/c queue", zorder=0)
        if np.isfinite(scv):
            ax.plot(rho, [M.latency_inflation(loss, p, cpus, scv) for p in real],
                    color=GREEN, ls="--", label="M/G/c queue", zorder=0)
        ax.axhline(1, color=GREY, lw=0.6)
        ax.set(yscale="log", title=svc, xticks=(30, 50, 70, 90), yticks=(1, 2, 5, 10, 20),
               ylim=(0.85, 25))
        ax.set_yticklabels(("1", "2", "5", "10", "20"))
        ax.minorticks_off()
        ax.title.set_fontsize(8)
    axes[0].set_ylabel("Mean latency ratio")
    axes[2].set_xlabel("Nominal load (% of calibrated capacity)")
    axes[0].legend(fontsize=6.5)


def mitigations(r, ax):
    """Cycles per sample by boot kind, for the two programs at 100K."""
    df = r.s.get("mitigations", config="c100K")
    if df.empty:
        return False
    labels, pos = [], 0
    for w in (REF, DEEP):
        for kind in A.KINDS:
            d = df[(df.workload == w.name) & (df.variant == kind)]
            if d.empty:
                continue
            first = not labels
            k, x = d.k.mean(), d.x.mean()
            m, lo, hi = S.ci(d.cost, d.boot_id, draws=1000)
            ax.barh(pos, k, 0.7, color=GREEN, edgecolor="white", label="counted (k)" if first else None)
            ax.barh(pos, x, 0.7, left=k, color=PURPLE, edgecolor="white",
                    label="uncounted (x)" if first else None)
            ax.errorbar(m, pos, xerr=[[m - lo], [hi - m]], color="black", lw=1)
            labels.append((pos, f"{w.depth} frames, {kind.replace('default', 'as shipped')}"))
            pos += 1
        pos += 0.5
    ax.set(xlabel="Cycles per sample", yticks=[p for p, _ in labels])
    ax.set_yticklabels([t for _, t in labels], fontsize=6.5)
    ax.invert_yaxis()
    ax.legend(fontsize=6.5, ncol=2, loc="lower center", bbox_to_anchor=(0.4, 1.0))


def scope(r, ax):
    """Loss at 4,999 Hz against the context-switch rate: per CPU and per task."""
    cells = [c for c in A.scope_cells(r) if c["hz"] == 4999]
    if not cells:
        return False
    gap = all(np.isfinite(c["gap"]) for c in cells)
    for kind, colour, mark, label in (("cpu", BLUE, "o", "per CPU (-C)"), ("task", ORANGE, "s", "per task (-p)")):
        for i, c in enumerate(c for c in cells if c["scope"] == kind):
            m, lo, hi = S.ci(c["g"].throughput_loss, c["g"].boot_id, draws=1000)
            off, x = c["pred"] if gap else 0, c["switches"] / 1e3
            ax.errorbar(x, 100 * (m - off), [[100 * (m - lo)], [100 * (hi - m)]],
                        fmt=mark, color=colour, label=label if i == 0 else None)
            if kind == "task":
                ax.annotate(c["svc"], (x, 100 * (hi - off)), xytext=(0, 2),
                            textcoords="offset points", ha="center", fontsize=6.5)
    ax.axhline(0, color=GREY, lw=0.6)
    ax.margins(x=0.12, y=0.15)
    ax.set(xlabel="Context switches per CPU (thousands/s)",
           ylabel="Loss beyond the model (points)" if gap else "Throughput loss (%)")
    ax.legend(fontsize=6.5, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 1.0))


def tick(r, ax):
    """The fixed cost of -F, by sampling rate and boot kind."""
    df = r.s.get("tick")
    if df.empty:
        return False
    names = [f for f, _ in A.TICK_PAIRS]
    for i, (kind, colour, mark, label) in enumerate((("default", BLUE, "o", "as shipped"),
                                                     ("nohz-full", ORANGE, "s", "nohz_full"))):
        est = A.beyond(df[df.variant == kind], A.TICK_PAIRS)
        for j, f in enumerate(n for n in names if n in est):
            m, lo, hi = S.ci(*est[f], draws=1000)
            ax.errorbar(names.index(f) + 0.2 * (i - 0.5), 100 * m, [[100 * (m - lo)], [100 * (hi - m)]],
                        fmt=mark, color=colour, label=label if j == 0 else None)
    ax.axhline(0, color=GREY, lw=0.6)
    ax.set(ylabel="Fixed cost of -F (% of a CPU)", xticks=range(len(names)), xlim=(-0.5, len(names) - 0.5))
    ax.set_xticklabels([f"-F {f.split('_')[1]}" for f in names])
    ax.margins(y=0.2)
    ax.legend(fontsize=7, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))


def heldout_fp(r, ax):
    """Relative error of the prediction, with and without the per-frame term."""
    cells = [c for c in A.heldout_fp_cells(r) if c["period"] == 100_000]
    if not cells:
        return False
    if not np.isfinite(cells[0]["pred"]):  # no model: show what was measured
        ax.barh([c["program"] for c in cells], [100 * c["got"] for c in cells], 0.6, color=BLUE)
        ax.set(xlabel="CPU taken at 100K (%)")
        return None
    ax.axvspan(-10, 10, color=GREY, alpha=0.15, lw=0)
    ax.axvline(0, color=GREY, lw=0.6)
    for key, colour, mark, label in (("pred", BLUE, "o", "model"),
                                     ("flat", ORANGE, "s", "without the cost per frame")):
        ax.plot([100 * (c[key] / c["got"] - 1) for c in cells], range(len(cells)), mark, color=colour,
                label=label)
    ax.set(xlabel="Prediction error at 100K (%)", yticks=range(len(cells)), ylim=(len(cells) - 0.5, -0.5))
    ax.set_yticklabels([f"{c['program']} ({c['depth']:.0f} frames)" for c in cells])
    ax.legend(fontsize=6.5, ncol=2, loc="lower center", bbox_to_anchor=(0.35, 1.0))


ONE_PANEL = (rate, selfsample, depth, breakdown, handler, heldout, services, service_split, ghes, freqmode,
             mitigations, scope, tick, heldout_fp)


def draw(r):
    out = r.s.dir / "figures"
    out.mkdir(exist_ok=True)
    for fn in ONE_PANEL + (latency,):
        fig = plt.figure(figsize=(7, 2.3) if fn is latency else (3.5, 2.5))
        if fn(r, fig if fn is latency else fig.subplots()) is not False:
            if r.s.simulated:
                fig.suptitle("SIMULATED", color="red", fontsize=8)
            fig.tight_layout()
            fig.savefig(out / f"{fn.__name__}.pdf")
            fig.savefig(out / f"{fn.__name__}.png", dpi=220, facecolor="white")
        plt.close(fig)
