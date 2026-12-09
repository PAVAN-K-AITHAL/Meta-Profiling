#!/usr/bin/env python3
"""Calibrate constant-work sizes for THIS machine and write config/calibration.json.

For each mpwl mode, find the work amount that takes TARGET_SECONDS on the
workload CPU. If the Go API is running, also measure its saturated
throughput: E3's offered loads are fractions of that capacity.

  sudo -E python3 calibrate.py            # mpwl modes + Go API if running
  sudo -E python3 calibrate.py --no-api
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mp import workloads  # noqa: E402
from mp.config import CALIBRATION, MPWL, Config  # noqa: E402

PROBE = {"ptrchase": 3_000_000, "compute": 200_000_000, "syscall": 600_000, "pagefault": 20}
MB = {"ptrchase": 256, "pagefault": 64}


def run_mpwl(cfg, mode, work):
    argv = ["taskset", "-c", str(cfg.WORKLOAD_CPU), MPWL, mode, str(work)]
    if mode in MB:
        argv.append(str(MB[mode]))
    res = subprocess.run(argv, stdout=subprocess.PIPE, text=True, check=True)
    return json.loads(res.stdout.strip().splitlines()[-1])


def calibrate_mode(cfg, mode):
    target = cfg.TARGET_SECONDS * 1e9
    d = run_mpwl(cfg, mode, PROBE[mode])
    # Scale on the timed phase; setup (e.g. building the 256 MiB chain) is fixed.
    per_unit = d["elapsed_ns"] / PROBE[mode]
    work = max(1, int((target - d["setup_ns"]) / per_unit))
    runs = [run_mpwl(cfg, mode, work)["total_ns"] / 1e9 for _ in range(3)]
    med = statistics.median(runs)
    cv = statistics.pstdev(runs) / med if med else 0
    print(f"  {mode:10s} work={work:>14,d}  total={med:6.2f}s  (cv {cv*100:.2f}%)")
    return {"work": work, "mb": MB.get(mode, 0), "seconds": med, "cv": cv}


def calibrate_api(cfg):
    workloads.pin_api(cfg)
    if not workloads.api_pid(cfg):
        print("  Go API not running; skipped (docker compose up -d go-api)")
        return None
    w = workloads.warmup_api(cfg, 1000)
    if not w.get("app_ok"):
        print(f"  Go API warm-up failed ({w}). Check GOAPI_URL/GOAPI_METHOD.")
        return None
    rates = []
    for _ in range(3):
        res = subprocess.run(workloads.hey_argv(cfg, 3000, 32, 0), stdout=subprocess.PIPE,
                             text=True, timeout=600)
        h = workloads.parse_hey(res.stdout, 3000)
        if not h.get("app_ok"):
            print(f"  saturation run had failed requests: {h}")
            return None
        rates.append(h["app_rps"])
    cap = statistics.median(rates)
    print(f"  goapi      capacity={cap:,.0f} req/s on CPUs {cfg.GOAPI_CPUS}")
    return {"capacity_rps": cap, "url": cfg.GOAPI_URL, "cpus": cfg.GOAPI_CPUS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-api", action="store_true")
    args = ap.parse_args()
    cfg = Config()
    if not os.path.exists(MPWL):
        print(f"Build the workload first: make -C {os.path.dirname(MPWL)}")
        return 1
    out = {}
    if os.path.exists(CALIBRATION):
        with open(CALIBRATION) as f:
            out = json.load(f)
    print(f"Calibrating to {cfg.TARGET_SECONDS}s per run on CPU {cfg.WORKLOAD_CPU}")
    for mode in PROBE:
        out[mode] = calibrate_mode(cfg, mode)
    if not args.no_api:
        api = calibrate_api(cfg)
        if api:
            out["goapi"] = api
    with open(CALIBRATION, "w") as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {CALIBRATION}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
