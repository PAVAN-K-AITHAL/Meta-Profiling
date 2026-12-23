# Report: machine2-pilot

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `nmi` | 1 | 6 | 36 | 0 | 0 |
| `stopwatch` | 1 | 6 | 54 | 0 | 0 |
| `selfsample` | 1 | 3 | 60 | 27 | 9 |
| `rate` | 1 | 18 | 342 | 162 | 54 |
| `depth` | 1 | 42 | 126 | 0 | 0 |

Invalid attempts by reason (all are kept in the CSVs):

- `rate`: 53 x lost samples
- `rate`: 109 x throttled
- `selfsample`: 10 x lost samples
- `selfsample`: 17 x throttled

**Intervals below are within-boot only** (most boots in any experiment: 1; 5 are needed). Run `scripts/reboot_campaign.sh`.


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `nmi` | slowdown | 0.002% | [-0.011%, 0.016%] | yes | 0.018% | 6 |
| `stopwatch` | slowdown | -0.042% | [-0.119%, 0.022%] | yes | 0.100% | 6 |
| `selfsample` | slowdown | 0.001% | [0.001%, 0.002%] | **no** | 0.001% | 3 |
| `rate` | slowdown | -0.009% | [-0.023%, 0.002%] | yes | 0.028% | 18 |
| `depth` | slowdown | -0.001% | [-0.003%, 0.002%] | yes | 0.009% | 42 |


## 2. Is the uncounted time really the interrupt handler?

*Uncounted*: cycles missing from every counter on the profiled CPU, per sample. *Handler*: time in perf's NMI handler per sample, by the kernel clock. If the uncounted time is the handler, the handler time rises one-for-one with it as depth and period change (slope 1). Part of the handler runs before the counters stop, so a fixed offset is expected (the intercept).

| Workload | Config | Uncounted (ns/sample) | Handler (ns/sample) | Relative difference | Other NMI handlers (ns/sample) | irq_work per NMI |
|---|---|---|---|---|---|---|
| chase_d4_1024k | c100K_off_traced | 19 [17, 20] | 2,213 [2,204, 2,226] | 11667.05% [10736.00%, 12627.51%] | 119 | 0.00 |
| chase_d4_1024k | c100K_traced | 22 [22, 23] | 4,663 [4,651, 4,678] | 20722.69% [20364.62%, 21421.16%] | 118 | 0.00 |
| chase_d4_1024k | c1M_traced | 16 [16, 17] | 5,289 [5,281, 5,296] | 32017.33% [31041.54%, 33426.24%] | 133 | 0.00 |
| chase_d64_1024k | c100K_off_traced | 20 [17, 23] | 2,217 [2,212, 2,223] | 11114.61% [9497.52%, 12855.82%] | 120 | 0.00 |
| chase_d64_1024k | c100K_traced | 32 [25, 39] | 15,727 [15,720, 15,740] | 50773.66% [39858.06%, 63080.15%] | 116 | 0.00 |
| chase_d64_1024k | c1M_traced | 30 [27, 31] | 16,323 [16,317, 16,329] | 55111.76% [51783.07%, 59930.25%] | 134 | 0.00 |

Slope: **889.392** [675.893, 1028.925]; offset: **-12,695 ns** [-15,830, -9,444] per sample, from 3 blocks.

Tracing itself changes the slowdown by 2.275%.


## 3. Do the counters agree with a plain clock?

| Workload | Period | Slowdown by clock | by counters | Difference |
|---|---|---|---|---|
| chase_d4_1024k | c20M | 0.01% [-0.20%, 0.19%] | 0.13% | -0.115% |
| chase_d4_1024k | c2M | 1.02% [0.75%, 1.27%] | 1.15% | -0.123% |
| chase_d4_1024k | c1M | 1.97% [1.68%, 2.15%] | 2.22% | -0.255% |
| chase_d4_1024k | c500K | 4.07% [3.83%, 4.21%] | 4.32% | -0.254% |
| chase_d4_1024k | c100K | 14.53% [14.33%, 14.65%] | 14.99% | -0.463% |
| chase_d64_1024k | c100K | 38.57% [38.45%, 38.64%] | 39.03% | -0.458% |

- Slowdown caused by the ruler alone (chase_d4_1024k): 0.05% [0.02%, 0.10%]
- Slowdown caused by the ruler alone (chase_d64_1024k): 0.02% [-0.03%, 0.05%]

## 4. Cost versus sampling rate, and the model

**alu_d4_1k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,899 | 57.45% [57.05%, 57.69%] | 54.64% [54.24%, 54.88%] | 54.98% | 6.21% | 1.16% | 10,920 | 18 |
| c50K | 43,980 | 23.10% [22.91%, 23.21%] | 21.96% [21.77%, 22.07%] | 22.04% | 1.47% | 0.49% | 10,963 | 22 |
| c100K | 21,995 | 11.60% [11.51%, 11.65%] | 11.03% [10.94%, 11.08%] | 11.05% | 0.65% | 0.27% | 11,011 | 20 |
| c200K | 10,999 | 5.81% [5.76%, 5.84%] | 5.53% [5.48%, 5.56%] | 5.55% | 0.30% | 0.15% | 11,041 | 18 |
| c500K | 4,400 | 2.35% [2.33%, 2.36%] | 2.24% [2.22%, 2.25%] | 2.25% | 0.12% | 0.06% | 11,168 | 20 |
| c1M | 2,200 | 1.22% [1.20%, 1.25%] | 1.16% [1.14%, 1.19%] | 1.14% | 0.06% | 0.00% | 11,567 | 21 |
| c2M | 1,100 | 0.61% [0.61%, 0.62%] | 0.58% [0.58%, 0.59%] | 0.59% | 0.03% | 0.00% | 11,660 | 20 |
| c20M | 110 | 0.06% [0.06%, 0.07%] | 0.06% [0.06%, 0.06%] | 0.06% | 0.00% | 0.00% | 11,712 | 22 |

**branchy_d4_16384k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,920 | 58.26% [58.23%, 58.29%] | 55.26% [55.24%, 55.29%] | 56.83% | 6.72% | 1.20% | 11,046 | 14 |
| c50K | 43,987 | 23.98% [23.95%, 24.01%] | 22.62% [22.60%, 22.64%] | 23.50% | 1.76% | 0.50% | 11,301 | 15 |
| c100K | 21,996 | 12.31% [12.29%, 12.35%] | 11.55% [11.53%, 11.57%] | 12.13% | 0.87% | 0.32% | 11,536 | 15 |
| c200K | 10,999 | 6.49% [6.47%, 6.52%] | 5.96% [5.94%, 5.97%] | 6.26% | 0.57% | 0.17% | 11,904 | 15 |
| c500K | 4,400 | 2.95% [2.86%, 3.08%] | 2.70% [2.61%, 2.85%] | 2.58% | 0.25% | 0.06% | 13,487 | 16 |
| c1M | 2,200 | 1.56% [1.51%, 1.64%] | 1.43% [1.38%, 1.51%] | 1.31% | 0.13% | 0.00% | 14,305 | 16 |
| c2M | 1,100 | 0.78% [0.77%, 0.79%] | 0.72% [0.71%, 0.73%] | 0.66% | 0.06% | 0.00% | 14,438 | 15 |
| c20M | 110 | 0.21% [0.18%, 0.24%] | 0.20% [0.17%, 0.23%] | 0.07% | 0.01% | 0.00% | 39,282 | 86 |

**chase_d4_1024k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,767 | 60.87% [60.73%, 61.06%] | 56.33% [56.21%, 56.47%] | 58.55% | 10.45% | 1.15% | 11,248 | 42 |
| c50K | 43,959 | 26.79% [26.66%, 26.92%] | 23.36% [23.25%, 23.42%] | 24.43% | 4.50% | 0.48% | 11,645 | 45 |
| c100K | 21,988 | 15.02% [14.89%, 15.14%] | 12.04% [11.94%, 12.11%] | 12.58% | 3.40% | 0.27% | 11,997 | 53 |
| c200K | 10,997 | 9.02% [9.01%, 9.03%] | 6.38% [6.34%, 6.42%] | 6.43% | 2.83% | 0.16% | 12,727 | 44 |
| c500K | 4,400 | 4.32% [4.28%, 4.36%] | 2.71% [2.68%, 2.73%] | 2.62% | 1.66% | 0.06% | 13,516 | 31 |
| c1M | 2,200 | 2.22% [2.19%, 2.26%] | 1.37% [1.37%, 1.38%] | 1.32% | 0.86% | 0.00% | 13,693 | 40 |
| c2M | 1,100 | 1.15% [1.12%, 1.19%] | 0.69% [0.67%, 0.70%] | 0.66% | 0.46% | 0.00% | 13,712 | 47 |
| c20M | 110 | 0.13% [0.12%, 0.13%] | 0.07% [0.07%, 0.07%] | 0.07% | 0.06% | 0.00% | 14,133 | 62 |

**chase_d4_128k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,863 | 59.91% [59.85%, 59.98%] | 55.72% [55.71%, 55.73%] | 60.70% | 9.51% | 1.13% | 11,133 | 25 |
| c50K | 43,974 | 24.20% [24.17%, 24.23%] | 22.45% [22.44%, 22.46%] | 25.26% | 2.27% | 0.48% | 11,202 | 29 |
| c100K | 21,993 | 12.15% [12.12%, 12.17%] | 11.28% [11.25%, 11.30%] | 12.89% | 0.99% | 0.27% | 11,249 | 29 |
| c200K | 10,998 | 6.11% [6.10%, 6.12%] | 5.67% [5.66%, 5.68%] | 6.53% | 0.47% | 0.15% | 11,313 | 28 |
| c500K | 4,400 | 2.48% [2.48%, 2.48%] | 2.30% [2.30%, 2.30%] | 2.64% | 0.19% | 0.06% | 11,471 | 26 |
| c1M | 2,200 | 1.27% [1.26%, 1.27%] | 1.17% [1.17%, 1.18%] | 1.32% | 0.10% | 0.00% | 11,703 | 27 |
| c2M | 1,100 | 0.65% [0.65%, 0.66%] | 0.61% [0.60%, 0.61%] | 0.66% | 0.05% | 0.00% | 12,095 | 32 |
| c20M | 110 | 0.07% [0.07%, 0.07%] | 0.06% [0.06%, 0.07%] | 0.07% | 0.01% | 0.00% | 12,799 | 27 |

**chase_d4_16k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,885 | 58.54% [58.17%, 58.88%] | 55.05% [54.94%, 55.13%] | 55.01% | 7.80% | 1.13% | 11,001 | 21 |
| c50K | 43,979 | 23.51% [23.35%, 23.67%] | 22.12% [22.08%, 22.13%] | 22.06% | 1.80% | 0.48% | 11,039 | 24 |
| c100K | 21,994 | 11.84% [11.80%, 11.87%] | 11.11% [11.10%, 11.13%] | 11.07% | 0.82% | 0.27% | 11,090 | 24 |
| c200K | 10,999 | 5.93% [5.89%, 5.97%] | 5.58% [5.57%, 5.59%] | 5.57% | 0.37% | 0.15% | 11,139 | 18 |
| c500K | 4,400 | 2.41% [2.41%, 2.42%] | 2.26% [2.26%, 2.27%] | 2.26% | 0.15% | 0.06% | 11,301 | 20 |
| c1M | 2,200 | 1.23% [1.23%, 1.24%] | 1.15% [1.15%, 1.16%] | 1.16% | 0.08% | 0.00% | 11,508 | 20 |
| c2M | 1,100 | 0.64% [0.63%, 0.64%] | 0.59% [0.59%, 0.60%] | 0.60% | 0.04% | 0.00% | 11,873 | 25 |
| c20M | 110 | 0.07% [0.06%, 0.07%] | 0.06% [0.06%, 0.06%] | 0.06% | 0.00% | 0.00% | 12,324 | 24 |

**chase_d4_262144k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,570 | 57.19% [57.09%, 57.25%] | 55.54% [55.42%, 55.64%] | 55.60% | 3.74% | 1.18% | 11,073 | 78 |
| c50K | 43,938 | 24.50% [24.47%, 24.55%] | 22.73% [22.70%, 22.75%] | 22.60% | 2.31% | 0.48% | 11,310 | 68 |
| c100K | 21,977 | 12.72% [12.68%, 12.78%] | 11.70% [11.67%, 11.75%] | 11.54% | 1.16% | 0.28% | 11,610 | 101 |
| c200K | 10,997 | 6.57% [6.57%, 6.58%] | 5.91% [5.89%, 5.92%] | 5.94% | 0.71% | 0.16% | 11,762 | 53 |
| c500K | 4,399 | 2.95% [2.92%, 2.99%] | 2.51% [2.48%, 2.55%] | 2.48% | 0.46% | 0.06% | 12,478 | 63 |
| c1M | 2,200 | 1.64% [1.61%, 1.69%] | 1.34% [1.31%, 1.38%] | 1.27% | 0.31% | 0.00% | 13,316 | 62 |
| c2M | 1,100 | 0.85% [0.80%, 0.88%] | 0.69% [0.64%, 0.72%] | 0.65% | 0.16% | 0.00% | 13,692 | 68 |
| c20M | 110 | 0.15% [0.14%, 0.15%] | 0.12% [0.12%, 0.13%] | 0.07% | 0.02% | 0.00% | 24,483 | 142 |

**Fitted model** (cycles per sample)

- k = 10,978 + 2,261 g, x = 16 + 4 g + 1.0 per frame, g = c (r + 0.0003) / (c (r + 0.0003) + 1,334), r = L1-dcache-load-misses (AMD mapping) per cycle
- Covariate chosen by leave-one-program-out error: none 12.4%, L1-dcache-load-misses (AMD mapping) 11.7%, cache-references (AMD mapping) 11.7%, branch misses 13.1%
- Events per 1,000 cycles without a profiler:
  - alu_d4_1k: L1-dcache-load-misses (AMD mapping) 0.00166, cache-references (AMD mapping) 0.0787, branch misses 0.116
  - branchy_d4_16384k: L1-dcache-load-misses (AMD mapping) 13.2, cache-references (AMD mapping) 26.5, branch misses 23.3
  - chase_d120_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d16_1024k: L1-dcache-load-misses (AMD mapping) 31, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d1_1024k: L1-dcache-load-misses (AMD mapping) 31, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d32_1024k: L1-dcache-load-misses (AMD mapping) 30.9, cache-references (AMD mapping) 47.4, branch misses 0.107
  - chase_d4_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d4_128k: L1-dcache-load-misses (AMD mapping) 69, cache-references (AMD mapping) 136, branch misses 0.162
  - chase_d4_16k: L1-dcache-load-misses (AMD mapping) 0.149, cache-references (AMD mapping) 0.226, branch misses 0.27
  - chase_d4_262144k: L1-dcache-load-misses (AMD mapping) 3.89, cache-references (AMD mapping) 14, branch misses 0.0874
  - chase_d64_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d8_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d96_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107

**Leave-one-program-out prediction error.** Each program is predicted by a model fitted without it. Decision rule: the proposed model's mean error is at most 10% and lower than every rival's.

| Model | Mean relative error | Mean absolute error (points) | Worst program |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 14.4% | 3.33 | 78.8% |
| constant per-sample cost | 28.5% | 6.38 | 76.9% |
| linear in requested rate | 5.8% | 0.73 | 9.0% |
| power law | 7.5% | 0.97 | 31.0% |
|   with none only | 12.4% | 3.00 | 79.3% |
|   with L1D replacements only | 11.7% | 3.20 | 78.6% |
|   with L2 misses (L3 references) only | 11.7% | 3.20 | 78.8% |
|   with branch misses only | 13.1% | 3.54 | 79.8% |

Decision rule: **NOT met**.

**Leave-one-family-out prediction error (exploratory).** 13 programs, but only 6 families: programs that differ only in stack depth run the same loop on the same memory, so above, a program left out still has its twins in the training set. Here the whole family is left out.

| Model | Mean relative error | Mean absolute error (points) | Worst family |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 15.3% | 3.44 | 28.4% |
| constant per-sample cost | 27.6% | 6.06 | 34.2% |
| linear in requested rate | 43.4% | 15.65 | 136.5% |
| power law | 238123.0% | 128455.70 | 833416.5% |

| Family left out | Cells | Error | Cells at depths the others cover | Their error |
|---|---|---|---|---|
| alu_1k | 7 | 9.3% | 7 | 9.3% |
| branchy_16384k | 7 | 8.6% | 7 | 8.6% |
| chase_1024k | 14 | 28.4% | 7 | 9.8% |
| chase_128k | 7 | 20.1% | 7 | 20.1% |
| chase_16k | 7 | 8.2% | 7 | 8.2% |
| chase_262144k | 7 | 4.5% | 7 | 4.5% |

If the remaining families all have one stack depth, the cost per frame cannot be estimated from them; the last column leaves out the depths they do not cover.

**How well the data fix the parameters (exploratory).** 400 bootstrap samples of blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so their intervals are grid points.

| Parameter | Estimate | 95% interval |
|---|---|---|
| k0 | 10,978 | [10,880, 10,981] |
| k1 | 2,261 | [2,226, 2,290] |
| x0 | 15.7 | [15.2, 16] |
| x1 | 4.48 | [3.11, 5.55] |
| m | 0.965 | [0.921, 1.03] |
| h | 1,334 | [1,000, 1,334] |
| r0 | 0.0003 | [0.0003, 0.0003] |

Correlations between the estimates (h and r0 as logarithms; n/a: never moved). Near +1 or -1, only the combination of two parameters is known, not each one.

|  | k0 | k1 | x0 | x1 | m | h | r0 |
|---|---|---|---|---|---|---|---|
| k0 | 1.00 | 0.77 | 0.62 | 0.72 | -0.18 | 0.98 | 0.00 |
| k1 | 0.77 | 1.00 | 0.74 | 0.78 | -0.25 | 0.80 | 0.00 |
| x0 | 0.62 | 0.74 | 1.00 | 0.33 | -0.64 | 0.72 | 0.00 |
| x1 | 0.72 | 0.78 | 0.33 | 1.00 | -0.16 | 0.63 | -0.00 |
| m | -0.18 | -0.25 | -0.64 | -0.16 | 1.00 | -0.19 | 0.00 |
| h | 0.98 | 0.80 | 0.72 | 0.63 | -0.19 | 1.00 | 0.00 |
| r0 | 0.00 | 0.00 | 0.00 | -0.00 | 0.00 | 0.00 | 1.00 |


## 5. Is the cliff the profiler sampling itself?

`cycles` also counts the profiler's kernel work; `cycles:u` does not. If that is the cause, only `cycles` runs away at short periods. k and x come from the `cycles` runs; the `cycles:u` column is a prediction.

| Period | CPU taken, cycles | CPU taken, cycles:u | cycles:u predicted | Profiler core, cycles | Profiler core, cycles:u |
|---|---|---|---|---|---|
| 20,000 | 54.89% [54.85%, 54.95%] | 35.52% [35.45%, 35.57%] | 35.46% | 1.19% | 0.79% |
| 50,000 | 22.08% [22.03%, 22.10%] | 18.07% [18.05%, 18.09%] | 18.09% | 0.49% | 0.41% |
| 100,000 | 11.08% [11.07%, 11.10%] | 9.95% [9.94%, 9.96%] | 9.98% | 0.27% | 0.27% |


## 6. Cost per stack frame

- Compact frames (pad 0 B): x = 66 + **0.4 cycles per frame**
- Spread-out frames (pad 512 B): x = 64 + **0.4 cycles per frame**

| Pad (B) | Depth | Slowdown | k | x | Uncounted share |
|---|---|---|---|---|---|
| 0 | 1 | 13.80% [13.69%, 13.91%] | 10,790 | 54 | 0.5% |
| 0 | 8 | 16.61% [16.50%, 16.74%] | 13,637 | 65 | 0.5% |
| 0 | 16 | 19.74% [19.67%, 19.82%] | 16,746 | 85 | 0.5% |
| 0 | 32 | 26.07% [25.97%, 26.13%] | 23,296 | 83 | 0.4% |
| 0 | 64 | 39.18% [39.11%, 39.24%] | 36,400 | 94 | 0.3% |
| 0 | 96 | 51.81% [51.66%, 51.88%] | 49,289 | 100 | 0.2% |
| 0 | 120 | 61.34% [61.27%, 61.39%] | 58,959 | 112 | 0.2% |
| 512 | 1 | 13.96% [13.92%, 14.00%] | 10,863 | 52 | 0.5% |
| 512 | 8 | 16.67% [16.57%, 16.72%] | 13,600 | 64 | 0.5% |
| 512 | 16 | 19.83% [19.75%, 19.96%] | 16,817 | 80 | 0.5% |
| 512 | 32 | 26.15% [26.11%, 26.21%] | 23,225 | 85 | 0.4% |
| 512 | 64 | 39.15% [39.00%, 39.23%] | 36,353 | 93 | 0.3% |
| 512 | 96 | 51.84% [51.77%, 51.99%] | 49,245 | 98 | 0.2% |
| 512 | 120 | 61.41% [61.29%, 61.47%] | 58,974 | 109 | 0.2% |


## 7. Does the working set matter?

*Not run yet: `memory`.*

## 8. Unwinding methods

*Not run yet: `callgraph`.*

## 9. Timer-driven and eBPF profilers

*Not run yet: `mechanism`.*

## 10. The 1M/500K inversion and the uncore clock

*Not run yet: `uncore`.*

## 11. Predicting programs the model never saw

*Not run yet: `heldout`.*

## 12. Real services

*Not run yet: `services`.*

## 13. Across reboots, without mitigations, and without GHES

*Not run yet: `replicate`.*

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| Handler time rises one-for-one with uncounted time (slope 1 +/- 0.1) | slope 889.392 | 0.99 | Not confirmed |
| Clock = counters (chase_d4_1024k, c20M) | differ by -0.115% | 0.039 | Not confirmed |
| Clock = counters (chase_d4_1024k, c2M) | differ by -0.123% | 0.063 | Not confirmed |
| Clock = counters (chase_d4_1024k, c1M) | differ by -0.255% | 0.11 | Not confirmed |
| Clock = counters (chase_d4_1024k, c500K) | differ by -0.254% | 0.083 | Not confirmed |
| Clock = counters (chase_d4_1024k, c100K) | differ by -0.463% | 0.37 | Not confirmed |
| Clock = counters (chase_d64_1024k, c100K) | differ by -0.458% | 0.28 | Not confirmed |
| The ruler costs nothing (chase_d4_1024k) | 0.048% | 0.0015 | **Confirmed** |
| The ruler costs nothing (chase_d64_1024k) | 0.022% | 0.0015 | **Confirmed** |

