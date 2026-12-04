# Meta-profiling results (two-sided measurement)

Sources: `h1.csv`, `h1w.csv`, `h2.csv`, `h3.csv`, `h3deep.csv`

## Data quality

- Profiled windows paired with a baseline: **1210** (workload_profiled rows: 1210, tool_overhead rows: 1210)
- Excluded for lost samples or throttling: **1**
  - H3 synth_d64_s1 dwarf -c 100000: 1
- Conservation check |user lost − kernel − uncounted| / window: median 0.0000% (≈0 by construction; large values mean the window lengths differ)
- Baseline run-to-run variation of instructions:u (CV %):
  - H1 dummy_workload: 0.009%
  - H1W dummy_workload: 0.007%
  - H1W synth_d120_s1: 0.067%
  - H1W synth_d120_s256: 0.070%
  - H1W synth_d16_s1: 0.058%
  - H1W synth_d1_s1: 0.076%
  - H1W synth_d1_s256: 0.072%
  - H1W synth_d64_s1: 0.080%
  - H2 dummy_workload: 0.009%
  - H3 dummy_workload: 0.009%
  - H3 synth_d64_s1: 0.005%

## H1 / H4 — perf record -g -c 100K

### Cost to the workload and to the machine

| Group | N | Slowdown % | Time stolen % | IPC loss % | Uncounted share of lost | perf record % of core | Samples | Cycles/sample on CPU 6 | perf record cycles/sample |
|---|---|---|---|---|---|---|---|---|---|
| dummy_workload | 100 | 9.864 [9.858, 9.869] | 9.542 [9.538, 9.546] | 0.356 [0.353, 0.358] | 45.3% [45.3, 45.3] | 0.23 [0.23, 0.23] | 100.32K | 9.94K [9.93K, 9.94K] | 231.9 [231.3, 232.4] |

Values are mean [95% bootstrap CI]. *Slowdown* = work lost (instructions:u). *Time stolen* = user cycles lost. *IPC loss* = user code running slower (pollution). *Uncounted* = cycles inside the PMU interrupt handler, where every counter is off.

### perf's own work vs. its effect on the workload (mean per 5 s window)

| Workload | perf record process (CPU 7) | perf kernel work, counted (CPU 6) | perf kernel work, uncounted (CPU 6) | **perf's own work, total** | Share seen by old method | Workload IPC loss (pollution) |
|---|---|---|---|---|---|---|
| dummy_workload | 23.26M | 545.41M | 451.67M | **1.02B** (9.73% of a core) | 2.3% | 0.356% |

*perf's own work* = everything perf executes: its process on CPU 7 plus its interrupt/unwinding work in the kernel on CPU 6. The old method (perf stat on perf record's PID) sees only the first column. *IPC loss* is indirect: the workload's own code running slower afterwards.

### H4 — TOST on slowdown (percentage points)

| Workload | Mean slowdown | 90% CI | TOST p (Δ=1.0) | TOST p (Δ=0.5) |
|---|---|---|---|---|
| dummy_workload | 9.864% | [9.859, 9.868] | 1.0000 ❌ | 1.0000 ❌ |

## H2 — Sampling period sweep (-g)

| -c | Runs (valid) | Samples/s | Slowdown % | perf record % of core | Cycles/sample on CPU 6 | perf record cycles/sample |
|---|---|---|---|---|---|---|
| 20.00M | 50 (50) | 104.8 | 0.084 [0.079, 0.088] | 0.00 [0.00, 0.00] | 11.42K [10.54K, 12.16K] | 402.0 [393.1, 410.7] |
| 2.00M | 50 (50) | 1.05K | 1.358 [1.353, 1.362] | 0.01 [0.01, 0.01] | 13.18K [13.10K, 13.24K] | 265.6 [260.9, 270.4] |
| 1.00M | 50 (50) | 2.09K | 2.628 [2.622, 2.634] | 0.03 [0.03, 0.03] | 12.27K [12.24K, 12.30K] | 293.7 [290.7, 296.8] |
| 500.00K | 50 (50) | 4.15K | 1.942 [1.934, 1.950] | 0.05 [0.05, 0.05] | 10.80K [10.79K, 10.82K] | 256.2 [254.3, 258.1] |
| 100.00K | 50 (50) | 20.07K | 9.835 [9.829, 9.842] | 0.23 [0.23, 0.23] | 9.92K [9.91K, 9.92K] | 230.3 [229.5, 231.0] |
| 50.00K | 50 (50) | 38.53K | 18.216 [18.207, 18.225] | 0.41 [0.41, 0.42] | 9.33K [9.32K, 9.34K] | 217.4 [216.9, 217.9] |
| 20.00K | 50 (50) | 89.27K | 34.587 [31.795, 37.028] | 0.67 [0.62, 0.72] | 7.63K [6.96K, 8.18K] | 156.7 [143.3, 167.7] |
| 10.00K | 50 (50) | 152.48K | 63.223 [59.667, 65.592] | 1.23 [1.16, 1.28] | 8.17K [7.70K, 8.49K] | 167.9 [158.1, 174.5] |
| 7.50K | 50 (50) | 184.17K | 78.716 [76.926, 79.619] | 1.64 [1.60, 1.66] | 8.38K [8.15K, 8.49K] | 183.2 [178.0, 186.1] |
| 5.00K | 50 (50) | 256.16K | 87.474 [78.482, 95.337] | 85.18 [75.92, 92.81] | 7.39K [6.60K, 8.09K] | 7.59K [6.79K, 8.28K] |

⚠️ **Cliff:** -c 5.00K (saturated). perf record can no longer keep up, so these periods are excluded from the fits below.

### Scaling fits (valid runs, cliff excluded)

| Cost | Exponent b [95% CI] | R² (log-log) | AIC linear | AIC power | Reading |
|---|---|---|---|---|---|
| Slowdown % (CPU 6) | 0.849 [0.830, 0.868] | 0.9450 | 1799.1 | 1837.6 | sub-linear |
| perf record cycles (CPU 7) | 0.877 [0.863, 0.892] | 0.9684 | 14915.4 | 14943.5 | sub-linear |

b = 1 means cost is proportional to the number of samples; lower AIC is the better model.

## H3 — Call-graph mode (-c 100K)

### dummy_workload

| Group | N | Slowdown % | Time stolen % | IPC loss % | Uncounted share of lost | perf record % of core | Samples | Cycles/sample on CPU 6 | perf record cycles/sample |
|---|---|---|---|---|---|---|---|---|---|
| dwarf | 50 | 9.259 [9.252, 9.265] | 8.985 [8.980, 8.991] | 0.300 [0.297, 0.303] | 43.5% [43.4, 43.5] | 6.87 [6.86, 6.88] | 100.76K | 9.32K [9.31K, 9.32K] | 6.99K [6.99K, 7.00K] |
| lbr | 50 | 11.174 [11.167, 11.180] | 10.884 [10.879, 10.889] | 0.325 [0.321, 0.329] | 53.4% [53.4, 53.4] | 0.35 [0.35, 0.35] | 98.76K | 11.52K [11.51K, 11.52K] | 355.3 [354.3, 356.2] |
| off | 50 | 7.927 [7.919, 7.934] | 7.615 [7.609, 7.621] | 0.337 [0.334, 0.341] | 33.4% [33.4, 33.4] | 0.14 [0.14, 0.14] | 102.18K | 7.79K [7.78K, 7.79K] | 136.6 [135.2, 138.0] |
| on | 50 | 9.852 [9.844, 9.860] | 9.527 [9.521, 9.533] | 0.359 [0.355, 0.363] | 45.3% [45.3, 45.3] | 0.23 [0.22, 0.23] | 100.33K | 9.92K [9.92K, 9.93K] | 226.9 [225.9, 227.9] |

Values are mean [95% bootstrap CI]. *Slowdown* = work lost (instructions:u). *Time stolen* = user cycles lost. *IPC loss* = user code running slower (pollution). *Uncounted* = cycles inside the PMU interrupt handler, where every counter is off.

Paired vs no call graph (dummy_workload):

| Mode | Pairs | Δ slowdown (pp) | Δ perf record cycles | Wilcoxon p (slowdown) | Wilcoxon p (perf record cycles) |
|---|---|---|---|---|---|
| dwarf | 50 | 1.332 [1.322, 1.342] | 690.49M [689.81M, 691.22M] | 7.56e-10 | 7.56e-10 |
| lbr | 50 | 3.247 [3.239, 3.256] | 21.13M [20.96M, 21.31M] | 7.56e-10 | 7.56e-10 |
| on | 50 | 1.926 [1.915, 1.936] | 8.81M [8.65M, 8.97M] | 7.56e-10 | 7.56e-10 |

### synth_d64_s1

| Group | N | Slowdown % | Time stolen % | IPC loss % | Uncounted share of lost | perf record % of core | Samples | Cycles/sample on CPU 6 | perf record cycles/sample |
|---|---|---|---|---|---|---|---|---|---|
| dwarf | 49 | 10.554 [10.546, 10.562] | 8.753 [8.750, 8.757] | 1.973 [1.968, 1.979] | 42.4% [42.4, 42.4] | 9.05 [9.04, 9.06] | 100.96K | 9.06K [9.06K, 9.07K] | 9.19K [9.19K, 9.20K] |
| lbr | 50 | 16.687 [16.680, 16.694] | 14.950 [14.946, 14.954] | 2.042 [2.035, 2.049] | 67.0% [67.0, 67.0] | 1.15 [1.15, 1.16] | 94.37K | 16.56K [16.55K, 16.56K] | 1.25K [1.25K, 1.26K] |
| off | 50 | 8.557 [8.549, 8.566] | 7.182 [7.178, 7.187] | 1.481 [1.476, 1.487] | 29.7% [29.7, 29.7] | 0.10 [0.10, 0.10] | 102.61K | 7.32K [7.31K, 7.32K] | 99.3 [98.3, 100.3] |
| on | 50 | 16.043 [16.035, 16.051] | 14.380 [14.375, 14.385] | 1.942 [1.938, 1.947] | 65.5% [65.4, 65.5] | 1.13 [1.12, 1.13] | 95.00K | 15.82K [15.81K, 15.83K] | 1.21K [1.21K, 1.22K] |

Values are mean [95% bootstrap CI]. *Slowdown* = work lost (instructions:u). *Time stolen* = user cycles lost. *IPC loss* = user code running slower (pollution). *Uncounted* = cycles inside the PMU interrupt handler, where every counter is off.

Paired vs no call graph (synth_d64_s1):

| Mode | Pairs | Δ slowdown (pp) | Δ perf record cycles | Wilcoxon p (slowdown) | Wilcoxon p (perf record cycles) |
|---|---|---|---|---|---|
| dwarf | 49 | 1.996 [1.989, 2.003] | 918.08M [917.24M, 919.02M] | 1.11e-09 | 1.11e-09 |
| lbr | 50 | 8.130 [8.122, 8.137] | 108.13M [107.92M, 108.36M] | 7.56e-10 | 7.56e-10 |
| on | 50 | 7.486 [7.476, 7.496] | 105.09M [104.81M, 105.38M] | 7.56e-10 | 7.56e-10 |

## H1W — Does the cost depend on the workload?

### Per workload (-g -c 100K)

| Group | N | Slowdown % | Time stolen % | IPC loss % | Uncounted share of lost | perf record % of core | Samples | Cycles/sample on CPU 6 | perf record cycles/sample |
|---|---|---|---|---|---|---|---|---|---|
| dummy_workload | 30 | 9.841 [9.834, 9.849] | 9.503 [9.498, 9.509] | 0.374 [0.368, 0.380] | 45.6% [45.5, 45.6] | 0.23 [0.23, 0.23] | 100.32K | 9.90K [9.89K, 9.91K] | 229.2 [228.3, 230.1] |
| synth_d120_s1 | 30 | 20.138 [20.116, 20.162] | 18.437 [18.419, 18.457] | 2.085 [2.076, 2.095] | 74.1% [74.0, 74.1] | 1.93 [1.93, 1.94] | 90.56K | 21.28K [21.26K, 21.30K] | 2.19K [2.19K, 2.19K] |
| synth_d120_s256 | 30 | 19.295 [19.272, 19.319] | 18.141 [18.133, 18.150] | 1.411 [1.381, 1.440] | 75.0% [75.0, 75.1] | 1.94 [1.94, 1.94] | 90.63K | 20.89K [20.88K, 20.90K] | 2.19K [2.19K, 2.20K] |
| synth_d16_s1 | 30 | 12.264 [12.238, 12.290] | 10.669 [10.647, 10.691] | 1.786 [1.779, 1.793] | 51.1% [51.0, 51.2] | 0.43 [0.43, 0.44] | 99.14K | 11.25K [11.22K, 11.27K] | 448.0 [446.7, 449.3] |
| synth_d1_s1 | 30 | 10.984 [10.964, 11.006] | 9.417 [9.401, 9.435] | 1.730 [1.720, 1.740] | 44.0% [43.9, 44.1] | 0.20 [0.20, 0.20] | 100.51K | 9.79K [9.78K, 9.81K] | 199.8 [198.4, 201.1] |
| synth_d1_s256 | 30 | 9.978 [9.953, 10.002] | 9.158 [9.146, 9.169] | 0.902 [0.877, 0.926] | 45.2% [45.1, 45.2] | 0.26 [0.26, 0.26] | 100.52K | 9.51K [9.50K, 9.52K] | 262.3 [260.5, 264.0] |
| synth_d64_s1 | 30 | 16.102 [16.082, 16.123] | 14.451 [14.434, 14.469] | 1.930 [1.919, 1.941] | 65.4% [65.3, 65.4] | 1.14 [1.14, 1.14] | 94.97K | 15.90K [15.88K, 15.92K] | 1.23K [1.23K, 1.23K] |

Values are mean [95% bootstrap CI]. *Slowdown* = work lost (instructions:u). *Time stolen* = user cycles lost. *IPC loss* = user code running slower (pollution). *Uncounted* = cycles inside the PMU interrupt handler, where every counter is off.

Kruskal-Wallis on cycles/sample across workloads: H = 204.0, p = 2.73e-41 (cost differs between workloads).

**Stack depth, 1 MB working set:** cycles/sample = 9704 + 96.5 × depth (95% CI of slope [96.3, 96.8], R² = 1.000, p = 5.69e-223). The slope is the cost of unwinding one frame.
perf record's own cycles/sample vs depth: slope 16.7 (R² = 1.000): bigger callchains also cost the tool more to write.

## Figures

- `/home/user/Desktop/Meta-Profiling/meta_profiling_deliverables/results/paper_20261128_232001/figures/fig_h2_scaling.pdf`
- `/home/user/Desktop/Meta-Profiling/meta_profiling_deliverables/results/paper_20261128_232001/figures/fig_h3_modes.pdf`
- `/home/user/Desktop/Meta-Profiling/meta_profiling_deliverables/results/paper_20261128_232001/figures/fig_h1w_depth.pdf`

## Wall-clock cross-check (no PMU counters involved)

synth_wl (depth 3, 1 MB) does a fixed amount of work on CPU 6; each run is timed with no profiler and with perf record -g at each period.

| -c | Runs | Seconds | Extra time vs. no profiler | Implied slowdown |
|---|---|---|---|---|
| none | 10 | 4.616 [4.610, 4.622] | — | — |
| 100.00K | 10 | 5.189 [5.183, 5.195] | 12.40% [12.32, 12.51] | 11.04% [10.97, 11.11] |
| 500.00K | 10 | 4.762 [4.755, 4.770] | 3.16% [3.03, 3.34] | 3.06% [2.95, 3.23] |
| 20.00M | 10 | 4.625 [4.618, 4.631] | 0.18% [0.08, 0.35] | 0.18% [0.08, 0.35] |

*Implied slowdown* = 1 − t(no profiler) / t(profiled): directly comparable to the counter-based slowdown at the same period.

## Go API — constant work (1,000 requests per run)

Excluded for lost samples or throttling: 0 of 300

| -c | Pairs | CPU time overhead % | Wall time overhead % | Cycles overhead % | TOST p CPU time (Δ=1.0%) | TOST p CPU time (Δ=0.5%) |
|---|---|---|---|---|---|---|
| 20.00M | 100 | 1.154 [0.298, 2.049] | 1.196 [0.695, 1.696] | 0.222 [-0.538, 1.003] | 0.6340 ❌ | 0.9256 ❌ |
| 500.00K | 100 | 4.737 [3.883, 5.614] | 4.579 [4.026, 5.130] | 2.244 [1.499, 3.024] | 1.0000 ❌ | 1.0000 ❌ |
| 100.00K | 100 | 15.468 [14.546, 16.415] | 14.329 [13.788, 14.818] | 7.712 [6.901, 8.533] | 1.0000 ❌ | 1.0000 ❌ |

CPU time = task-clock of the API's threads; it includes time in the PMU interrupt handler, which *cycles* cannot see. A gap between the CPU-time and cycles columns is that blind spot.

perf record's own process over 1,000 requests: 189.87M [188.57M, 191.21M] cycles, 91.6 ms [91.0, 92.2] CPU time (N = 100).

## Holm-Bonferroni correction (all tests above)

| Rank | Test | Detail | Raw p | Holm α | Significant? |
|---|---|---|---|---|---|
| 1 | H1W depth slope | 1 MB cycles/sample vs depth | 5.69e-223 | 1.85e-03 | ✅ |
| 2 | H2 exponent = 1 | perf record cycles (CPU 7) | 9.94e-48 | 1.92e-03 | ✅ |
| 3 | H2 exponent = 1 | Slowdown % (CPU 6) | 6.28e-44 | 2.00e-03 | ✅ |
| 4 | H1W Kruskal-Wallis | cycles/sample across workloads | 2.73e-41 | 2.08e-03 | ✅ |
| 5 | H3 Wilcoxon | dummy_workload dwarf vs off slowdown | 7.56e-10 | 2.17e-03 | ✅ |
| 6 | H3 Wilcoxon | dummy_workload dwarf vs off perf record cycles | 7.56e-10 | 2.27e-03 | ✅ |
| 7 | H3 Wilcoxon | dummy_workload lbr vs off slowdown | 7.56e-10 | 2.38e-03 | ✅ |
| 8 | H3 Wilcoxon | dummy_workload lbr vs off perf record cycles | 7.56e-10 | 2.50e-03 | ✅ |
| 9 | H3 Wilcoxon | dummy_workload on vs off slowdown | 7.56e-10 | 2.63e-03 | ✅ |
| 10 | H3 Wilcoxon | dummy_workload on vs off perf record cycles | 7.56e-10 | 2.78e-03 | ✅ |
| 11 | H3 Wilcoxon | synth_d64_s1 lbr vs off slowdown | 7.56e-10 | 2.94e-03 | ✅ |
| 12 | H3 Wilcoxon | synth_d64_s1 lbr vs off perf record cycles | 7.56e-10 | 3.13e-03 | ✅ |
| 13 | H3 Wilcoxon | synth_d64_s1 on vs off slowdown | 7.56e-10 | 3.33e-03 | ✅ |
| 14 | H3 Wilcoxon | synth_d64_s1 on vs off perf record cycles | 7.56e-10 | 3.57e-03 | ✅ |
| 15 | H3 Wilcoxon | synth_d64_s1 dwarf vs off slowdown | 1.11e-09 | 3.85e-03 | ✅ |
| 16 | H3 Wilcoxon | synth_d64_s1 dwarf vs off perf record cycles | 1.11e-09 | 4.17e-03 | ✅ |
| 17 | Wall-clock check | -c 100000 extra time > 0 | 0.0020 | 4.55e-03 | ✅ |
| 18 | Wall-clock check | -c 500000 extra time > 0 | 0.0020 | 5.00e-03 | ✅ |
| 19 | Wall-clock check | -c 20000000 extra time > 0 | 0.0020 | 5.56e-03 | ✅ |
| 20 | Go API TOST | -c 20000000 CPU time Δ=1.0% | 0.6340 | 6.25e-03 | ❌ |
| 21 | Go API TOST | -c 20000000 CPU time Δ=0.5% | 0.9256 | 7.14e-03 | ❌ |
| 22 | Go API TOST | -c 500000 CPU time Δ=1.0% | 1.0000 | 8.33e-03 | ❌ |
| 23 | Go API TOST | -c 500000 CPU time Δ=0.5% | 1.0000 | 1.00e-02 | ❌ |
| 24 | H4 TOST | dummy_workload slowdown Δ=1.0pp | 1.0000 | 1.25e-02 | ❌ |
| 25 | H4 TOST | dummy_workload slowdown Δ=0.5pp | 1.0000 | 1.67e-02 | ❌ |
| 26 | Go API TOST | -c 100000 CPU time Δ=1.0% | 1.0000 | 2.50e-02 | ❌ |
| 27 | Go API TOST | -c 100000 CPU time Δ=0.5% | 1.0000 | 5.00e-02 | ❌ |
