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

    def __init__(self, cfg, target_cpus, profiler_cpu, data_dir):
        self.cfg, self.cpus, self.cpu = cfg, str(target_cpus), str(profiler_cpu)
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.data, self.log = self.dir / "perf.data", self.dir / "profiler.log"
        self.proc = self.ctl = self.ack = self.out = None

    def argv(self):
        c = self.cfg
        if c.tool == "perf":
            cmd = ["perf", "record", "-e", c.event, "-C", self.cpus, "-o", str(self.data),
                   "--no-buildid", "-D", "-1",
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
            cond = f"/cpu == {self.cpus}/" if self.cpus.isdigit() else ""
            return ["bpftrace", "-e",
                    f"profile:hz:{c.freq} {cond} {{ @s[kstack, ustack] = count(); @n = count(); }} "
                    "END { clear(@s); }"]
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
                                     stdout=self.out, stderr=subprocess.STDOUT)
        if self.cfg.tool == "perf":
            self._control("enable")
        elif not _wait(self._attached, 90):  # BCC compiles its program first
            self._kill()
            raise ProfilerError(f"{self.cfg.tool} never attached: {self._tail()}")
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
            t_off = self._control("disable") if self.cfg.tool == "perf" else time.monotonic()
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
        else:
            m = re.search(r"^@n: (\d+)", text, re.M)
            n = int(m.group(1)) if m else 0
        return {"file_samples": n, "lost": 0, "throttled": 0}

    def mean_depth(self, limit_lines=200_000):
        """Average recorded call-chain length of the last perf.data."""
        p = subprocess.Popen(["perf", "script", "-i", str(self.data), "-F", "ip"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        depth = chain_depth(line for _, line in zip(range(limit_lines), p.stdout))
        p.stdout.close()
        p.kill()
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
            "throttled": counts.get("THROTTLE", 0)}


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
