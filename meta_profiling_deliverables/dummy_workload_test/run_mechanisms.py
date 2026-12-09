#!/usr/bin/env python3
"""
run_mechanisms.py — follow-up experiments for the paper (two-sided method)

Uses the same workload, CPU pinning, rulers and CSV schema as
run_hypotheses_dummy.py (imported), so analyze_v2.py pairs the windows the
same way. Three experiments:

  NMI  Time the PMU interrupt handler directly. The nmi:nmi_handler
       tracepoint records how long perf's NMI handler ran (delta_ns), traced
       on CPU 6 only. Compared with the "uncounted" cycles of the same window,
       it tests the paper's central claim that uncounted = time inside the
       handler. Profiled windows with and without tracing measure what the
       tracing itself adds.

  H5   Sampling mechanism and eBPF profilers at production rates.
       perf record -e cycles -F N    PMU overflow -> NMI, counters off in handler
       perf record -e cpu-clock -F N hrtimer interrupt, counters keep running
       BCC profile -F N              hrtimer + BPF stack collection in kernel
       bpftrace profile:hz:N         hrtimer + BPF, fires on every CPU
       at N = 99 (continuous profiling), 999 and 4999 Hz. Prediction: only
       the NMI-based configuration has uncounted cycles.

  LC   Lifecycle cost of a complete session, from both sides: perf stat
       around the whole profiler command, and CPU 6 counted for the session's
       lifetime against a no-profiler session of the same length (start-up: /proc synthesis, kallsyms, BPF compile and
       load; shutdown: build-id pass, stack symbolisation) for sessions of
       1, 3 and 9 s. OLS of cost on duration separates the fixed per-launch
       cost (intercept) from the steady-state cost per second (slope).
       Writes its own CSV (lifecycle schema).

Usage (normally via run_paper_experiments.sh: phases nmi, h5, lifecycle):
  sudo python3 run_mechanisms.py --experiment NMI --iterations 15 --output nmi.csv
  sudo python3 run_mechanisms.py --experiment H5  --iterations 30 --output h5.csv
  sudo python3 run_mechanisms.py --experiment LC  --iterations 15 --output lifecycle.csv
"""

import argparse
import csv
import os
import random
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time
from datetime import datetime

import run_hypotheses_dummy as R   # also puts common/ on sys.path
from perf_record_stats import read_record_stats  # noqa: E402
from perf_stat_ruler import _parse_perf_stat_output  # noqa: E402

BCC_PROFILE = os.environ.get("BCC_PROFILE", "profile-bpfcc")
BPFTRACE = os.environ.get("BPFTRACE", "bpftrace")
TOOL_LOG = "/tmp/mechanisms-tool.out"

# ---------------------------------------------------------------------------
# Profiler control (perf with any event, BCC, bpftrace)
# ---------------------------------------------------------------------------

def _perf_event_fds(pid):
    """Number of perf_event file descriptors a process holds. eBPF profilers
    open them when they attach their probes, i.e. when sampling begins."""
    n = 0
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                if os.readlink(f"/proc/{pid}/fd/{fd}") == "anon_inode:[perf_event]":
                    n += 1
            except OSError:
                pass
    except OSError:
        return -1  # process gone
    return n


class Profiler:
    """One profiler run pinned to CPU 7, sampling CPU 6."""

    def __init__(self, tool, hz=None, flags=""):
        self.tool, self.hz, self.flags = tool, hz, flags
        self.proc = None
        self.out = None

    def argv(self):
        cpu = R.WORKLOAD_CPU
        if self.tool == "perf_cycles":
            return ["perf", "record", "-g", "-e", "cycles", "-F", str(self.hz),
                    "-C", cpu, "-o", R.PERF_DATA]
        if self.tool == "perf_cpuclock":
            return ["perf", "record", "-g", "-e", "cpu-clock", "-F", str(self.hz),
                    "-C", cpu, "-o", R.PERF_DATA]
        if self.tool == "perf_c":   # -c mode with the given flags (NMI experiment)
            return ["perf", "record", *self.flags.split(), "-e", "cycles",
                    "-C", cpu, "-o", R.PERF_DATA]
        if self.tool == "bcc":
            # user + kernel stacks, in-kernel aggregation, folded output at exit
            return [BCC_PROFILE, "-F", str(self.hz), "-C", cpu, "-f"]
        if self.tool == "bpftrace":
            # profile:hz fires on every CPU; the filter keeps CPU 6's samples.
            # The stack map is cleared at exit so nothing is symbolised after
            # the window; @n (sample count) is printed.
            prog = (f"profile:hz:{self.hz} /cpu == {cpu}/ "
                    "{ @s[kstack, ustack] = count(); @n = count(); } "
                    "END { clear(@s); }")
            return [BPFTRACE, "-e", prog]
        raise ValueError(self.tool)

    def start(self, timeout=90):
        """Start and wait until sampling has begun. Returns the PID or None."""
        R.run_cmd("pkill -9 -x perf 2>/dev/null")
        self.out = open(TOOL_LOG, "w")
        # taskset execs the profiler, so Popen's pid is the profiler's pid
        self.proc = subprocess.Popen(["taskset", "-c", R.PERF_RECORD_CPU, *self.argv()],
                                     stdout=self.out, stderr=subprocess.STDOUT)
        if self.tool.startswith("perf"):
            time.sleep(1)  # same settle time as run_hypotheses_dummy.py
            return self.proc.pid if self.proc.poll() is None else None
        deadline = time.time() + timeout   # BCC compiles its program first
        while time.time() < deadline:
            n = _perf_event_fds(self.proc.pid)
            if n < 0 or self.proc.poll() is not None:
                return None
            if n > 0:
                time.sleep(1)  # all CPUs attached, maps warm
                return self.proc.pid
            time.sleep(0.2)
        return None

    def stop(self):
        """Stop gracefully; return {'lost_events','throttle_events','samples'}.
        The process is a child of this script, so it is reaped here (wait):
        pgrep-based helpers would keep seeing it as a zombie."""
        q = {"lost_events": "", "throttle_events": "", "samples": ""}
        clean = True
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(timeout=180)   # perf writes its build-id section
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
                clean = False
        self._close()
        if self.tool.startswith("perf"):
            return read_record_stats(R.PERF_DATA) if clean else q
        text = open(TOOL_LOG, errors="replace").read()
        if self.tool == "bcc":   # folded: "comm;f1;f2 count"
            q["samples"] = sum(int(m) for m in re.findall(r" (\d+)$", text, re.MULTILINE))
        else:
            m = re.search(r"^@n: (\d+)", text, re.MULTILINE)
            q["samples"] = int(m.group(1)) if m else ""
        return q

    def _close(self):
        if self.out:
            self.out.close()
            self.out = None


def profiled_window(writer, hyp, spec, prof, config_g, config_c, it, extra=None):
    """One profiled window, both sides. extra(start|stop) hooks run right
    around the measured window (used by NMI to trace it)."""
    pid = prof.start()
    if not pid:
        print(f"\n  could not start {prof.tool} ({config_g} {config_c}); see {TOOL_LOG}")
        prof.stop()
        return False
    if extra:
        extra("start")
    tool, workload = R.measure_profiled_window(pid, R.DURATION)
    added = extra("stop") if extra else {}
    quality = prof.stop()
    if quality.get("lost_events") or quality.get("throttle_events"):
        print(f"\n  ⚠️ {hyp} {config_g} {config_c} iter {it}: lost/throttled — flagged")
    for run_type, data in (("tool_overhead", tool), ("workload_profiled", workload)):
        if data:
            data.update(quality)
            if run_type == "workload_profiled":
                data.update(added or {})
            writer.write_row(hyp, spec, config_g, config_c, it, run_type, data)
    return bool(tool) and bool(workload)


# ---------------------------------------------------------------------------
# NMI: trace perf's PMU interrupt handler on CPU 6
# ---------------------------------------------------------------------------

NMI_FIELDS = ["nmi_count", "nmi_trace_s", "nmi_ns_per_s", "nmi_ns_mean",
              "nmi_ns_p50", "nmi_ns_p99", "trace_overrun"]
_NMI_RE = re.compile(r"\s(\d+\.\d+): nmi_handler: .*?delta_ns=(\d+)")


class NmiTrace:
    """ftrace of nmi:nmi_handler restricted to one CPU (tracefs, no tools)."""

    def __init__(self, cpu):
        self.cpu = int(cpu)
        self.root = next((p for p in ("/sys/kernel/tracing", "/sys/kernel/debug/tracing")
                          if os.path.exists(os.path.join(p, "events/nmi/nmi_handler"))), None)
        self.saved = {}

    def _path(self, rel):
        return os.path.join(self.root, rel)

    def _write(self, rel, value):
        with open(self._path(rel), "w") as f:
            f.write(str(value))

    def _read(self, rel):
        with open(self._path(rel)) as f:
            return f.read().strip()

    def setup(self):
        if not self.root:
            raise RuntimeError("tracefs with events/nmi/nmi_handler not found")
        cpu_dir = f"per_cpu/cpu{self.cpu}"
        for rel in ("tracing_on", "tracing_cpumask", f"{cpu_dir}/buffer_size_kb",
                    "events/nmi/nmi_handler/enable"):
            self.saved[rel] = self._read(rel)
        self._write("tracing_on", 0)
        self._write("tracing_cpumask", format(1 << self.cpu, "x"))
        # per-CPU buffer only on CPU 6 (the global knob would size all 32)
        self._write(f"{cpu_dir}/buffer_size_kb", 65536)
        self._write("events/nmi/nmi_handler/enable", 1)

    def __call__(self, phase):
        if phase == "start":
            self._write("trace", "")          # clear
            self._write("tracing_on", 1)
            return {}
        self._write("tracing_on", 0)
        text = self._read(f"per_cpu/cpu{self.cpu}/trace")
        stats_txt = self._read(f"per_cpu/cpu{self.cpu}/stats")
        overrun = re.search(r"overrun: (\d+)", stats_txt)
        hits = _NMI_RE.findall(text)
        if len(hits) < 2:
            return {"nmi_count": len(hits), "trace_overrun": overrun.group(1) if overrun else ""}
        ts = [float(t) for t, _ in hits]
        ns = sorted(int(d) for _, d in hits)
        span = ts[-1] - ts[0]
        return {"nmi_count": len(ns), "nmi_trace_s": round(span, 6),
                "nmi_ns_per_s": sum(ns) / span if span > 0 else "",
                "nmi_ns_mean": statistics.fmean(ns),
                "nmi_ns_p50": ns[len(ns) // 2], "nmi_ns_p99": ns[int(len(ns) * 0.99)],
                "trace_overrun": overrun.group(1) if overrun else ""}

    def restore(self):
        for rel, v in self.saved.items():
            if rel != "tracing_cpumask":
                try:
                    self._write(rel, v)
                except OSError:
                    pass
        try:
            self._write("tracing_cpumask", self.saved.get("tracing_cpumask", "ffffffff"))
        except OSError:
            pass


# (config_g, perf flags, period, traced)
NMI_CONFIGS = [
    ("on_traced",  "-g -c 100000",  100000,  True),
    ("on",         "-g -c 100000",  100000,  False),   # tracing's own cost
    ("off_traced", "-c 100000",     100000,  True),    # handler without unwinding
    ("on_traced",  "-g -c 1000000", 1000000, True),
]


def run_nmi(writer, iterations, spec):
    trace = NmiTrace(R.WORKLOAD_CPU)
    trace.setup()
    print(f"\n  NMI: handler timing on CPU {R.WORKLOAD_CPU} ({iterations} blocks × "
          f"{len(NMI_CONFIGS)} configs, tracefs {trace.root})")
    fails = 0
    try:
        for i in range(iterations):
            R.baseline_row(writer, "NMI", spec, 0, i + 1)
            time.sleep(1)
            for label, flags, c, traced in random.sample(NMI_CONFIGS, len(NMI_CONFIGS)):
                print(f"  NMI block {i+1}/{iterations} {label} -c {c} (fail {fails})   ", end="\r")
                ok = profiled_window(writer, "NMI", spec, Profiler("perf_c", flags=flags),
                                     label, c, i + 1, extra=trace if traced else None)
                fails += not ok
                time.sleep(2)
    finally:
        trace.restore()
    print(f"\n  NMI complete. Failures: {fails}")


# ---------------------------------------------------------------------------
# H5: sampling mechanism and eBPF profilers
# ---------------------------------------------------------------------------

H5_RATES = [99, 999, 4999]
H5_TOOLS = ["perf_cycles", "perf_cpuclock", "bcc", "bpftrace"]


def run_h5(writer, iterations, spec, tools):
    configs = [(t, hz) for t in tools for hz in H5_RATES]
    print(f"\n  H5: {', '.join(tools)} at {H5_RATES} Hz "
          f"({iterations} blocks × {len(configs)} configs)")
    fails = 0
    for i in range(iterations):
        R.baseline_row(writer, "H5", spec, 0, i + 1)
        time.sleep(1)
        for tool, hz in random.sample(configs, len(configs)):
            print(f"  H5 block {i+1}/{iterations} {tool} {hz} Hz (fail {fails})   ", end="\r")
            fails += not profiled_window(writer, "H5", spec, Profiler(tool, hz=hz),
                                         tool, hz, i + 1)
            time.sleep(2)
    print(f"\n  H5 complete. Failures: {fails}")


# ---------------------------------------------------------------------------
# LC: lifecycle cost of complete sessions
# ---------------------------------------------------------------------------

LC_DURATIONS = [1, 3, 9]
LC_FIELDS = ["session_id", "timestamp", "iteration", "tool", "duration_s", "wall_s", "rc",
             "task_clock_ms", "cycles", "instructions", "page_faults", "context_switches",
             # workload side: CPU 6 counted for the whole session (outer ruler)
             "wl_cpu_clock_ms", "wl_instructions_u", "wl_cycles_u", "wl_cycles_k",
             "wl_multiplexed"]
LC_EVENTS = "task-clock,cycles,instructions,page-faults,context-switches"
# CPU 6 during the session. cpu-clock (software) is the counting interval;
# instructions:u is the workload's work. 3 hardware counters + perf record's
# one sampling counter on CPU 6 stay within Broadwell's budget.
LC_WL_EVENTS = "cpu-clock,instructions:u,cycles:u,cycles:k"


def lc_argv(tool, secs, wl_pid):
    cpu = R.WORKLOAD_CPU
    perf = ["perf", "record", "-g", "-e", "cycles", "-F", "99", "-o", "/tmp/perf-lc.data"]
    if tool == "none":       # baseline session: same rulers, no profiler
        return ["sleep", str(secs)]
    if tool == "perf_cpu":
        return perf + ["-C", cpu, "--", "sleep", str(secs)]
    if tool == "perf_pid":
        return perf + ["-p", str(wl_pid), "--", "sleep", str(secs)]
    if tool == "perf_all":   # system-wide: synthesizes every task at start-up
        return perf + ["-a", "--", "sleep", str(secs)]
    if tool == "bcc":
        return [BCC_PROFILE, "-F", "99", "-C", cpu, "-f", str(secs)]
    if tool == "bpftrace":   # map printed (and symbolised) at exit, as in normal use
        return [BPFTRACE, "-e", f"profile:hz:99 /cpu == {cpu}/ {{ @[kstack, ustack] = count(); }} "
                                f"interval:s:{secs} {{ exit(); }}"]
    raise ValueError(tool)


def _read_stat(path):
    """Parse a perf stat -x, output file; ({} , []) if it is missing."""
    try:
        with open(path) as f:
            return _parse_perf_stat_output(f.read())
    except OSError:
        return {}, []


def run_lc(path, iterations, tools, wl_pid):
    """Each session is counted from both sides, as in the window phases:
    the profiler's process tree (inner perf stat, follows children on CPU 7)
    and CPU 6 for the session's whole lifetime (outer perf stat -C 6), so
    in-kernel/BPF/PMI work on the workload's CPU is included. A "none"
    session per duration and block is the workload-side baseline."""
    stat_csv = "/tmp/mechanisms-lc-stat.csv"
    wl_csv = "/tmp/mechanisms-lc-cpu6.csv"
    configs = [(t, s) for t in ["none"] + list(tools) for s in LC_DURATIONS]
    print(f"\n  LC: {', '.join(tools)} (+ baseline) × sessions {LC_DURATIONS} s ({iterations} blocks)")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LC_FIELDS)
        w.writeheader()
        for i in range(iterations):
            for tool, secs in random.sample(configs, len(configs)):
                print(f"  LC block {i+1}/{iterations} {tool} {secs} s   ", end="\r")
                R.run_cmd("pkill -9 -x perf 2>/dev/null")
                # a run that fails before perf stat writes must not inherit
                # the previous run's counts
                for p in (stat_csv, wl_csv):
                    try:
                        os.remove(p)
                    except FileNotFoundError:
                        pass
                # both rulers run on CPU 14 (the inner one inherits the
                # affinity); the profiler itself is moved to CPU 7
                cmd = ["taskset", "-c", R.RULER_CPU,
                       "perf", "stat", "-x,", "-o", wl_csv, "-C", R.WORKLOAD_CPU,
                       "-e", LC_WL_EVENTS, "--",
                       "perf", "stat", "-x,", "-o", stat_csv, "-e", LC_EVENTS, "--",
                       "taskset", "-c", R.PERF_RECORD_CPU, *lc_argv(tool, secs, wl_pid)]
                t0 = time.monotonic()
                try:
                    res = subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, timeout=600)
                    rc = res.returncode
                except subprocess.TimeoutExpired:
                    rc = "timeout"
                row = {"session_id": R.SESSION_ID, "timestamp": datetime.now().isoformat(),
                       "iteration": i + 1, "tool": tool, "duration_s": secs,
                       "wall_s": round(time.monotonic() - t0, 4), "rc": rc}
                proc, _ = _read_stat(stat_csv)
                row.update({k: v for k, v in proc.items() if k in LC_FIELDS})
                wl, mux = _read_stat(wl_csv)
                row.update({f"wl_{k}": v for k, v in wl.items() if f"wl_{k}" in LC_FIELDS})
                row["wl_multiplexed"] = int(bool(mux))
                w.writerow(row)
                f.flush()
                time.sleep(1)
    print("\n  LC complete.")


# ---------------------------------------------------------------------------

def available_tools(wanted):
    have = []
    for t in wanted:
        exe = {"bcc": BCC_PROFILE, "bpftrace": BPFTRACE}.get(t, "perf")
        if shutil.which(exe):
            have.append(t)
        else:
            print(f"  ⚠️ {exe} not found — skipping {t} "
                  f"({'sudo apt install bpfcc-tools' if t == 'bcc' else 'sudo apt install bpftrace'})")
    return have


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--experiment", choices=["NMI", "H5", "LC"], required=True)
    ap.add_argument("--iterations", type=int, default=15)
    ap.add_argument("--workload", choices=["dummy_workload", "synth"], default="dummy_workload")
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--size-mb", type=int, default=1)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    spec = {"kind": args.workload}
    if args.workload == "synth":
        spec.update(depth=args.depth, size_mb=args.size_mb)

    R.configure_sample_rate_limits()
    wl_pid = R.start_workload(spec)
    if not wl_pid:
        sys.exit(f"  FATAL: could not start {R.workload_label(spec)}")
    print(f"  Workload: {R.workload_label(spec)} (PID {wl_pid}, CPU {R.WORKLOAD_CPU})")
    if not R.check_perf_stat_available(ruler_cpu=R.RULER_CPU):
        sys.exit(1)

    writer = None
    try:
        if args.experiment == "LC":
            run_lc(args.output, args.iterations,
                   available_tools(["perf_cpu", "perf_pid", "perf_all", "bcc", "bpftrace"]), wl_pid)
        else:
            writer = R.ResultsWriter(args.output, extra_fields=NMI_FIELDS)
            if args.experiment == "NMI":
                run_nmi(writer, args.iterations, spec)
            else:
                run_h5(writer, args.iterations, spec, available_tools(H5_TOOLS))
    except KeyboardInterrupt:
        print("\n  Interrupted — partial results kept.")
    finally:
        if writer:
            writer.close()
        R.run_cmd("pkill -INT -x bpftrace; pkill -INT -f profile-bpfcc")
        R.stop_perf_record()
        R.stop_workload()
    print(f"  Results: {args.output}")


if __name__ == "__main__":
    main()
