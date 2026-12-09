"""--dry-run backend: synthetic trial rows with the real schema.

The numbers come from a toy cost model, NOT from measurement. They exist
only so the whole pipeline (engine -> JSONL -> analysis -> figures) can be
exercised on a laptop. Every simulated row carries simulated=1, and the
analysis report prints a banner when it sees one.
"""
import random

_rng = random.Random(2027)

KERNEL_FRACTION = {"ptrchase": 0.02, "compute": 0.005, "syscall": 0.6,
                   "pagefault": 0.7, "latmemrd": 0.15}
NOISE = {"ptrchase": 0.003, "compute": 0.001, "syscall": 0.004, "pagefault": 0.006,
         "latmemrd": 0.01}
CYCLES_PER_SAMPLE = {"none": 3000, "fp": 7000, "dwarf": 30000, "lbr": 4500, "both": 9000}
THROTTLE_CAP = 25000.0   # effective samples/s once the kernel lowers the rate
HZ = 2.1e9


def _g(mu, rel):
    return max(0.0, _rng.gauss(mu, abs(mu) * rel))


def simulate_trial(ctx, t, block):
    cfg = ctx["cfg"]
    w, p = t.workload, t.profiler
    secs = cfg.TARGET_SECONDS
    is_api = w.kind == "goapi"
    kf = 0.3 if is_api else KERNEL_FRACTION.get(w.mode or w.id, 0.1)
    noise = 0.004 if is_api else NOISE.get(w.mode or w.id, 0.003)
    base_cycles = secs * HZ * (0.6 if is_api else 1.0)

    rate, cps = 0.0, 0.0
    if p.kind != "none":
        if p.mode == "c":
            evs = HZ * (kf if p.event.endswith(":k") else 1.0)
            rate = evs / p.value
        else:
            rate = float(p.value)
        cps = CYCLES_PER_SAMPLE[p.callgraph]
    throttled = rate > THROTTLE_CAP
    eff = min(rate, THROTTLE_CAP)
    if t.ruler == "perfstat+bpftrace" and p.event.endswith(":k"):
        eff *= 1.08                                   # ruler NMIs become samples
    slowdown = eff * cps / HZ + (0.0015 if w.mode == "ptrchase" and eff > 1000 else 0.0)
    if "bpftrace" in t.ruler:
        slowdown += 0.011
    cycles = _g(base_cycles * (1 + slowdown), noise)
    samples = int(eff * secs)

    row = {"simulated": 1, "status": "ok", "wl_rc": 0, "wl_multiplexed": "",
           "max_sample_rate_before": cfg.MAX_SAMPLE_RATE,
           "max_sample_rate_after": int(cfg.MAX_SAMPLE_RATE * (0.4 if throttled else 1.0)),
           "throttled_sysctl": int(throttled)}
    if t.ruler != "none":
        row.update(wl_cycles=cycles, wl_instructions=_g(secs * 1.2e9, 0.0005),
                   wl_instructions_u=secs * 1.2e9 * (1 - kf),
                   wl_task_clock_ms=cycles / HZ * 1e3,
                   wl_branch_misses=_g(secs * 2e6, 0.01),
                   wl_llc_load_misses=_g(secs * (3e7 if w.mode == "ptrchase" else 1e5), 0.01)
                   * (1 + 0.5 * slowdown),
                   wl_context_switches=_g(5 + samples / 2000, 0.1),
                   wl_page_faults=_g(100 if w.mode != "pagefault" else 3e6, 0.01),
                   wl_cpu_migrations=0.0)
    row["wl_wall_s"] = cycles / HZ + 0.01
    if is_api:
        lat = 2.0 + 30.0 * (w.work / max(1, secs) / 4000.0)
        row.update(app_ok=1, app_elapsed_ns=cycles / HZ * 1e9 * 1.4,
                   app_rps=w.work / (cycles / HZ * 1.4),
                   app_lat_p50_ms=_g(lat * (1 + slowdown), 0.03),
                   app_lat_p99_ms=_g(lat * 4 * (1 + 3 * slowdown), 0.08),
                   app_http_200=w.work, app_http_other=0, warmup_ok=1)
    else:
        row.update(app_ok=1, app_elapsed_ns=cycles / HZ * 1e9,
                   app_total_ns=cycles / HZ * 1e9 * 1.05, app_setup_ns=0)

    if p.kind != "none":
        bytes_per = {"none": 48, "fp": 48 + 8 * 24, "dwarf": 8192 + 300, "lbr": 48 + 16 * 32,
                     "both": 0}[p.callgraph]
        nbytes = samples * bytes_per
        wakeups = max(3, nbytes // (256 * 1024)) if p.kind == "perf" else 2
        pr_cycles = (_g(2e5 + wakeups * 3e5 + nbytes * 2.5, 0.25)
                     if p.kind == "perf" else _g(1.5e5, 0.3))
        row.update(pr_cycles=pr_cycles, pr_instructions=pr_cycles * 0.8,
                   pr_task_clock_ms=pr_cycles / HZ * 1e3,
                   pr_context_switches=_g(wakeups + 3, 0.15),
                   pr_page_faults=_g(20 + nbytes / 4096 * 0.05, 0.1),
                   pr_branch_misses=pr_cycles * 0.002,
                   pr_llc_load_misses=pr_cycles * 0.001,
                   pr_l1_dcache_load_misses=pr_cycles * 0.01,
                   pr_window_s=secs, pr_multiplexed="",
                   prof_samples=samples, prof_lost=0, prof_lost_samples=0,
                   prof_throttle=int(throttled) * 12, prof_unthrottle=int(throttled) * 12,
                   prof_bytes=nbytes or samples * 200, prof_ready_s=1.0, prof_stop_s=0.3,
                   prof_rc=0)
        if "bpftrace" in t.ruler:
            row["bt_cycles"] = round(pr_cycles / 50000) * 50000
    return row
