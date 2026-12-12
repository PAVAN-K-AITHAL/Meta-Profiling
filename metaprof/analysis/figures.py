"""Vector figures for the paper. Single-column width, colour-blind-safe."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ..experiments import REF, SERVICES  # noqa: E402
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
    ax.legend(loc="lower right", fontsize=7)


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
    ax.legend(fontsize=7, ncols=2)


def draw(r):
    out = r.s.dir / "figures"
    out.mkdir(exist_ok=True)
    for fn in (rate, depth, breakdown, handler, services):
        fig, ax = plt.subplots(figsize=(3.5, 2.5))
        if fn(r, ax) is not False:
            if r.s.simulated:
                ax.set_title("SIMULATED", color="red", fontsize=8)
            fig.tight_layout()
            fig.savefig(out / f"{fn.__name__}.pdf")
        plt.close(fig)
