# Profiling the Profiler — Full-run results, explained

Session: `meta_profiling_deliverables/results/paper_20261128_232001`
Report: `report.md` in that directory (regenerated 2026-12-04 with the fixed analyzer)
Figures: `figures/fig_h2_scaling.pdf`, `fig_h3_modes.pdf`, `fig_h1w_depth.pdf`, `fig_goapi_overhead.pdf`

This document is the context a reader needs to understand, trust and use the
numbers in `report.md`: what was measured, how, what each result means, how
ready it is for publication, and what still has to be run.

---

## 1. The question

`perf record` is the standard Linux sampling profiler. People run it on
production services and assume the overhead is small. **How much does it really
cost, who pays that cost, and what does it depend on?**

Earlier work (and our own first attempts) measured perf's overhead by running
`perf stat` on `perf record`'s own process. That only sees perf's *user-space
process*. Most of perf's work happens elsewhere: in the kernel, in the PMU
interrupt handler, on the CPU of the workload being profiled. And a lot of it is
invisible to the hardware counters themselves.

## 2. Method: two-sided measurement

Every profiled 5-second window is measured from **both sides**:

| Side | What | Where | How |
|---|---|---|---|
| Tool side | `perf record`'s own process | CPU 7 | `perf stat -p <perf record PID>` |
| Workload side | the profiled program | CPU 6 | `perf stat -C 6` (counts u and k separately) |
| Baseline | the same program, no profiler | CPU 6 | same counters, same window length |

The measuring `perf stat` itself is pinned to CPU 14 (the "outer ruler"), so it
does not disturb either CPU. CPUs 6, 7, 14 (and their SMT siblings) are isolated
with `isolcpus`. Only fixed counters / ≤ 4 general counters are used, so nothing
is multiplexed; any multiplexed window is rejected.

From a profiled window and its block's baseline we derive:

| Metric | Formula | Meaning |
|---|---|---|
| **Slowdown %** | 1 − instructions:u(prof) / instructions:u(base) | work the program lost: the headline number |
| **Time stolen %** | user cycles lost / baseline user cycles | CPU time perf took away |
| **IPC loss %** | 1 − IPC(prof) / IPC(base) | program running slower afterwards (cache, TLB, branch-predictor pollution) |
| **Kernel cycles (counted)** | cycles:k(prof) − cycles:k(base) | perf's kernel work the PMU can see |
| **Uncounted cycles** | (u+k)(base) − (u+k)(prof) | time with *every counter off*: inside the PMU interrupt handler |
| **perf record % of core** | perf record task-clock / window | the only thing the old method measured |
| **Cycles/sample** | user cycles lost / samples | cost of one sample to the workload |

Slowdown ≈ time stolen + IPC loss. A conservation check (user cycles lost =
counted kernel + uncounted) holds to 0.0000% median, so the windows line up.

**Design:** randomized complete blocks. Each block has one baseline and then every
configuration in shuffled order, so drift and order effects average out.
Lost-sample or throttled windows are excluded (1 of 1,210 in total).

**Independent check:** a *wall-clock* experiment (`xcheck`) uses no PMU counters at
all. A fixed amount of work is timed with and without perf record. If the counter
method is right, the two must agree.

### Machine

Intel Xeon E5-2620 v4 (Broadwell-EP, 2.1 GHz, Turbo off), 2 sockets, Linux
6.8.0-149, perf 6.8.12, `perf_event_paranoid=-1`, NMI watchdog off,
`perf_cpu_time_max_percent=0` (no kernel throttling), THP off, ASLR off.
**PTI (Meltdown mitigation) is on**: every kernel entry/exit is more expensive
than on newer CPUs. This matters when comparing per-interrupt costs to other papers.

At 2.1 GHz, `-c N` means one sample every N cycles: `-c 100K` ≈ 20,000
samples/s; `-c 20M` ≈ 100 samples/s (typical of continuous production
profilers, which sample at 19–100 Hz).

## 3. Results

### H1: what does `perf record -g -c 100K` cost? (dummy_workload, N = 100)

| | Value |
|---|---|
| Workload slowdown | **9.86%** [9.86, 9.87] |
| perf's own work, total | **1.02 B cycles / 5 s = 9.73% of a core** |
| … of which perf record's process (what the old method sees) | 23.3 M (**2.3%** of the total) |
| … of which counted kernel work on CPU 6 | 545 M |
| … of which uncounted (PMU interrupt handler) | 452 M (**45%** of the cycles the workload lost) |
| Cost per sample to the workload | 9.9 K cycles |

**Meaning.** Measuring perf by watching perf's own process underestimates its cost
by about **40×**. Almost all of the cost lands on the profiled program's CPU, and
almost half of it happens while the hardware counters are switched off, so a
PMU-based tool cannot see it at all.

### H4: is the overhead negligible (< 1%)?

* **dummy_workload, `-c 100K`:** 9.86%. Not negligible (TOST p = 1.0).
* **dummy_workload, `-c 20M`:** 0.084% [0.079, 0.088] (from H2). Negligible.
  The wall-clock check agrees: 0.18% [0.08, 0.35] at `-c 20M`.
* **Go API** (1,000 POST requests per run, 100 paired blocks), overhead vs no profiler:

| `-c` | CPU time | Wall time | Cycles |
|---|---|---|---|
| 20M (~100 Hz) | **1.15%** [0.27, 2.03], median 0.65% | 1.20% | 0.22% (CI includes 0) |
| 500K | 4.74% | 4.58% | 2.24% |
| 100K | **15.47%** | 14.33% | 7.71% |

**Meaning.**
1. At the sampling rates production profilers use (~100 Hz), the cost is small:
   ~0.1% on a CPU-bound loop and about 1% on a real service. But **we cannot claim
   the Go API cost is below 1%**: the 95% CI reaches 2%. The honest statement
   is "about 1%, at most 2%". The Go API's own run-to-run noise (CV 3.8% of CPU
   time) limits precision; more iterations would not help much because the
   mean itself is near 1%.
2. At `-c 100K` (a common interactive-profiling setting) the cost is 10–15%.
   That is far from negligible.
3. **The PMU blind spot shows up in a real service.** CPU time (task-clock,
   which includes the interrupt handler) shows twice the overhead that cycles
   show (15.5% vs 7.7%). About half the cost is invisible to the cycle counter.
   That matches the 45–50% uncounted share measured directly on the synthetic workloads.
4. The Go API pays more than the dummy loop at the same period (15.5% vs 9.9%).
   That is consistent with H1W (deeper stacks cost more per sample), since a Go HTTP
   handler runs on a much deeper stack than the dummy loop. We did not measure its
   depth directly, so call this the likely reason, not a measured one.

### H2: how does the cost scale with sampling rate? (dummy_workload, 10 periods, 50 blocks)

* Over 20M → 50K (100 → 38,500 samples/s) the slowdown grows roughly in
  proportion, from 0.08% to 18%. The fitted exponent is **b = 0.85**
  [0.83, 0.87]: slightly sub-linear. Per-sample cost falls from ~13 K to ~9 K
  cycles as the rate rises (caches stay warm between interrupts).
* **Cliff at `-c 5K`** (256 K samples/s). perf record saturates its own core
  (85%) and the workload loses 87% of its work. Below about 7.5K the profiler
  cannot keep up. These periods are excluded from the fit.
* **⚠️ Inversion between 1M and 500K.** `-c 1M` costs 2.63%, but `-c 500K`,
  with twice the samples, costs only 1.94%. The CIs are tight (±0.01) and the
  effect does not depend on the run's position in the block, so it is
  systematic, not noise. The decomposition shows *where* it comes from:

  | `-c` | Slowdown | Time stolen | IPC loss |
  |---|---|---|---|
  | 2M | 1.36% | 0.66% | 0.70% |
  | 1M | 2.63% | 1.22% | 1.42% |
  | 500K | 1.94% | **2.15%** | **−0.21%** |
  | 100K | 9.84% | 9.52% | 0.34% |

  Perf's own work (time stolen) rises smoothly as it should. The anomaly is
  entirely in the *program's own IPC*: at 1M–2M the dummy workload runs about 1–1.4%
  slower per cycle, and at 500K it runs slightly *faster*. The dummy workload
  (`dummy_workload.c`) is a tight loop with a 50/50 data-dependent branch and a
  libc `rand()` call per iteration, so it is very sensitive to branch-predictor
  and cache state. The likely cause is an interaction between the interrupt
  interval and that loop. The existing data cannot confirm this, because
  branch-misses were not recorded on the profiled side. **This needs the
  targeted rerun in §5 before H2 goes into a paper.**

### H3: which call-graph mode costs what? (`-c 100K`, 50 blocks each)

| Mode | dummy_workload slowdown | synth depth 64 slowdown | perf record % of core (d64) |
|---|---|---|---|
| no call graph | 7.93% | 8.56% | 0.10 |
| frame pointers (`-g`) | 9.85% | 16.04% | 1.13 |
| LBR | 11.17% | 16.69% | 1.15 |
| DWARF | 9.26% | 10.55% | **9.05** |

All differences vs no call graph are significant (Wilcoxon, Holm-corrected).

**Meaning.**
* Frame-pointer unwinding is cheap on shallow stacks but grows with depth: +7.5
  points at depth 64. It runs inside the interrupt, on the workload's CPU.
* **DWARF moves the cost from the workload to the tool.** The kernel only copies
  8 KB of stack per sample, which is cheap for the workload. The unwinding happens
  later, so perf record's own core use jumps to 7–9% and perf.data grows to ~1 GB
  per run. Lowest workload slowdown on deep stacks, highest tool cost.
* LBR is the most expensive for the workload on this CPU (probably the cost of
  reading the LBR registers on every sample; not measured separately). **Caveat:** Broadwell's LBR holds only 16 entries, so at
  depth 64 the LBR call stacks are truncated. Its cost is for an incomplete
  stack, so do not present LBR as "equivalent output, higher cost".

### H1W: does the cost depend on the workload? (7 workloads, 30 blocks each)

* Cost per sample differs strongly between workloads (Kruskal-Wallis
  p = 3e-41). Slowdown at `-c 100K` ranges from 9.8% to 20.1%.
* **Stack depth drives it, linearly.** Cycles/sample = 9,704 + **96.5 × depth**
  (95% CI of slope [96.3, 96.8], R² = 1.000). Each extra frame costs about 97
  cycles to unwind. perf record's own cost also grows, by 16.7 cycles per frame.
* Working-set size (1 MB vs 256 MB) changes the slowdown by only ~1 point (e.g. depth 120: 20.1% vs 19.3%). Depth dominates.

### Cross-check: does the counter method agree with a stopwatch?

synth_wl (depth 3, 1 MB), fixed work, wall clock only:

| `-c` | Implied slowdown (wall clock) | Counter method, closest workload |
|---|---|---|
| 100K | **11.04%** [10.97, 11.11] | synth depth 1, 1 MB: **10.98%** (H1W) |
| 500K | 3.06% | (no synth H2 data yet; dummy: 1.94%) |
| 20M | 0.18% | (dummy: 0.08%) |

At `-c 100K` the two independent methods agree within 0.06 points. That is the
strongest single piece of evidence that the two-sided method measures the right
thing. The 500K and 20M rows compare different workloads. The `h2synth` rerun
(§5) gives the counter side on exactly the xcheck workload.

### Stability across the campaign

The same configuration (dummy_workload, `-g -c 100K`) was measured in four
separate phases spread over ~4 hours: H1 9.864%, H2 9.835%, H3 9.852%,
H1W 9.841%. These agree to 0.03 points, so the machine state was stable through
the run.

## 4. Is it ready for publication?

**Short answer: the core findings are publishable now. H2 needs one targeted
rerun (~1.5 h), and a few claims need careful wording.**

### Strong (publishable as is)
1. **The two-sided method and its main result:** the old method sees ~2% of
   perf's work, and ~45% of the cost is invisible to the PMU. This is backed by
   the conservation check, the wall-clock cross-check (agreement within 0.06 pp),
   and the Go API's CPU-time-vs-cycles gap.
2. **H1W:** a linear per-frame unwinding cost of ~97 cycles, R² = 1.000.
3. **H3:** the call-graph mode trade-off, especially DWARF moving cost onto the tool.
4. **Go API:** 10–15% at `-c 100K` and ~1% (≤ 2%) at ~100 Hz on a real service.
5. Statistics: randomized blocks, bootstrap CIs, TOST for equivalence,
   Holm-Bonferroni over all 27 tests, under 0.1% exclusions, baseline CV
   under 0.1% on the synthetic workloads.

### Needs work before submission
| Issue | Severity | Action |
|---|---|---|
| H2 inversion at 1M/500K (dummy_workload) | **Blocking for H2** | Rerun: `h2synth` + `xcheck2` (§5) |
| H4 wording | Wording | Say "≈1%, CI up to 2%" at ~100 Hz on the Go API, not "< 1%". Say clearly that `-c 100K` is *not* a production rate. (The comment in `run_hypotheses_goapi.py` calling 100K "production-style" is wrong: ~20 K samples/s.) |
| One machine, one CPU generation, PTI on | Limitation | State it. A second machine (newer Intel without PTI, or AMD) would turn this into a general claim. That is the biggest gap for a top venue, but it is not needed for a workshop/student paper or a poster. |
| LBR truncated to 16 frames on Broadwell | Wording | Footnote in H3. |
| Go API: one service, one request type | Limitation | State it. |
| Run was started from a tree with 4 uncommitted files (`system_state.txt`: "Git dirty files: 4") | Reproducibility | Tag the commit used for the paper and note it. Commit any code changes before the rerun. |
| Wilcoxon p-values depend on SciPy version (7.6e-10 on the run machine, 1.8e-15 with SciPy 1.11 here: exact vs normal approximation) | Cosmetic | Both are far below every Holm threshold; no conclusion changes. Report the SciPy version, or quote "p < 1e-9". |
| Go API baseline always ran first in each block | Minor, checked | No position effect in this data (overhead per position within noise, e.g. 20M: 0.77 / 1.10 / 1.59%, SE ≈ 0.8). **No rerun needed.** Fixed in code for future runs. |

## 5. Reruns

### Required: H2 on the cross-check workload (~1.5 h)

Two new phases were added to `run_paper_experiments.sh`:

* **`h2synth`**: the full H2 sweep (10 periods, 30 blocks) on `synth_wl` depth
  3, 1 MB, which is exactly the workload xcheck uses. It answers whether the
  1M/500K inversion is a quirk of `dummy_workload` or real. It also gives
  counter-based numbers that can be compared directly with the wall clock.
* **`xcheck2`**: the wall-clock check at `-c 2M, 1M, 500K, 100K`, so the
  stopwatch covers the region where the inversion appears.

Run on the experiment machine, into the **same session** so one report covers everything:

```bash
cd ~/Desktop/Meta-Profiling && git pull
cd meta_profiling_deliverables
sudo bash common/system_harden.sh            # same state as the original run
sudo bash run_paper_experiments.sh --session paper_20261128_232001 h2synth xcheck2 analyze
```

**Reading the outcome:**
* synth H2 is monotonic **and** xcheck2 is monotonic → the inversion is a
  `dummy_workload` artifact. Use the synth H2 curve in the paper and mention the
  dummy result as a workload-sensitivity example (IPC loss can even go negative).
* the inversion also appears in synth H2 **and** in xcheck2 → it is a real
  effect of perf at those rates. That is publishable but needs explaining. Next
  step: record branch-misses/L1 misses on the profiled side at 2M/1M/500K/250K.
* it appears in counters but **not** in xcheck2 → measurement problem in the
  counter method at those periods. Investigate before publishing H2.

### Added for the paper (2026-12-09): three follow-up experiments (~2.5 h)

Reviewers at ISPASS/ICPE will ask three questions that the current data
cannot answer. Each is now a phase in `run_paper_experiments.sh`
(code: `dummy_workload_test/run_mechanisms.py`; same workload, pinning,
rulers and CSV schema; analysed by new sections in `analyze_v2.py`).

| Phase | Question | Design | Time |
|---|---|---|---|
| `nmi` | Is "uncounted" really time inside the PMU interrupt handler? This is the paper's central claim, and so far it rests only on the conservation identity. | `nmi:nmi_handler` tracepoint, traced on CPU 6 only (tracefs, 64 MB buffer on that CPU). Handler `delta_ns` summed per window and compared with that window's uncounted cycles. Configs: `-g -c 100K` traced and untraced (the cost of tracing itself), `-c 100K` without `-g` (handler time without unwinding), `-g -c 1M`. | 15 blocks, ~20 min |
| `h5` | Does the cost (and the blind spot) depend on the sampling mechanism? How do eBPF profilers compare at production rates? | perf `-e cycles -F N` (PMU NMI), perf `-e cpu-clock -F N` (hrtimer), BCC `profile -F N -C 6`, `bpftrace profile:hz:N`, at N = 99 / 999 / 4999 Hz, two-sided as usual. | 30 blocks, ~1 h 40 min |
| `lifecycle` | What does a complete session cost, start-up and shutdown included? The old draft's kallsyms/`seq_printf` trace was start-up cost. | `perf stat` around whole 1/3/9 s sessions of perf `-C 6`, `-p PID`, `-a`, BCC and bpftrace at 99 Hz. OLS: intercept = fixed cost per launch, slope = steady cost per second. | 15 blocks, ~35 min |

Run everything still missing (H2 rerun included) in one go, into the main session:

```bash
cd ~/Desktop/Meta-Profiling && git pull
cd meta_profiling_deliverables
sudo apt install -y bpftrace bpfcc-tools     # for h5 and lifecycle (missing tools are skipped, not fatal)
sudo bash common/system_harden.sh
sudo bash run_paper_experiments.sh --session paper_20261128_232001 followup
#   = h2synth xcheck2 nmi h5 lifecycle analyze   (~4 h 30 min)
```

**Reading the outcome:**
* **nmi**: "Handler / uncounted" between about 70% and 100% confirms the
  blind spot is the handler. `delta_ns` does not include NMI entry/exit
  (PTI page-table switch, `iret`), so somewhat below 100% is expected and
  the remainder is the entry/exit cost. Far below that: something else
  stops the counters, and the paper's explanation has to change. Check that
  the traced vs untraced slowdown difference is small, and that there are
  0 trace overruns.
* **h5**: the prediction is that the uncounted share is ≈ 0 for cpu-clock,
  BCC and bpftrace (timer interrupts leave the counters on) and ≈ 45% only
  for `-e cycles`. If that holds, it is a clean mechanism result. The 99 Hz
  TOST rows give the production-rate negligibility verdict for all four tools.
* **lifecycle**: the fixed costs, especially BCC (clang compile) and `-a`
  (synthesizing every task), and the break-even session length go straight
  into the paper. They replace the old kallsyms paragraph.

### Not required
* **Go API H4:** the data is clean (0/300 excluded, no position effect). More
  iterations would not prove < 1% because the mean is ~1%. Rerun only if
  you want the 20M point under the new shuffled-baseline design.
* **H1, H3, H3deep, H1W, xcheck:** solid; no rerun.
* **Second machine:** recommended for a full conference paper, not required otherwise.

## 6. What was changed (2026-12-04)

**`common/analyze_v2.py`**
* `Sources:` now lists every input (`xcheck.csv`, `goapi.csv` were missing).
* Figure paths in the report are relative (`figures/…`) instead of absolute
  paths from the run machine.
* New figure **`fig_goapi_overhead.pdf`**: Go API overhead per period (CPU time,
  wall time, cycles) with 95% CIs and the 1% budget line.
* Go API section: adds the baseline CV and the median overhead (the 20M
  distribution is skewed: mean 1.15%, median 0.65%), and explains how to read ❌.
* H2 table: adds *Time stolen* and *IPC loss* columns. It also automatically flags
  non-monotonic periods and names the component that caused the inversion.
* H2 is analyzed per workload, and `--xcheck` accepts several files, so the
  reruns slot into the same report.

**`run_paper_experiments.sh`**: new phases `h2synth` and `xcheck2`; `analyze`
picks up every `xcheck*.csv`.

**`go_api_test/run_hypotheses_goapi.py`**: H4 now shuffles the baseline into
each block's order instead of always running it first.

**`report.md` + figures** regenerated for this session.

## 7. Glossary

* **PMU**: Performance Monitoring Unit, the CPU's hardware counters.
  `perf record -c N` asks the PMU to interrupt every N cycles and take a sample.
* **PMU interrupt handler**: the kernel code that runs on every sample. It
  stops all counters while it runs, which is why its cost is "uncounted".
* **`-g` / frame pointers, LBR, DWARF**: three ways to collect the call stack
  per sample. They are: walk frame pointers in the kernel; read the CPU's Last
  Branch Record; copy raw stack memory and unwind it later.
* **TOST**: two one-sided tests. Shows a value lies *within* ±Δ (equivalence).
  ❌ means "not shown", not "shown to be bigger".
* **Holm-Bonferroni**: correction for running many tests at once.
* **Randomized block**: one baseline plus every configuration in random order,
  repeated N times.
