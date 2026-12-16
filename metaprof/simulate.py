"""A stand-in for the hardware, to test the pipeline anywhere.

It generates data from a known cost model, so the tests can check that the
analysis recovers what was put in. Simulated rows carry simulated=1 and every
report made from them says so. They are never results.

The truth mimics the pilot: the handler is evicted at a rate set by the
program's L1D replacements, so a program that barely touches memory keeps it
warm; the handler runs ~200 ns before the counters stop; and the syscall
workload spends most of its time in the kernel.
"""
import random

from .backend import Context, expected_for_work, expected_samples, invalid_reason
from .perfstat import COVARIATES, EXTRA_EVENTS
from .profilers import HUGE_PERIOD

GHZ = 2.1
# Ground truth: cycles per sample
K0, K1 = 4500.0, 2500.0      # counted kernel work: warm, extra when cold
X0, X1 = 2300.0, 1500.0      # handler (uncounted): warm, extra when cold
UNWIND_BASE, FRAME = 1500.0, 96.0
H, R0 = 5000.0, 3e-4         # eviction: g = c (r + R0) / (c (r + R0) + H)
TRUE_COVARIATE = "l1d_misses"
HANDLER_OFFSET_NS = 200.0    # handler time before the counters stop
TIMER = 9000.0               # cost of a timer-driven sample (all counted)
POLLUTION = 0.10             # IPC loss as a share of the time stolen
SERVICE_KERNEL_SHARE = 0.25  # services' own kernel time (network stack, system calls)
FREQ_FIXED = 0.003           # perf -F: CPU share taken whatever the rate, half of it uncounted
# What each boot kind changes
GHES_K = 3000.0              # counted cycles per sample the GHES handler adds (gone in ghes-off)
ENTRY_X = 600.0              # uncounted cycles mitigations add at interrupt entry and exit
TICK_HZ = 250                # scheduler ticks per second
TICK_COST = 4000.0           # cycles per tick; nohz-full stops ticks unless perf uses -F
SWITCH_COST = {"cpu": 1500.0, "task": 6000.0}  # cycles a profiler adds per context switch

PROGRAM_DEPTH = {"xz": 0, "xz_long": 0, "sort": 1, "json": 0, "sqlite": 0,
                 "xz_fp": 6, "sort_fp": 14, "json_fp": 18, "sqlite_fp": 32}
# context switches per second over the service CPUs, and the spread of service times (SD / mean)
SWITCHES = {"nginx": 30_000, "redis": 9_000, "postgres": 50_000, "goapi": 20_000, "javaapi": 8_000}
SERVICE_CV = {"nginx": 1.0, "redis": 0.6, "postgres": 0.7, "goapi": 0.6, "javaapi": 0.3}
SERVICE = {"nginx": (60_000, 25), "redis": (90_000, 15), "postgres": (12_000, 30),
           "goapi": (8_000, 25), "javaapi": (2_200, 40)}
# events per cycle without a profiler: L1D replacements, L3 references, branch misses
CHASE_L1D = {16: 3e-5, 128: 0.074, 1024: 0.026, 8192: 0.024, 262144: 0.0094}
OTHER = {"alu": (3e-6, 1e-6, 5e-5), "branchy": (0.012, 0.02, 0.022), "syscall": (3e-6, 1e-6, 3e-5),
         "xz": (0.01, 0.002, 0.004), "xz_long": (0.01, 0.002, 0.004), "sort": (0.02, 0.004, 0.01), "json": (0.005, 0.0005, 0.003),
         "sqlite": (0.008, 0.001, 0.004), "nginx": (0.015, 0.003, 0.004),
         "redis": (0.01, 0.002, 0.002), "postgres": (0.02, 0.004, 0.006),
         "goapi": (0.012, 0.002, 0.003), "javaapi": (0.02, 0.003, 0.005)}
OTHER.update({f"{p}_fp": OTHER[p] for p in ("xz", "sort", "json", "sqlite")})


def rates(w):
    """{column: events per cycle} for a workload."""
    if w.mode == "chase":
        l1d = CHASE_L1D.get(w.kb, 0.02)
        v = (l1d, 0.0 if w.kb <= 128 else 0.01, 3e-5)
    else:
        v = OTHER[w.mode or w.name]
    return dict(zip(COVARIATES.values(), v))


def truth(cfg, depth, rate, ghz=GHZ):
    """-> (samples per cycle of window, k, x) for one configuration."""
    if cfg.tool == "none" or cfg.period >= HUGE_PERIOD:
        return 0.0, 0.0, 0.0
    period = cfg.period or ghz * 1e9 / cfg.freq
    unwind = 0 if cfg.callgraph == "off" else UNWIND_BASE + FRAME * depth
    if cfg.tool != "perf" or cfg.event == "cpu-clock":
        return cfg.freq / (ghz * 1e9), TIMER + unwind, 0.0
    g = period * (rate + R0) / (period * (rate + R0) + H)
    k, x = K0 + K1 * g, X0 + X1 * g + unwind
    if cfg.freq:
        return cfg.freq / (ghz * 1e9), k, x
    own = k if cfg.event.endswith(":u") else 0
    return 1 / (period + own + x), k, x


def fixed(cfg):
    """The share perf's frequency mode takes whatever its rate."""
    return FREQ_FIXED if cfg.tool == "perf" and cfg.freq and cfg.event == "cycles" else 0.0


def stolen(cfg, depth, rate):
    n, k, x = truth(cfg, depth, rate)
    return min(0.995, n * (k + x) + fixed(cfg))


class SimBackend:
    def __init__(self, cfg, session, seed=1):
        self.cfg, self.session, self.rng = cfg, session, random.Random(seed)
        self.trace_slope = 1.0  # handler time per uncounted time; a test sets 0.7

    def open(self, exp, w, block):
        return Context(exp, w, block, extra=EXTRA_EVENTS[block % len(EXTRA_EVENTS)])

    def close(self, ctx):
        pass

    def end_experiment(self):
        pass

    def measure(self, ctx, cfg):
        return getattr(self, "_" + ctx.exp.kind)(ctx, cfg)

    def _counts(self, cfg, extra, cycles, r):
        """Covariate counts: all of them without a profiler, else the block's one."""
        n = lambda col: r[col] * cycles * (1 + self.rng.gauss(0, 0.003))  # noqa: E731
        if cfg.tool == "none":
            return {col: n(col) for col in r}
        return {COVARIATES[extra]: n(COVARIATES[extra])}

    def _window(self, ctx, cfg):
        g, w = self.rng.gauss, ctx.workload
        r = rates(w)
        ns = 5.004e9 * (1 + g(0, 1e-5))
        total = ns * GHZ
        n, k, x = truth(cfg, w.depth, r[TRUE_COVARIATE])
        if n:  # what this boot leaves out of every sample
            k -= GHES_K if self.session.ghes == "off" else 0
            x -= ENTRY_X if self.session.mitigations == "off" else 0
        quiet = self.session.nohz == "on"
        ticks = TICK_HZ if not quiet or cfg.tool == "perf" and cfg.freq else 1
        ticking = TICK_COST * (ticks - (1 if quiet else TICK_HZ)) / (GHZ * 1e9)
        per = n * (k + x) * (1 + g(0, 0.002)) if n else 0.0
        lost = min(0.995, per + fixed(cfg) + ticking)
        samples = n * total
        unc = (per * total * (x / (k + x)) if n else 0.0) + fixed(cfg) * total / 2
        # The program's own kernel work (share s of its time when unprofiled)
        # goes with its progress p; pollution f slows only its user code.
        s = (0.9 if w.mode == "syscall" else 0.003) * (1 + g(0, 2e-5))
        f = 1 - POLLUTION * lost
        progress = (1 - lost) / (s + (1 - s) / f)
        user = (1 - s) * progress * total / f
        kern = s * progress * total + (lost * total - unc)
        ipc = 1.2 * (1 + g(0, 2e-4)) * f
        row = {"window_ns": ns, "instr_u": user * ipc, "cycles_u": user, "cycles_k": kern,
               "ref_cycles": user + kern, "extra_event": ctx.extra,
               **self._counts(cfg, ctx.extra, user + kern, r)}
        if "nohz-full" in ctx.exp.boot_kinds:
            row["timer_irq_hz"] = ticks
        if ctx.exp.diagnostics:
            # 25 is the kernel's default: at 0, as hardened, it would neither warn nor slow perf
            row.update(perf_cpu_pct=25, perf_rate_before=10_000_000, perf_rate_after=10_000_000,
                       dmesg_new=0, dmesg_too_long=0)
        if cfg.tool == "none":
            return row, ""
        if cfg.ftrace:
            row.update(tick_fn_hz=ticks, tick_fn_ns=FREQ_FIXED * 1e9 / TICK_HZ + 150 if cfg.freq else 150,
                       **({"adjust_fn_hz": ticks, "adjust_fn_ns": FREQ_FIXED * 1e9 / TICK_HZ} if cfg.freq else {}))
        rec = ns / 1e9 + 0.6
        early = cfg.period and cfg.period <= 20_000 and self.rng.random() < 0.05
        row.update(tool_cycles=200 * samples + 3e5, tool_task_ms=1 + samples / 1e4,
                   tool_window_ns=5e9, rec_s=rec, lost=0, throttled=0,
                   file_samples=int(samples / (ns / 1e9) * rec * (0.1 if early else 1)))
        if ctx.exp.diagnostics:
            row.update(tool_cpu_s=0.001 + samples / 1e7, wakeups=1 + int(samples / 3e4))
            if early:  # the cause to be found: the kernel lowered perf's sample-rate limit
                row.update(dmesg_new=1, dmesg_too_long=1, perf_rate_after=79_000)
        if cfg.tool == "perf" and samples:  # an early stop shows as a long pause mid-run
            row.update(span_s=rec - 0.001, max_gap_s=0.9 * rec if early else 3 * ns / 1e9 / samples,
                       gap_at_s=0.05 * rec if early else rec / 2)
        if cfg.trace:
            per = (x / GHZ * self.trace_slope + HANDLER_OFFSET_NS) * (1 + g(0, 0.005))
            row.update(nmi_count=int(samples), nmi_ns_mean=per,
                       nmi_ns_per_s=per * samples / (ns / 1e9),
                       nmi_other_ns_mean=2500 - (GHES_K / GHZ if self.session.ghes == "off" else 0),
                       irq_work_per_nmi=0.001)
        if cfg.period < HUGE_PERIOD:
            row["expected_samples"] = expected_samples(cfg, row, rec)
        return row, invalid_reason(cfg, row)

    def _timed(self, cfg, depth, base, noise, r, count):
        lost = stolen(cfg, depth, r[TRUE_COVARIATE]) if cfg.tool != "none" else 0
        seconds = base / (1 - min(lost * (1 + POLLUTION), 0.99)) * (1 + self.rng.gauss(0, noise))
        row = {"seconds": seconds}
        if count:  # counters during the run: the program's own cycles do not change
            own = base * GHZ * 1e9
            k = 0.02 * own
            u = (own - k) * (1 + POLLUTION * lost)
            row.update(window_ns=seconds * 1e9 + 2e8, instr_u=(own - k) * 1.2, cycles_u=u,
                       cycles_k=k + lost * seconds * GHZ * 1e9 * 0.5,
                       **self._counts(cfg, EXTRA_EVENTS[0], own, r))
        if cfg.tool != "none":
            row.update(rec_s=base + 0.5, lost=0, throttled=0, file_samples=1000,
                       mean_depth=depth + 3)
            if count:
                row["expected_samples"] = expected_for_work(cfg, row)
                row["file_samples"] = round(row["expected_samples"])
                return row, invalid_reason(cfg, row)
        return row, ""

    def _stopwatch(self, ctx, cfg):
        w = ctx.workload
        return self._timed(cfg, w.depth, 5.0, 1e-3, rates(w), False)

    def _program(self, ctx, cfg):
        w = ctx.workload
        return self._timed(cfg, PROGRAM_DEPTH[w.name], 4.0, 3e-3, rates(w), True)

    def _service(self, ctx, cfg):
        w = ctx.workload
        cap, depth = SERVICE[w.name]
        r = rates(w)
        lost = stolen(cfg, depth, r[TRUE_COVARIATE]) if cfg.tool != "none" else 0
        cpus = 1 if w.name == "redis" else 2
        g = self.rng.gauss
        if ctx.exp.switches and lost:  # both CPUs' switches, as a share of the busy CPUs
            lost += SWITCH_COST[cfg.scope] * SWITCHES[w.name] / (cpus * GHZ * 1e9)
        mu = cap * (1 - lost)
        if w.load == "sat":
            rps, lat = mu * (1 + g(0, 0.006)), 32 / mu * 1e3
        else:
            rps = cap * int(w.load) / 100
            lat = 1e3 * cpus / mu / (1 - (rps / mu) ** cpus) * (1 + g(0, 0.02))
        row = {"rps": rps, "requests": int(rps * 12), "errors": 0,
               "cpu_s": rps * 12 * cpus / mu, "lat_mean_ms": lat, "lat_p50_ms": lat * 0.7,
               "lat_p90_ms": lat * 2.3, "lat_p99_ms": lat * 4.6, "lat_p999_ms": lat * 7,
               "lat_max_ms": lat * 9, "lat_sd_ms": lat * SERVICE_CV[w.name],
               "offered_rps": "" if w.load == "sat" else rps}
        busy = 1.0 if w.load == "sat" else rps / mu  # saturated CPUs never idle
        row.update(self._service_cpus(cfg, w, depth, r, lost, busy, cpus))
        if cfg.tool != "none":
            row.update(rec_s=12, lost=0, throttled=0, file_samples=1000,
                       mean_depth=depth + 3 if cfg.name == "perf_999" else "",
                       side_mmap=400, side_comm=60, side_fork=80, side_switch=0)
        if ctx.exp.switches:
            row.update(ctx_switches=SWITCHES[w.name] * (1 - lost) * (1 + g(0, 0.01)), migrations=40)
        return row, ""

    def _service_cpus(self, cfg, w, depth, r, lost, busy, cpus):
        """Counters on the service CPUs. Of the share `lost`, POLLUTION/(1+POLLUTION)
        is the service's own code running slower; the rest is the handler, split
        into counted (k) and uncounted (x) time as in a window."""
        ns = 12e9 * (1 + self.rng.gauss(0, 1e-5))
        total = ns * GHZ * cpus * busy
        slow = lost * POLLUTION / (1 + POLLUTION)
        _, k, x = truth(cfg, depth, r[TRUE_COVARIATE])
        handler = lost - slow
        kern_h, unc = (handler * k / (k + x), handler * x / (k + x)) if lost else (0.0, 0.0)
        own, s = (1 - lost) * total, SERVICE_KERNEL_SHARE
        user = (1 - s) * own + slow * total
        kern = s * own + kern_h * total
        cycles = user + kern
        return {"window_ns": ns, "instr_u": (1 - s) * own * 0.9, "cycles_u": user,
                "cycles_k": kern, "ref_cycles": cycles, "cycles": cycles,
                **(self._counts(cfg, None, cycles, r) if cfg.tool == "none" else {})}
