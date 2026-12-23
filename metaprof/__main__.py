"""Command line: python3 -m metaprof <command>   (see README.md)"""
import argparse
import json
import sys
from pathlib import Path

from . import config, experiments, runner, system


def session_dir(name):
    path = Path(name)
    return path if path.is_dir() else config.RESULTS / name


def cmd_list(args):
    cfg, total = config.load(args.config), 0.0
    for name in experiments.ORDER:
        e = experiments.EXPERIMENTS[name]
        h = experiments.estimate_hours(e, e.blocks, cfg)
        total += 0 if e.per_boot else h
        unit = "blocks per boot" if e.per_boot else "blocks"
        est = experiments.fmt_hours(h) + ("/boot" if e.per_boot else "")
        print(f"  {name:11s} {est:>12s} {e.blocks:3d} {unit:16s} {e.concern}")
    print(f"\n  Total without the per-boot experiments: about {total:.0f} h")


def show_preflight(cfg):
    problems = system.preflight(cfg)
    for level, msg in problems:
        print(f"  {'ERROR' if level == 'error' else 'warn '}  {msg}")
    return not any(level == "error" for level, _ in problems)


def show_features(cfg):
    """What the addendum's experiments need. Anything missing is skipped, not an error."""
    print("\n  For the addendum's experiments:")
    for exp, what, ok, detail in system.features(cfg):
        print(f"  {'ok' if ok else 'absent':6s} {exp:11s} {what}" + (f": {detail}" if detail else ""))
    print()


def cmd_doctor(args):
    """Pre-flight, then one real measurement of each kind the host supports."""
    cfg = config.load(args.config)
    ready = show_preflight(cfg)
    show_features(cfg)
    if not ready:
        sys.exit("\nFix the errors above first.")
    from .backend import RealBackend
    from .profilers import BASELINE, available, ebpf, perf_c, traced
    exp = experiments.EXPERIMENTS["nmi"]
    session = runner.Session("doctor", cfg)
    be = RealBackend(cfg, session)
    tests = [BASELINE, perf_c(100_000), perf_c(5000), perf_c(100_000, "lbr"),
             perf_c(100_000, "dwarf"), traced(perf_c(100_000), "nmi_trace"),
             ebpf("bcc", 99), ebpf("bpftrace", 99)]
    failed = 0
    ctx = be.open(exp, experiments.REF, 0)
    try:
        for c in tests:
            if not available(c):
                print(f"  skip   {c.name}: {c.tool} is not installed")
                continue
            if c.callgraph == "lbr" and not system.lbr_supported():
                print(f"  skip   {c.name}: this CPU cannot record LBR call stacks")
                continue
            row, reason = be.measure(ctx, c)
            detail = f"{row['window_ns'] / 1e9:.3f} s window" if "window_ns" in row else ""
            if reason.startswith(("throttled", "lost samples")) and 0 < c.period <= 5000:
                # The shortest period can overload this machine (machine 2, Zen 1):
                # the kernel throttles, or perf record cannot empty its buffer in
                # time. That is a result, not a setup fault: the experiments record
                # it in their rows (valid, reason, lost, throttled). The throttle
                # settings themselves are checked by pre-flight.
                print(f"  {'warn':6s} {c.name:14s} {reason}: the shortest period overloads this machine")
                continue
            failed += bool(reason)
            print(f"  {'FAIL' if reason else 'ok':6s} {c.name:14s} {reason or detail}")
    finally:
        be.close(ctx)
    for key, value in system.ebpf_libs(cfg).items():
        print(f"  {'info':6s} {key:14s} {value}")
    sys.exit(f"\n{failed} check(s) failed." if failed else 0)


def cmd_run(args):
    cfg = config.load(args.config)
    exps = experiments.find(args.experiments)
    if args.simulate:
        from .simulate import SimBackend
        name = args.session if args.session.startswith("sim-") else f"sim-{args.session}"
        session = runner.Session(name, cfg, simulated=True)
        backend = SimBackend(cfg, session)
    else:
        if not show_preflight(cfg):
            sys.exit("\nPre-flight failed; nothing was run.")
        kind = system.variant(cfg)
        for e in [e for e in exps if kind not in e.boot_kinds]:
            print(f"  skip   {e.name}: it does not run in a '{kind}' boot")
            exps.remove(e)
        if not exps:
            sys.exit(f"This boot is '{kind}': none of the chosen experiments may run in it.")
        from .backend import RealBackend
        session = runner.Session(args.session, cfg)
        backend = RealBackend(cfg, session)
    failed = []
    for e in exps:
        try:
            (runner.simulate if args.simulate else runner.run)(e, session, backend, args.blocks)
        except RuntimeError as err:  # e.g. Docker is down: do the others anyway
            session.log(f"{e.name} FAILED: {err}")
            failed.append(e.name)
    print(f"\nNext: python3 -m metaprof analyze {session.dir.name}")
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")


def cmd_analyze(args):
    from .analysis.report import Report
    for name in args.sessions:
        base = session_dir(args.model) if args.model else None
        print(f"Report: {Report(session_dir(name), base).build()}")


def cmd_compare(args):
    """Side-by-side model parameters: one column per machine."""
    models = {n: json.loads((session_dir(n) / "model.json").read_text()) for n in args.sessions}
    print(f"{'':10s}" + "".join(f"{n[:22]:>24s}" for n in models))
    for key in ("machine", "ghz", "covariate", "k0", "k1", "x0", "x1", "m", "h", "r0"):
        cells = (m[key] for m in models.values())
        print(f"{key:10s}" + "".join(f"{v:>24}" if isinstance(v, str) else f"{v:>24,.4g}" for v in cells))


def cmd_advise(args):
    from .analysis.model import CostModel
    data = json.loads((session_dir(args.session) / "model.json").read_text())
    if data.pop("simulated"):
        print("WARNING: this model was fitted to simulated data.")
    data.pop("machine")
    m = CostModel(**data)
    rate = None if args.events is None or not m.covariate else args.events / 1000
    hz = m.max_rate(args.budget / 100, args.depth, rate)
    print(f"For at most {args.budget:g}% of a CPU with {args.depth:g}-frame stacks: up to {hz:,.0f} samples/s")
    if rate is None:
        print(f"(assuming a cold handler; pass --events with the program's {m.covariate or 'covariate'}\n"
              " per 1,000 cycles for a sharper answer)")
    print()
    for f in (99, 999, 4999, 20_000):
        warm, cold = m.bounds(args.depth, f)
        exact = "" if rate is None else f"  ->  {100 * m.stolen(args.depth, freq=f, rate=rate):.3f}%"
        print(f"  {f:>6,} Hz costs {100 * warm:.3f}% (warm) to {100 * cold:.3f}% (cold){exact}")


def main():
    ap = argparse.ArgumentParser(prog="python3 -m metaprof", description=__doc__)
    ap.add_argument("--config", help="testbed file (default: config/testbed.toml)")
    sub = ap.add_subparsers(dest="command", required=True)

    def command(name, fn, text):
        p = sub.add_parser(name, help=text)
        p.set_defaults(fn=fn)
        return p

    command("list", cmd_list, "list the experiments")
    command("harden", lambda a: system.harden(config.load(a.config)), "prepare the host (root)")
    command("restore", lambda a: system.restore(), "undo harden (root)")
    command("doctor", cmd_doctor, "check the host with real measurements (root)")
    p = command("run", cmd_run, "run experiments (root); safe to repeat, it resumes")
    p.add_argument("experiments", nargs="+", help="names, or all")
    p.add_argument("--session", default="main", help="folder under results/ (default: main)")
    p.add_argument("--blocks", type=int, help="override the number of blocks")
    p.add_argument("--simulate", action="store_true", help="fake data, any OS; writes results/sim-*")
    p = command("analyze", cmd_analyze, "write report.md, model.json and figures/")
    p.add_argument("sessions", nargs="+")
    p.add_argument("--model", metavar="SESSION", help="take the cost model from this session (read "
                   "only), for a session without `rate` and `depth`")
    command("bootkind", lambda a: print(system.variant(config.load(a.config))),
            "print this boot's configuration, e.g. default or ghes-off")
    p = command("compare", cmd_compare, "compare fitted models between sessions (machines)")
    p.add_argument("sessions", nargs="+")
    p = command("advise", cmd_advise, "sampling rate for an overhead budget")
    p.add_argument("session")
    p.add_argument("--budget", type=float, default=1.0, help="percent of a CPU (default 1)")
    p.add_argument("--depth", type=float, default=30, help="typical stack depth (default 30)")
    p.add_argument("--events", type=float, help="the model's covariate, per 1,000 cycles, "
                   "e.g. from: perf stat -e L1-dcache-load-misses,cycles -p PID")
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
