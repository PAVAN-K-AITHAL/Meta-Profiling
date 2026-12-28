"""Containerised services and the load generator.

The service under test runs on cpus.services, the generator on cpus.loadgen
(another socket). Nothing here uses a PMU counter: throughput and latency come
from the generator, CPU time from the kernel's cgroup accounting.
"""
import json
import os
import subprocess
import time

from . import config, system

COMPOSE = ["docker", "compose", "-f", str(config.SERVICES / "docker-compose.yml")]


def cpu_seconds(container):
    """CPU time used so far by a container's cgroup, or '' if unavailable."""
    pid = subprocess.run(["docker", "inspect", "-f", "{{.State.Pid}}", container],
                         capture_output=True, text=True).stdout.strip()
    for line in system.read(f"/proc/{pid}/cgroup", "").splitlines():
        if line.startswith("0::"):
            stat = system.read(f"/sys/fs/cgroup{line[3:]}/cpu.stat", "")
            for entry in stat.splitlines():
                if entry.startswith("usage_usec"):
                    return int(entry.split()[1]) / 1e6
    return ""


class Service:
    def __init__(self, name, cfg):
        self.name, self.s = name, cfg["services"]

    def load(self, rate, seed, duration=None):
        """One load run. rate = 0: closed loop, as fast as the service allows."""
        s, box = self.s, f"metaprof-{self.name}"
        duration = duration or s["duration_s"]
        before = cpu_seconds(box)
        res = subprocess.run(
            ["docker", "exec", "metaprof-loadgen", "/loadgen", "-target", self.name,
             "-rate", f"{rate:.3f}", "-conns", str(s["connections"]),
             "-warmup", f"{s['warmup_s']}s", "-duration", f"{duration}s",
             "-seed", str(seed)],
            capture_output=True, text=True, timeout=120 + duration + s["warmup_s"])
        if res.returncode:
            raise RuntimeError(f"load generator failed: {res.stderr[-200:]}")
        after = cpu_seconds(box)
        row = json.loads(res.stdout)
        row["offered_rps"] = rate or ""
        row["cpu_s"] = after - before if "" not in (before, after) else ""
        return row

    def pids(self):
        """Host ids of the container's processes, for per-task profiling."""
        out = subprocess.run(["docker", "top", f"metaprof-{self.name}", "-eo", "pid"],
                             capture_output=True, text=True).stdout.split()[1:]
        if not out:
            raise RuntimeError(f"no processes found in metaprof-{self.name}")
        return [int(p) for p in out]

    def capacity(self):
        """Saturated throughput without a profiler; the load levels derive from it."""
        self.load(0, seed=0)  # warm caches and JIT first
        return self.load(0, seed=0)["rps"]


class Services:
    def __init__(self, cfg):
        self.cfg, self.current = cfg, None
        self.env = dict(os.environ, SERVICE_CPUS=cfg["cpus"]["services"],
                        LOADGEN_CPUS=cfg["cpus"]["loadgen"])
        self._build()
        self._compose("up", "-d", "--no-build", "--wait", "loadgen", timeout=1800)

    def _build(self):
        """Build every image once, here, instead of at each container start.

        A build asks Docker Hub about the base images. In the main run a DNS
        outage failed one mid-experiment; now, if the registry cannot be
        reached but every image is already built, the run goes on with them.
        """
        try:
            self._compose("build", timeout=1800)
        except RuntimeError as e:
            images = subprocess.run([*COMPOSE, "config", "--images"], env=self.env,
                                    capture_output=True, text=True).stdout.split()
            missing = [i for i in images if subprocess.run(
                ["docker", "image", "inspect", i], capture_output=True).returncode]
            if missing or not images:
                raise
            print(f"warning: rebuild failed, using the images already built ({e})", flush=True)

    def _compose(self, *args, timeout=300):
        res = subprocess.run([*COMPOSE, *args], env=self.env, capture_output=True, text=True,
                             timeout=timeout)
        if res.returncode:
            raise RuntimeError(f"docker compose {' '.join(args)}: {res.stderr[-400:]}")

    def ensure(self, name, block):
        """A freshly started `name`, alone on its CPUs; restarted for each block."""
        if self.current != (name, block):
            if self.current:
                # only one service runs at a time, so none shares the CPUs
                self._compose("stop", self.current[0])
            self._up(name)
            # Warm-up, discarded. The JVM keeps compiling for about a minute:
            # with less, whichever config ran first in a block looked slow.
            warm = self.cfg["services"].get("warmup_runs_s", {}).get(name)
            Service(name, self.cfg).load(0, seed=0, duration=warm)
            time.sleep(1)
            self.current = (name, block)
        return Service(name, self.cfg)

    def _up(self, name, tries=3):
        """Start `name` and wait until it is healthy.

        Machine 2 (main run, block 15 of `services` and block 2 of `scope`): a
        container that had just been stopped exited again while `up --wait`
        waited for it ("container metaprof-postgres exited (0)"), and the whole
        experiment stopped. A start that fails this way is retried; no
        measurement has begun, so nothing recorded depends on it.
        """
        for attempt in range(1, tries + 1):
            try:
                self._compose("up", "-d", "--no-build", "--wait", name, timeout=1800)
                return
            except RuntimeError as e:
                if attempt == tries or "exited" not in str(e):
                    raise
                print(f"warning: {name} exited while starting (try {attempt} of {tries}), "
                      f"starting it again: {str(e)[-120:]}", flush=True)
                time.sleep(10)

    def down(self):
        self._compose("down", "-v")
