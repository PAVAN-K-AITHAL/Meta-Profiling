"""Testbed configuration: config/testbed.env, overridable by environment."""
import json
import os

SUITE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ENV = os.path.join(SUITE_DIR, "config", "testbed.env")
CALIBRATION = os.path.join(SUITE_DIR, "config", "calibration.json")
MPWL = os.path.join(SUITE_DIR, "workloads", "mpwl")
LEGACY_BT_RULER = os.path.join(SUITE_DIR, "..", "common", "ebpf_counter_pid_cpu.bt")


def _parse_env(path):
    values = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


class Config:
    """Attribute access to testbed settings (env vars win over the file)."""

    FLOATS = {"TARGET_SECONDS", "PERF_SETTLE_S", "BCC_SETTLE_S",
              "BPFTRACE_SETTLE_S", "COOLDOWN_S"}
    INTS = {"MAX_SAMPLE_RATE", "CPU_TIME_MAX_PERCENT", "GOAPI_WARMUP_REQUESTS"}
    LISTS = {"WORKLOAD_EVENTS", "PROFILER_EVENTS"}

    def __init__(self, path=None):
        self.path = path or os.environ.get("MP_CONFIG", DEFAULT_ENV)
        raw = _parse_env(self.path)
        for key in list(raw):
            if key in os.environ:
                raw[key] = os.environ[key]
        self.raw = raw
        for key, value in raw.items():
            if key in self.FLOATS:
                value = float(value)
            elif key in self.INTS:
                value = int(value)
            elif key in self.LISTS:
                value = [v.strip() for v in value.split(",") if v.strip()]
            setattr(self, key, value)

    def as_dict(self):
        return dict(self.raw)


def load_calibration():
    """Work amounts per workload, written by calibrate.py."""
    if not os.path.exists(CALIBRATION):
        return {}
    with open(CALIBRATION) as f:
        return json.load(f)
