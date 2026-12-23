"""The real measurement procedures, one per experiment kind."""
import os
import random
import re
import subprocess
import time
from dataclasses import dataclass

from . import config, ftrace, perfstat, system
from .nmitrace import NmiTrace
from .perfstat import RulerError
from .profilers import HUGE_PERIOD, Profiler, ProfilerError

SYNTH = config.WORKLOADS / "synth"
HELDOUT = config.WORKLOADS / "heldout.py"
# A profiler that took far fewer (or more) samples than its period implies was
# not really running at that period.
RATIO_LIMITS = (0.90, 1.10)


@dataclass
class Context:
    """What one group keeps alive: a workload process, or a running service."""
    exp: object
    workload: object
    block: int
    proc: subprocess.Popen = None
    extra: str = ""
    steps: int = 0
    service: object = None


def expected_samples(cfg, row, rec_s):
    """Samples the profiler should have recorded while it was enabled."""
    if cfg.freq:
        return cfg.freq * rec_s
    counted = row["cycles_u"] + (0 if cfg.event.endswith(":u") else row["cycles_k"])
    return counted / cfg.period / (row["window_ns"] / 1e9) * rec_s


def expected_for_work(cfg, row):
    """The same, for fixed work counted from start to end: one per period of cycles."""
    counted = row["cycles_u"] + (0 if cfg.event.endswith(":u") else row["cycles_k"])
    return counted / cfg.period


def invalid_reason(cfg, row):
    """Why this measurement must not be used, or '' if it is fine."""
    if cfg.tool == "none" or cfg.period >= HUGE_PERIOD:
        return ""
    if row.get("lost"):
        return f"lost samples ({row['lost']})"
    if row.get("throttled"):
        return f"throttled ({row['throttled']})"
    if not row.get("file_samples"):
        return "no samples recorded"
    expected = row.get("expected_samples")
    if expected and expected >= 20:
        ratio = row["sample_ratio"] = row["file_samples"] / expected
        # eBPF tools start sampling before we notice, and perf's frequency mode
        # hunts for its period, so only fixed-period sampling is checked tightly.
        lo, hi = RATIO_LIMITS if cfg.period else (0.5, 2.0)
        if not lo <= ratio <= hi:
            return f"sample count is {ratio:.2f}x the expected (profiler stopped early?)"
    return ""


class RealBackend:
    def __init__(self, cfg, session):
        self.cfg, self.session, self.m, self.c = cfg, session, cfg["measure"], cfg["cpus"]
        self.services = None
        subprocess.run(["make", "-C", str(config.WORKLOADS), "synth"], check=True,
                       stdout=subprocess.DEVNULL)

    # -- groups --------------------------------------------------------------

    def open(self, exp, w, block):
        ctx = Context(exp, w, block)
        if exp.kind == "window":
            ctx.extra = perfstat.EXTRA_EVENTS[block % len(perfstat.EXTRA_EVENTS)]
            ctx.proc = self._start_synth(w)
        elif exp.kind == "stopwatch":
            ctx.steps = self.session.calibration(f"steps_{w.name}", lambda: self._calibrate(w))
        elif exp.kind == "program":
            self._prepare_heldout()
        elif exp.kind == "service":
            from .services import Services
            self.services = self.services or Services(self.cfg)
            ctx.service = self.services.ensure(w.name, block)
        return ctx

    def close(self, ctx):
        if ctx.proc:
            ctx.proc.kill()
            ctx.proc.wait()
            ctx.proc.stdout.close()

    def end_experiment(self):
        if self.services:
            self.services.down()
            self.services = None

    def _diagnose(self, prof, cfg, ctx):
        """Before a window -> a function that returns what changed by its end."""
        log, limits = system.kernel_log(), system.sampling_limits()

        def after(tool_cpu_s):
            new = system.new_log_lines(log, system.kernel_log())
            if new:
                with open(self.session.dir / "kernel.log", "a", encoding="utf-8") as f:
                    f.write(f"# {ctx.exp.name} block {ctx.block} {ctx.workload.name} {cfg.name}\n")
                    f.writelines(line + "\n" for line in new)
            row = {"perf_cpu_pct": limits["cpu_pct"], "perf_rate_before": limits["rate"],
                   "perf_rate_after": system.sampling_limits()["rate"], "dmesg_new": len(new),
                   "dmesg_too_long": sum("interrupt took too long" in line for line in new)}
            if cfg.tool == "perf":
                row.update(tool_cpu_s=tool_cpu_s, wakeups=prof.wakeups())
            return row
        return after

    def measure(self, ctx, cfg):
        """-> (row values, reason). An empty reason means the measurement is valid."""
        try:
            return getattr(self, "_" + ctx.exp.kind)(ctx, cfg)
        except (RulerError, ProfilerError, RuntimeError, OSError,
                subprocess.SubprocessError) as e:
            return {}, f"{type(e).__name__}: {e}".replace("\n", " ")[:300]

    def _profiler(self, cfg, cpus, pids=()):
        return Profiler(cfg, cpus, self.c["profiler"], self.m["data_dir"], pids,
                        self.cfg.get("tools"))

    # -- workloads -----------------------------------------------------------

    def _synth_cmd(self, w, steps=None):
        cmd = ["taskset", "-c", str(self.c["workload"]), str(SYNTH), w.mode, str(w.depth),
               str(w.kb), str(w.pad)]
        return cmd + ([str(steps)] if steps else [])

    def _start_synth(self, w):
        # A random-length environment variable shifts the stack, so results are
        # averaged over memory layouts instead of depending on one of them.
        env = dict(os.environ, METAPROF_PAD="x" * random.randrange(4096))
        p = subprocess.Popen(self._synth_cmd(w), stdout=subprocess.PIPE, text=True, env=env)
        if p.stdout.readline().strip() != "READY":
            p.kill()
            raise SystemExit(f"workload {w.name} failed to start")
        time.sleep(1)  # let the caches settle
        return p

    def _run_steps(self, w, steps):
        env = dict(os.environ, METAPROF_PAD="x" * random.randrange(4096))
        res = subprocess.run(self._synth_cmd(w, steps), capture_output=True, text=True,
                             timeout=300, env=env)
        m = re.search(r"SECONDS ([\d.]+)", res.stdout)
        if not m:
            raise RuntimeError(f"workload failed: {res.stderr[:200]}")
        return float(m.group(1))

    def _calibrate(self, w):
        steps = 1000
        while (t := self._run_steps(w, steps)) < 0.5:
            steps *= 4
        return max(1, int(steps * self.m["window_s"] / t))

    def _prepare_heldout(self):
        text = os.path.join(self.m["data_dir"], "heldout", "text")
        if not os.path.exists(text):  # /dev/shm is empty after a reboot
            subprocess.run(["python3", str(HELDOUT), "prepare", os.path.dirname(text)], check=True)
        return text

    # -- window: the two-sided measurement ------------------------------------

    def _window(self, ctx, cfg):
        c, seconds = self.c, self.m["window_s"]
        if ctx.proc.poll() is not None:
            raise SystemExit(f"workload {ctx.workload.name} died")
        prof = self._profiler(cfg, c["workload"])
        rulers, trace, nmi, functions, extra = [], None, {}, None, {}
        tick = self.cfg.get("tick", {}) if "nohz-full" in ctx.exp.boot_kinds else {}
        after = self._diagnose(prof, cfg, ctx) if ctx.exp.diagnostics else None
        try:
            prof.start()
            time.sleep(self.m["settle_s"])
            if cfg.trace:
                trace = NmiTrace(c["workload"])
                trace.start()
            if cfg.ftrace:
                functions = ftrace.FunctionProfile(c["workload"], tick["functions"])
                functions.start()
            t0 = time.monotonic()
            irqs = system.timer_interrupts(c["workload"], tick["timer_interrupt"]) if tick else None
            # Unprofiled windows have counters to spare: they count every covariate
            extras = list(perfstat.COVARIATES) if cfg.tool == "none" else [ctx.extra]
            rulers.append(perfstat.cpu_ruler(c["workload"], extras, seconds, c["ruler"]).start())
            if prof.pid:
                rulers.append(perfstat.pid_ruler(prof.pid, seconds, c["ruler"]).start())
            counts = [r.finish() for r in rulers]
            if irqs is not None:
                now = system.timer_interrupts(c["workload"], tick["timer_interrupt"])
                extra["timer_irq_hz"] = (now - irqs) / (time.monotonic() - t0)
            if functions:
                extra.update(functions.stop(time.monotonic() - t0))
                functions = None
            if trace:
                nmi, trace = trace.stop(), None
            used = prof.own_cpu_s() if after and prof.pid else ""
            quality = prof.stop()
            if after:
                extra.update(after(used))
        except BaseException:
            for r in rulers:
                r.cancel()
            if trace:
                try:
                    trace.stop()
                except (RuntimeError, OSError):
                    pass
            if functions:
                functions.cancel()
            prof.abort()
            raise
        cpu = counts[0]
        row = {"window_ns": cpu["window_ns"], "instr_u": cpu["instructions:u"],
               "cycles_u": cpu["cycles:u"], "cycles_k": cpu["cycles:k"],
               "ref_cycles": cpu.get("ref-cycles", ""), "extra_event": ctx.extra,
               **perfstat.covariates(cpu), **nmi, **extra, **quality}
        if len(counts) > 1:
            row.update(tool_cycles=counts[1].get("cycles", 0),
                       tool_task_ms=counts[1].get("task-clock", 0),
                       tool_window_ns=seconds * 1e9)
        if quality and cfg.period < HUGE_PERIOD:
            row["expected_samples"] = expected_samples(cfg, row, quality["rec_s"])
            if cfg.tool == "perf":  # after the window: costs the measurement nothing
                row.update(prof.sample_times())
        return row, invalid_reason(cfg, row)

    # -- stopwatch and program: fixed work ------------------------------------

    def _timed(self, cfg, work):
        """Fixed work. work: a callable returning seconds, or a command to run.

        A command is started by perf stat, so the CPU is counted for exactly as
        long as it runs (not the idle time around it), and timed by the clock.
        """
        cpu = self.c["workload"]
        prof = self._profiler(cfg, cpu)
        ruler, counts = None, None
        try:
            prof.start()
            time.sleep(self.m["settle_s"])
            if callable(work):
                if "ruler" in cfg.name:
                    ruler = perfstat.cpu_ruler(cpu, perfstat.EXTRA_EVENTS[0], 600, self.c["ruler"])
                    ruler.start()
                    time.sleep(0.2)
                row = {"seconds": work()}
            else:
                extras = list(perfstat.COVARIATES) if cfg.tool == "none" else []
                run = perfstat.cpu_ruler(cpu, extras, 300, self.c["ruler"], command=work)
                t0 = time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
                counts = run.start().finish()
                row = {"seconds": time.clock_gettime(time.CLOCK_MONOTONIC_RAW) - t0}
                if run.returncode:
                    raise RuntimeError(f"{work[3]} exited with status {run.returncode}")
            row.update(prof.stop())
        except BaseException:
            prof.abort()
            raise
        finally:
            if ruler:
                ruler.cancel()
        if counts:
            row.update(window_ns=counts["window_ns"], instr_u=counts["instructions:u"],
                       cycles_u=counts["cycles:u"], cycles_k=counts["cycles:k"],
                       **perfstat.covariates(counts))
            if cfg.tool == "perf" and cfg.period < HUGE_PERIOD:
                row["expected_samples"] = expected_for_work(cfg, row)
        if cfg.tool == "perf" and cfg.callgraph == "fp":
            row["mean_depth"] = prof.mean_depth()
        return row, invalid_reason(cfg, row)

    def _stopwatch(self, ctx, cfg):
        return self._timed(cfg, lambda: self._run_steps(ctx.workload, ctx.steps))

    def _program(self, ctx, cfg):
        text = self._prepare_heldout()
        fp = str(config.FP_BIN)  # built with frame pointers by scripts/build_fp.sh
        argv = {"xz_fp": ["bash", "-c", "for i in 1 2 3 4; do \"$1/xz\" -T1 -1 -c -k \"$0\" >/dev/null; done",
                          text, fp],
                "sort_fp": ["bash", "-c", "for i in {1..60}; do LC_ALL=C \"$1/sort\" --parallel=1 -S 200M "
                            "-k5 \"$0\" >/dev/null; done", text, fp],
                "json_fp": [f"{fp}/python3", str(HELDOUT), "json"],
                "sqlite_fp": [f"{fp}/python3", str(HELDOUT), "sqlite"],
                "xz": ["xz", "-T1", "-1", "-c", "-k", text],
                # four times over (about 6 s): one 1.6 s run was too short to time
                "xz_long": ["bash", "-c", "for i in 1 2 3 4; do xz -T1 -1 -c -k \"$0\" >/dev/null; done",
                            text],
                "sort": ["bash", "-c", "for i in {1..60}; do LC_ALL=C sort --parallel=1 -S 200M -k5 \"$0\"; done", text],
                "json": ["python3", str(HELDOUT), "json"],
                "sqlite": ["python3", str(HELDOUT), "sqlite"]}[ctx.workload.name]
        return self._timed(cfg, ["taskset", "-c", str(self.c["workload"]), *argv])

    # -- services --------------------------------------------------------------

    def _service(self, ctx, cfg):
        w, svc = ctx.workload, ctx.service
        rate = 0.0
        if w.load != "sat":
            cap = self.session.calibration(f"capacity_{w.name}", svc.capacity)
            rate = cap * int(w.load) / 100
        prof = self._profiler(cfg, self.c["services"], svc.pids() if cfg.scope == "task" else ())
        try:
            prof.start()
            time.sleep(self.m["settle_s"])
            # The same arrival times for every config of a block, so arrival
            # randomness cancels in the comparison.
            ruler = self._service_ruler(cfg, ctx.exp)
            try:
                row = svc.load(rate, seed=ctx.block + 1)
                row.update(self._service_counts(ruler, w, cfg))
                ruler = None
            finally:
                if ruler:
                    ruler.cancel()
            row.update(prof.stop())
        except BaseException:
            prof.abort()
            raise
        if row["errors"]:
            return row, f"{row['errors']} failed requests"
        if rate and cfg.tool == "none" and row["rps"] < 0.97 * rate:
            return row, f"only {row['rps']:.0f} of {rate:.0f} req/s reached without a profiler"
        if cfg.name == "perf_999":
            row["mean_depth"] = prof.mean_depth()
        return row, invalid_reason(cfg, row)

    def _service_ruler(self, cfg, exp):
        """Counts the service CPUs in every run, profiled or not.

        User and kernel cycles and user instructions in every run split a
        throughput loss into slower service code, extra kernel work and the
        handler's uncounted time. Unprofiled runs also count the covariates for
        the model; profiled runs leave those counters to the profiler. Counting
        every config keeps the comparison symmetric, and the `stopwatch`
        experiment shows that counting costs nothing measurable.
        """
        extras = list(perfstat.COVARIATES) if cfg.tool == "none" else []
        extras += list(perfstat.SWITCH_EVENTS) if exp.switches else []
        return perfstat.cpu_ruler(self.c["services"], extras, 900, self.c["ruler"]).start()

    def _service_counts(self, ruler, w, cfg):
        """The counts are optional: throughput and latency need no counter.

        If they cannot be read (another tool holds the counters), the run is
        kept without its breakdown, and the log says so.
        """
        try:
            return service_row(ruler.interrupt())
        except perfstat.RulerError as e:
            self.session.log(f"  no counts: services {w.name} {w.load} {cfg.name}: {e}")
            return {}


def service_row(counts):
    """CSV columns from a ruler's counts on the service CPUs."""
    return {"window_ns": counts["window_ns"], "instr_u": counts["instructions:u"],
            "cycles_u": counts["cycles:u"], "cycles_k": counts["cycles:k"],
            "ref_cycles": counts.get("ref-cycles", ""),
            "cycles": counts["cycles:u"] + counts["cycles:k"], **perfstat.covariates(counts),
            **perfstat.switches(counts)}
