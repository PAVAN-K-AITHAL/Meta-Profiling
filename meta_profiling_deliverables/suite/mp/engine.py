"""Trial engine: one constant-work run of a workload under a profiler config,
observed by two counting-mode rulers at once.

    workload side : perf stat -- <constant work>           (counts the work itself,
                    including NMI/unwind time spent on the workload's CPU)
    profiler side : perf stat -p <profiler pids>           (the profiler process)

Experiments are lists of TrialSpecs. Each block runs every trial once in a
freshly shuffled order (randomized complete block design). Results stream to
JSON-lines, one object per trial, so an interrupted campaign can --resume.
"""
import json
import os
import platform
import random
import socket
import subprocess
import time
import traceback
from dataclasses import dataclass
from datetime import datetime

from . import perfstat, profilers, workloads
from .config import LEGACY_BT_RULER

SYSCTL_RATE = "/proc/sys/kernel/perf_event_max_sample_rate"
SYSCTL_PCT = "/proc/sys/kernel/perf_cpu_time_max_percent"


@dataclass
class TrialSpec:
    part: str                        # sub-experiment, e.g. "H2"
    workload: workloads.WorkloadSpec
    profiler: profilers.ProfilerSpec
    ruler: str = "perfstat"          # perfstat | none | perfstat+bpftrace

    @property
    def key(self):
        return f"{self.part}|{self.workload.id}|{self.profiler.id}|{self.ruler}"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _write_sysctl(path, value):
    try:
        with open(path, "w") as f:
            f.write(str(value))
    except OSError:
        pass


def _read_int(path):
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _prefixed(prefix, counts):
    return {f"{prefix}{k}": v for k, v in counts.items()}


def _start_bpftrace_ruler(ctx, pid, duration_s, tag):
    """The July-campaign ruler: overflow-sampling bpftrace counters.

    Armed here only to quantify its quantization and coupling (audit E0).
    """
    cfg = ctx["cfg"]
    log = os.path.join(ctx["tmpdir"], f"{tag}.bt.out")
    proc = subprocess.Popen(
        [cfg.BPFTRACE, LEGACY_BT_RULER, str(pid), str(cfg.PROFILER_CPU), str(duration_s)],
        stdout=open(log, "w"), stderr=subprocess.STDOUT)
    deadline = time.monotonic() + cfg.BPFTRACE_SETTLE_S
    while time.monotonic() < deadline and proc.poll() is None:
        if "Attaching" in profilers._read(log):
            break
        time.sleep(0.05)
    return proc, log


def _bpftrace_counts(text):
    out, on = {}, False
    for line in text.splitlines():
        line = line.strip()
        if line == "CSV_START":
            on = True
        elif line == "CSV_END":
            break
        elif on and line.count(",") == 2:
            name, count, period = line.split(",")
            out["bt_" + perfstat.event_key(name)] = int(count) * int(period)
    return out


# --------------------------------------------------------------------------
# one trial
# --------------------------------------------------------------------------

def run_trial(ctx, t, tag):
    cfg = ctx["cfg"]
    row = {}
    _write_sysctl(SYSCTL_RATE, cfg.MAX_SAMPLE_RATE)
    _write_sysctl(SYSCTL_PCT, cfg.CPU_TIME_MAX_PERCENT)
    row["max_sample_rate_before"] = _read_int(SYSCTL_RATE)

    if t.workload.kind == "goapi":
        w = workloads.warmup_api(cfg)
        row["warmup_ok"] = w.get("app_ok", 0)

    run, counter, bt = None, None, None
    try:
        if t.profiler.kind != "none":
            run = profilers.start(cfg, t.profiler, t.workload.target(ctx), ctx["tmpdir"], tag)

        if "bpftrace" in t.ruler:
            window = int(cfg.TARGET_SECONDS) + 3
            bt = _start_bpftrace_ruler(ctx, run.pids[0] if run else 1, window, tag)

        if run and t.ruler != "none":
            # With the bpftrace ruler armed on the same CPU, keep the
            # profiler-side event set small so the two do not multiplex.
            events = (["cycles", "task-clock", "context-switches", "page-faults"]
                      if bt else cfg.PROFILER_EVENTS)
            counter = perfstat.BackgroundCounter(
                cfg, run.pids, events, os.path.join(ctx["tmpdir"], f"{tag}.pr.csv")).start()

        cmd = workloads.command(cfg, t.workload)
        target_args = ["-p", str(ctx["api_pid"])] if t.workload.kind == "goapi" else []
        if t.ruler == "none":
            t0 = time.monotonic()
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, timeout=600)
            wl = dict(counts={}, multiplexed=[], missing=[], stdout=res.stdout,
                      stderr=res.stderr, rc=res.returncode, wall_s=time.monotonic() - t0)
        else:
            wl = perfstat.count_command(cfg, cmd, cfg.WORKLOAD_EVENTS,
                                        os.path.join(ctx["tmpdir"], f"{tag}.wl.csv"),
                                        target_args=target_args)
        row.update(_prefixed("wl_", wl["counts"]))
        row["wl_wall_s"] = wl["wall_s"]
        row["wl_rc"] = wl["rc"]
        row["wl_multiplexed"] = ";".join(wl["multiplexed"])
        row.update(workloads.parse_output(t.workload, wl["stdout"], wl["stderr"]))

        if counter:
            pr = counter.stop()
            counter = None
            row.update(_prefixed("pr_", pr["counts"]))
            row["pr_window_s"] = pr["wall_s"]
            row["pr_multiplexed"] = ";".join(pr["multiplexed"])

        if bt:
            proc, log = bt
            try:
                proc.wait(timeout=int(cfg.TARGET_SECONDS) + 30)
            except subprocess.TimeoutExpired:
                proc.kill()
            row.update(_bpftrace_counts(profilers._read(log)))
            bt = None
    finally:
        if counter:
            counter.stop()
        if bt:
            bt[0].kill()
        if run:
            row.update(profilers.stop(cfg, run, keep_data=ctx["keep_data"]))

    row["max_sample_rate_after"] = _read_int(SYSCTL_RATE)
    row["throttled_sysctl"] = int(row["max_sample_rate_after"] is not None
                                  and row["max_sample_rate_before"] is not None
                                  and row["max_sample_rate_after"] < row["max_sample_rate_before"])
    ok = (row.get("app_ok", 1) == 1 and row.get("wl_rc", 0) == 0
          and not row.get("wl_multiplexed") and not row.get("pr_multiplexed"))
    row["status"] = "ok" if ok else "flagged"
    return row


# --------------------------------------------------------------------------
# campaign
# --------------------------------------------------------------------------

def _done_keys(path):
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


def run_campaign(ctx, experiment, trials, blocks, out_path, resume=False, seed=None,
                 simulate=None, progress=True):
    """Run `blocks` randomized blocks of `trials`. Returns number of rows written."""
    rnd = random.Random(seed)
    done = _done_keys(out_path) if resume else set()
    if not resume and os.path.exists(out_path):
        raise FileExistsError(f"{out_path} exists; pass --resume or choose another --out")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    session = datetime.now().strftime("%Y%m%d_%H%M%S")
    host = socket.gethostname()
    n_written, n_flagged, t_start = 0, 0, time.monotonic()
    total = blocks * len(trials)

    with open(out_path, "a") as out:
        for b in range(1, blocks + 1):
            order = list(trials)
            rnd.shuffle(order)
            for k, t in enumerate(order):
                if (b, t.key) in done:
                    continue
                tag = f"b{b}_{k}"
                meta = {"experiment": experiment, "part": t.part, "block": b,
                        "order_in_block": k, "trial": t.key, "ruler": t.ruler,
                        "session": session, "host": host,
                        "timestamp": datetime.now().isoformat(timespec="seconds")}
                meta.update(t.workload.params())
                meta.update(t.profiler.params())
                try:
                    row = (simulate(ctx, t, b) if simulate else run_trial(ctx, t, tag))
                except Exception as exc:  # keep the campaign alive; record why
                    row = {"status": "error", "error": f"{type(exc).__name__}: {exc}",
                           "traceback": traceback.format_exc()[-1500:]}
                row = {**meta, **row}
                out.write(json.dumps(row) + "\n")
                out.flush()
                n_written += 1
                n_flagged += row["status"] != "ok"
                if progress:
                    elapsed = time.monotonic() - t_start
                    eta = elapsed / n_written * (total - len(done) - n_written)
                    print(f"\r  [{experiment}] block {b}/{blocks}  trial {k+1}/{len(order)}"
                          f"  written {n_written}  flagged {n_flagged}"
                          f"  ETA {eta/3600:5.1f} h   ", end="", flush=True)
                if not simulate:
                    time.sleep(ctx["cfg"].COOLDOWN_S)
    if progress:
        print()
    return n_written


def environment_record(cfg):
    """Machine facts stored next to every results file."""
    def sh(cmd):
        try:
            return subprocess.run(cmd, shell=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, timeout=20).stdout.strip()
        except Exception as exc:  # noqa: BLE001 - best effort
            return f"unavailable: {exc}"
    files = {
        "cmdline": "/proc/cmdline",
        "perf_event_paranoid": "/proc/sys/kernel/perf_event_paranoid",
        "nmi_watchdog": "/proc/sys/kernel/nmi_watchdog",
        "max_sample_rate": SYSCTL_RATE,
        "cpu_time_max_percent": SYSCTL_PCT,
        "no_turbo": "/sys/devices/system/cpu/intel_pstate/no_turbo",
        "smt_control": "/sys/devices/system/cpu/smt/control",
        "thp": "/sys/kernel/mm/transparent_hugepage/enabled",
        "aslr": "/proc/sys/kernel/randomize_va_space",
        "governor_workload_cpu": f"/sys/devices/system/cpu/cpu{cfg.WORKLOAD_CPU}/cpufreq/scaling_governor",
    }
    rec = {}
    for k, p in files.items():
        try:
            with open(p) as f:
                rec[k] = f.read().strip()
        except OSError:
            rec[k] = None
    rec.update({
        "uname": platform.uname()._asdict(),
        "perf_version": sh(f"{cfg.PERF} --version"),
        "bpftrace_version": sh(f"{cfg.BPFTRACE} --version"),
        "lscpu": sh("lscpu"),
        "numactl": sh("numactl --hardware"),
        "git_commit": sh("git rev-parse HEAD"),
        "git_dirty_files": sh("git status --porcelain | wc -l"),
        "config": cfg.as_dict(),
    })
    return rec
