# Meta-profiling experiment suite

This suite measures what a profiler costs the system it profiles. It covers `perf record`, BCC `profile`, and `bpftrace`. Every cost is counted from outside, by a `perf stat` ruler on a different socket.

It replaces the July campaign scripts (`../run_full_experiments.sh`, `../*_test/run_hypotheses_*.py`). It fixes the four problems found in that data:

| Problem in the July data | What the suite does |
|---|---|
| The ruler counted only the profiler process. NMI and unwinding cost on the workload CPU was invisible. | Two rulers per trial: one counts the **workload** for a constant amount of work, one counts the **profiler process**. |
| The bpftrace ruler had its own PMU sampling on every CPU. That perturbed the profiler and quantized small counts to a floor. | Counting-mode `perf stat` only, with no sampling. E0 measures what the old ruler did. |
| The kernel lowered `perf_event_max_sample_rate` mid-campaign, and the lowered value persisted. | The sysctls are reset before every trial. Delivered, lost and throttled samples are recorded per trial. |
| The Go API load generator sent GET to a POST-only endpoint. Every request was answered with 405 before any work ran. | `hey -m POST`. A trial counts only if **every** response is HTTP 200. |

---

## 1. What runs, and what it answers

| Exp | Question | Cells × blocks | Hours | Paper |
|---|---|---|---|---|
| **E0** Ruler audit | How noisy is the ruler? Does it slow the workload? How much did the July bpftrace ruler inflate perf's samples? | 10 × 100 (+30 noise reps) | 1.9 | §Methodology, §Auditing the ruler |
| **E1** Core hypotheses | **H1** Is absolute cost the same on four workloads? **H2** Does cost scale linearly with sampling rate? **H3** What share of the cost is `-g`? | 27 × 200 | 8.2 | §H1–H3 |
| **E2** Deployment configs | Workload slowdown and cost per sample for 8 configurations (plus the unprofiled baseline): `-F 99/999`, fp / dwarf / LBR call graphs, cpu-clock, BCC, bpftrace | 27 × 100 | 6.8 | §H4, §Comparison with eBPF |
| **E3** Go API | **H4** Is profiling negligible for a real service? Measures Δ CPU cycles per request and Δ p50/p99 latency at 10%, 50% and saturating load. | 12 × 150 | 6.0 | §H4 (production) |
| **E4** Lifecycle | What does a complete 2 s profiling session cost, including start-up (symbol and `/proc` synthesis, BPF load) and shutdown? | 17 × 30 | 1.1 | §Lifecycle cost |
| E5 (optional) | Re-runs the July `lat_mem_rd` configuration with the new ruler. Turns the July numbers into a corrected replication. | 3 × 100 | 3.3 | §Replication |

Total for E0–E4 is about **24 hours**; E5 adds 3.3 h. A trial is one profiler configuration × one workload × one constant amount of work. Within a block, the trial order is randomized and every cell, including the unprofiled baseline, appears once. Slowdowns are therefore *paired*: each profiled run is compared with the baseline from the same block.

### Workloads (`workloads/mpwl.c`)

Each run does a fixed amount of work. `calibrate.py` sizes it to about 3 s on this machine.

| Mode | Stresses | Why it is here |
|---|---|---|
| `ptrchase` | Cache and TLB misses (random pointer chase over 256 MB) | Same character as July's `lat_mem_rd`. Long stalls, few instructions. |
| `compute` | ALU only (integer mixing) | Baseline. Easy to unwind, no memory pressure. |
| `syscall` | Kernel entry and exit (`getppid` + `read /dev/zero`) | Samples land in the kernel. Exposes `cycles:k` vs `cycles` differences. |
| `pagefault` | Page faults (mmap / touch / munmap) | Kernel-heavy, deep kernel stacks to unwind. |

The Go API (`../../microservice`, POST `/compute?n=2000`, SHA-256 work) is the production-style workload for E3.

### Hypotheses and the pre-specified test for each

| | Hypothesis | Test (in `analysis/analyze.py`) | Decision rule |
|---|---|---|---|
| H1 | Absolute profiler cost is constant across workloads | Welch ANOVA, plus pairwise TOST on profiler cycles/s and on cycles per delivered sample, at `perf record -e cycles -c 100000 -g` | Equivalent if every pair is within ±10% after Holm correction |
| H2 | Cost scales linearly with sampling rate | Lack-of-fit F test against requested rate; log-log elasticity; R² against **delivered** rate | Linear in requested rate is rejected if lack-of-fit p < 0.05 |
| H3 | Call-graph recording is at least half the cost | Share of `-g` in *total* cost (extra workload cycles + profiler cycles), paired on/off within a block, bootstrap 95% CI | Supported if the CI lower bound is ≥ 50% for every workload at `-c 100000` |
| H4 | Production profiling is negligible | TOST on the paired change in workload CPU time (E2) and in API cycles per request (E3) | Negligible if the 90% CI lies inside ±1% after Holm correction |

---

## 2. Requirements

**Hardware.** One Linux machine. The defaults in `config/testbed.env` are for the paper's testbed: dual-socket Xeon E5-2620 v4 (Broadwell, 2 × 8 cores, HT on). On another machine, edit the CPU roles in that file:

| Role | Default | Rule |
|---|---|---|
| `WORKLOAD_CPU` | 6 | isolated |
| `PROFILER_CPU` | 7 | isolated, same socket as the workload (shares its LLC, as in deployment) |
| `RULER_CPU` | 14 | isolated, **other socket** |
| `ISOLATED_CPUS` | 6,7,14,15,22,23,30,31 | the three above, plus their HT siblings so nothing shares their cores |
| `LOADGEN_CPUS` | 8-13 | `hey` for E3, on the other socket |

Use `lscpu -e` to see which logical CPUs share a core and a socket.

**Software.** Tested target is Ubuntu 22.04/24.04 on bare metal; a VM's virtual PMU is not good enough.

```bash
sudo apt install linux-tools-$(uname -r) linux-tools-generic \
                 bpftrace bpfcc-tools build-essential python3-pip curl \
                 lmbench                       # lmbench only for E5
sudo pip3 install -r requirements.txt          # root's python runs the suite
# E3 only:
sudo apt install docker.io docker-compose-v2 golang-go
go install github.com/rakyll/hey@latest && sudo cp ~/go/bin/hey /usr/local/bin/
```

---

## 3. Run it

All commands run from this directory (`meta_profiling_deliverables/suite`).

### Step 0: check the pipeline without hardware (any OS, about 1 minute)

```bash
./run_suite.sh --dry-run --pilot --with-e5
```

Every trial is **simulated** by a toy model. Use this to check that the code, Python packages and analysis work. The report carries a "SIMULATED DATA" banner. Never report those numbers.

### Step 1: isolate the measurement CPUs (once, then reboot)

```bash
sudo scripts/setup_isolation.sh      # shows the new kernel command line, asks, runs update-grub
sudo reboot
cat /sys/devices/system/cpu/isolated # should list ISOLATED_CPUS
```

Add `--nosmt` to turn Hyper-Threading off as well. If you do, say so in the paper; the defaults assume HT on with siblings isolated. `--remove` undoes the change.

### Step 2: pilot on the real machine (about 1 hour)

```bash
sudo -E ./run_suite.sh --pilot
```

This runs, in order:

1. `scripts/harden.sh apply`: Turbo off, performance governor, ASLR/THP/NUMA balancing off, `nmi_watchdog=0`, `perf_event_paranoid=-1`, `kptr_restrict=0`, IRQs steered off the isolated CPUs, irqbalance and NTP stopped. The result is recorded in `machine_state.txt`.
2. `make -C workloads`.
3. Start the Go API (`docker compose up -d go-api`). Only the API and its database start, so nothing scrapes it during a run.
4. `scripts/preflight.sh`. This includes a **multiplexing test**: the workload counter set is opened while `perf record` samples the same CPU. If any counter is multiplexed, preflight fails and tells you which events to remove.
5. `calibrate.py`: work sizes for about 3 s per run, and the Go API's saturated throughput.
6. E0–E4 at pilot block counts.
7. `analysis/analyze.py`.

**Before the full run, read `results/<session>_pilot/report.md`:**

- **Data quality.** `flagged` and `error` should be near 0. A non-zero `multiplexed windows` count means the event list is too long for the PMU.
- **E0 constant-work check.** The CV of user-space instructions should be well below 0.1%. If it isn't, the work is not constant and paired comparisons are invalid.
- **E0 noise floor.** It should be tiny next to the profiler costs in E1.
- **E3.** Every row is `ok`. If a load level fails, `app_http_other` in the JSONL shows the status codes.

### Step 3: full campaign (about 24 hours; it can be resumed)

```bash
sudo -E ./run_suite.sh                      # E0–E4
sudo -E ./run_suite.sh --with-e5            # plus the July replication (+3.3 h)
```

Run it inside `tmux` or `screen`. If it is interrupted (or rebooted, after which you must run `harden.sh apply` again), continue the same session:

```bash
sudo -E ./run_suite.sh --resume results/20261210_0900
```

Finished trials are skipped, so a resumed session is the same design as an uninterrupted one.

Other useful forms:

```bash
sudo -E ./run_suite.sh --only "E1"            # one experiment
sudo -E ./run_suite.sh --no-api               # everything except E3 (no Docker)
sudo -E python3 run_experiment.py E2 --blocks 50 --out results/x/E2.jsonl   # direct
python3 run_experiment.py --list              # cells, blocks, hours per experiment
python3 analysis/analyze.py results/<session> # re-run the analysis
sudo scripts/harden.sh restore                # undo the per-boot settings (or reboot)
```

---

## 4. Outputs

```
results/<session>/
  report.md               every hypothesis: tables, test statistics, verdicts
  tables/*.csv            the same tables, for the paper
  figures/h2_scaling.pdf  requested vs delivered rate, cost, slowdown
  figures/e2_slowdown.pdf workload slowdown with 95% CIs per configuration
  E0.jsonl ... E5.jsonl   one row per trial (raw counts, never aggregated)
  E*.env.json             kernel, perf/bpftrace versions, sysctls, CPU model
  machine_state*.txt      hardening state at start and end of the run
  calibration.json, testbed.env, git_commit.txt, run.log
```

These are the fields of a trial row:

| Prefix | Meaning |
|---|---|
| `wl_*` | Workload-side counters for the constant-work run: `wl_cycles`, `wl_task_clock_ms`, `wl_instructions_u`, … |
| `pr_*` | Profiler-process counters over the same window, plus `pr_window_s` |
| `prof_*` | Profiler config (`prof_event`, `prof_mode`, `prof_value`, `prof_callgraph`), samples delivered / lost / throttled, bytes written |
| `app_*` | What the workload reported: `app_elapsed_ns`; for E3, `app_rps`, `app_lat_p50_ms`, `app_lat_p99_ms`, `app_http_200` |
| `bt_*` | E0 only: what the July bpftrace ruler would have reported |
| `lc_*` | E4 only: counters for a complete profiling session |
| `status` | `ok`, `flagged` (multiplexed, non-200 responses, non-zero exit) or `error`. The analysis uses only `ok`. |
| `max_sample_rate_after`, `throttled_sysctl` | Whether the kernel lowered the sampling budget during this trial |

---

## 5. Layout

```
run_suite.sh            orchestration (harden, build, calibrate, run, analyse)
run_experiment.py       runs one experiment; --dry-run, --resume, --pilot, --blocks
calibrate.py            constant-work sizes and Go API capacity -> config/calibration.json
config/testbed.env      CPU roles, events, sysctl budget, tool names (env vars override)
workloads/mpwl.c        synthetic constant-work workloads
mp/engine.py            one trial: reset sysctls, start profiler, two rulers, stop, record
mp/profilers.py         perf / BCC / bpftrace command lines and sample accounting
mp/perfstat.py          perf stat runner and CSV parser (detects multiplexing)
mp/workloads.py         workload commands, hey driver, Go API pinning and warm-up
mp/matrices.py          the design: which cells each experiment contains
mp/special.py           E0 noise floor and E4 lifecycle
mp/sim.py               toy model used only by --dry-run
mp/stats.py             TOST, Welch ANOVA, lack-of-fit, Holm, bootstrap
analysis/analyze.py     report.md, tables, figures
scripts/                setup_isolation.sh, harden.sh, preflight.sh, lib.sh
```

To change the design (for example, add a sampling period or a profiler), edit `mp/matrices.py`. Every profiler configuration is built from `perf(...)`, `bcc(hz)` or `bpftrace(hz)` in `mp/profilers.py`.

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| Preflight: `counters multiplexed` | Remove events from `WORKLOAD_EVENTS`. With HT on, Broadwell has 4 general-purpose counters per logical CPU, and the profiler's sampling event needs one. |
| Preflight: `cpuN not isolated` | `scripts/setup_isolation.sh`, then reboot. |
| `kernel lowered sample rate` is non-zero in Data quality | Expected at `-c 1000`/`10000` (that throttling is part of H2's answer). Elsewhere, check that `harden.sh apply` ran after the last reboot. |
| E3 warm-up fails | `curl -X POST "$GOAPI_URL"` must return 200; check `docker logs perf-go-api`. |
| `bpftrace` / BCC start-up times out | Raise `BPFTRACE_SETTLE_S` / `BCC_SETTLE_S` in `config/testbed.env`. |
| `ModuleNotFoundError` under sudo | Root's Python lacks the packages: `sudo pip3 install -r requirements.txt`. |
