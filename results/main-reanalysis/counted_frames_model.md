# Exploratory model with a counted cost per frame: main-reanalysis

Written by `scripts/counted_frames_model.py`; do not edit. Designed **after** the data had been seen, so nothing here is confirmatory. The planned model and its verdicts are in `report.md` and stand.

## Fitted model

- k = 4,679 + 3,149 g + -1.4 per frame
- x = 4,061 + 1,930 g + 94.5 per frame
- h = 4,217, r0 = 0.0001, event: llc_refs

## Leaving programs out

**Leave-one-program-out prediction error.** Each program is predicted by a model fitted without it. Decision rule: the proposed model's mean error is at most 10% and lower than every rival's.

| Model | Mean relative error | Mean absolute error (points) | Worst program |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 3.8% | 0.61 | 6.9% |
| constant per-sample cost | 8.8% | 1.88 | 13.4% |
| linear in requested rate | 25.8% | 8.24 | 32.6% |
| power law | 12.3% | 3.01 | 26.9% |
|   with none only | 7.4% | 0.54 | 11.2% |
|   with L1D replacements only | 5.9% | 0.57 | 16.4% |
|   with L2 misses (L3 references) only | 3.8% | 0.61 | 6.9% |
|   with branch misses only | 8.1% | 0.92 | 10.9% |

Decision rule: **met**.

**Leave-one-family-out prediction error (exploratory).** 13 programs, but only 6 families: programs that differ only in stack depth run the same loop on the same memory, so above, a program left out still has its twins in the training set. Here the whole family is left out.

| Model | Mean relative error | Mean absolute error (points) | Worst family |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 33.9% | 5.16 | 123.7% |
| constant per-sample cost | 40.1% | 6.56 | 129.4% |
| linear in requested rate | 69.8% | 15.30 | 197.8% |
| power law | 52253.1% | 9333.46 | 205899.7% |

| Family left out | Cells | Error | Cells at depths the others cover | Their error |
|---|---|---|---|---|
| alu_1k | 10 | 2.3% | 10 | 2.3% |
| branchy_16384k | 10 | 4.7% | 10 | 4.7% |
| chase_1024k | 17 | 123.7% | 10 | 7.1% |
| chase_128k | 10 | 5.1% | 10 | 5.1% |
| chase_16k | 10 | 0.5% | 10 | 0.5% |
| chase_262144k | 10 | 4.2% | 10 | 4.2% |

If the remaining families all have one stack depth, the cost per frame cannot be estimated from them; the last column leaves out the depths they do not cover.

**How well the data fix the parameters (exploratory).** 400 bootstrap samples of blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so their intervals are grid points.

| Parameter | Estimate | 95% interval |
|---|---|---|
| k0 | 4,679 | [4,656, 4,682] |
| k1 | 3,149 | [2,863, 3,202] |
| mk | -1.38 | [-2.54, -1.23] |
| x0 | 4,061 | [4,047, 4,063] |
| x1 | 1,930 | [1,759, 1,948] |
| m | 94.5 | [93.5, 94.6] |
| h | 4,217 | [3,162, 4,217] |
| r0 | 0.0001 | [0.0001, 0.0001] |

## Checks of the model, repeated with this variant (not confirmatory)

| Check | Estimate | p | Within the margin |
|---|---|---|---|
| Model predicts the per-sample cost (chase_d64_16k) | 2.9% | 1.4e-29 | yes |
| Model predicts the per-sample cost (chase_d64_128k) | 8.2% | 8.9e-08 | yes |
| Model predicts the per-sample cost (chase_d64_262144k) | 2.7% | 9.1e-29 | yes |
| Model predicts the per-sample cost (chase_d4_8192k) | -2.2% | 4.6e-24 | yes |
| Model predicts the per-sample cost (chase_d64_8192k) | 1.5% | 1e-27 | yes |

## 7. Does the working set matter?

Per-sample cost does depend on the working set: a program that evicts the handler from the caches makes each sample dearer. The question is whether the model's covariate captures it, for working sets it was not fitted on.

| Workload | Slowdown | Cycles per sample | Predicted | Measured vs predicted | Cost vs 1 MB | IPC loss |
|---|---|---|---|---|---|---|
| chase_d4_1024k (fitted) | 11.42% [11.38%, 11.45%] | 10,287 | 10,788 | -4.64% [-4.97%, -4.33%] | -0.00% [-0.34%, 0.33%] | 1.77% |
| chase_d4_128k (fitted) | 11.66% [11.26%, 12.07%] | 9,999 | 9,213 | 8.53% [7.92%, 9.15%] | -2.80% [-3.34%, -2.23%] | 2.32% |
| chase_d4_16k (fitted) | 9.48% [9.45%, 9.50%] | 9,118 | 9,124 | -0.07% [-0.27%, 0.13%] | -11.37% [-11.54%, -11.18%] | 0.82% |
| chase_d4_262144k (fitted) | 10.38% [10.34%, 10.42%] | 9,980 | 9,975 | 0.05% [-0.22%, 0.33%] | -2.98% [-3.24%, -2.71%] | 0.94% |
| chase_d4_8192k | 11.35% [11.30%, 11.40%] | 10,540 | 10,778 | -2.21% [-2.44%, -1.98%] | 2.46% [2.22%, 2.69%] | 1.45% |
| chase_d64_1024k (fitted) | 16.41% [16.39%, 16.44%] | 16,282 | 16,372 | -0.55% [-0.73%, -0.35%] | 0.00% [-0.18%, 0.20%] | 2.01% |
| chase_d64_128k | 17.10% [16.58%, 17.68%] | 16,039 | 14,822 | 8.21% [7.85%, 8.69%] | -1.49% [-1.83%, -1.06%] | 3.04% |
| chase_d64_16k | 14.61% [14.58%, 14.64%] | 15,138 | 14,708 | 2.92% [2.82%, 3.03%] | -7.03% [-7.12%, -6.93%] | 1.03% |
| chase_d64_262144k | 15.51% [15.48%, 15.54%] | 15,987 | 15,559 | 2.75% [2.63%, 2.87%] | -1.81% [-1.93%, -1.70%] | 1.26% |
| chase_d64_8192k | 16.31% [16.27%, 16.35%] | 16,611 | 16,362 | 1.52% [1.37%, 1.69%] | 2.02% [1.87%, 2.19%] | 1.58% |
| syscall_d4_1k | 8.74% [8.70%, 8.78%] | 9,185 | 9,124 | 0.66% [0.39%, 0.93%] | -10.71% [-10.95%, -10.47%] | -0.65% |

## 11. Predicting programs the model never saw

| Program | Period | Stack depth (frames) | Slowdown | CPU taken | Predicted | Error (points) | Relative error |
|---|---|---|---|---|---|---|---|
| json | 100,000 | 0.1 | 10.90% [10.58%, 11.15%] | 9.17% [9.13%, 9.21%] | 8.92% | -0.25% | -2.7% |
| json | 500,000 | 0.1 | 2.53% [2.28%, 2.77%] | 2.02% [1.99%, 2.05%] | 2.11% | 0.09% | 4.5% |
| json | 2,000,000 | 0.1 | 0.67% [0.22%, 1.24%] | 0.50% [0.47%, 0.52%] | 0.62% | 0.12% | 23.8% |
| sort | 100,000 | 0.9 | 11.03% [10.97%, 11.08%] | 9.94% [9.93%, 9.96%] | 9.68% | -0.26% | -2.7% |
| sort | 500,000 | 0.8 | 2.85% [2.81%, 2.89%] | 2.38% [2.37%, 2.39%] | 2.38% | 0.00% | 0.1% |
| sort | 2,000,000 | 0.8 | 0.71% [0.65%, 0.77%] | 0.59% [0.57%, 0.60%] | 0.66% | 0.07% | 12.7% |
| sqlite | 100,000 | 0.0 | 10.76% [10.43%, 11.09%] | 9.27% [9.23%, 9.30%] | 9.75% | 0.48% | 5.2% |
| sqlite | 500,000 | 0.0 | 2.54% [2.14%, 2.95%] | 2.09% [2.06%, 2.11%] | 2.40% | 0.31% | 14.9% |
| sqlite | 2,000,000 | 0.0 | 0.48% [0.13%, 0.84%] | 0.43% [0.41%, 0.45%] | 0.66% | 0.23% | 52.7% |
| xz (replaced) | 100,000 | 0.0 | 10.34% [10.22%, 10.46%] | 9.02% [9.00%, 9.04%] | 9.74% | 0.72% | 7.9% |
| xz (replaced) | 500,000 | 0.0 | 2.45% [2.32%, 2.59%] | 2.03% [2.01%, 2.06%] | 2.40% | 0.36% | 17.9% |
| xz (replaced) | 2,000,000 | 0.0 | 0.25% [0.17%, 0.34%] | 0.21% [0.18%, 0.24%] | 0.66% | 0.45% | 220.6% |
| xz_long | 100,000 | 0.0 | 10.87% [10.80%, 10.94%] | 9.44% [9.42%, 9.46%] | 9.74% | 0.30% | 3.2% |
| xz_long | 500,000 | 0.0 | 2.91% [2.82%, 3.00%] | 2.39% [2.38%, 2.39%] | 2.40% | 0.01% | 0.5% |
| xz_long | 2,000,000 | 0.0 | 0.86% [0.71%, 1.04%] | 0.56% [0.55%, 0.58%] | 0.66% | 0.10% | 17.3% |

Prediction error, weighted by size: **4.6%** (total error / total CPU taken). Mean error: 0.19% points; unweighted mean relative error: 11.7%, dominated by the cells with the least CPU taken. *Slowdown* also includes cache pollution, which the model does not predict. These programs are built without frame pointers, so perf records only a few frames: they test the per-sample cost, not the cost per frame.

*(replaced)*: the first `xz` runs took 1.6 s, and at 2M measured less CPU taken than any program can lose per sample; `xz_long` (the same work, four times over) replaced them after the main run. Counting the replaced rows too, the weighted error is 6.3%.

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode (0.275% of each CPU, section 14; exploratory).

| Service | Profiler | Throughput loss | Predicted | Predicted + fixed | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.54% [0.36%, 0.73%] | 0.10% | 0.37% | 0.57% [0.45%, 0.70%] | 1.116 [0.981, 1.328] | 1.098 [0.893, 1.315] |
| nginx | perf_999 | 2.00% [1.83%, 2.18%] | 0.98% | 1.25% | 2.22% [2.07%, 2.36%] | 1.090 [0.994, 1.210] | 1.205 [0.963, 1.498] |
| nginx | perf_4999 | 8.31% [8.09%, 8.54%] | 4.71% | 4.98% | 9.18% [9.01%, 9.33%] | 1.253 [1.149, 1.380] | 1.294 [1.065, 1.551] |
| nginx | bpftrace_99 | 0.28% [0.11%, 0.44%] | n/a | n/a | 0.32% [0.23%, 0.42%] | 1.000 [0.934, 1.090] | 1.234 [0.990, 1.540] |
| redis | perf_99 | 0.56% [0.43%, 0.67%] | 0.10% | 0.38% | 0.67% [0.54%, 0.81%] | 1.017 [1.014, 1.020] | 1.176 [0.837, 1.603] |
| redis | perf_999 | 2.12% [1.99%, 2.26%] | 1.03% | 1.31% | 2.36% [2.23%, 2.49%] | 1.057 [1.054, 1.060] | 1.236 [0.846, 1.717] |
| redis | perf_4999 | 7.34% [7.20%, 7.49%] | 4.87% | 5.14% | 8.48% [8.31%, 8.65%] | 1.294 [1.285, 1.302] | 1.324 [1.022, 1.699] |
| redis | bpftrace_99 | 0.35% [0.19%, 0.49%] | n/a | n/a | 0.34% [0.20%, 0.48%] | 1.001 [0.998, 1.004] | 0.871 [0.683, 1.085] |
| postgres | perf_99 | 1.19% [1.01%, 1.37%] | 0.07% | 0.34% | 1.30% [1.14%, 1.47%] | 1.024 [1.017, 1.031] | 1.018 [0.991, 1.045] |
| postgres | perf_999 | 2.39% [2.22%, 2.56%] | 0.69% | 0.96% | 2.56% [2.38%, 2.74%] | 1.066 [1.057, 1.075] | 1.054 [1.027, 1.085] |
| postgres | perf_4999 | 7.32% [7.13%, 7.51%] | 3.25% | 3.53% | 8.19% [7.97%, 8.40%] | 1.278 [1.265, 1.291] | 1.264 [1.197, 1.350] |
| postgres | bpftrace_99 | 0.29% [0.12%, 0.47%] | n/a | n/a | 0.29% [0.13%, 0.46%] | 1.001 [0.996, 1.006] | 0.991 [0.966, 1.017] |
| goapi | perf_99 | 0.72% [0.59%, 0.87%] | 0.07% | 0.35% | 0.65% [0.55%, 0.73%] | 1.017 [1.009, 1.025] | 1.025 [0.980, 1.072] |
| goapi | perf_999 | 2.08% [1.99%, 2.16%] | 0.69% | 0.97% | 2.08% [2.01%, 2.15%] | 1.075 [1.065, 1.084] | 1.077 [1.025, 1.135] |
| goapi | perf_4999 | 6.31% [6.17%, 6.45%] | 3.13% | 3.40% | 6.60% [6.49%, 6.71%] | 1.261 [1.240, 1.284] | 1.299 [1.246, 1.352] |
| goapi | bpftrace_99 | 0.28% [0.17%, 0.40%] | n/a | n/a | 0.29% [0.20%, 0.39%] | 1.004 [0.996, 1.012] | 0.998 [0.956, 1.041] |
| javaapi | perf_99 | 1.00% [0.66%, 1.48%] | 0.07% | 0.35% | 1.11% [0.65%, 1.78%] | 1.022 [1.006, 1.035] | 1.017 [0.908, 1.115] |
| javaapi | perf_999 | 2.02% [1.87%, 2.17%] | 0.70% | 0.98% | 1.99% [1.87%, 2.11%] | 1.082 [1.056, 1.116] | 1.213 [1.035, 1.400] |
| javaapi | perf_4999 | 5.47% [5.22%, 5.84%] | 3.14% | 3.42% | 5.66% [5.27%, 6.28%] | 1.209 [1.175, 1.245] | 1.462 [1.207, 1.762] |
| javaapi | bpftrace_99 | 0.64% [0.27%, 1.07%] | n/a | n/a | 0.88% [0.25%, 1.65%] | 0.991 [0.974, 1.008] | 0.994 [0.893, 1.084] |




