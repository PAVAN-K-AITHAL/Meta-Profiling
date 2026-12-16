"""Time perf's interrupt handler directly, with kernel tracepoints.

nmi:nmi_handler reports how long each NMI handler ran. It uses the kernel
clock, so it keeps working while the PMU is off: this is the direct test of
the claim that uncounted cycles are time inside perf's handler.

Two more numbers help explain the kernel cycles that *are* counted: time in
other NMI handlers (GHES error polling, backtrace...), and how often the handler
deferred work to an irq_work interrupt.
"""
import os
import re
import statistics

_NMI = re.compile(r"\s(\d+\.\d+): nmi_handler: (\S+?)(?:\(\))? delta_ns[:=]\s*(\d+)")
EVENTS = ("events/nmi/nmi_handler/enable", "events/irq_vectors/irq_work_entry/enable")


def parse(text):
    """Trace text -> dict of per-window measurements."""
    rows = [(float(t), name, int(ns)) for t, name, ns in _NMI.findall(text)]
    perf = [(t, ns) for t, name, ns in rows if name.startswith("perf_event_nmi_handler")]
    if len(perf) < 2:
        raise RuntimeError("no perf_event_nmi_handler entries in the trace")
    span = perf[-1][0] - perf[0][0]
    other = sum(ns for _, name, ns in rows if not name.startswith("perf_event_nmi_handler"))
    return {"nmi_count": len(perf),
            "nmi_ns_mean": statistics.fmean(ns for _, ns in perf),
            "nmi_ns_per_s": sum(ns for _, ns in perf) / span,
            "nmi_other_ns_mean": other / len(perf),
            "irq_work_per_nmi": text.count(" irq_work_entry: ") / len(perf)}


def tracefs():
    """Where tracefs offers nmi:nmi_handler, or None."""
    return next((p for p in ("/sys/kernel/tracing", "/sys/kernel/debug/tracing")
                 if os.path.exists(f"{p}/{EVENTS[0]}")), None)


class NmiTrace:
    def __init__(self, cpu):
        self.cpu = int(cpu)
        self.root = tracefs()
        if not self.root:
            raise RuntimeError("tracepoint nmi:nmi_handler not found (is tracefs mounted?)")
        self.events = [e for e in EVENTS if os.path.exists(f"{self.root}/{e}")]
        self.saved = {}

    def _read(self, rel):
        with open(f"{self.root}/{rel}") as f:
            return f.read()

    def _write(self, rel, value):
        with open(f"{self.root}/{rel}", "w") as f:
            f.write(str(value))

    def start(self):
        buf = f"per_cpu/cpu{self.cpu}/buffer_size_kb"
        for rel in ("tracing_cpumask", buf, *self.events, "tracing_on"):
            self.saved[rel] = self._read(rel).split()[0]
        self._write("tracing_on", 0)
        self._write("tracing_cpumask", format(1 << self.cpu, "x"))
        self._write(buf, 131072)
        for e in self.events:
            self._write(e, 1)
        self._write("trace", "")
        self._write("tracing_on", 1)

    def _restore(self):
        for rel, v in self.saved.items():
            try:
                self._write(rel, v)
            except OSError:
                pass
        self.saved = {}

    def stop(self):
        self._write("tracing_on", 0)
        try:
            text = self._read(f"per_cpu/cpu{self.cpu}/trace")
            lost = re.search(r"overrun: (\d+)", self._read(f"per_cpu/cpu{self.cpu}/stats"))
        finally:
            self._write("trace", "")
            self._restore()
        if lost and int(lost.group(1)):
            raise RuntimeError(f"the trace overflowed ({lost.group(1)} events lost)")
        return parse(text)
