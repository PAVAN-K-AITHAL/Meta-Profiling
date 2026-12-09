"""Experiment matrices: which workloads x profiler configs x rulers each
experiment runs, and why. Identical (workload, profiler, ruler) cells that
serve several hypotheses run ONCE per block. Their `part` lists them all,
e.g. "H1,H2".

  E0  ruler audit       noise floor; ruler-induced slowdown; ruler->profiler coupling
  E1  perf record core  H1 cross-workload, H2 period/frequency sweep, H3 -g ablation
  E2  deployment cfgs   -F modes, call-graph fp/dwarf/lbr, cpu-clock, bcc & bpftrace
  E3  Go API (H4)       slowdown + latency at three offered loads, POST /compute
  E4  lifecycle         start-up/shutdown cost of complete profiling sessions
  E5  July replication  lat_mem_rd + cycles:k, so new data can be set beside old
"""
from collections import OrderedDict

from . import profilers as P
from . import workloads as W
from .config import load_calibration
from .engine import TrialSpec


def _dedupe(trials):
    merged = OrderedDict()
    for t in trials:
        k = (t.workload.id, t.profiler.id, t.ruler)
        if k in merged:
            parts = merged[k].part.split(",")
            if t.part not in parts:
                merged[k].part = ",".join(parts + [t.part])
        else:
            merged[k] = t
    return list(merged.values())


def _cells(part, wls, profs, ruler="perfstat"):
    return [TrialSpec(part, w, p, ruler) for w in wls for p in profs]


# ---------------------------------------------------------------- E0
def e0():
    compute, ptr, sysc = W.mpwl("compute"), W.mpwl("ptrchase"), W.mpwl("syscall")
    trials = []
    # Does the ruler itself slow the workload? none = timing only, no counters.
    for ruler in ("none", "perfstat", "perfstat+bpftrace"):
        trials += _cells("ruler_perturb", [compute, ptr], [P.NONE], ruler)
    # Do ruler NMIs feed the profiler's sample stream (cycles:k on the workload CPU)?
    coupled = [P.perf("cycles:k", "c", 10000, "fp"), P.perf("cycles:k", "c", 100000, "fp")]
    for ruler in ("perfstat", "perfstat+bpftrace"):
        trials += _cells("coupling", [sysc], coupled, ruler)
    return _dedupe(trials)


# ---------------------------------------------------------------- E1
H2_PERIODS = [1000, 10000, 50000, 100000, 500000, 1000000]
H2_FREQS = [19, 99, 999, 4999, 19999]


def e1():
    wls = [W.mpwl(m) for m in ("ptrchase", "compute", "syscall", "pagefault")]
    ref = P.perf("cycles", "c", 100000, "fp")           # reference configuration
    july = P.perf("cycles:k", "c", 100000, "fp")         # July campaign configuration
    trials = _cells("H1", wls, [P.NONE, ref, july])
    ptr, sysc = wls[0], wls[2]
    trials += _cells("H2", [ptr], [P.perf("cycles", "c", c, "fp") for c in H2_PERIODS])
    trials += _cells("H2F", [ptr], [P.perf("cycles", "F", f, "fp") for f in H2_FREQS])
    trials += _cells("H3", [ptr, sysc], [
        P.perf("cycles", "c", 100000, "none"), ref,
        P.perf("cycles", "F", 99, "none"), P.perf("cycles", "F", 99, "fp")])
    return _dedupe(trials)


# ---------------------------------------------------------------- E2
def e2():
    wls = [W.mpwl(m) for m in ("ptrchase", "compute", "syscall")]
    profs = [P.NONE,
             P.perf("cycles", "F", 99, "none"),
             P.perf("cycles", "F", 99, "fp"),
             P.perf("cycles", "F", 99, "dwarf"),
             P.perf("cycles", "F", 99, "lbr"),
             P.perf("cpu-clock", "F", 99, "fp"),
             P.perf("cycles", "F", 999, "fp"),
             P.bcc(99),
             P.bpftrace(99)]
    return _dedupe(_cells("deploy", wls, profs))


# ---------------------------------------------------------------- E3
def goapi_levels():
    """Offered loads as fractions of the API's measured capacity (calibrate.py)."""
    cap = load_calibration().get("goapi", {}).get("capacity_rps", 1000.0)
    secs = 5.0
    levels = []
    for name, frac, conc in (("low", 0.10, 4), ("mid", 0.50, 8)):
        rps = max(10.0, cap * frac)
        levels.append(W.goapi(name, int(rps * secs), conc, max(1, int(round(rps / conc)))))
    levels.append(W.goapi("sat", int(cap * secs), 32, 0))      # closed loop
    return levels


def e3():
    profs = [P.NONE,
             P.perf("cycles", "F", 99, "fp"),
             P.perf("cycles:k", "c", 100000, "fp"),
             P.bcc(99)]
    return _dedupe(_cells("H4", goapi_levels(), profs))


# ---------------------------------------------------------------- E4
E4_SPECS = [P.perf("cycles", "F", 99, "none"), P.perf("cycles", "F", 99, "fp"),
            P.perf("cycles", "F", 99, "dwarf"), P.perf("cycles", "c", 100000, "fp"),
            P.bcc(99), P.bpftrace(99)]
E4_TARGETS = ["cpu", "pid", "all"]


# ---------------------------------------------------------------- E5
def e5():
    return _dedupe(_cells("july", [W.latmemrd()], [
        P.NONE, P.perf("cycles:k", "c", 100000, "fp"),
        P.perf("cycles:k", "c", 100000, "none")]))


EXPERIMENTS = OrderedDict([
    ("E0", dict(title="Ruler audit", build=e0, blocks=100, pilot=5, special="noise",
                per_trial_s=7.0)),
    ("E1", dict(title="perf record core hypotheses (H1-H3)", build=e1, blocks=200,
                pilot=5, per_trial_s=5.5)),
    ("E2", dict(title="Deployment configurations and eBPF profilers", build=e2,
                blocks=100, pilot=3, per_trial_s=9.0)),
    ("E3", dict(title="Go API production negligibility (H4)", build=e3, blocks=150,
                pilot=3, per_trial_s=12.0, needs_api=True)),
    ("E4", dict(title="Profiler lifecycle (start-up) cost", build=None, blocks=30,
                pilot=2, special="lifecycle", per_trial_s=8.0)),
    ("E5", dict(title="July-campaign replication (lat_mem_rd)", build=e5, blocks=100,
                pilot=2, per_trial_s=40.0, optional=True)),
])


def estimate_hours(name, blocks):
    e = EXPERIMENTS[name]
    if e.get("special") == "lifecycle":
        n = len(E4_SPECS) * len(E4_TARGETS) - 1
    else:
        n = len(e["build"]())
    return blocks * n * e["per_trial_s"] / 3600.0, n
