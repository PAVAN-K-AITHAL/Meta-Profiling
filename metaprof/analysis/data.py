"""Loads a session's CSVs and pairs every measurement with its own baseline."""
from pathlib import Path

import numpy as np
import pandas as pd

from ..experiments import EXPERIMENTS
from ..profilers import HUGE_PERIOD

TEXT = {"machine", "boot_id", "mitigations", "gid", "timestamp", "experiment", "workload", "mode",
        "load", "uncore", "config", "tool", "event", "callgraph", "reason", "extra_event"}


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
                for c in TEXT & set(df.columns):
                    df[c] = df[c].fillna("")
                if len(df):
                    self.raw[name] = df
        for name, df in self.raw.items():
            if (df.groupby("gid")[["workload", "load", "uncore", "block"]].nunique() > 1).any(axis=None):
                raise SystemExit(f"{name}.csv: one group id covers several workloads")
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
        ok["stolen"] = (bu - u) / total       # share of the CPU taken from the program
        ok["ipc_loss"] = 1 - (ok.instr_u / ok.cycles_u) / (b("instr_u") / b("cycles_u"))
        ok["counted"] = (k - bk) / total      # kernel work the counters saw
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
        ok["k"] = (k - bk) / n                # cycles per sample
        ok["x"] = (total - u - k) / n
        ok["cost"] = ok.k + ok.x
    elif kind == "service":
        ok["throughput_loss"] = 1 - ok.rps / b("rps")
        ok["cpu_increase"] = (ok.cpu_s / ok.requests) / (b("cpu_s") / b("requests")) - 1
        for q in ("mean", "p50", "p99"):
            ok[f"lat_{q}_ratio"] = ok[f"lat_{q}_ms"] / b(f"lat_{q}_ms")
    else:
        ok["slowdown"] = 1 - b("seconds") / ok.seconds
    return ok
