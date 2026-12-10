"""A stand-in for the hardware, to test the pipeline anywhere.

It generates data from a known cost model, so the tests can check that the
analysis recovers what was put in. Simulated rows carry simulated=1 and every
report made from them says so. They are never results.
"""
import random

from .backend import Context, expected_samples, invalid_reason
from .profilers import HUGE_PERIOD

GHZ = 2.1
# Ground truth: cycles per sample
K0, K1 = 4500.0, 2500.0      # counted kernel work: warm, extra when cold
X0, X1 = 2300.0, 1500.0      # handler (uncounted): warm, extra when cold
UNWIND_BASE, FRAME = 1500.0, 96.0
H = 600_000.0                # period at which a sample is half cold
TIMER = 9000.0               # cost of a timer-driven sample (all counted)
POLLUTION = 0.10             # IPC loss as a share of the time stolen
ATTACH_LOSS = 0.0

PROGRAM_DEPTH = {"xz": 6, "sort": 8, "json": 18, "sqlite": 22}
SERVICE = {"nginx": (60_000, 25), "redis": (90_000, 15), "postgres": (12_000, 30),
           "goapi": (8_000, 25), "javaapi": (2_200, 40)}


def truth(cfg, depth, ghz=GHZ):
    """-> (samples per cycle of window, k, x) for one configuration."""
    if cfg.tool == "none" or cfg.period >= HUGE_PERIOD:
        return 0.0, 0.0, 0.0
    period = cfg.period or ghz * 1e9 / cfg.freq
    unwind = 0 if cfg.callgraph == "off" else UNWIND_BASE + FRAME * depth
    if cfg.tool != "perf" or cfg.event == "cpu-clock":
        return cfg.freq / (ghz * 1e9), TIMER + unwind, 0.0
    cold = period / (period + H)
    k, x = K0 + K1 * cold, X0 + X1 * cold + unwind
    if cfg.freq:
        return cfg.freq / (ghz * 1e9), k, x
    own = k if cfg.event.endswith(":u") else 0
    return 1 / (period + own + x), k, x


def stolen(cfg, depth):
    n, k, x = truth(cfg, depth)
    return min(0.995, n * (k + x))


class SimBackend:
    def __init__(self, cfg, session, seed=1):
        self.cfg, self.session, self.rng = cfg, session, random.Random(seed)
        self.trace_ratio = 1.0

    def open(self, exp, w, block):
        return Context(exp, w, block)

    def close(self, ctx):
        pass

    def end_experiment(self):
        pass

    def measure(self, ctx, cfg):
        return getattr(self, "_" + ctx.exp.kind)(ctx, cfg)

    def _window(self, ctx, cfg):
        g, w = self.rng.gauss, ctx.workload
        ns = 5.004e9 * (1 + g(0, 1e-5))
        total = ns * GHZ
        base_k = 0.003 * total * (1 + g(0, 0.01))
        n, k, x = truth(cfg, w.depth)
        lost = min(0.995, n * (k + x) * (1 + g(0, 0.002))) if n else 0.0
        samples = n * total
        unc = lost * total * (x / (k + x)) if n else 0.0
        kern = base_k + (lost * total - unc)
        user = total - unc - kern
        ipc = 1.2 * (1 + g(0, 2e-4)) * (1 - POLLUTION * lost)
        row = {"window_ns": ns, "instr_u": user * ipc, "cycles_u": user, "cycles_k": kern,
               "ref_cycles": user + kern, "extra_event": "branch-misses", "extra_count": 1e6}
        if cfg.tool == "none":
            return row, ""
        rec = ns / 1e9 + 0.6
        early = cfg.period and cfg.period <= 20_000 and self.rng.random() < 0.05
        row.update(tool_cycles=200 * samples + 3e5, tool_task_ms=1 + samples / 1e4,
                   tool_window_ns=5e9, rec_s=rec, lost=0, throttled=0,
                   file_samples=int(samples / (ns / 1e9) * rec * (0.1 if early else 1)))
        if cfg.trace:
            row.update(nmi_count=int(samples), nmi_ns_mean=x / GHZ,
                       nmi_ns_per_s=unc / total * 1e9 * self.trace_ratio,
                       nmi_other_ns_mean=0, irq_work_per_nmi=1.0)
        if cfg.period < HUGE_PERIOD:
            row["expected_samples"] = expected_samples(cfg, row, rec)
        return row, invalid_reason(cfg, row)

    def _timed(self, cfg, depth, base, noise):
        lost = stolen(cfg, depth) * (1 + POLLUTION) if cfg.tool != "none" else 0
        row = {"seconds": base / (1 - min(lost, 0.99)) * (1 + self.rng.gauss(0, noise))}
        if cfg.tool != "none":
            row.update(rec_s=6, lost=0, throttled=0, file_samples=1000, mean_depth=depth + 3)
        return row, ""

    def _stopwatch(self, ctx, cfg):
        return self._timed(cfg, ctx.workload.depth, 5.0, 1e-3)

    def _program(self, ctx, cfg):
        return self._timed(cfg, PROGRAM_DEPTH[ctx.workload.name], 4.0, 3e-3)

    def _service(self, ctx, cfg):
        cap, depth = SERVICE[ctx.workload.name]
        lost = stolen(cfg, depth) if cfg.tool != "none" else 0
        cpus = 1 if ctx.workload.name == "redis" else 2
        g = self.rng.gauss
        mu = cap * (1 - lost)
        if ctx.workload.load == "sat":
            rps, lat = mu * (1 + g(0, 0.006)), 32 / mu * 1e3
        else:
            rps = cap * int(ctx.workload.load) / 100
            lat = 1e3 * cpus / mu / (1 - (rps / mu) ** cpus) * (1 + g(0, 0.02))
        row = {"rps": rps, "requests": int(rps * 12), "errors": 0,
               "cpu_s": rps * 12 * cpus / mu, "lat_mean_ms": lat, "lat_p50_ms": lat * 0.7,
               "lat_p90_ms": lat * 2.3, "lat_p99_ms": lat * 4.6, "lat_p999_ms": lat * 7,
               "lat_max_ms": lat * 9,
               "offered_rps": "" if ctx.workload.load == "sat" else rps}
        if cfg.tool != "none":
            row.update(rec_s=12, lost=0, throttled=0, file_samples=1000,
                       mean_depth=depth + 3 if cfg.name == "perf_999" else "")
        return row, ""
