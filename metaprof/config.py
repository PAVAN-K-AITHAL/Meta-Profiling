"""Paths, testbed settings, and CPU-list parsing."""
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
WORKLOADS = ROOT / "workloads"
SERVICES = ROOT / "services"
FP_BIN = WORKLOADS / "fp" / "bin"  # programs built with frame pointers


def load(path=None):
    with open(path or ROOT / "config" / "testbed.toml", "rb") as f:
        return tomllib.load(f)


def parse_cpus(text):
    """'0-2,7' -> [0, 1, 2, 7]"""
    out = []
    for part in str(text).split(","):
        lo, _, hi = part.strip().partition("-")
        out += range(int(lo), int(hi or lo) + 1)
    return out
