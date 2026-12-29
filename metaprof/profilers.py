"""The profilers under test, and checks that each really sampled."""
import os
import re
import select
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass, replace
from pathlib import Path

from .config import parse_cpus

BCC = os.environ.get("BCC_PROFILE", "profile-bpfcc")
HUGE_PERIOD = 10**12  # about 8 minutes of cycles: attached, but never samples


@dataclass(frozen=True)
class Config:
    """One cell of an experiment. Exactly one of period/freq for a sampler."""
    name: str
    tool: str = "none"        # none | perf | bcc | bpftrace
    event: str = "cycles"
    period: int = 0
    freq: int = 0
    callgraph: str = "off"    # off | fp | lbr | dwarf
    trace: bool = False       # time the NMI handler during the window
    ftrace: bool = False      # time the kernel's per-tick functions during the window
    scope: str = "cpu"        # cpu: every task on the target CPUs | task: the target processes


BASELINE = Config("none")
PLACEBO = Config("none2")     # a second baseline: every block holds its own A/A test
ATTACH = Config("attach", "perf", period=HUGE_PERIOD, callgraph="fp")


def perf_c(period, callgraph="fp", event="cycles", name=None, **kw):
    label = f"{period / 1000:g}K" if period % 10**6 else f"{period // 10**6}M"
    return Config(name or f"c{label}" + ("" if callgraph == "fp" else f"_{callgraph}"),
                  "perf", event, period=period, callgraph=callgraph, **kw)


def perf_f(freq, event="cycles", name=None):
    return Config(name or f"perf_{freq}", "perf", event, freq=freq, callgraph="fp")


def ebpf(tool, freq):
    return Config(f"{tool}_{freq}", tool, freq=freq, callgraph="fp")


class ProfilerError(Exception):
    pass


EBPF_TOOLS = ("bcc", "bpftrace")


def ebpf_env(tools, base=None):
    """Environment for bpftrace and BCC, from the config's [tools] section.

    ebpf_lib_dir goes first in LD_LIBRARY_PATH and ebpf_python_dir first in
    PYTHONPATH, so the profilers load the libbcc and Python bcc module found
    there instead of the system's (machine 2: a source-built bcc 0.31 replaced
    Ubuntu's 0.18, and its built-in LLVM crashes bpftrace 0.14). None when
    neither is set: the profilers then inherit the environment unchanged.
    """
    tools = tools or {}
    add = {"LD_LIBRARY_PATH": tools.get("ebpf_lib_dir", ""),
           "PYTHONPATH": tools.get("ebpf_python_dir", "")}
    if not any(add.values()):
        return None
    env = dict(os.environ if base is None else base)
    for var, d in add.items():
        if d:
            env[var] = ":".join(x for x in (d, env.get(var, "")) if x)
    return env


def _wait(cond, timeout, step=0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return False


class Profiler:
    """Runs one profiler on `profiler_cpu`, sampling `target_cpus`.

    perf record starts disabled and is switched on and off through its control
    FIFO, so the exact sampling time is known. That gives an expected sample
    count, which is how a profiler that quietly stopped early is caught: perf
    reports neither lost nor throttled samples in that case.
    """

    def __init__(self, cfg, target_cpus, profiler_cpu, data_dir, pids=(), tools=None):
        self.cfg, self.cpus, self.cpu = cfg, str(target_cpus), str(profiler_cpu)
        self.pids = pids
        self.env = ebpf_env(tools) if cfg.tool in EBPF_TOOLS else None
        if cfg.scope == "task" and not pids:
            raise ProfilerError(f"{cfg.name} needs the target's process ids")
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.data, self.log = self.dir / "perf.data", self.dir / "profiler.log"
        self.proc = self.ctl = self.ack = self.out = None

    def argv(self):
        c = self.cfg
        if c.tool == "perf":
            # -m: a 4 MB ring buffer per CPU. The default lost samples at the
            # highest rates and with DWARF stacks.
            # -p follows the processes' threads, and their children (perf inherits by default)
            target = (["-p", ",".join(map(str, self.pids))] if c.scope == "task"
                      else ["-C", self.cpus])
            cmd = ["perf", "record", "-e", c.event, *target, "-o", str(self.data),
                   "--no-buildid", "-D", "-1", "-m", "1024",
                   f"--control=fifo:{self.dir}/ctl,{self.dir}/ack"]
            cmd += ["-c", str(c.period)] if c.period else ["-F", str(c.freq)]
            if c.callgraph != "off":
                cmd += ["--call-graph", c.callgraph]
            return cmd
        if c.tool == "bcc":
            # -C takes a single CPU; without it BCC samples all of them
            one = ["-C", self.cpus] if self.cpus.isdigit() else []
            return [BCC, "-F", str(c.freq), *one, "-f"]
        if c.tool == "bpftrace":
            # Only the target CPUs, like perf. The sample count is printed
            # twice a second and bpftrace is killed at the end: printing the
            # stack map on exit took minutes for the JVM (bpftrace 0.14
            # rejects clearing it in END).
            cond = " || ".join(f"cpu == {n}" for n in parse_cpus(self.cpus))
            return ["bpftrace", "-e",
                    f"profile:hz:{c.freq} /{cond}/ {{ @s[kstack, ustack] = count(); @n = count(); }} "
                    "interval:ms:500 { print(@n); }"]
        raise ValueError(c.tool)

    # -- life cycle ---------------------------------------------------------

    def start(self):
        if self.cfg.tool == "none":
            return
        for f in (self.data, self.dir / "ctl", self.dir / "ack"):
            f.unlink(missing_ok=True)
        self.out = open(self.log, "w")
        if self.cfg.tool == "perf":
            os.mkfifo(self.dir / "ctl")
            os.mkfifo(self.dir / "ack")
            self.ctl = os.open(self.dir / "ctl", os.O_RDWR | os.O_NONBLOCK)
            self.ack = os.open(self.dir / "ack", os.O_RDWR | os.O_NONBLOCK)
        # taskset execs the profiler, so this pid is the profiler's own
        self.proc = subprocess.Popen(["taskset", "-c", self.cpu, *self.argv()],
                                    stdout=self.out, stderr=subprocess.STDOUT, env=self.env,
                                    # nohup ... & leaves SIGINT ignored, and BCC would never stop
                                    preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        if self.cfg.tool == "perf":
            self._control("enable")
        elif not _wait(self._attached, 90):  # BCC compiles its program first
            self._kill()
            raise ProfilerError(f"{self.cfg.tool} never attached: {self._tail()}")
        elif not self.alive():  # _attached() stops waiting when the process is gone
            code = self.proc.returncode
            self._kill()
            raise ProfilerError(f"{self.cfg.tool} exited at start (code {code}): {self._tail()}")
        self.t_on = time.monotonic()

    def _control(self, command):
        os.write(self.ctl, f"{command}\n".encode())
        end = time.monotonic() + 60
        while time.monotonic() < end:
            ready, _, _ = select.select([self.ack], [], [], 0.2)
            if ready and b"ack" in os.read(self.ack, 64):
                return time.monotonic()
            if not self.alive():
                break
        raise ProfilerError(f"perf did not acknowledge '{command}': {self._tail()}")

    def _attached(self):
        """True once the process holds perf_event file descriptors."""
        if not self.alive():
            return True  # stop waiting; alive() is checked again by the caller
        try:
            fds = os.listdir(f"/proc/{self.proc.pid}/fd")
            links = (os.readlink(f"/proc/{self.proc.pid}/fd/{d}") for d in fds)
            return any("perf_event" in x for x in links)
        except OSError:
            return False

    def own_cpu_s(self):
        """CPU time the profiler's process has used so far."""
        try:
            f = Path(f"/proc/{self.proc.pid}/stat").read_text().rsplit(")", 1)[1].split()
            return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
        except (OSError, IndexError, ValueError):
            return ""

    def wakeups(self):
        """How often the ring buffer woke perf record, from its closing message."""
        try:
            return parse_wakeups(self.log.read_text(errors="replace"))
        except OSError:
            return ""

    def alive(self):
        return self.cfg.tool == "none" or (self.proc is not None and self.proc.poll() is None)

    @property
    def pid(self):
        return self.proc.pid if self.proc else None

    def stop(self):
        """Stop cleanly -> quality record. Raises ProfilerError if it died early."""
        if self.cfg.tool == "none":
            return {}
        if not self.alive():
            msg = self._tail()
            self._kill()
            raise ProfilerError(f"profiler exited during the window: {msg}")
        try:
            if self.cfg.tool == "perf":
                t_off = self._control("disable")
                self.proc.send_signal(signal.SIGINT)
            elif self.cfg.tool == "bpftrace":
                time.sleep(0.6)  # one more count print; the window is already over
                t_off = time.monotonic() - 0.25  # on average, when it was printed
                self.proc.kill()
            else:
                t_off = time.monotonic()
                self.proc.send_signal(signal.SIGINT)
            self.proc.wait(timeout=180)
        except (subprocess.TimeoutExpired, ProfilerError):
            self._kill()
            raise ProfilerError("profiler did not stop cleanly")
        q = {"rec_s": t_off - self.t_on}
        self._close()
        q.update(self._perf_stats() if self.cfg.tool == "perf" else self._ebpf_stats())
        return q

    def _kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        if self.proc:
            self.proc.wait()
        self._close()

    def abort(self):
        self._kill()

    def _close(self):
        for fd in (self.ctl, self.ack):
            if fd is not None:
                os.close(fd)
        self.ctl = self.ack = None
        if self.out:
            self.out.close()
            self.out = None

    def _tail(self):
        try:
            return Path(self.log).read_text(errors="replace")[-300:].strip()
        except OSError:
            return ""

    # -- what was recorded --------------------------------------------------

    def _perf_stats(self):
        res = subprocess.run(["perf", "report", "-i", str(self.data), "--stats"],
                             capture_output=True, text=True, timeout=600)
        return parse_record_stats(res.stdout)

    def _ebpf_stats(self):
        text = Path(self.log).read_text(errors="replace")
        if self.cfg.tool == "bcc":  # folded output: "comm;frame;frame COUNT"
            n = sum(int(x) for x in re.findall(r" (\d+)$", text, re.M))
        else:  # the last count printed
            found = re.findall(r"^@n: (\d+)", text, re.M)
            n = int(found[-1]) if found else 0
        return {"file_samples": n, "lost": 0, "throttled": 0}

    def sample_times(self):
        """When the samples of the last perf.data started, ended and paused.

        Read after the run, so it costs the measurement nothing. A run with too
        few samples either paused in the middle (a long gap) or sampled for
        only part of the time (a short span): these columns tell which.
        """
        try:
            p = subprocess.Popen(["perf", "script", "-i", str(self.data), "-F", "time", "--ns"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            times = sample_gaps(p.stdout)
            p.stdout.close()
            p.wait(timeout=600)
            return times
        except (OSError, subprocess.SubprocessError):
            return {}

    def mean_depth(self):
        """Average recorded call-chain length of the last perf.data, over the whole run.

        Until analysis-plan-v1.1 this read only the first 200,000 lines, which
        for the services was the start-up and warm-up (AUDIT.md, check A9).
        """
        p = subprocess.Popen(["perf", "script", "-i", str(self.data), "-F", "ip"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        depth = chain_depth(p.stdout)
        p.stdout.close()
        p.wait()
        return depth


def parse_record_stats(text):
    counts = {}
    for name, n in re.findall(r"^\s*([A-Z_0-9]+) events:\s*(\d+)", text, re.M):
        counts[name] = max(counts.get(name, 0), int(n))
    if "TOTAL" not in counts:
        raise ProfilerError(f"unreadable perf.data: {text[:200]}")
    return {"file_samples": counts.get("SAMPLE", 0),
            "lost": counts.get("LOST", 0) + counts.get("LOST_SAMPLES", 0),
            "throttled": counts.get("THROTTLE", 0),
            # bookkeeping records: what per-task profiling writes as tasks come and go
            "side_mmap": counts.get("MMAP", 0) + counts.get("MMAP2", 0),
            "side_comm": counts.get("COMM", 0),
            "side_fork": counts.get("FORK", 0) + counts.get("EXIT", 0),
            "side_switch": counts.get("SWITCH", 0) + counts.get("SWITCH_CPU_WIDE", 0)}


def parse_wakeups(text):
    m = re.search(r"Woken up (\d+) times", text)
    return int(m.group(1)) if m else ""


_TIME = re.compile(r"(\d+)\.(\d{9}):")


def sample_gaps(lines):
    """Span of the sample times in `perf script -F time --ns` output, and its longest gap.

    -> {span_s, max_gap_s, gap_at_s}: gap_at_s is where the longest gap starts,
    in seconds after the first sample. Empty if there were under two samples.
    """
    first = prev = None
    gap, at = 0, 0
    for line in lines:
        m = _TIME.search(line)
        if not m:
            continue
        t = int(m.group(1)) * 1_000_000_000 + int(m.group(2))
        if first is None:
            first = t
        elif t - prev > gap:
            gap, at = t - prev, prev - first
        prev = t
    if first is None or prev == first:
        return {}
    return {"span_s": (prev - first) / 1e9, "max_gap_s": gap / 1e9, "gap_at_s": at / 1e9}


def chain_depth(lines):
    """Mean frames per sample in `perf script -F ip` output (blank-line separated)."""
    chains, frames = 0, 0
    inside = False
    for line in lines:
        if line.strip():
            frames += 1
            chains += not inside
            inside = True
        else:
            inside = False
    return frames / chains if chains else float("nan")


def available(cfg):
    exe = {"bcc": BCC, "bpftrace": "bpftrace", "perf": "perf"}.get(cfg.tool)
    return exe is None or shutil.which(exe) is not None


def traced(cfg, name):
    return replace(cfg, name=name, trace=True)
