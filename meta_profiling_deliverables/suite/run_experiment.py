#!/usr/bin/env python3
"""Run one meta-profiling experiment.

  sudo python3 run_experiment.py --list
  sudo python3 run_experiment.py E1 --pilot
  sudo python3 run_experiment.py E1 --blocks 200 --out results/s1/E1.jsonl
  sudo python3 run_experiment.py E1 --resume --out results/s1/E1.jsonl
  python3 run_experiment.py E1 --dry-run --blocks 3     # no hardware needed

See README.md for the experiment design and the full procedure.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mp import engine, matrices, sim, special, workloads  # noqa: E402
from mp.config import MPWL, Config  # noqa: E402


def preflight(cfg, name, exp):
    problems = []
    if os.geteuid() != 0:
        problems.append("must run as root (sudo -E python3 ...)")
    if not os.path.exists(MPWL):
        problems.append(f"workload binary missing: run `make -C {os.path.dirname(MPWL)}`")
    for tool in (cfg.PERF, "taskset"):
        if not shutil.which(tool):
            problems.append(f"'{tool}' not found")
    if name in ("E0", "E2", "E4") and not shutil.which(cfg.BPFTRACE):
        problems.append(f"'{cfg.BPFTRACE}' not found (needed by {name})")
    if name in ("E2", "E3", "E4") and not shutil.which(cfg.BCC_PROFILE):
        problems.append(f"'{cfg.BCC_PROFILE}' not found (apt install bpfcc-tools)")
    if exp.get("needs_api") and not shutil.which(cfg.HEY):
        problems.append(f"'{cfg.HEY}' not found (go install github.com/rakyll/hey@latest)")
    if name == "E5" and not workloads.find_lat_mem_rd():
        problems.append("lat_mem_rd not found (apt install lmbench)")
    try:
        with open("/proc/sys/kernel/nmi_watchdog") as f:
            if f.read().strip() != "0":
                problems.append("nmi_watchdog=1 occupies a PMU counter: run scripts/harden.sh")
    except OSError:
        pass
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("experiment", nargs="?", choices=list(matrices.EXPERIMENTS))
    ap.add_argument("--list", action="store_true", help="list experiments and exit")
    ap.add_argument("--blocks", type=int, help="randomized blocks (replicates per cell)")
    ap.add_argument("--pilot", action="store_true", help="use the small pilot block count")
    ap.add_argument("--out", help="output .jsonl (default results/<timestamp>/<EXP>.jsonl)")
    ap.add_argument("--resume", action="store_true", help="append to --out, skipping done trials")
    ap.add_argument("--dry-run", action="store_true",
                    help="simulate trials (fake numbers, for testing the pipeline)")
    ap.add_argument("--keep-data", action="store_true", help="keep perf.data files")
    ap.add_argument("--seed", type=int, default=None, help="block-order RNG seed")
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    args = ap.parse_args()

    cfg = Config()
    if args.list or not args.experiment:
        print(f"{'Exp':4} {'cells':>5} {'blocks':>6} {'est. h':>7}  title")
        for name, e in matrices.EXPERIMENTS.items():
            hours, n = matrices.estimate_hours(name, e["blocks"])
            opt = "  (optional)" if e.get("optional") else ""
            print(f"{name:4} {n:5d} {e['blocks']:6d} {hours:7.1f}  {e['title']}{opt}")
        return 0

    name = args.experiment
    exp = matrices.EXPERIMENTS[name]
    blocks = args.blocks or (exp["pilot"] if args.pilot else exp["blocks"])
    hours, ncells = matrices.estimate_hours(name, blocks)
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results",
                                   datetime.now().strftime("%Y%m%d_%H%M%S"), f"{name}.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    print(f"  {name}: {exp['title']}")
    print(f"  {ncells} cells x {blocks} blocks  ~{hours:.1f} h   -> {out}")
    if args.dry_run:
        print("  DRY RUN: simulated numbers, not measurements.")
    else:
        problems = preflight(cfg, name, exp)
        if problems:
            print("  Preflight failed:\n    - " + "\n    - ".join(problems))
            return 1
        if not args.yes and sys.stdin.isatty():
            if input("  Start? [y/N] ").strip().lower() != "y":
                return 1

    tmpdir = cfg.MP_TMP if not args.dry_run else tempfile.mkdtemp(prefix="mp_")
    os.makedirs(tmpdir, exist_ok=True)
    ctx = {"cfg": cfg, "tmpdir": tmpdir, "keep_data": args.keep_data, "api_pid": None}

    env_path = out.replace(".jsonl", ".env.json")
    if os.path.exists(env_path):   # resumed: keep the first record, add one per restart
        env_path = out.replace(".jsonl", datetime.now().strftime(".env.resume_%Y%m%d_%H%M%S.json"))
    with open(env_path, "w") as f:
        json.dump({"dry_run": args.dry_run, "experiment": name, "blocks": blocks,
                   "environment": None if args.dry_run else engine.environment_record(cfg)},
                  f, indent=2)

    saved = {p: engine._read_int(p) for p in (engine.SYSCTL_RATE, engine.SYSCTL_PCT)}
    try:
        if exp.get("needs_api") and not args.dry_run:
            workloads.pin_api(cfg)
            ctx["api_pid"] = workloads.api_pid(cfg)
            if not ctx["api_pid"]:
                print(f"  Go API container '{cfg.GOAPI_CONTAINER}' is not running "
                      "(docker compose up -d go-api)")
                return 1
            w = workloads.warmup_api(cfg)
            if not w.get("app_ok"):
                print(f"  Go API warm-up failed: {w}. Check GOAPI_URL / GOAPI_METHOD.")
                return 1

        simulate = sim.simulate_trial if args.dry_run else None
        if exp.get("special") == "noise":
            special.noise_floor(ctx, min(blocks, 30), out, simulate=args.dry_run)
        if exp.get("special") == "lifecycle":
            special.lifecycle(ctx, matrices.E4_SPECS, matrices.E4_TARGETS, blocks,
                              2, out, simulate=args.dry_run)
        else:
            engine.run_campaign(ctx, name, exp["build"](), blocks, out,
                                resume=args.resume or exp.get("special") == "noise",
                                seed=args.seed, simulate=simulate)
    finally:
        if not args.dry_run:
            for path, value in saved.items():
                if value is not None:
                    engine._write_sysctl(path, value)
    print(f"  Done: {out}")
    print(f"  Analyse: python3 analysis/analyze.py {os.path.dirname(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
