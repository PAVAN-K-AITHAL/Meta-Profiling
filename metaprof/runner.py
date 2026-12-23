"""Runs experiments: blocking, randomisation, retries, and crash-safe resume.

A *group* is one workload instance measured under every config, in random
order, with two unprofiled measurements among them. The first (`none`) is the
baseline every config in the group is compared with. The second (`none2`) is a
placebo: it shows how large a difference appears when nothing differs.

Groups are the unit of resume. An interrupted group is discarded and repeated,
because its baseline would belong to a different process.
"""
import csv
import hashlib
import json
import os
import random
import uuid
from datetime import datetime

from . import config, experiments, system
from .profilers import available

FIELDS = [
    # identity
    "simulated", "machine", "boot_id", "mitigations", "ghes", "gid", "timestamp", "experiment", "block",
    "workload", "mode", "depth", "kb", "pad", "load", "uncore",
    "config", "tool", "event", "period", "freq", "callgraph", "order", "attempt",
    "valid", "reason",
    # counting window: the program's CPU, then the profiler's process
    "window_ns", "instr_u", "cycles_u", "cycles_k", "ref_cycles", "extra_event",
    # cache and branch activity (perfstat.COVARIATES); "cycles": services' CPUs
    "l1d_misses", "llc_refs", "branch_misses", "cycles",
    "tool_cycles", "tool_task_ms", "tool_window_ns",
    # what the profiler recorded
    "rec_s", "file_samples", "expected_samples", "sample_ratio", "lost", "throttled", "mean_depth",
    # when the samples ran: span from first to last, the longest gap and where it began
    "span_s", "max_gap_s", "gap_at_s",
    # interrupt-handler trace
    "nmi_count", "nmi_ns_mean", "nmi_ns_per_s", "nmi_other_ns_mean", "irq_work_per_nmi",
    # fixed-work runs and services
    "seconds", "offered_rps", "rps", "requests", "errors", "cpu_s", "lat_mean_ms", "lat_p50_ms",
    "lat_p90_ms", "lat_p99_ms", "lat_p999_ms", "lat_max_ms",
    # -- added with analysis-plan-v1.1; older CSVs get these columns left empty --
    "code", "nohz", "config_hz", "scope", "lat_sd_ms",
    # services: per second over the service CPUs, then perf's bookkeeping records per run
    "ctx_switches", "migrations", "side_mmap", "side_comm", "side_fork", "side_switch",
    # scheduler ticks: interrupts per second, and the kernel functions behind them
    "timer_irq_hz", "tick_fn_hz", "tick_fn_ns", "adjust_fn_hz", "adjust_fn_ns",
    # diagnostics: perf's own limits before and after, kernel messages, perf's own work
    "perf_cpu_pct", "perf_rate_before", "perf_rate_after", "dmesg_new", "dmesg_too_long",
    "tool_cpu_s", "wakeups",
]


class Session:
    """results/<name>/: one CSV per experiment, plus machine state and calibration."""

    def __init__(self, name, cfg, simulated=False):
        self.dir = config.RESULTS / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.cfg, self.simulated = cfg, simulated
        marker = self.dir / "SIMULATED"
        if simulated:
            if any(self.dir.glob("*.csv")) and not marker.exists():
                raise SystemExit(f"{name} holds real data; choose another session name")
            marker.touch()
        elif marker.exists():
            raise SystemExit(f"{name} holds simulated data; choose another session name")
        self.boot = "sim0" if simulated else system.boot_id()
        self.mitigations = "on" if simulated else system.mitigations_tag()
        self.ghes = "on" if simulated else system.ghes_tag()
        self.nohz = "off" if simulated else system.nohz_tag(cfg)
        self.hz = "250" if simulated else system.kernel_option("HZ")
        # Recorded in every row: one boot can run several versions of the code,
        # and the state file below is written only once per boot.
        self.code = "simulated" if simulated else system.code_version()
        if not simulated:
            path = self.dir / f"state_{self.boot}.json"
            if not path.exists():
                path.write_text(json.dumps(system.snapshot(cfg), indent=1))

    def log(self, msg):
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
        print(line, flush=True)
        with open(self.dir / "run.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def set_boot(self, boot, kind="default"):
        """Simulation only: pretend the machine rebooted into `kind`."""
        self.boot = boot
        self.mitigations = "off" if "mitigations-off" in kind else "on"
        self.ghes = "off" if "ghes-off" in kind else "on"
        self.nohz = "on" if "nohz-full" in kind else "off"

    def skip(self, name, reasons):
        """Remember what could not run and why, for the report."""
        path = self.dir / "skipped.json"
        old = json.loads(path.read_text()) if path.exists() else {}
        new = {**old, name: reasons}
        if not reasons:
            new.pop(name)
        if new != old:
            path.write_text(json.dumps(new, indent=1))

    def calibration(self, key, compute):
        """A value measured once per session (e.g. the steps in a 5 s run)."""
        path = self.dir / "calibration.json"
        vals = json.loads(path.read_text()) if path.exists() else {}
        if key not in vals:
            vals[key] = compute()
            path.write_text(json.dumps(vals, indent=1))
            self.log(f"calibrated {key} = {vals[key]}")
        return vals[key]


def finished(path, names):
    """{(boot, block, workload, load, uncore)} of the complete groups in a CSV."""
    if not path.exists():
        return set()
    groups = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            key = (r["boot_id"], r["block"], r["workload"], r["load"], r["uncore"])
            groups.setdefault((r["gid"], key), set()).add(r["config"])
    return {key for (_, key), seen in groups.items() if names <= seen}


def upgrade_header(path):
    """Give a CSV written by an older version every column in FIELDS.

    Rows keep their values; columns the old file lacks are left empty. The new
    file replaces the old one in a single step, so a crash leaves one or the
    other, never half of each.
    """
    if not path.exists():
        return
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        old = reader.fieldnames or []
        if not set(FIELDS) - set(old):
            return
        rows = list(reader)
    fields = FIELDS + [c for c in old if c not in FIELDS]
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="") as f:
        out = csv.DictWriter(f, fields, restval="")
        out.writeheader()
        out.writerows(rows)
    os.replace(tmp, path)


def seed_for(*parts):
    return int(hashlib.sha256("/".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def run(exp, session, backend, blocks=None):
    blocks = blocks or exp.blocks
    cfgs, missing = list(exp.all_configs()), {}
    if not session.simulated:
        missing = {c.name: f"{c.tool} is not installed" for c in cfgs if not available(c)}
        missing.update(system.missing(exp, session.cfg))
        for name, reason in missing.items():
            session.log(f"{exp.name}: skipping {'everything' if name == '*' else name}: {reason}")
        if exp.name in experiments.ADDENDUM or missing:   # the report says what was skipped
            session.skip(exp.name, missing)
        if "*" in missing:
            return
        cfgs = [c for c in cfgs if c.name not in missing]
    crossed = len(exp.uncore) > 1
    if crossed and not session.simulated and not system.uncore_available():
        session.log(f"{exp.name}: uncore frequency is not controllable here, skipped")
        return
    path = session.dir / f"{exp.name}.csv"
    upgrade_header(path)  # appending new columns under an old header would shift every value
    done = finished(path, {c.name for c in cfgs})
    if not exp.per_boot:  # blocks finished in an earlier boot count too
        done = {("*",) + key[1:] for key in done}
    hours = experiments.estimate_hours(exp, blocks, session.cfg)
    session.log(f"{exp.name}: {blocks} blocks, up to {experiments.fmt_hours(hours)}. {exp.concern}")

    new = not path.exists() or path.stat().st_size == 0
    header = FIELDS
    if not new:  # write in the file's own column order
        with open(path, newline="") as f:
            header = next(csv.reader(f), FIELDS)
    with open(path, "a", newline="") as f:
        out = csv.DictWriter(f, header, restval="", extrasaction="ignore")
        if new:
            out.writeheader()
        for block in range(blocks):
            cells = [(w, u) for w in exp.workloads for u in exp.uncore]
            # Orders depend only on (experiment, boot, block), so a run can be
            # reproduced, and no config always sits in the same position.
            random.Random(seed_for(exp.name, session.boot, block)).shuffle(cells)
            if exp.kind == "service":  # start each container once per block
                first = [w.name for w, _ in cells]
                cells.sort(key=lambda cell: first.index(cell[0].name))
            for w, u in cells:
                boot = session.boot if exp.per_boot else "*"
                if (boot, str(block), w.name, w.load, u) not in done:
                    _group(exp, session, backend, out, f, block, w, u, cfgs)
            session.log(f"{exp.name}: block {block + 1}/{blocks} done")
    backend.end_experiment()
    if crossed and not session.simulated:
        system.set_uncore("pinned")


def simulate(exp, session, backend, blocks=None, boots=5):
    """Run one simulated experiment, over made-up boots of each kind it needs."""
    if not exp.per_boot:
        return run(exp, session, backend, blocks)
    first = session.boot
    for i in range(boots):
        for kind in exp.boot_kinds:
            session.set_boot(first if (i, kind) == (0, "default") else f"sim_{kind}_{i}", kind)
            run(exp, session, backend, blocks)
    session.set_boot(first)


def _group(exp, session, backend, out, f, block, w, u, cfgs):
    gid = uuid.uuid4().hex[:12]
    order = list(cfgs)
    random.Random(seed_for(exp.name, session.boot, block, w.name, w.load, u)).shuffle(order)
    if len(exp.uncore) > 1 and not session.simulated:
        system.set_uncore(u)
    ctx = backend.open(exp, w, block)
    try:
        for pos, c in enumerate(order):
            for attempt in range(1, session.cfg["measure"]["max_attempts"] + 1):
                row = dict(simulated=int(session.simulated), machine=session.cfg["machine"]["name"],
                           boot_id=session.boot, mitigations=session.mitigations,
                           ghes=session.ghes, nohz=session.nohz, config_hz=session.hz,
                           code=session.code, scope=c.scope if c.tool != "none" else "", gid=gid,
                           timestamp=datetime.now().isoformat(timespec="milliseconds"),
                           experiment=exp.name, block=block, workload=w.name, mode=w.mode,
                           depth=w.depth or "", kb=w.kb or "", pad=w.pad, load=w.load, uncore=u,
                           config=c.name, tool=c.tool, event=c.event if c.tool != "none" else "",
                           period=c.period or "", freq=c.freq or "", callgraph=c.callgraph,
                           order=pos, attempt=attempt)
                data, reason = backend.measure(ctx, c)
                row.update(data, valid=int(not reason), reason=reason)
                out.writerow({k: row.get(k, "") for k in FIELDS})  # columns outside FIELDS stay empty
                f.flush()
                if not reason:
                    break
                session.log(f"  invalid: {exp.name} {w.name} {w.load} {c.name} "
                            f"(attempt {attempt}): {reason}")
    finally:
        backend.close(ctx)
