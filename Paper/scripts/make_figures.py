#!/usr/bin/env python3
"""Draw every figure of the paper into Paper/figures/, in one style.

    .venv/bin/python Paper/scripts/make_figures.py       (from the repository root)

The two diagrams come from figures/src/*.tex and need pdflatex with TikZ; without
it they are left as they are. The plots use the functions of
metaprof/analysis/figures.py, with the paper's fonts and colors and readable
names, and the data of the sessions named below. No session is written to.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
ROOT = PAPER.parent
OUT = PAPER / "figures"
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from metaprof.analysis import addendum as A  # noqa: E402
from metaprof.analysis import figures as F  # noqa: E402
from metaprof.analysis import stats as S  # noqa: E402
from metaprof.analysis.report import Report  # noqa: E402

plt = F.plt
NAVY, TEAL, STEEL, CRIMSON, GRAY = "#1F3B5C", "#2F7F6F", "#A9C4DC", "#A63446", "#666666"
# In figures.py green marks counted and purple uncounted cycles.
F.BLUE, F.ORANGE, F.GREEN, F.PURPLE, F.GREY = NAVY, TEAL, STEEL, CRIMSON, GRAY
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 9, "axes.linewidth": 0.6,
    "axes.spines.top": True, "axes.spines.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "legend.fontsize": 7.5, "lines.linewidth": 1.0, "hatch.linewidth": 0.4})
SERVICE = {"nginx": "nginx", "redis": "Redis", "postgres": "PostgreSQL", "goapi": "Go API", "javaapi": "Java API"}
PROGRAM = {"xz_fp": "xz", "sort_fp": "sort", "json_fp": "JSON", "sqlite_fp": "SQLite"}


def load(session, base=None):
    r = Report(ROOT / "results" / session)
    b = Report(ROOT / "results" / base) if base else r
    b.fit_model(write=False)
    r.model, r.points = b.model, b.points
    r.fixed = b._fixed_cost()
    if base:
        r.s.rates = {**b.s.rates, **r.s.rates}
        r.base = b
    return r


def save(name, fig):
    fig.tight_layout(pad=0.4)
    fig.savefig(OUT / f"{name}.pdf", metadata={"CreationDate": None})
    plt.close(fig)


def plot(name, r, after=None, size=(3.4, 2.5)):
    """One function of figures.py, then `after(ax)` for names and labels."""
    fig = plt.figure(figsize=size)
    ax = fig.subplots()
    getattr(F, name)(r, ax)
    for t in ax.get_yticklabels() + ax.get_xticklabels():
        t.set_fontsize(8)
    if after:
        after(ax)
    if ax.get_legend():
        for t in ax.get_legend().get_texts():
            t.set_fontsize(7.5)
    save(name, fig)


def rename(names, axis="y"):
    def f(ax):
        old = getattr(ax, f"get_{axis}ticklabels")()
        text = [t.get_text() for t in old]
        for a, b in names.items():
            text = [t.replace(a, b) for t in text]
        getattr(ax, f"set_{axis}ticks")(getattr(ax, f"get_{axis}ticks")(), text)
    return f


def outline(ax):
    """Thin black outlines, so that the segments of bars also differ in print without color."""
    for p in ax.patches:
        p.set(edgecolor="black", linewidth=0.4)
    ax.tick_params(axis="y", length=0)


def scope(ax, r):
    """Loss beyond the prediction against context switches, with names clear of the points."""
    at = {"nginx": (0, 12), "goapi": (6, 11), "redis": (-9, -14), "javaapi": (22, -3), "postgres": (-26, -3)}
    for kind, color, mark, label in (("cpu", NAVY, "o", "per CPU (-C)"), ("task", TEAL, "s", "per task (-p)")):
        for i, c in enumerate(c for c in A.scope_cells(r) if c["hz"] == 4999 and c["scope"] == kind):
            m, lo, hi = S.ci(c["g"].throughput_loss, c["g"].boot_id, draws=1000)
            x = c["switches"] / 1e3
            ax.errorbar(x, 100 * (m - c["pred"]), [[100 * (m - lo)], [100 * (hi - m)]], fmt=mark, color=color,
                        capsize=1.5, elinewidth=0.8, label=label if i == 0 else None)
            if kind == "task":
                ax.annotate(SERVICE[c["svc"]], (x, 100 * (m - c["pred"])), xytext=at[c["svc"]],
                            textcoords="offset points", ha="center", fontsize=7.5)
    ax.axhline(0, color=GRAY, lw=0.6)
    ax.set(xlabel="Context switches per CPU (thousands/s)", ylabel="Loss beyond the model (points)",
           xlim=(-0.15, 3.4), ylim=(-0.6, 9))
    ax.legend(loc="upper left")


def latency(r):
    fig = plt.figure(figsize=(6.6, 2.75))
    F.GREEN = GRAY  # here green is only a line
    F.latency(r, fig)
    F.GREEN = STEEL
    for ax, name in zip(fig.axes, SERVICE.values()):
        ax.set_title(name, fontsize=9)
        ax.tick_params(labelsize=8)
    leg = fig.axes[0].get_legend()
    handles, labels = fig.axes[0].get_legend_handles_labels()
    leg.remove()
    fig.axes[0].legend(handles, labels, fontsize=7, loc="upper left", handlelength=1.5, borderpad=0.2)
    save("latency", fig)


def cost_by_depth(intel, amd):
    """Counted and uncounted cycles per sample at 100K, by stack depth, on both processors."""
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    for i, (r, hatch, name) in enumerate(((intel, None, "Intel"), (amd, "////", "AMD"))):
        g = r.s.get("depth", config="c100K", pad=0).groupby("depth")[["k", "x"]].mean()
        pos = np.arange(len(g)) + (i - 0.5) * 0.4
        ax.bar(pos, g.k / 1e3, 0.38, color=STEEL, hatch=hatch, edgecolor="black", lw=0.4, label=f"{name}, counted")
        ax.bar(pos, g.x / 1e3, 0.38, bottom=g.k / 1e3, color=CRIMSON, hatch=hatch, edgecolor="black", lw=0.4,
               label=f"{name}, uncounted")
    ax.set(xlabel="Stack depth (frames)", ylabel="Thousand cycles per sample", ylim=(0, 65),
           xticks=range(len(g)))
    ax.set_xticklabels([str(int(d)) for d in g.index])
    ax.tick_params(axis="x", length=0, labelsize=8)
    ax.legend(loc="upper left", fontsize=7.5)
    save("machines_depth", fig)


def frequency_mode(intel, amd):
    """CPU taken against the sampling rate, -F and -c, on both processors."""
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    for r, color, name in ((intel, NAVY, "Intel"), (amd, CRIMSON, "AMD")):
        df = r.s.get("freqmode")
        df = df[df.config != "none2"]
        for by, mark, ls, face, flag in (("freq", "o", "-", color, "-F"), ("period", "s", "--", "white", "-c")):
            d = df[df[by].notna()]
            g = d.groupby(by)[["hz", "stolen"]].mean().sort_values("hz")
            ax.plot(g.hz, 100 * g.stolen, mark + ls, color=color, mfc=face, label=f"{name}, {flag}")
    ax.set(xscale="log", yscale="log", xlabel="Samples per second", ylabel="CPU taken (%)", ylim=(0.04, 12))
    ax.set_yticks([0.1, 1, 10], ["0.1", "1", "10"])
    ax.legend(loc="lower right", fontsize=7.5)
    save("machines_freqmode", fig)


def diagrams():
    if not shutil.which("pdflatex"):
        return print("pdflatex not found: the diagrams were left as they are")
    for src in sorted((OUT / "src").glob("*.tex")):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(src, tmp)
            subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", src.name], cwd=tmp, check=True,
                           stdout=subprocess.DEVNULL)
            shutil.copy(Path(tmp) / f"{src.stem}.pdf", OUT)


def main():
    first, second = load("main-reanalysis"), load("addendum", "main-reanalysis")
    amd = load("machine2")
    for name in ("rate", "depth", "handler", "selfsample", "freqmode"):
        plot(name, first)
    plot("breakdown", first, outline)
    plot("service_split", first, lambda ax: (rename(SERVICE)(ax), outline(ax)))
    plot("tick", second)
    plot("heldout_fp", second, rename(PROGRAM))
    plot("mitigations", second, lambda ax: (rename(
        {"ghes-off": "GHES handler off", "mitigations-off": "mitigations off"})(ax), outline(ax)))
    fig = plt.figure(figsize=(3.4, 2.5))
    scope(fig.subplots(), second)
    save("scope", fig)
    latency(first)
    cost_by_depth(first, amd)
    frequency_mode(first, amd)
    diagrams()


if __name__ == "__main__":
    main()
