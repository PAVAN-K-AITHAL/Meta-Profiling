#!/usr/bin/env python3
"""Throughput lost at saturation, pooled over every boot on which the services were measured.

    python3 Paper/scripts/pool_services.py        (from the repository root)

Sessions read (never written):
    results/main            services, boot 1
    results/addendum        scope, per-CPU rows only (boot 2; perf at 99, 999 and 4,999 Hz, saturation only)
    results/services-boot3  services, boot 3
    results/services-boot4  services, boot 4
    results/services-boot5  services, boot 5

Rows are paired and filtered by metaprof's own loader (metaprof.analysis.data.Session),
and intervals come from its own hierarchical bootstrap (metaprof.analysis.stats.ci):
boots are resampled when a cell has at least 5 of them (perf, 5 boots), otherwise
blocks (bpftrace, 4 boots: a within-boot interval).

Writes Paper/data/services_pooled.csv: one row per service and profiler.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pandas as pd  # noqa: E402

from metaprof.analysis import stats as S  # noqa: E402
from metaprof.analysis.data import Session  # noqa: E402

SOURCES = [("results/main", "services", "boot 1"), ("results/addendum", "scope", "boot 2"),
           ("results/services-boot3", "services", "boot 3"), ("results/services-boot4", "services", "boot 4"),
           ("results/services-boot5", "services", "boot 5")]
CONFIGS = ("perf_99", "perf_999", "perf_4999", "bpftrace_99")
SERVICES = ("nginx", "redis", "postgres", "goapi", "javaapi")

frames = []
for path, exp, label in SOURCES:
    d = Session(ROOT / path).get(exp, load="sat")
    d = d[d.config.isin(CONFIGS)]          # drops none2 and scope's per-task rows
    frames.append(d.assign(source=label)[["workload", "config", "boot_id", "block", "throughput_loss", "source"]])
df = pd.concat(frames, ignore_index=True)

out = ROOT / "Paper/data/services_pooled.csv"
out.parent.mkdir(exist_ok=True)
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["service", "config", "boots", "windows", "pooled", "lo", "hi", "interval",
                "boot_min", "boot_max", "per_boot"])
    for svc in SERVICES:
        for cfg in CONFIGS:
            g = df[(df.workload == svc) & (df.config == cfg)]
            if g.empty:
                continue
            m, lo, hi = S.ci(100 * g.throughput_loss, g.boot_id)
            per = g.groupby("source").throughput_loss.mean().mul(100)
            n = g.boot_id.nunique()
            w.writerow([svc, cfg, n, len(g), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}",
                        "between boots" if n >= S.MIN_BOOTS else "within boots",
                        f"{per.min():.2f}", f"{per.max():.2f}",
                        "; ".join(f"{k}: {v:.2f}" for k, v in per.items())])
print(f"wrote {out.relative_to(ROOT)} ({df.boot_id.nunique()} boots, {len(df)} windows)")
