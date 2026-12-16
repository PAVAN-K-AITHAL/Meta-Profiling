"""The outer ruler: perf stat in counting mode, pinned to its own CPU.

Counting mode reads the counters exactly and takes no interrupts. Each count
comes with the time its counter actually ran, so counts are normalised by the
true window length instead of assuming that `sleep 5` lasted 5 s.

duration_time is deliberately not used: in perf 6.8, `perf stat -p` sums it
over the target's threads, which inflates wall time by the thread count.
"""
import os
import signal
import subprocess

CPU_EVENTS = ["instructions:u", "cycles:u", "cycles:k", "ref-cycles"]
REQUIRED = {"instructions:u", "cycles:u", "cycles:k"}
# How hard the program works the caches and branch predictor. These decide
# how cold the profiler's handler is when a sample arrives, so the cost model
# uses them. Unprofiled windows count all three; profiled windows count one,
# rotated between blocks, so they fit in the four general-purpose counters
# next to cycles:k and the profiler's own counter.
COVARIATES = {"L1-dcache-load-misses": "l1d_misses",   # L1D lines replaced
              "cache-references": "llc_refs",          # L2 misses sent to the L3
              "branch-misses": "branch_misses"}
EXTRA_EVENTS = list(COVARIATES)
TOOL_EVENTS = ["cycles", "instructions", "task-clock"]
# Software events: counted by the kernel, so they take no hardware counter.
SWITCH_EVENTS = {"context-switches": "ctx_switches", "cpu-migrations": "migrations"}


class RulerError(Exception):
    """The window is not a valid measurement (multiplexed, missing counter...)."""


def parse(text):
    """Parse `perf stat -x,` output -> ({event: count}, {event: run_ns}, [multiplexed])."""
    counts, run_ns, muxed = {}, {}, []
    for line in text.splitlines():
        f = line.strip().split(",")
        if len(f) < 5 or line.startswith("#"):
            continue
        event = f[2]
        try:
            value, ns, pct = float(f[0]), float(f[3]), float(f[4])
        except ValueError:
            continue  # <not counted> / <not supported>
        counts[event], run_ns[event] = value, ns
        if pct < 100.0:
            muxed.append(f"{event} {pct:.1f}%")
    return counts, run_ns, muxed


class Ruler:
    """One perf stat process. start(), then finish() -> counts plus window_ns."""

    def __init__(self, target, events, seconds, ruler_cpu, required=(), command=None):
        """Counts for `seconds`, or, given `command`, for exactly as long as it runs."""
        self.cmd = ["taskset", "-c", str(ruler_cpu), "perf", "stat", "-x,", *target,
                    "-e", ",".join(events), "--", *(command or ["sleep", str(seconds)])]
        self.required, self.seconds = set(required), seconds

    def start(self):
        # Own process group: interrupt() signals perf stat and its `sleep`
        # together, as Ctrl-C would. perf stat alone ignores SIGINT until
        # its child exits.
        self.proc = subprocess.Popen(self.cmd, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE, text=True, start_new_session=True)
        return self

    def interrupt(self):
        """Stop counting now (perf stat prints its counts on SIGINT) -> counts."""
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGINT)
        return self.finish()

    def cancel(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait()

    def finish(self):
        try:
            _, err = self.proc.communicate(timeout=self.seconds + 20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.communicate()
            raise RulerError("perf stat timed out")
        if self.proc.returncode not in (0, -signal.SIGINT, 128 + signal.SIGINT):
            if not parse(err)[0]:  # perf stat itself failed; a command's own failure shows below
                raise RulerError(f"perf stat failed: {err.strip()[-300:]}")
        self.returncode = self.proc.returncode
        counts, run_ns, muxed = parse(err)
        missing = self.required - counts.keys()
        if missing:
            raise RulerError(f"not counted: {sorted(missing)}: {err.strip()[:200]}")
        if muxed:
            raise RulerError("multiplexed: " + "; ".join(muxed))
        key = next(iter(self.required), None) or next(iter(run_ns), None)
        counts["window_ns"] = run_ns[key] if key else float("nan")
        return counts


def cpu_ruler(cpu, extras, seconds, ruler_cpu, command=None):
    """Counts CPU(s) `cpu`. extras: a list of events, or one event name."""
    extras = [extras] if isinstance(extras, str) else list(extras or [])
    return Ruler(["-C", str(cpu)], CPU_EVENTS + extras, seconds, ruler_cpu, REQUIRED, command)


def covariates(counts):
    """{column: count} for the covariate events present in a ruler's counts."""
    return {col: counts[ev] for ev, col in COVARIATES.items() if ev in counts}


def switches(counts):
    """{column: events per second, over all the counted CPUs}, if they were counted."""
    return {col: counts[ev] / (counts["window_ns"] / 1e9)
            for ev, col in SWITCH_EVENTS.items() if ev in counts}


def pid_ruler(pid, seconds, ruler_cpu):
    return Ruler(["-p", str(pid)], TOOL_EVENTS, seconds, ruler_cpu)
