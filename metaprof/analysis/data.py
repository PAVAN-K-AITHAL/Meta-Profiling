"""Loads a session's CSVs and pairs every measurement with its own baseline."""
from pathlib import Path

import numpy as np
import pandas as pd

from ..experiments import EXPERIMENTS
from ..perfstat import COVARIATES
from ..profilers import HUGE_PERIOD

TEXT = {"machine", "boot_id", "mitigations", "ghes", "gid", "timestamp", "experiment", "workload",
        "mode", "load", "uncore", "config", "tool", "event", "callgraph", "reason", "extra_event"}
COV_COLUMNS = list(COVARIATES.values())


class Session:
    def __init__(self, path):
        self.dir = Path(path)
        self.simulated = (self.dir / "SIMULATED").exists()
        self.raw = {}
        for name in EXPERIMENTS:
            f = self.dir / f"{name}.csv"
            if f.exists():
                df = pd.read_csv(f, dtype={c: str for c in TEXT}, keep_default_na=False,
                                 na_values=[""])
                if len(df):
                    self.raw[name] = _upgrade(df)
        for name, df in self.raw.items():
            if (df.groupby("gid")[["workload", "load", "uncore", "block"]].nunique() > 1).any(axis=None):
                raise SystemExit(f"{name}.csv: one group id covers several workloads")
        self.rates = _rates(self.raw)
        self.dropped = {}
        self.paired = {n: _pair(df, EXPERIMENTS[n].kind, n, self.dropped)
                       for n, df in self.raw.items()}

    def get(self, name, **where):
        """Valid, paired rows of one experiment, filtered by column values."""
        df = self.paired.get(name)
        if df is None:
            return pd.DataFrame()
        for col, v in where.items():
            df = df[df[col].isin(v) if isinstance(v, (list, tuple, set)) else df[col] == v]
        return df


def _upgrade(df):
    """Fill columns that older versions of the CSV did not have."""
    for c in TEXT & set(df.columns):
        df[c] = df[c].fillna("")
    if "ghes" not in df:
        df["ghes"] = "on"
    for col in COV_COLUMNS + ["cycles"]:
        if col not in df:
            df[col] = np.nan
    if "extra_count" in df:  # the pilot stored one rotating event per window
        for event, col in COVARIATES.items():
            hit = df.extra_event == event
            df.loc[hit, col] = df.loc[hit, "extra_count"]
    df["variant"] = np.where(df.mitigations == "off", "mitigations-off", "")
    df["variant"] = np.where(df.ghes == "off", (df.variant + "+ghes-off").str.lstrip("+"), df.variant)
    df["variant"] = df.variant.replace("", "default")
    return df


def _rates(raw):
    """{workload: {covariate: events per cycle}} from unprofiled runs of every experiment.

    The same program (e.g. the reference workload) appears in several
    experiments; its rates are pooled.
    """
    parts = []
    for name, df in raw.items():
        b = df[(df.valid == 1) & df.config.isin(["none", "none2"])]
        if EXPERIMENTS[name].kind == "service":
            cyc = b.cycles
        else:
            cyc = b.cycles_u + b.cycles_k
        parts.append(pd.DataFrame({"workload": b.workload,
                                   **{c: b[c] / cyc for c in COV_COLUMNS}}))
    if not parts:
        return {}
    allr = pd.concat(parts).groupby("workload").mean()
    return {w: {c: v for c, v in row.items() if np.isfinite(v)} for w, row in allr.iterrows()}


def _pair(df, kind, name, dropped):
    ok = df[df.valid == 1].copy()
    # perf can stop sampling without reporting anything. Windows check for this
    # against the counters; fixed-work runs have none, so compare with the
    # config's typical sample rate instead.
    if kind != "window":
        rate = ok.file_samples / ok.rec_s
        typical = rate.groupby([ok.workload, ok.load, ok.config]).transform("median")
        low = rate < 0.8 * typical
        if low.any():
            dropped[name] = int(low.sum())
        ok = ok[~low]
    base = ok[ok.config == "none"].drop_duplicates("gid").set_index("gid")
    ok = ok[(ok.config != "none") & ok.gid.isin(base.index)].copy()
    if ok.empty:
        return ok

    def b(col):
        return ok.gid.map(base[col]).astype(float)

    if kind == "window":
        bu, bk = b("cycles_u") / b("window_ns"), b("cycles_k") / b("window_ns")
        u, k = ok.cycles_u / ok.window_ns, ok.cycles_k / ok.window_ns
        total = bu + bk                       # cycles per ns, i.e. GHz
        ok["ghz"] = total
        ok["slowdown"] = 1 - (ok.instr_u / ok.window_ns) / (b("instr_u") / b("window_ns"))
        # The program's own kernel work (system calls, page faults) shrinks as
        # it slows down; what is left of the kernel time is the profiler's.
        own_k = bk * (1 - ok.slowdown)
        ok["stolen"] = (total - u - own_k) / total   # share of the CPU the program lost
        ok["ipc_loss"] = 1 - (ok.instr_u / ok.cycles_u) / (b("instr_u") / b("cycles_u"))
        ok["counted"] = (k - own_k) / total   # kernel work the counters saw
        ok["uncounted"] = (total - u - k) / total
        ok["tool"] = ok.tool.astype(str)
        ok["tool_core"] = (ok.tool_cycles / ok.tool_window_ns / total).fillna(0)
        ok["handler"] = ok.nmi_ns_per_s * 1e-9
        counted = np.where(ok.event == "cycles:u", u, u + k)
        n = np.select([ok.period.fillna(0) >= HUGE_PERIOD, ok.period > 0,
                       (ok.freq > 0) & (ok.event == "cycles") & (ok.tool == "perf"), ok.freq > 0],
                      [np.nan, counted / ok.period, ok.file_samples / ok.rec_s / 1e9,
                       ok.freq / 1e9], np.nan)
        ok["hz"] = n * 1e9
        ok["k"] = (k - own_k) / n             # cycles per sample
        ok["x"] = (total - u - k) / n
        ok["cost"] = ok.k + ok.x
    elif kind == "service":
        ok["throughput_loss"] = 1 - ok.rps / b("rps")
        ok["cpu_increase"] = (ok.cpu_s / ok.requests) / (b("cpu_s") / b("requests")) - 1
        for q in ("mean", "p50", "p99"):
            ok[f"lat_{q}_ratio"] = ok[f"lat_{q}_ms"] / b(f"lat_{q}_ms")
        if "cycles_u" in ok and ok.cycles_u.notna().any():
            # Where the lost throughput went, as shares of the service CPUs.
            # The unprofiled run's cycle rate is the CPUs' capacity; work done
            # is the throughput ratio. With the same cycles per request as the
            # baseline, the service would need bu*w and bk*w; the rest is lost:
            #   user  - its own code ran slower (cache pollution, interrupts)
            #   kernel - kernel work the counters saw (handler, profiler I/O)
            #   uncounted - cycles no counter saw (the handler's blind spot),
            #               and any idle time
            # The three add up to the throughput loss exactly.
            bu, bk = b("cycles_u") / b("window_ns"), b("cycles_k") / b("window_ns")
            u, k = ok.cycles_u / ok.window_ns, ok.cycles_k / ok.window_ns
            total, w = bu + bk, ok.rps / b("rps")
            ok["loss_user"] = (u - bu * w) / total
            ok["loss_kernel"] = (k - bk * w) / total
            ok["loss_uncounted"] = (total - u - k) / total
            ok["ipc_loss"] = 1 - (ok.instr_u / ok.cycles_u) / (b("instr_u") / b("cycles_u"))
            ok["instr_increase"] = (ok.instr_u / ok.window_ns) / (b("instr_u") / b("window_ns")) / w - 1
    else:
        ok["slowdown"] = 1 - b("seconds") / ok.seconds
        if ok.cycles_u.notna().any():
            # Fixed work: the clock speed comes from the unprofiled run, which
            # kept the CPU busy throughout. CPU taken = time not spent on the program.
            ghz = (b("cycles_u") + b("cycles_k")) / (b("seconds") * 1e9)
            total = ok.seconds * 1e9 * ghz
            ok["stolen"] = 1 - (ok.cycles_u + b("cycles_k")) / total
            ok["ipc_loss"] = 1 - (ok.instr_u / ok.cycles_u) / (b("instr_u") / b("cycles_u"))
    return ok
