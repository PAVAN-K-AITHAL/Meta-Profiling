"""Time the kernel functions that run at every scheduler tick (experiment `tick`).

Uses the ftrace function profiler: per CPU, how often each chosen function ran
and for how long. Nothing here depends on the processor. Which functions exist
depends on the kernel build (the compiler may inline one), so the names come
from config/testbed.toml and are checked against the running kernel.
"""
import os
import re

ROOTS = ("/sys/kernel/tracing", "/sys/kernel/debug/tracing")
NEEDED = ("function_profile_enabled", "set_ftrace_filter", "available_filter_functions")


def root():
    return next((p for p in ROOTS if all(os.path.exists(f"{p}/{f}") for f in NEEDED)), None)


def traceable(names):
    """Those of `names` the function profiler can time on this kernel."""
    base = root()
    if not base:
        return []
    try:
        with open(f"{base}/available_filter_functions") as f:
            have = {line.split()[0] for line in f if line.strip()}
    except OSError:
        return []
    return [n for n in names if n in have]


def parse(text):
    """`trace_stat/functionN` -> {function: (hits, total ns)}; ns is None if times are off."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*(\S+)\s+(\d+)(?:\s+([\d.]+) us)?", line)
        if m and m.group(1) != "Function":
            out[m.group(1)] = (int(m.group(2)), float(m.group(3)) * 1e3 if m.group(3) else None)
    return out


def columns(stats, names, seconds):
    """CSV columns: calls per second and ns per call, for the outer and the inner function."""
    row = {}
    for prefix, name in zip(("tick_fn", "adjust_fn"), names):
        if name in stats:
            hits, ns = stats[name]
            row[f"{prefix}_hz"] = hits / seconds
            row[f"{prefix}_ns"] = ns / hits if ns is not None and hits else ""
    return row


class FunctionProfile:
    """start(), then stop(seconds) -> CSV columns. Restores the tracer's settings."""

    def __init__(self, cpu, names):
        self.cpu, self.names, self.found = int(cpu), list(names), traceable(names)
        self.root = root()
        if not self.found:
            raise RuntimeError(f"the function profiler cannot time any of {', '.join(names)}")

    def _write(self, rel, value):
        with open(f"{self.root}/{rel}", "w") as f:
            f.write(value)

    def start(self):
        self._write("function_profile_enabled", "0")
        self._write("set_ftrace_filter", "\n".join(self.found) + "\n")
        self._write("function_profile_enabled", "1")  # also clears the old counts

    def stop(self, seconds):
        try:
            self._write("function_profile_enabled", "0")
            with open(f"{self.root}/trace_stat/function{self.cpu}") as f:
                return columns(parse(f.read()), self.names, seconds)
        finally:
            self.cancel()

    def cancel(self):
        try:
            self._write("function_profile_enabled", "0")
            self._write("set_ftrace_filter", "\n")  # empty: no filter, the default
        except OSError:
            pass
