"""Profilers under test (Layer 2): perf record, bcc profile, bpftrace.

A ProfilerSpec describes one configuration. start() launches it pinned to
PROFILER_CPU and returns a handle. stop() ends it and reports what it
actually delivered: samples, lost samples, throttle events, and bytes
written. Delivered samples are the denominator that makes different rates
and different profilers comparable ("cost per sample").
"""
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass, field, asdict


@dataclass
class ProfilerSpec:
    id: str
    kind: str                       # none | perf | bcc | bpftrace
    event: str = ""                 # perf event (cycles, cycles:k, cpu-clock)
    mode: str = ""                  # c (period) | F (frequency)
    value: int = 0                  # period or Hz
    callgraph: str = "none"         # none | fp | dwarf | lbr | both (eBPF k+u)
    extra: list = field(default_factory=list)

    def params(self):
        d = asdict(self)
        d.pop("extra")
        return {f"prof_{k}" if k != "id" else "profiler": v for k, v in d.items()}


# --------------------------------------------------------------------------
# Builders (the vocabulary used by matrices.py)
# --------------------------------------------------------------------------

NONE = ProfilerSpec("none", "none")


def perf(event="cycles", mode="c", value=100000, callgraph="fp", extra=None):
    ev = {"cycles": "", "cycles:k": "k", "cpu-clock": "clk"}.get(event, event)
    cg = {"none": "", "fp": "_g", "dwarf": "_dwarf", "lbr": "_lbr"}[callgraph]
    val = f"{value // 1000}k" if mode == "c" and value % 1000 == 0 else str(value)
    pid = f"perf_{mode}{val}{cg}" + (f"_{ev}" if ev else "")
    return ProfilerSpec(pid, "perf", event, mode, value, callgraph, list(extra or []))


def bcc(hz=99):
    return ProfilerSpec(f"bcc_F{hz}", "bcc", "cpu-clock", "F", hz, "both")


def bpftrace(hz=99):
    return ProfilerSpec(f"bpftrace_F{hz}", "bpftrace", "cpu-clock", "F", hz, "both")


# --------------------------------------------------------------------------
# Launch / stop
# --------------------------------------------------------------------------

@dataclass
class Running:
    spec: ProfilerSpec
    proc: subprocess.Popen
    data_path: str
    log_path: str
    out_path: str
    started: float
    ready_s: float = 0.0

    @property
    def pids(self):
        return [self.proc.pid]


def _target_args(spec, target):
    """target = {'mode': 'cpu', 'cpu': n} | {'mode': 'pid', 'pid': n} | {'mode': 'all'}"""
    if spec.kind in ("perf", "bcc"):
        if target["mode"] == "cpu":
            return ["-C", str(target["cpu"])]
        if target["mode"] == "pid":
            return ["-p", str(target["pid"])]
        return ["-a"] if spec.kind == "perf" else []
    return []


def _bpftrace_script(spec, target, exit_after_s=None):
    flt = {"cpu": f" /cpu == {target.get('cpu')}/", "pid": f" /pid == {target.get('pid')}/",
           "all": ""}[target["mode"]]
    script = f"profile:hz:{spec.value}{flt} {{ @[kstack, ustack, comm] = count(); }}"
    if exit_after_s:
        script += f" interval:s:{int(exit_after_s)} {{ exit(); }}"
    return script


def session_argv(cfg, spec, target, data_path, seconds):
    """argv for a complete, self-terminating profiling session of `seconds`.

    Used by the lifecycle experiment to count start-up + sampling + shutdown.
    """
    if spec.kind == "perf":
        return argv_for(cfg, spec, target, data_path) + ["--", "sleep", str(seconds)]
    if spec.kind == "bcc":
        return argv_for(cfg, spec, target, data_path) + [str(int(seconds))]
    if spec.kind == "bpftrace":
        pin = ["taskset", "-c", str(cfg.PROFILER_CPU)]
        return pin + [cfg.BPFTRACE, "-e", _bpftrace_script(spec, target, seconds)] + spec.extra
    raise ValueError(spec.kind)


def argv_for(cfg, spec, target, data_path):
    pin = ["taskset", "-c", str(cfg.PROFILER_CPU)]
    if spec.kind == "perf":
        cg = {"none": [], "fp": ["-g"], "dwarf": ["--call-graph", "dwarf"],
              "lbr": ["--call-graph", "lbr"]}[spec.callgraph]
        rate = ["-c", str(spec.value)] if spec.mode == "c" else ["-F", str(spec.value)]
        return (pin + [cfg.PERF, "record", "-e", spec.event] + rate + cg
                + _target_args(spec, target) + spec.extra + ["-o", data_path])
    if spec.kind == "bcc":
        return (pin + [cfg.BCC_PROFILE, "-F", str(spec.value), "-f",
                       "--stack-storage-size", "65536"]
                + _target_args(spec, target) + spec.extra)
    if spec.kind == "bpftrace":
        return pin + [cfg.BPFTRACE, "-e", _bpftrace_script(spec, target)] + spec.extra
    raise ValueError(f"cannot launch profiler kind {spec.kind}")


def settle_seconds(cfg, spec):
    return {"perf": cfg.PERF_SETTLE_S, "bcc": cfg.BCC_SETTLE_S,
            "bpftrace": cfg.BPFTRACE_SETTLE_S}.get(spec.kind, 0.0)


def start(cfg, spec, target, tmpdir, tag):
    """Launch the profiler and wait until it is sampling. Returns Running or raises."""
    data_path = os.path.join(tmpdir, f"{tag}.data")
    log_path = os.path.join(tmpdir, f"{tag}.log")      # stderr
    out_path = os.path.join(tmpdir, f"{tag}.out")      # stdout (eBPF stacks)
    for p in (data_path, log_path, out_path):
        if os.path.exists(p):
            os.remove(p)
    argv = argv_for(cfg, spec, target, data_path)
    t0 = time.monotonic()
    proc = subprocess.Popen(argv, stdout=open(out_path, "w"), stderr=open(log_path, "w"))
    run = Running(spec, proc, data_path, log_path, out_path, t0)

    limit = settle_seconds(cfg, spec)
    if spec.kind == "bpftrace":
        # Ready once bpftrace reports that probes are attached.
        deadline = t0 + limit
        while time.monotonic() < deadline and proc.poll() is None:
            if "Attaching" in _read(log_path):
                break
            time.sleep(0.05)
        time.sleep(0.5)
    else:
        time.sleep(limit)
    if proc.poll() is not None:
        raise RuntimeError(f"{spec.id} exited during start-up: {_read(log_path)[-400:]}")
    run.ready_s = time.monotonic() - t0
    return run


def stop(cfg, run, keep_data=False):
    """SIGINT the profiler, wait for it to flush, and collect delivered-sample stats."""
    t0 = time.monotonic()
    if run.proc.poll() is None:
        run.proc.send_signal(signal.SIGINT)
    try:
        run.proc.wait(timeout=120)
    except subprocess.TimeoutExpired:
        run.proc.kill()
        run.proc.wait()
    stats = {"prof_stop_s": time.monotonic() - t0, "prof_ready_s": run.ready_s,
             "prof_rc": run.proc.returncode}
    if run.spec.kind == "perf":
        stats.update(perf_data_stats(cfg, run))
    elif run.spec.kind == "bcc":
        stats.update(samples_from_folded(_read(run.out_path)))
    elif run.spec.kind == "bpftrace":
        stats.update(samples_from_bpftrace_map(_read(run.out_path)))
    if not keep_data:
        for p in (run.data_path, run.data_path + ".old"):
            if os.path.exists(p):
                os.remove(p)
    return stats


# --------------------------------------------------------------------------
# Delivered-sample accounting
# --------------------------------------------------------------------------

_STAT_LINE = re.compile(r"^\s*([A-Z_]+) events:\s+(\d+)", re.M)
_CAPTURED = re.compile(r"Captured and wrote ([\d.]+) MB .*?\((\d+) samples\)")


def perf_data_stats(cfg, run):
    out = {"prof_samples": None, "prof_lost": None, "prof_throttle": None,
           "prof_unthrottle": None, "prof_lost_samples": None,
           "prof_bytes": os.path.getsize(run.data_path) if os.path.exists(run.data_path) else None}
    if out["prof_bytes"]:
        try:
            rep = subprocess.run(
                ["taskset", "-c", str(cfg.HOUSEKEEPING_CPUS), cfg.PERF, "report",
                 "-i", run.data_path, "--stats"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300)
            stats = dict((k, int(v)) for k, v in _STAT_LINE.findall(rep.stdout))
            out["prof_samples"] = stats.get("SAMPLE")
            out["prof_lost"] = stats.get("LOST", 0)
            out["prof_lost_samples"] = stats.get("LOST_SAMPLES", 0)
            out["prof_throttle"] = stats.get("THROTTLE", 0)
            out["prof_unthrottle"] = stats.get("UNTHROTTLE", 0)
        except (subprocess.TimeoutExpired, OSError):
            pass
    if out["prof_samples"] is None:  # fall back to perf record's exit banner
        m = _CAPTURED.search(_read(run.log_path))
        if m:
            out["prof_samples"] = int(m.group(2))
    return out


def samples_from_folded(text):
    """bcc profile -f prints 'frame;frame;... count' lines."""
    total = 0
    for line in text.splitlines():
        parts = line.rsplit(" ", 1)
        if len(parts) == 2 and parts[1].isdigit():
            total += int(parts[1])
    return {"prof_samples": total, "prof_bytes": len(text)}


_BT_COUNT = re.compile(r"\]:\s*(\d+)\s*$", re.M)


def samples_from_bpftrace_map(text):
    return {"prof_samples": sum(int(x) for x in _BT_COUNT.findall(text)),
            "prof_bytes": len(text)}


def _read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return ""
