"""The outer ruler: perf stat in counting mode, pinned to its own CPU.

Counting mode reads the counters exactly and takes no interrupts. Each count
comes with the time its counter actually ran, so counts are normalised by the
true window length instead of assuming that `sleep 5` lasted 5 s.

duration_time is deliberately not used: in perf 6.8, `perf stat -p` sums it
over the target's threads, which inflates wall time by the thread count.
"""
import subprocess

CPU_EVENTS = ["instructions:u", "cycles:u", "cycles:k", "ref-cycles"]
REQUIRED = {"instructions:u", "cycles:u", "cycles:k"}
# One extra event per window, rotated between blocks: more would not fit in
# the four general-purpose counters next to the profiler's own counter.
EXTRA_EVENTS = ["L1-dcache-load-misses", "branch-misses",
                "LLC-load-misses", "dTLB-load-misses"]
TOOL_EVENTS = ["cycles", "instructions", "task-clock"]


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

    def __init__(self, target, events, seconds, ruler_cpu, required=()):
        self.cmd = ["taskset", "-c", str(ruler_cpu), "perf", "stat", "-x,", *target,
                    "-e", ",".join(events), "--", "sleep", str(seconds)]
        self.required, self.seconds = set(required), seconds

    def start(self):
        self.proc = subprocess.Popen(self.cmd, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE, text=True)
        return self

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
        counts, run_ns, muxed = parse(err)
        missing = self.required - counts.keys()
        if missing:
            raise RulerError(f"not counted: {sorted(missing)}: {err.strip()[:200]}")
        if muxed:
            raise RulerError("multiplexed: " + "; ".join(muxed))
        key = next(iter(self.required), None) or next(iter(run_ns), None)
        counts["window_ns"] = run_ns[key] if key else float("nan")
        return counts


def cpu_ruler(cpu, extra, seconds, ruler_cpu):
    events = CPU_EVENTS + ([extra] if extra else [])
    return Ruler(["-C", str(cpu)], events, seconds, ruler_cpu, REQUIRED)


def pid_ruler(pid, seconds, ruler_cpu):
    return Ruler(["-p", str(pid)], TOOL_EVENTS, seconds, ruler_cpu)
