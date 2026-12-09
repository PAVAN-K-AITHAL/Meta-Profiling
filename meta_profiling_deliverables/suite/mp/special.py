"""Experiments that are not 'constant work under a running profiler'.

noise_floor : what the counting ruler reports when there is nothing to
              count (idle isolated CPU; a sleeping PID). Sets the
              resolution limit for every profiler-side number.
lifecycle   : total cost of a complete short profiling session (start-up,
              sampling, shutdown), counted with `perf stat -- <profiler>`.
              The July traces were dominated by start-up (/proc/kallsyms
              read, /proc synthesis), which this measures directly.
"""
import json
import os
import random
import subprocess
import time
from datetime import datetime

from . import perfstat, profilers
from .config import MPWL


def _emit(out, row):
    out.write(json.dumps(row) + "\n")
    out.flush()


def _done_keys(path):
    """(block, trial) pairs already written, so a resumed run skips them."""
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    done.add((r["block"], r["trial"]))
                except (ValueError, KeyError):
                    continue
    return done


def noise_floor(ctx, reps, out_path, simulate=False):
    cfg = ctx["cfg"]
    rnd = random.Random(7)
    done = _done_keys(out_path)
    with open(out_path, "a") as out:
        for r in range(1, reps + 1):
            if (r, "noise_cpu") in done and (r, "noise_pid") in done:
                continue   # resumed session: this repetition is already recorded
            base = {"experiment": "E0", "block": r, "ruler": "perfstat",
                    "timestamp": datetime.now().isoformat(timespec="seconds")}
            if simulate:
                for part in ("noise_cpu", "noise_pid"):
                    _emit(out, {**base, "part": part, "trial": part, "status": "ok",
                                "pr_cycles": max(0.0, rnd.gauss(4e4, 1e4)),
                                "pr_instructions": max(0.0, rnd.gauss(1e4, 3e3)),
                                "pr_context_switches": rnd.choice([0, 1, 2])})
                continue
            # (a) everything on the idle profiler CPU for 3 s
            res = perfstat.count_command(cfg, ["sleep", "3"], cfg.PROFILER_EVENTS,
                                         os.path.join(ctx["tmpdir"], "noise_cpu.csv"),
                                         target_args=["-C", str(cfg.PROFILER_CPU)])
            _emit(out, {**base, "part": "noise_cpu", "trial": "noise_cpu", "status": "ok",
                        "pr_multiplexed": ";".join(res["multiplexed"]),
                        **{f"pr_{k}": v for k, v in res["counts"].items()}})
            # (b) a sleeping process pinned to the profiler CPU, counted for 3 s
            sleeper = subprocess.Popen(["taskset", "-c", str(cfg.PROFILER_CPU), "sleep", "60"])
            time.sleep(0.2)
            c = perfstat.BackgroundCounter(cfg, [sleeper.pid], cfg.PROFILER_EVENTS,
                                           os.path.join(ctx["tmpdir"], "noise_pid.csv")).start()
            time.sleep(3)
            res = c.stop()
            sleeper.kill()
            sleeper.wait()
            _emit(out, {**base, "part": "noise_pid", "trial": "noise_pid", "status": "ok",
                        "pr_multiplexed": ";".join(res["multiplexed"]),
                        **{f"pr_{k}": v for k, v in res["counts"].items()}})
            print(f"\r  [E0 noise] rep {r}/{reps}   ", end="", flush=True)
    print()


def lifecycle(ctx, specs, targets, blocks, seconds, out_path, simulate=False):
    """Count complete profiling sessions of `seconds` while a workload runs on WORKLOAD_CPU.

    specs   : list of ProfilerSpec
    targets : list of target modes to try, from {'cpu', 'pid', 'all'}
    """
    cfg = ctx["cfg"]
    rnd = random.Random(11)
    resident = None
    if not simulate:
        # Resident background workload so the profiler has something to sample.
        resident = subprocess.Popen(["taskset", "-c", str(cfg.WORKLOAD_CPU), MPWL,
                                     "compute", str(10 ** 13)],
                                    stdout=subprocess.DEVNULL)
        time.sleep(0.5)
    trials = [(s, m) for s in specs for m in targets
              if not (s.kind == "bpftrace" and m == "pid")]
    done = _done_keys(out_path)
    try:
        with open(out_path, "a") as out:
            for b in range(1, blocks + 1):
                order = list(trials)
                rnd.shuffle(order)
                for k, (spec, mode) in enumerate(order):
                    if (b, f"lifecycle|{spec.id}|{mode}") in done:
                        continue   # resumed session
                    target = {"mode": mode, "cpu": cfg.WORKLOAD_CPU,
                              "pid": resident.pid if resident else 0}
                    row = {"experiment": "E4", "part": "lifecycle", "block": b,
                           "order_in_block": k, "trial": f"lifecycle|{spec.id}|{mode}",
                           "target_mode": mode, "session_s": seconds, "ruler": "perfstat",
                           "timestamp": datetime.now().isoformat(timespec="seconds"),
                           **spec.params()}
                    if simulate:
                        base = {"perf": 2.5e8, "bcc": 3.5e9, "bpftrace": 1.2e9}[spec.kind]
                        scale = 3.0 if mode == "all" else 1.0
                        row.update(status="ok", lc_cycles=rnd.gauss(base * scale, base * 0.05),
                                   lc_task_clock_ms=rnd.gauss(base * scale / 2.1e6, 5),
                                   lc_wall_s=seconds + rnd.uniform(0.1, 0.5) +
                                   (2.0 if spec.kind == "bcc" else 0.0),
                                   prof_samples=int(seconds * spec.value))
                        _emit(out, row)
                        continue
                    data = os.path.join(ctx["tmpdir"], f"lc_{b}_{k}.data")
                    argv = profilers.session_argv(cfg, spec, target, data, seconds)
                    res = perfstat.count_command(cfg, argv, cfg.PROFILER_EVENTS,
                                                 os.path.join(ctx["tmpdir"], "lc.csv"))
                    row.update({f"lc_{k2}": v for k2, v in res["counts"].items()})
                    row["lc_wall_s"] = res["wall_s"]
                    row["lc_rc"] = res["rc"]
                    row["lc_multiplexed"] = ";".join(res["multiplexed"])
                    if spec.kind == "perf" and os.path.exists(data):
                        fake = profilers.Running(spec, None, data, os.devnull, os.devnull, 0)
                        row.update(profilers.perf_data_stats(cfg, fake))
                        os.remove(data)
                    elif spec.kind == "bcc":
                        row.update(profilers.samples_from_folded(res["stdout"]))
                    elif spec.kind == "bpftrace":
                        row.update(profilers.samples_from_bpftrace_map(res["stdout"]))
                    row["status"] = ("ok" if res["rc"] == 0 and not res["multiplexed"]
                                     else "flagged")
                    if res["rc"] != 0:
                        row["error"] = res["stderr"][-400:]
                    _emit(out, row)
                    print(f"\r  [E4 lifecycle] block {b}/{blocks} trial {k+1}/{len(order)}   ",
                          end="", flush=True)
                    time.sleep(cfg.COOLDOWN_S)
    finally:
        if resident:
            resident.kill()
            resident.wait()
    print()
