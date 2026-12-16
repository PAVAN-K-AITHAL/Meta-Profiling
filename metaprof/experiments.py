"""Every experiment, as data: which workloads, which configs, how many blocks.

Each experiment answers one concern a reviewer would raise (see README.md).
`kind` selects the procedure in backend.py:
  window     fixed-length counting windows on a workload that never stops
  stopwatch  fixed work, timed by the workload itself (no counters needed)
  program    fixed work, real programs timed from outside
  service    a containerised service under load
"""
from dataclasses import dataclass, replace

from .profilers import ATTACH, BASELINE, PLACEBO, Config, ebpf, perf_c, perf_f, traced


@dataclass(frozen=True)
class Workload:
    """Parameters of workloads/synth.c, or the name of a program or service."""
    name: str
    mode: str = ""
    depth: int = 0
    kb: int = 0
    pad: int = 0
    load: str = ""        # services: "sat", or a percentage of capacity


def synth(mode="chase", depth=4, kb=1024, pad=0):
    return Workload(f"{mode}_d{depth}_{kb}k" + (f"_p{pad}" if pad else ""), mode, depth, kb, pad)


@dataclass(frozen=True)
class Experiment:
    name: str
    concern: str
    kind: str
    workloads: tuple
    configs: tuple
    blocks: int
    per_boot: bool = False          # `blocks` counts per boot, not per session
    uncore: tuple = ("pinned",)     # uncore settings to cross with the workloads
    boot_kinds: tuple = ("default",)  # system.variant() values it may run in
    diagnostics: bool = False       # record the kernel log and perf's own limits and CPU time
    switches: bool = False          # service: count context switches and migrations too

    def all_configs(self):
        return (BASELINE, PLACEBO) + self.configs


# The sweep, the stopwatch and the replicates share this workload, so their
# results can be compared without adjusting for depth or memory.
REF = synth("chase", 4, 1024)
DEEP = synth("chase", 64, 1024)
MECH = synth("chase", 16, 1024)
SWEEP = (5000, 7500, 10_000, 20_000, 50_000, 100_000, 200_000, 500_000,
         1_000_000, 2_000_000, 20_000_000)
SERVICES = ("nginx", "redis", "postgres", "goapi", "javaapi")
HELDOUT_FP = ("xz_fp", "sort_fp", "json_fp", "sqlite_fp")


def per_task(cfg):
    """The same profiler, attached to the service's processes instead of its CPUs."""
    return replace(cfg, name=cfg.name + "_task", scope="task")


def ftraced(cfg):
    """The same profiler, with the kernel's per-tick functions timed."""
    return replace(cfg, name=cfg.name + "_traced", ftrace=True)



_ALL = [
    Experiment(
        "nmi", "Is the uncounted time really spent inside perf's interrupt handler?",
        "window", (REF, DEEP),
        (perf_c(100_000), traced(perf_c(100_000), "c100K_traced"),
         traced(perf_c(100_000, "off"), "c100K_off_traced"),
         traced(perf_c(1_000_000), "c1M_traced")), 15),
    Experiment(
        "stopwatch", "Do counter-based slowdowns agree with a plain clock? Does the ruler add cost?",
        "stopwatch", (REF, DEEP),
        tuple(perf_c(c) for c in (20_000_000, 2_000_000, 1_000_000, 500_000, 100_000))
        + (Config("ruler_only"), perf_c(100_000, name="c100K_ruler")), 20),
    Experiment(
        "selfsample", "Is the cliff caused by the profiler sampling its own kernel work?",
        "window", (synth("alu", 4, 1),),
        tuple(perf_c(c, event=e, name=perf_c(c).name + ("_user" if e == "cycles:u" else ""))
              for e in ("cycles", "cycles:u")
              for c in (5000, 7500, 10_000, 20_000, 50_000, 100_000)), 20),
    Experiment(
        "rate", "How does cost scale with sampling rate? Does the model predict it?",
        # Six programs that stress the caches differently: from alu (the
        # handler stays warm) to DRAM-bound chase (it is evicted quickly).
        # chase 128 KB fits in L2: many L1 misses but few L2 misses, so the
        # model can tell which of the two drives the cost.
        "window", (REF, synth("alu", 4, 1), synth("branchy", 4, 16384),
                   synth("chase", 4, 16), synth("chase", 4, 128), synth("chase", 4, 262144)),
        tuple(perf_c(c) for c in SWEEP), 30),
    Experiment(
        "depth", "What does unwinding cost per frame? Does the stack's memory layout matter?",
        "window", tuple(synth("chase", d, 1024, p) for p in (0, 512)
                        for d in (1, 8, 16, 32, 64, 96, 120)),
        (perf_c(100_000),), 20),
    Experiment(
        "memory", "Does cost depend on the program's working set (L1 to DRAM)?",
        "window", tuple(synth("chase", d, kb) for d in (4, 64)
                        for kb in (16, 128, 1024, 8192, 262144))
        + (synth("syscall", 4, 1),),
        (perf_c(100_000),), 20),
    Experiment(
        "callgraph", "How do the unwinding methods compare, at high and at production rates?",
        "window", (REF, DEEP),
        tuple(perf_c(c, m) for c in (100_000, 2_000_000)
              for m in ("off", "fp", "lbr", "dwarf")), 20),
    Experiment(
        "mechanism", "Do timer-based and eBPF profilers have the blind spot too?",
        "window", (MECH,),
        tuple(f for hz in (99, 999, 4999)
              for f in (perf_f(hz), perf_f(hz, "cpu-clock", f"cpuclock_{hz}"),
                        ebpf("bcc", hz), ebpf("bpftrace", hz))), 20),
    Experiment(
        "uncore", "Is the 1M/500K inversion an artefact of the uncore clock?",
        "window", (synth("branchy", 4, 16384),),
        tuple(perf_c(c) for c in (4_000_000, 2_000_000, 1_000_000, 750_000, 500_000,
                                  250_000, 100_000)), 20, uncore=("pinned", "auto")),
    Experiment(
        "heldout", "Does the model predict programs it was never fitted on?",
        # xz_long is xz four times over (about 6 s). The single 1.6 s xz run of
        # the main session measured below the physical minimum at 2M; its rows
        # stay in the CSV and the report shows them separately.
        "program", tuple(Workload(n) for n in ("xz_long", "sort", "json", "sqlite")),
        tuple(perf_c(c) for c in (2_000_000, 500_000, 100_000)), 20),
    Experiment(
        "services", "What do real services lose, in throughput and in latency?",
        "service", tuple(Workload(s, load=ld) for s in SERVICES for ld in ("50", "80", "sat")),
        (perf_f(99), perf_f(999), perf_f(4999), ebpf("bpftrace", 99)), 20),
    Experiment(
        "replicate", "Do results hold across reboots, and without GHES or security mitigations?",
        "window", (REF, DEEP),
        (ATTACH, perf_c(20_000_000), perf_c(500_000), perf_c(100_000), perf_c(100_000, "off")),
        5, per_boot=True, boot_kinds=("default", "ghes-off", "mitigations-off")),
    # -- Follow-ups to the main run (exploratory: added after analysis-plan-v1) --
    Experiment(
        "freqmode", "Does perf's frequency mode (-F) cost more than its samples explain?",
        # The same program as `mechanism`. Each -F rate is paired with the
        # fixed period that gives about the same samples/s at 2.1 GHz, and
        # -F 10 takes almost no samples: what it costs is the fixed part.
        "window", (MECH,),
        (perf_f(10), perf_f(99), perf_f(999), perf_f(4999),
         perf_c(21_000_000), perf_c(2_100_000), perf_c(420_000)), 20),
    Experiment(
        "gaps", "Why do some runs at the shortest periods record too few samples?",
        # The periods where the main run rejected 3-17% of attempts. Every
        # profiled run records when its samples started, ended and paused.
        "window", (synth("alu", 4, 1), synth("chase", 4, 16), synth("chase", 4, 262144)),
        tuple(perf_c(c) for c in (5000, 7500, 10_000, 20_000)), 10, diagnostics=True),
    Experiment(
        "loadcurve", "Does the queueing model hold across load, not only at 50% and 80%?",
        # Adds 30, 70 and 90% to the 50 and 80% of `services`; the capacities
        # come from the same session's calibration, so the loads match.
        "service", tuple(Workload(s, load=ld) for s in SERVICES for ld in ("30", "70", "90")),
        (perf_f(4999),), 10),
    # -- Second addendum (ANALYSIS_PLAN_ADDENDUM.md, analysis-plan-v1.1) --
    Experiment(
        "mitigations", "Which part of the cost per sample do GHES and security mitigations add?",
        # The traced run splits the uncounted time into the handler itself and
        # what lies around it: interrupt entry and exit, where mitigations act.
        "window", (REF, DEEP),
        (perf_c(500_000), perf_c(100_000), traced(perf_c(100_000), "c100K_traced")),
        5, per_boot=True, boot_kinds=("default", "ghes-off", "mitigations-off")),
    Experiment(
        "scope", "Do context switches explain why services lose more than the model predicts?",
        "service", tuple(Workload(s, load="sat") for s in SERVICES),
        tuple(f(perf_f(hz)) for hz in (99, 999, 4999) for f in (lambda c: c, per_task)),
        10, switches=True),
    Experiment(
        "tick", "Is the fixed cost of -F the work perf does at every scheduler tick?",
        # c210M, c21M and c2.1M give about 10, 100 and 1,000 samples/s at 2.1 GHz.
        "window", (MECH,),
        tuple(perf_f(hz) for hz in (10, 99, 999))
        + (perf_c(210_000_000), perf_c(21_000_000), perf_c(2_100_000))
        + tuple(ftraced(c) for c in (perf_f(10), perf_f(99), perf_f(999), perf_c(21_000_000))),
        5, per_boot=True, boot_kinds=("default", "nohz-full")),
    Experiment(
        "heldout_fp", "Does the cost per frame hold for real programs with deep stacks?",
        # The programs of `heldout`, built with frame pointers by scripts/build_fp.sh.
        "program", tuple(Workload(n) for n in HELDOUT_FP),
        tuple(perf_c(c) for c in (2_000_000, 500_000, 100_000)), 20),
]
FOLLOWUPS = ("freqmode", "gaps", "loadcurve")
ADDENDUM = ("mitigations", "scope", "tick", "heldout_fp")
EXPERIMENTS = {e.name: e for e in _ALL}
ORDER = [e.name for e in _ALL]  # cheapest first: a set-up problem shows itself early


def estimate_hours(exp, blocks, cfg):
    m, s = cfg["measure"], cfg["services"]
    n = len(exp.all_configs())
    if exp.kind == "window":
        per = len(exp.workloads) * len(exp.uncore) * (2 + n * (m["window_s"] + m["settle_s"] + 2))
    elif exp.kind == "service":
        names = len({w.name for w in exp.workloads})
        per = names * 25 + len(exp.workloads) * n * (s["duration_s"] + s["warmup_s"] + 3)
    else:
        per = len(exp.workloads) * n * 8
    return per * blocks / 3600


def fmt_hours(hours):
    """An estimate for people: minutes under an hour, so short runs don't read as 0.0 h."""
    return f"{hours:.1f} h" if hours >= 1 else f"{max(1, round(hours * 60))} min"


def find(names):
    if not names or "all" in names:
        return [EXPERIMENTS[n] for n in ORDER]
    unknown = [n for n in names if n not in EXPERIMENTS]
    if unknown:
        raise SystemExit(f"unknown experiment(s): {', '.join(unknown)}. Choose from: {', '.join(ORDER)}")
    return [EXPERIMENTS[n] for n in names]
