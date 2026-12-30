# Exploratory model with a counted cost per frame: machine2

Written by `scripts/counted_frames_model.py`; do not edit. Designed **after** the data had been seen, so nothing here is confirmatory. The planned model and its verdicts are in `report.md` and stand.

## Fitted model

- k = 9,731 + 10,093 g + 414.3 per frame
- x = 18 + 23 g + 1.0 per frame
- h = 10,000,000, r0 = 1, event: none

## Leaving programs out

**Leave-one-program-out prediction error.** Each program is predicted by a model fitted without it. Decision rule: the proposed model's mean error is at most 10% and lower than every rival's.

| Model | Mean relative error | Mean absolute error (points) | Worst program |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 7.9% | 0.61 | 16.5% |
| constant per-sample cost | 6.1% | 0.83 | 8.3% |
| linear in requested rate | 5.7% | 0.73 | 8.7% |
| power law | 7.4% | 0.95 | 30.5% |
|   with none only | 5.3% | 0.40 | 7.6% |
|   with L1D replacements only | 6.6% | 0.58 | 15.4% |
|   with L2 misses (L3 references) only | 6.0% | 0.48 | 16.5% |
|   with branch misses only | 5.7% | 0.64 | 9.4% |

Decision rule: **NOT met**.

**Leave-one-family-out prediction error (exploratory).** 13 programs, but only 6 families: programs that differ only in stack depth run the same loop on the same memory, so above, a program left out still has its twins in the training set. Here the whole family is left out.

| Model | Mean relative error | Mean absolute error (points) | Worst family |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 25.9% | 5.84 | 69.0% |
| constant per-sample cost | 25.0% | 6.24 | 70.7% |
| linear in requested rate | 43.5% | 15.74 | 137.2% |
| power law | 241584.3% | 130437.72 | 845531.1% |

| Family left out | Cells | Error | Cells at depths the others cover | Their error |
|---|---|---|---|---|
| alu_1k | 7 | 6.2% | 7 | 6.2% |
| branchy_16384k | 7 | 7.4% | 7 | 7.4% |
| chase_1024k | 14 | 69.0% | 7 | 9.7% |
| chase_128k | 7 | 16.5% | 7 | 16.5% |
| chase_16k | 7 | 6.2% | 7 | 6.2% |
| chase_262144k | 7 | 7.3% | 7 | 7.3% |

If the remaining families all have one stack depth, the cost per frame cannot be estimated from them; the last column leaves out the depths they do not cover.

**How well the data fix the parameters (exploratory).** 400 bootstrap samples of blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so their intervals are grid points.

| Parameter | Estimate | 95% interval |
|---|---|---|
| k0 | 9,731 | [9,675, 9,793] |
| k1 | 10,093 | [9,703, 10,408] |
| mk | 414 | [413, 416] |
| x0 | 18.1 | [17.7, 18.5] |
| x1 | 22.9 | [20.4, 25.4] |
| m | 0.975 | [0.918, 1.06] |
| h | 10,000,000 | [10,000,000, 10,000,000] |
| r0 | 1 | [1, 1] |

## Checks of the model, repeated with this variant (not confirmatory)

| Check | Estimate | p | Within the margin |
|---|---|---|---|
| Model predicts the per-sample cost (chase_d64_128k) | -1.6% | 9e-20 | yes |
| Model predicts the per-sample cost (chase_d64_8192k) | 0.1% | 1.4e-20 | yes |
| Model predicts the per-sample cost (chase_d64_16k) | -2.5% | 8.9e-30 | yes |
| Model predicts the per-sample cost (chase_d64_262144k) | -0.7% | 2.8e-24 | yes |
| Model predicts the per-sample cost (chase_d4_8192k) | 4.1% | 2e-24 | yes |
| Model predicts the CPU taken (xz_fp, 100K) | 2.1% | 1.2e-22 | yes |
| Model predicts the CPU taken (sort_fp, 100K) | 3.1% | 3.3e-11 | yes |
| Model predicts the CPU taken (json_fp, 100K) | 3.7% | 2.5e-19 | yes |
| Model predicts the CPU taken (sqlite_fp, 100K) | 0.1% | 5.3e-15 | yes |

## 7. Does the working set matter?

Per-sample cost does depend on the working set: a program that evicts the handler from the caches makes each sample dearer. The question is whether the model's covariate captures it, for working sets it was not fitted on.

| Workload | Slowdown | Cycles per sample | Predicted | Measured vs predicted | Cost vs 1 MB | IPC loss |
|---|---|---|---|---|---|---|
| chase_d4_1024k (fitted) | 15.11% [14.99%, 15.25%] | 12,165 | 11,510 | 5.69% [4.65%, 7.03%] | 0.00% [-0.99%, 1.27%] | 3.37% |
| chase_d4_128k (fitted) | 12.34% [12.18%, 12.54%] | 11,437 | 11,510 | -0.64% [-2.14%, 1.20%] | -5.99% [-7.41%, -4.25%] | 1.03% |
| chase_d4_16k (fitted) | 11.98% [11.80%, 12.18%] | 11,264 | 11,510 | -2.14% [-3.72%, -0.43%] | -7.41% [-8.90%, -5.79%] | 0.81% |
| chase_d4_262144k (fitted) | 12.88% [12.76%, 13.05%] | 11,848 | 11,510 | 2.93% [1.81%, 4.47%] | -2.61% [-3.68%, -1.16%] | 1.20% |
| chase_d4_8192k | 14.53% [14.47%, 14.58%] | 11,977 | 11,510 | 4.06% [3.88%, 4.21%] | -1.55% [-1.71%, -1.40%] | 2.93% |
| chase_d64_1024k (fitted) | 39.14% [39.03%, 39.28%] | 36,520 | 36,427 | 0.26% [-0.05%, 0.64%] | -0.00% [-0.31%, 0.38%] | 4.19% |
| chase_d64_128k | 36.85% [36.68%, 37.02%] | 35,859 | 36,427 | -1.56% [-1.95%, -1.13%] | -1.81% [-2.20%, -1.38%] | 1.58% |
| chase_d64_16k | 36.34% [36.29%, 36.40%] | 35,504 | 36,427 | -2.53% [-2.65%, -2.43%] | -2.78% [-2.90%, -2.68%] | 1.35% |
| chase_d64_262144k | 37.28% [37.21%, 37.37%] | 36,189 | 36,427 | -0.65% [-0.87%, -0.35%] | -0.91% [-1.12%, -0.60%] | 1.78% |
| chase_d64_8192k | 40.45% [40.30%, 40.62%] | 36,465 | 36,427 | 0.11% [-0.31%, 0.56%] | -0.15% [-0.56%, 0.30%] | 6.36% |
| syscall_d4_1k | 13.63% [13.42%, 13.87%] | 13,517 | 11,510 | 17.43% [15.92%, 19.24%] | 11.11% [9.67%, 12.82%] | 0.88% |

## 11. Predicting programs the model never saw

| Program | Period | Stack depth (frames) | Slowdown | CPU taken | Predicted | Error (points) | Relative error |
|---|---|---|---|---|---|---|---|
| json | 100,000 | 0.0 | 11.71% [11.25%, 12.23%] | 10.17% [10.14%, 10.21%] | 9.85% | -0.33% | -3.2% |
| json | 500,000 | 0.0 | 2.05% [1.63%, 2.46%] | 2.13% [2.12%, 2.14%] | 2.05% | -0.09% | -4.1% |
| json | 2,000,000 | 0.0 | 0.61% [0.13%, 1.12%] | 0.52% [0.51%, 0.53%] | 0.57% | 0.05% | 9.5% |
| sort | 100,000 | 1.3 | 11.73% [11.56%, 11.95%] | 10.80% [10.65%, 11.00%] | 10.40% | -0.40% | -3.7% |
| sort | 500,000 | 1.3 | 2.61% [2.54%, 2.67%] | 2.35% [2.25%, 2.45%] | 2.15% | -0.20% | -8.5% |
| sort | 2,000,000 | 1.2 | 0.72% [0.60%, 0.84%] | 0.58% [0.49%, 0.68%] | 0.60% | 0.01% | 2.1% |
| sqlite | 100,000 | 0.0 | 11.03% [10.58%, 11.48%] | 9.66% [9.61%, 9.68%] | 9.85% | 0.19% | 2.0% |
| sqlite | 500,000 | 0.0 | 2.47% [1.79%, 3.15%] | 2.11% [2.11%, 2.12%] | 2.05% | -0.07% | -3.2% |
| sqlite | 2,000,000 | 0.0 | 1.19% [0.41%, 2.14%] | 0.46% [0.45%, 0.47%] | 0.57% | 0.11% | 23.6% |
| xz_long | 100,000 | 0.0 | 11.44% [11.31%, 11.58%] | 9.49% [9.41%, 9.56%] | 9.85% | 0.36% | 3.8% |
| xz_long | 500,000 | 0.0 | 3.06% [2.93%, 3.20%] | 2.18% [2.14%, 2.21%] | 2.05% | -0.13% | -6.0% |
| xz_long | 2,000,000 | 0.0 | 0.91% [0.78%, 1.03%] | 0.51% [0.50%, 0.53%] | 0.57% | 0.06% | 11.2% |

Prediction error, weighted by size: **3.9%** (total error / total CPU taken). Mean error: 0.17% points; unweighted mean relative error: 6.7%, dominated by the cells with the least CPU taken. *Slowdown* also includes cache pollution, which the model does not predict. These programs are built without frame pointers, so perf records only a few frames: they test the per-sample cost, not the cost per frame.

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode (2.166% of each CPU, section 14; exploratory).

| Service | Profiler | Throughput loss | Predicted | Predicted + fixed | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 2.13% [1.66%, 2.63%] | 0.22% | 2.39% | 2.60% [2.16%, 3.08%] | 1.092 [0.938, 1.312] | 1.189 [1.044, 1.349] |
| nginx | perf_999 | 3.91% [3.62%, 4.21%] | 2.01% | 4.18% | 4.55% [4.23%, 4.87%] | 1.134 [0.986, 1.300] | 1.208 [1.066, 1.373] |
| nginx | perf_4999 | 13.23% [12.87%, 13.54%] | 9.75% | 11.92% | 16.51% [15.97%, 16.89%] | 1.828 [1.553, 2.168] | 2.046 [1.810, 2.384] |
| nginx | bpftrace_99 | 1.75% [1.22%, 2.22%] | n/a | n/a | 1.85% [1.25%, 2.44%] | 1.071 [0.918, 1.265] | 1.065 [0.942, 1.193] |
| redis | perf_99 | 1.94% [1.73%, 2.16%] | 0.27% | 2.43% | 2.16% [1.95%, 2.38%] | 1.051 [1.046, 1.055] | 1.020 [0.935, 1.102] |
| redis | perf_999 | 4.57% [4.33%, 4.83%] | 2.45% | 4.62% | 5.14% [4.91%, 5.37%] | 1.140 [1.133, 1.147] | 1.326 [1.171, 1.503] |
| redis | perf_4999 | 15.51% [15.32%, 15.75%] | 11.94% | 14.11% | 19.43% [19.20%, 19.71%] | 2.634 [2.529, 2.736] | 4.651 [3.977, 5.376] |
| redis | bpftrace_99 | 0.45% [0.29%, 0.62%] | n/a | n/a | 0.57% [0.40%, 0.75%] | 1.012 [1.007, 1.016] | 1.002 [0.908, 1.108] |
| postgres | perf_99 | 2.78% [2.66%, 2.89%] | 0.09% | 2.26% | 3.04% [2.91%, 3.17%] | 1.066 [1.059, 1.072] | 1.050 [1.011, 1.088] |
| postgres | perf_999 | 4.02% [3.82%, 4.22%] | 0.71% | 2.87% | 4.46% [4.27%, 4.65%] | 1.110 [1.103, 1.118] | 1.091 [1.055, 1.123] |
| postgres | perf_4999 | 8.80% [8.66%, 8.94%] | 3.22% | 5.39% | 10.05% [9.88%, 10.23%] | 1.341 [1.328, 1.356] | 1.308 [1.261, 1.355] |
| postgres | bpftrace_99 | 1.05% [0.57%, 1.66%] | n/a | n/a | 1.08% [0.59%, 1.68%] | 1.015 [1.004, 1.028] | 1.003 [0.970, 1.037] |
| goapi | perf_99 | 1.97% [1.80%, 2.15%] | 0.11% | 2.27% | 2.00% [1.84%, 2.17%] | 1.043 [1.038, 1.048] | 1.087 [1.046, 1.125] |
| goapi | perf_999 | 3.19% [3.05%, 3.33%] | 0.83% | 3.00% | 3.26% [3.12%, 3.41%] | 1.086 [1.079, 1.095] | 1.153 [1.087, 1.219] |
| goapi | perf_4999 | 7.70% [7.57%, 7.82%] | 3.85% | 6.01% | 8.27% [8.12%, 8.42%] | 1.258 [1.247, 1.270] | 1.358 [1.308, 1.408] |
| goapi | bpftrace_99 | 0.19% [0.01%, 0.34%] | n/a | n/a | 0.19% [0.04%, 0.33%] | 1.003 [0.995, 1.010] | 1.038 [0.975, 1.104] |
| javaapi | perf_99 | 1.77% [1.38%, 2.12%] | 0.11% | 2.27% | 1.93% [1.29%, 2.56%] | 1.061 [1.045, 1.082] | 1.274 [1.145, 1.431] |
| javaapi | perf_999 | 2.95% [2.55%, 3.23%] | 0.85% | 3.01% | 3.05% [2.46%, 3.42%] | 1.103 [1.093, 1.117] | 1.331 [1.219, 1.473] |
| javaapi | perf_4999 | 7.15% [6.69%, 7.69%] | 3.93% | 6.10% | 7.72% [6.97%, 8.63%] | 1.333 [1.259, 1.449] | 2.654 [1.560, 4.259] |
| javaapi | bpftrace_99 | 0.32% [-0.18%, 0.80%] | n/a | n/a | 0.33% [-0.42%, 1.10%] | 1.013 [1.003, 1.029] | 1.242 [1.074, 1.475] |

**Context switches as a covariate.** The gap is modelled as a fixed cost per context switch, estimated on four services and applied to the fifth. Rule set in the addendum: the covariate closes the gap if it at least halves the mean absolute gap.

| Scope | Mean gap without it (points) | With it (points) | Cycles per switch | Closes the gap |
|---|---|---|---|---|
| -C | 0.76% | 0.84% | 12,750 | no |
| -p | 2.99% | 4.32% | 77,264 | no |

## 20. Held-out programs with frame pointers

The programs of section 11 rebuilt with frame pointers, so perf records their whole stacks and the per-frame term m is tested on real programs. *Without m*: the same model with the stack depth set to 0. The check at 100K per program is confirmatory; the rest is exploratory.

| Program | Period | Stack depth (frames) | CPU taken | Predicted | Relative error | Without m |
|---|---|---|---|---|---|---|
| json_fp | 100,000 | 14.5 | 16.47% [16.42%, 16.52%] | 15.88% | -3.6% | -40.2% |
| json_fp | 500,000 | 14.6 | 3.43% [3.42%, 3.44%] | 3.26% | -5.0% | -40.3% |
| json_fp | 2,000,000 | 14.6 | 0.88% [0.87%, 0.89%] | 0.88% | -0.6% | -35.0% |
| sort_fp | 100,000 | 7.5 | 13.38% [13.26%, 13.52%] | 12.98% | -3.0% | -26.4% |
| sort_fp | 500,000 | 7.4 | 2.82% [2.74%, 2.88%] | 2.66% | -5.5% | -27.3% |
| sort_fp | 2,000,000 | 7.4 | 0.76% [0.69%, 0.81%] | 0.73% | -4.1% | -24.4% |
| sqlite_fp | 100,000 | 13.4 | 15.42% [15.27%, 15.51%] | 15.40% | -0.1% | -36.2% |
| sqlite_fp | 500,000 | 13.2 | 3.18% [3.01%, 3.27%] | 3.15% | -1.0% | -35.6% |
| sqlite_fp | 2,000,000 | 13.2 | 0.66% [0.49%, 0.74%] | 0.85% | 28.5% | -13.2% |
| xz_fp | 100,000 | 8.3 | 13.58% [13.54%, 13.61%] | 13.29% | -2.1% | -27.5% |
| xz_fp | 500,000 | 8.3 | 3.03% [3.02%, 3.06%] | 2.73% | -9.8% | -32.5% |
| xz_fp | 2,000,000 | 8.3 | 0.72% [0.71%, 0.73%] | 0.74% | 3.2% | -20.7% |

Prediction error, weighted by size: **2.9%**; without the per-frame term 32.9%. The larger the difference, the more these programs say about m.
