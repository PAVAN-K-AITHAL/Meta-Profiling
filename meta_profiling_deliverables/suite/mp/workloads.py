"""Workloads (Layer 1). Every workload is CONSTANT WORK: the trial runs a
fixed amount of work and the workload-side ruler counts exactly that work.

  mpwl modes  : ptrchase | compute | syscall | pagefault   (pinned to WORKLOAD_CPU)
  latmemrd    : one full `lat_mem_rd -t 128M 512` sweep (July-campaign workload)
  goapi       : N requests to the Go REST API at a fixed offered load
"""
import json
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, asdict

from .config import MPWL, load_calibration

# Rough fallbacks (~3 s on a 2.1 GHz Broadwell). Run calibrate.py instead.
DEFAULT_WORK = {"ptrchase": 30_000_000, "compute": 2_000_000_000,
                "syscall": 6_000_000, "pagefault": 180}
DEFAULT_MB = {"ptrchase": 256, "pagefault": 64}


@dataclass
class WorkloadSpec:
    id: str
    kind: str                 # mpwl | latmemrd | goapi
    mode: str = ""            # mpwl mode
    work: int = 0             # mpwl work units / requests for goapi
    mb: int = 0
    concurrency: int = 0      # goapi
    qps_per_worker: int = 0   # goapi; 0 = closed loop (as fast as possible)

    def params(self):
        d = asdict(self)
        return {("workload" if k == "id" else f"wl_{k}"): v for k, v in d.items()}

    def target(self, ctx):
        if self.kind == "goapi":
            return {"mode": "pid", "pid": ctx["api_pid"]}
        return {"mode": "cpu", "cpu": ctx["cfg"].WORKLOAD_CPU}


def mpwl(mode, work=None, mb=None):
    calib = load_calibration()
    work = work or calib.get(mode, {}).get("work") or DEFAULT_WORK[mode]
    mb = mb or calib.get(mode, {}).get("mb") or DEFAULT_MB.get(mode, 0)
    return WorkloadSpec(mode, "mpwl", mode, int(work), int(mb))


def latmemrd():
    return WorkloadSpec("latmemrd", "latmemrd")


def goapi(level, requests, concurrency, qps_per_worker):
    return WorkloadSpec(f"goapi_{level}", "goapi", "", requests, 0,
                        concurrency, qps_per_worker)


def find_lat_mem_rd():
    for cand in ("lat_mem_rd", "/usr/lib/lmbench/bin/x86_64-linux-gnu/lat_mem_rd"):
        if shutil.which(cand):
            return shutil.which(cand)
    return None


def command(cfg, spec):
    """argv that performs one unit of constant work (run under the ruler)."""
    if spec.kind == "mpwl":
        argv = ["taskset", "-c", str(cfg.WORKLOAD_CPU), MPWL, spec.mode, str(spec.work)]
        if spec.mb:
            argv.append(str(spec.mb))
        return argv
    if spec.kind == "latmemrd":
        return ["taskset", "-c", str(cfg.WORKLOAD_CPU), find_lat_mem_rd() or "lat_mem_rd",
                "-t", "128M", "512"]
    if spec.kind == "goapi":
        return hey_argv(cfg, spec.work, spec.concurrency, spec.qps_per_worker)
    raise ValueError(spec.kind)


def parse_output(spec, stdout, stderr=""):
    """Application-level metrics from the workload's own output."""
    if spec.kind == "mpwl":
        for line in reversed(stdout.strip().splitlines()):
            try:
                d = json.loads(line)
                return {"app_elapsed_ns": d["elapsed_ns"], "app_total_ns": d["total_ns"],
                        "app_setup_ns": d["setup_ns"], "app_ok": 1}
            except (ValueError, KeyError):
                continue
        return {"app_ok": 0}
    if spec.kind == "latmemrd":
        return {"app_ok": 1}  # lat_mem_rd prints to stderr; timing comes from wall_s
    if spec.kind == "goapi":
        return parse_hey(stdout, spec.work)
    return {}


# --------------------------------------------------------------------------
# Go API helpers
# --------------------------------------------------------------------------

def hey_argv(cfg, n, concurrency, qps):
    argv = ["taskset", "-c", str(cfg.LOADGEN_CPUS), cfg.HEY, "-n", str(n),
            "-c", str(concurrency), "-m", cfg.GOAPI_METHOD]
    if qps:
        argv += ["-q", str(qps)]
    return argv + [cfg.GOAPI_URL]


_HEY_TOTAL = re.compile(r"Total:\s+([\d.]+) secs")
_HEY_RPS = re.compile(r"Requests/sec:\s+([\d.]+)")
_HEY_PCT = re.compile(r"(\d+)% in ([\d.]+) secs")
_HEY_STATUS = re.compile(r"\[(\d+)\]\s+(\d+) responses")


def parse_hey(text, expected):
    out = {"app_ok": 0}
    m = _HEY_TOTAL.search(text)
    if m:
        out["app_elapsed_ns"] = float(m.group(1)) * 1e9
    m = _HEY_RPS.search(text)
    if m:
        out["app_rps"] = float(m.group(1))
    for pct, secs in _HEY_PCT.findall(text):
        out[f"app_lat_p{pct}_ms"] = float(secs) * 1e3
    codes = {int(c): int(n) for c, n in _HEY_STATUS.findall(text)}
    out["app_http_200"] = codes.get(200, 0)
    out["app_http_other"] = sum(v for k, v in codes.items() if k != 200)
    # A window counts only if EVERY request succeeded. (The legacy harness
    # sent GET to the POST-only /compute and silently measured 405s.)
    out["app_ok"] = int(out["app_http_200"] == expected and out["app_http_other"] == 0)
    return out


def api_pid(cfg):
    res = subprocess.run(["docker", "inspect", "--format", "{{.State.Pid}}",
                          cfg.GOAPI_CONTAINER], stdout=subprocess.PIPE, text=True)
    pid = res.stdout.strip()
    return int(pid) if pid.isdigit() and pid != "0" else None


def pin_api(cfg):
    """Pin the API container to GOAPI_CPUS so profiler targets and LLC are fixed."""
    subprocess.run(["docker", "update", "--cpuset-cpus", str(cfg.GOAPI_CPUS),
                    cfg.GOAPI_CONTAINER], stdout=subprocess.DEVNULL, check=False)


def warmup_api(cfg, n=None):
    n = n or cfg.GOAPI_WARMUP_REQUESTS
    res = subprocess.run(hey_argv(cfg, n, 10, 0), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, timeout=600)
    time.sleep(0.5)
    return parse_hey(res.stdout, n)
