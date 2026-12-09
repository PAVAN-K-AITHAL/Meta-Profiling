"""Counting-mode outer ruler built on `perf stat`.

Two ways to run it, both pinned to the ruler CPU:
  * count_command(): count a command for exactly its lifetime (constant
    work). Used for the workload side, so the window is precisely the work.
  * BackgroundCounter: count existing PIDs (the profiler process) from
    start() until stop() (SIGINT). Used for the profiler side.

perf stat in counting mode reads PMU registers. It raises no ruler
interrupts and has no overflow quantization. Every result reports which
events were multiplexed (running < 100 %), so analysis can drop those
windows instead of trusting extrapolated counts.
"""
import os
import signal
import subprocess
import time


def event_key(event):
    """'LLC-load-misses' -> 'llc_load_misses', 'instructions:u' -> 'instructions_u'."""
    return (event.lower().replace("-", "_").replace(":", "_")
            .replace("/", "_").strip("_"))


def parse_perf_stat_csv(text):
    """Parse `perf stat -x,` output.

    Line format: value,unit,event,run_time,pct_running,metric,metric_unit
    Returns (counts, multiplexed, missing): counts maps event_key -> float.
    task-clock is reported in msec and keyed 'task_clock_ms'.
    """
    counts, multiplexed, missing = {}, [], []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split(",")
        if len(fields) < 3:
            continue
        value, unit, event = fields[0], fields[1], fields[2]
        if not event:
            continue
        key = event_key(event)
        if key.startswith("task_clock") or key.startswith("cpu_clock"):
            key = key + "_ms"
        if value.startswith("<"):
            missing.append(key)
            continue
        try:
            counts[key] = float(value)
        except ValueError:
            missing.append(key)
            continue
        if len(fields) >= 5 and fields[4]:
            try:
                if float(fields[4]) < 99.99:
                    multiplexed.append(key)
            except ValueError:
                pass
    return counts, multiplexed, missing


def _perf_stat_argv(cfg, events, out_path, target_args):
    return (["taskset", "-c", str(cfg.RULER_CPU), cfg.PERF, "stat", "-x,",
             "-o", out_path, "-e", ",".join(events)] + list(target_args))


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def count_command(cfg, command, events, out_path, target_args=(),
                  timeout=600, env=None):
    """Run `perf stat ... [target_args] -- command` and wait.

    With no target_args, perf stat counts the command's own process tree.
    With target_args=['-p', pid], it counts that PID for the command's lifetime.
    Returns dict(counts, multiplexed, missing, stdout, stderr, rc, wall_s).
    """
    argv = _perf_stat_argv(cfg, events, out_path, target_args) + ["--"] + list(command)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=timeout, env=env)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc, out, err = -999, exc.stdout or "", "timeout"
    wall = time.monotonic() - t0
    counts, mux, missing = parse_perf_stat_csv(_read(out_path))
    return dict(counts=counts, multiplexed=mux, missing=missing,
                stdout=out if isinstance(out, str) else out.decode(errors="replace"),
                stderr=err, rc=rc, wall_s=wall)


class BackgroundCounter:
    """`perf stat -p PIDS` running until stop()."""

    def __init__(self, cfg, pids, events, out_path):
        self.cfg, self.pids, self.events, self.out_path = cfg, pids, events, out_path
        self.proc = None
        self.t0 = None

    def start(self):
        pid_list = ",".join(str(p) for p in self.pids)
        argv = _perf_stat_argv(self.cfg, self.events, self.out_path, ["-p", pid_list])
        self.proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE, text=True)
        self.t0 = time.monotonic()
        # perf stat opens counters within milliseconds. Wait until it has
        # written its header, so counting has begun before the work starts.
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                break
            if os.path.exists(self.out_path) and os.path.getsize(self.out_path) > 0:
                break
            time.sleep(0.01)
        return self

    def stop(self):
        if self.proc is None:
            return dict(counts={}, multiplexed=[], missing=[], stderr="not started",
                        wall_s=0.0)
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
        try:
            _, err = self.proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            _, err = self.proc.communicate()
        wall = time.monotonic() - self.t0
        counts, mux, missing = parse_perf_stat_csv(_read(self.out_path))
        return dict(counts=counts, multiplexed=mux, missing=missing,
                    stderr=err or "", wall_s=wall)
