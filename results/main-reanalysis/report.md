# Report: main-reanalysis

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `nmi` | 1 | 30 | 180 | 0 | 0 |
| `stopwatch` | 1 | 40 | 360 | 0 | 0 |
| `selfsample` | 1 | 20 | 285 | 5 | 0 |
| `rate` | 1 | 180 | 2409 | 69 | 0 |
| `depth` | 1 | 280 | 840 | 0 | 0 |
| `memory` | 1 | 220 | 660 | 0 | 0 |
| `callgraph` | 1 | 40 | 400 | 0 | 0 |
| `mechanism` | 1 | 20 | 280 | 0 | 0 |
| `uncore` | 1 | 40 | 360 | 0 | 0 |
| `heldout` | 1 | 100 | 500 | 0 | 0 |
| `services` | 1 | 300 | 1800 | 0 | 0 |
| `replicate` | 16 | 160 | 1120 | 0 | 0 |
| `freqmode` | 1 | 20 | 180 | 0 | 0 |
| `gaps` | 1 | 30 | 190 | 11 | 1 |
| `loadcurve` | 1 | 150 | 450 | 0 | 0 |

Invalid attempts by reason (all are kept in the CSVs):

- `gaps`: 1 x sample count is 0.06x the expected
- `gaps`: 1 x sample count is 0.07x the expected
- `gaps`: 1 x sample count is 0.12x the expected
- `gaps`: 1 x sample count is 0.20x the expected
- `gaps`: 1 x sample count is 0.25x the expected
- `gaps`: 1 x sample count is 0.34x the expected
- `gaps`: 1 x sample count is 0.37x the expected
- `gaps`: 1 x sample count is 0.43x the expected
- `gaps`: 1 x sample count is 0.49x the expected
- `gaps`: 1 x sample count is 0.60x the expected
- `gaps`: 1 x sample count is 0.76x the expected
- `rate`: 3 x sample count is 0.00x the expected
- `rate`: 3 x sample count is 0.05x the expected
- `rate`: 3 x sample count is 0.06x the expected
- `rate`: 1 x sample count is 0.07x the expected
- `rate`: 3 x sample count is 0.08x the expected
- `rate`: 1 x sample count is 0.11x the expected
- `rate`: 3 x sample count is 0.12x the expected
- `rate`: 2 x sample count is 0.13x the expected
- `rate`: 1 x sample count is 0.14x the expected
- `rate`: 2 x sample count is 0.15x the expected
- `rate`: 1 x sample count is 0.16x the expected
- `rate`: 3 x sample count is 0.20x the expected
- `rate`: 2 x sample count is 0.21x the expected
- `rate`: 2 x sample count is 0.24x the expected
- `rate`: 1 x sample count is 0.25x the expected
- `rate`: 1 x sample count is 0.26x the expected
- `rate`: 1 x sample count is 0.27x the expected
- `rate`: 1 x sample count is 0.29x the expected
- `rate`: 1 x sample count is 0.30x the expected
- `rate`: 1 x sample count is 0.31x the expected
- `rate`: 2 x sample count is 0.33x the expected
- `rate`: 1 x sample count is 0.37x the expected
- `rate`: 2 x sample count is 0.40x the expected
- `rate`: 1 x sample count is 0.44x the expected
- `rate`: 1 x sample count is 0.47x the expected
- `rate`: 1 x sample count is 0.49x the expected
- `rate`: 1 x sample count is 0.50x the expected
- `rate`: 2 x sample count is 0.53x the expected
- `rate`: 1 x sample count is 0.54x the expected
- `rate`: 3 x sample count is 0.55x the expected
- `rate`: 1 x sample count is 0.59x the expected
- `rate`: 1 x sample count is 0.60x the expected
- `rate`: 1 x sample count is 0.61x the expected
- `rate`: 1 x sample count is 0.62x the expected
- `rate`: 1 x sample count is 0.63x the expected
- `rate`: 1 x sample count is 0.64x the expected
- `rate`: 1 x sample count is 0.65x the expected
- `rate`: 2 x sample count is 0.66x the expected
- `rate`: 1 x sample count is 0.70x the expected
- `rate`: 1 x sample count is 0.71x the expected
- `rate`: 2 x sample count is 0.74x the expected
- `rate`: 2 x sample count is 0.76x the expected
- `rate`: 2 x sample count is 0.79x the expected
- `rate`: 1 x sample count is 0.88x the expected
- `selfsample`: 1 x sample count is 0.19x the expected
- `selfsample`: 1 x sample count is 0.23x the expected
- `selfsample`: 1 x sample count is 0.40x the expected
- `selfsample`: 1 x sample count is 0.70x the expected
- `selfsample`: 1 x sample count is 0.78x the expected


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `nmi` | slowdown | -0.001% | [-0.005%, 0.002%] | yes | 0.010% | 30 |
| `stopwatch` | slowdown | -0.007% | [-0.026%, 0.013%] | yes | 0.064% | 40 |
| `selfsample` | slowdown | -0.001% | [-0.003%, 0.002%] | yes | 0.006% | 20 |
| `rate` | slowdown | 0.001% | [-0.004%, 0.006%] | yes | 0.032% | 180 |
| `depth` | slowdown | 0.001% | [-0.000%, 0.002%] | yes | 0.008% | 280 |
| `memory` | slowdown | -0.002% | [-0.011%, 0.006%] | yes | 0.064% | 220 |
| `callgraph` | slowdown | 0.001% | [-0.001%, 0.003%] | yes | 0.007% | 40 |
| `mechanism` | slowdown | 0.000% | [-0.003%, 0.003%] | yes | 0.007% | 20 |
| `uncore` | slowdown | -0.005% | [-0.015%, 0.005%] | yes | 0.034% | 40 |
| `heldout` | slowdown | 0.149% | [-0.026%, 0.383%] | yes | 1.037% | 100 |
| `services` | goapi throughput | 0.015% | [-0.126%, 0.152%] | yes | 0.325% | 20 |
| `services` | javaapi throughput | -0.015% | [-0.129%, 0.113%] | yes | 0.284% | 20 |
| `services` | nginx throughput | 0.005% | [-0.143%, 0.153%] | yes | 0.349% | 20 |
| `services` | postgres throughput | 0.046% | [-0.089%, 0.196%] | yes | 0.337% | 20 |
| `services` | redis throughput | -0.045% | [-0.173%, 0.088%] | yes | 0.303% | 20 |
| `replicate` | slowdown | 0.001% | [-0.000%, 0.002%] | yes | 0.007% | 160 |
| `freqmode` | slowdown | -0.002% | [-0.006%, 0.001%] | yes | 0.007% | 20 |
| `gaps` | slowdown | 0.015% | [-0.005%, 0.037%] | yes | 0.060% | 30 |


## 2. Is the uncounted time really the interrupt handler?

*Uncounted*: cycles missing from every counter on the profiled CPU, per sample. *Handler*: time in perf's NMI handler per sample, by the kernel clock. If the uncounted time is the handler, the handler time rises one-for-one with it as depth and period change (slope 1). Part of the handler runs before the counters stop, so a fixed offset is expected (the intercept).

| Workload | Config | Uncounted (ns/sample) | Handler (ns/sample) | Relative difference | Other NMI handlers (ns/sample) | irq_work per NMI |
|---|---|---|---|---|---|---|
| chase_d4_1024k | c100K_off_traced | 1,083 [1,080, 1,087] | 1,268 [1,265, 1,272] | 17.10% [17.04%, 17.17%] | 1,551 | 0.00 |
| chase_d4_1024k | c100K_traced | 2,296 [2,287, 2,306] | 2,508 [2,499, 2,518] | 9.28% [9.22%, 9.33%] | 1,536 | 0.00 |
| chase_d4_1024k | c1M_traced | 2,628 [2,620, 2,637] | 2,847 [2,838, 2,856] | 8.35% [8.31%, 8.38%] | 1,963 | 0.00 |
| chase_d64_1024k | c100K_off_traced | 1,079 [1,076, 1,082] | 1,264 [1,261, 1,267] | 17.17% [17.10%, 17.24%] | 1,569 | 0.00 |
| chase_d64_1024k | c100K_traced | 5,164 [5,146, 5,185] | 5,375 [5,357, 5,396] | 4.12% [4.10%, 4.14%] | 1,566 | 0.00 |
| chase_d64_1024k | c1M_traced | 5,640 [5,607, 5,673] | 5,859 [5,825, 5,892] | 3.90% [3.88%, 3.93%] | 1,962 | 0.00 |

Slope: **1.006** [1.006, 1.006]; offset: **187 ns** [187, 188] per sample, from 15 blocks.

Tracing itself changes the slowdown by 1.349%.


## 3. Do the counters agree with a plain clock?

| Workload | Period | Slowdown by clock | by counters | Difference |
|---|---|---|---|---|
| chase_d4_1024k | c20M | 0.08% [0.06%, 0.11%] | 0.09% | -0.005% |
| chase_d4_1024k | c2M | 0.85% [0.81%, 0.88%] | 0.86% | -0.012% |
| chase_d4_1024k | c1M | 1.58% [1.55%, 1.61%] | 1.58% | -0.001% |
| chase_d4_1024k | c500K | 3.02% [2.99%, 3.05%] | 3.01% | 0.006% |
| chase_d4_1024k | c100K | 11.52% [11.49%, 11.56%] | 11.42% | 0.108% |
| chase_d64_1024k | c20M | 0.11% [0.08%, 0.14%] | 0.12% | -0.014% |
| chase_d64_1024k | c500K | 4.26% [4.24%, 4.29%] | 4.29% | -0.023% |
| chase_d64_1024k | c100K | 16.59% [16.55%, 16.62%] | 16.45% | 0.133% |

- Slowdown caused by the ruler alone (chase_d4_1024k): -0.00% [-0.03%, 0.02%]
- Slowdown caused by the ruler alone (chase_d64_1024k): 0.00% [-0.03%, 0.03%]

## 4. Cost versus sampling rate, and the model

**alu_d4_1k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,381 | 99.96% [99.94%, 99.97%] | 95.31% [95.27%, 95.34%] | 96.52% | 99.12% | 1.43% | 4,556 | 4,464 |
| c7.5K | 175,536 | 79.31% [79.27%, 79.36%] | 75.39% [75.34%, 75.44%] | 76.31% | 15.96% | 1.13% | 4,563 | 4,436 |
| c10K | 145,189 | 65.54% [65.49%, 65.58%] | 62.28% [62.23%, 62.33%] | 63.10% | 8.65% | 0.93% | 4,557 | 4,430 |
| c20K | 85,793 | 38.68% [38.65%, 38.72%] | 36.75% [36.72%, 36.79%] | 37.28% | 3.05% | 0.56% | 4,555 | 4,421 |
| c50K | 38,494 | 17.37% [17.35%, 17.39%] | 16.51% [16.49%, 16.53%] | 16.74% | 1.03% | 0.26% | 4,557 | 4,428 |
| c100K | 20,062 | 9.06% [9.05%, 9.07%] | 8.61% [8.60%, 8.62%] | 8.73% | 0.49% | 0.16% | 4,563 | 4,433 |
| c200K | 10,248 | 4.64% [4.63%, 4.64%] | 4.41% [4.40%, 4.41%] | 4.47% | 0.24% | 0.09% | 4,570 | 4,442 |
| c500K | 4,153 | 1.89% [1.88%, 1.89%] | 1.79% [1.79%, 1.80%] | 1.82% | 0.10% | 0.04% | 4,592 | 4,457 |
| c1M | 2,086 | 0.96% [0.95%, 0.96%] | 0.91% [0.90%, 0.91%] | 0.92% | 0.05% | 0.00% | 4,640 | 4,482 |
| c2M | 1,045 | 0.48% [0.48%, 0.49%] | 0.46% [0.46%, 0.46%] | 0.47% | 0.02% | 0.00% | 4,730 | 4,489 |
| c20M | 105 | 0.05% [0.05%, 0.05%] | 0.05% [0.04%, 0.05%] | 0.05% | 0.00% | 0.00% | 4,882 | 4,616 |

**branchy_d4_16384k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,598 | 99.94% [99.92%, 99.96%] | 95.24% [95.19%, 95.29%] | 97.01% | 98.75% | 1.44% | 4,550 | 4,455 |
| c7.5K | 175,169 | 80.19% [80.14%, 80.23%] | 75.52% [75.46%, 75.57%] | 76.96% | 19.13% | 1.22% | 4,572 | 4,461 |
| c10K | 144,928 | 66.39% [66.34%, 66.44%] | 62.46% [62.41%, 62.51%] | 63.86% | 10.52% | 1.03% | 4,573 | 4,456 |
| c20K | 85,668 | 39.56% [39.31%, 39.71%] | 37.21% [36.97%, 37.36%] | 38.27% | 3.75% | 0.62% | 4,645 | 4,457 |
| c50K | 38,102 | 20.39% [20.36%, 20.42%] | 19.33% [19.30%, 19.35%] | 17.85% | 1.32% | 0.29% | 5,641 | 4,987 |
| c100K | 19,942 | 10.73% [10.71%, 10.75%] | 10.22% [10.21%, 10.24%] | 9.79% | 0.57% | 0.17% | 5,677 | 5,063 |
| c200K | 10,202 | 5.94% [5.92%, 5.97%] | 5.50% [5.48%, 5.51%] | 5.36% | 0.47% | 0.10% | 5,934 | 5,361 |
| c500K | 4,139 | 3.47% [3.44%, 3.50%] | 2.59% [2.58%, 2.60%] | 2.40% | 0.91% | 0.04% | 6,972 | 6,132 |
| c1M | 2,082 | 1.76% [1.74%, 1.78%] | 1.35% [1.34%, 1.36%] | 1.28% | 0.42% | 0.00% | 7,091 | 6,460 |
| c2M | 1,044 | 0.90% [0.88%, 0.91%] | 0.70% [0.69%, 0.71%] | 0.67% | 0.20% | 0.00% | 7,160 | 6,829 |
| c20M | 105 | 0.05% [0.04%, 0.07%] | 0.05% [0.05%, 0.06%] | 0.07% | -0.00% | 0.00% | 2,065 | 8,838 |

**chase_d4_1024k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,579 | 99.72% [99.61%, 99.78%] | 95.25% [95.14%, 95.32%] | 97.32% | 94.25% | 1.44% | 4,551 | 4,456 |
| c7.5K | 175,204 | 80.33% [80.27%, 80.38%] | 75.63% [75.57%, 75.68%] | 77.37% | 19.33% | 1.13% | 4,585 | 4,458 |
| c10K | 144,856 | 67.14% [67.09%, 67.19%] | 62.89% [62.84%, 62.94%] | 64.33% | 11.48% | 0.93% | 4,633 | 4,463 |
| c20K | 85,537 | 41.89% [41.80%, 41.96%] | 38.81% [38.73%, 38.88%] | 38.85% | 5.04% | 0.55% | 5,013 | 4,494 |
| c50K | 38,408 | 20.13% [20.11%, 20.16%] | 18.14% [18.12%, 18.17%] | 18.44% | 2.44% | 0.25% | 5,346 | 4,550 |
| c100K | 20,008 | 11.42% [11.38%, 11.46%] | 9.83% [9.79%, 9.86%] | 10.26% | 1.77% | 0.16% | 5,575 | 4,714 |
| c200K | 10,214 | 6.81% [6.78%, 6.83%] | 5.57% [5.55%, 5.60%] | 5.66% | 1.31% | 0.09% | 6,312 | 5,121 |
| c500K | 4,146 | 3.01% [3.00%, 3.02%] | 2.40% [2.39%, 2.40%] | 2.51% | 0.63% | 0.04% | 6,754 | 5,363 |
| c1M | 2,084 | 1.58% [1.58%, 1.59%] | 1.23% [1.22%, 1.23%] | 1.32% | 0.36% | 0.00% | 6,902 | 5,430 |
| c2M | 1,045 | 0.86% [0.85%, 0.86%] | 0.63% [0.63%, 0.64%] | 0.68% | 0.23% | 0.00% | 7,166 | 5,535 |
| c20M | 105 | 0.09% [0.09%, 0.10%] | 0.07% [0.07%, 0.07%] | 0.07% | 0.02% | 0.00% | 7,807 | 5,974 |

**chase_d4_128k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,514 | 99.93% [99.92%, 99.94%] | 95.29% [95.26%, 95.32%] | 96.55% | 98.55% | 1.43% | 4,554 | 4,458 |
| c7.5K | 175,236 | 84.19% [84.04%, 84.36%] | 76.40% [76.33%, 76.46%] | 76.35% | 33.08% | 1.13% | 4,678 | 4,456 |
| c10K | 144,685 | 72.99% [72.73%, 73.29%] | 65.23% [65.17%, 65.29%] | 63.15% | 22.36% | 0.93% | 4,965 | 4,481 |
| c20K | 85,476 | 46.63% [45.94%, 47.35%] | 40.22% [40.14%, 40.34%] | 37.35% | 10.74% | 0.55% | 5,347 | 4,511 |
| c50K | 38,407 | 22.44% [21.67%, 23.26%] | 18.27% [18.18%, 18.38%] | 16.82% | 5.12% | 0.26% | 5,416 | 4,551 |
| c100K | 20,036 | 11.97% [11.50%, 12.47%] | 9.58% [9.53%, 9.65%] | 8.82% | 2.65% | 0.16% | 5,454 | 4,568 |
| c200K | 10,241 | 6.28% [6.02%, 6.54%] | 4.92% [4.90%, 4.96%] | 4.55% | 1.43% | 0.09% | 5,483 | 4,589 |
| c500K | 4,152 | 2.61% [2.51%, 2.72%] | 2.02% [2.00%, 2.03%] | 1.90% | 0.61% | 0.04% | 5,537 | 4,638 |
| c1M | 2,085 | 1.39% [1.33%, 1.45%] | 1.04% [1.03%, 1.04%] | 0.99% | 0.36% | 0.00% | 5,654 | 4,752 |
| c2M | 1,045 | 0.75% [0.71%, 0.78%] | 0.53% [0.53%, 0.54%] | 0.53% | 0.22% | 0.00% | 5,850 | 4,819 |
| c20M | 105 | 0.08% [0.08%, 0.09%] | 0.06% [0.05%, 0.06%] | 0.07% | 0.03% | 0.00% | 6,069 | 5,054 |

**chase_d4_16k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,549 | 99.97% [99.96%, 99.97%] | 95.28% [95.26%, 95.30%] | 96.52% | 99.26% | 1.44% | 4,554 | 4,457 |
| c7.5K | 175,325 | 82.19% [82.07%, 82.31%] | 76.22% [76.13%, 76.31%] | 76.31% | 25.16% | 1.13% | 4,658 | 4,450 |
| c10K | 145,017 | 68.43% [68.31%, 68.54%] | 63.21% [63.15%, 63.28%] | 63.10% | 14.21% | 0.93% | 4,685 | 4,447 |
| c20K | 85,723 | 40.49% [40.42%, 40.57%] | 37.35% [37.31%, 37.40%] | 37.28% | 5.02% | 0.56% | 4,689 | 4,441 |
| c50K | 38,483 | 18.18% [18.15%, 18.22%] | 16.77% [16.75%, 16.79%] | 16.74% | 1.70% | 0.26% | 4,688 | 4,442 |
| c100K | 20,060 | 9.48% [9.46%, 9.49%] | 8.74% [8.73%, 8.75%] | 8.73% | 0.81% | 0.16% | 4,681 | 4,445 |
| c200K | 10,247 | 4.85% [4.84%, 4.86%] | 4.48% [4.47%, 4.48%] | 4.47% | 0.39% | 0.09% | 4,688 | 4,462 |
| c500K | 4,152 | 1.99% [1.99%, 1.99%] | 1.83% [1.83%, 1.83%] | 1.82% | 0.16% | 0.04% | 4,655 | 4,571 |
| c1M | 2,086 | 1.00% [1.00%, 1.00%] | 0.92% [0.92%, 0.92%] | 0.92% | 0.08% | 0.00% | 4,626 | 4,602 |
| c2M | 1,045 | 0.52% [0.52%, 0.52%] | 0.48% [0.48%, 0.48%] | 0.47% | 0.04% | 0.00% | 4,810 | 4,782 |
| c20M | 105 | 0.05% [0.05%, 0.06%] | 0.05% [0.05%, 0.05%] | 0.05% | 0.01% | 0.00% | 5,041 | 4,908 |

**chase_d4_262144k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,097 | 99.08% [99.06%, 99.11%] | 95.24% [95.21%, 95.28%] | 96.86% | 80.85% | 1.43% | 4,549 | 4,476 |
| c7.5K | 174,927 | 79.69% [79.63%, 79.75%] | 75.57% [75.52%, 75.62%] | 76.76% | 16.93% | 1.13% | 4,574 | 4,477 |
| c10K | 144,237 | 66.39% [66.34%, 66.44%] | 62.72% [62.67%, 62.76%] | 63.62% | 9.90% | 0.96% | 4,584 | 4,526 |
| c20K | 85,308 | 40.15% [40.11%, 40.19%] | 37.56% [37.53%, 37.59%] | 37.97% | 4.16% | 0.63% | 4,665 | 4,559 |
| c50K | 38,351 | 19.13% [19.10%, 19.15%] | 17.77% [17.75%, 17.78%] | 17.54% | 1.66% | 0.30% | 5,077 | 4,630 |
| c100K | 20,012 | 10.37% [10.33%, 10.40%] | 9.53% [9.52%, 9.55%] | 9.52% | 0.93% | 0.18% | 5,286 | 4,692 |
| c200K | 10,225 | 5.60% [5.57%, 5.62%] | 5.04% [5.02%, 5.05%] | 5.16% | 0.59% | 0.10% | 5,415 | 4,905 |
| c500K | 4,140 | 2.91% [2.87%, 2.95%] | 2.51% [2.50%, 2.53%] | 2.31% | 0.41% | 0.04% | 6,692 | 6,030 |
| c1M | 2,081 | 1.62% [1.59%, 1.66%] | 1.38% [1.37%, 1.40%] | 1.24% | 0.24% | 0.00% | 7,230 | 6,703 |
| c2M | 1,044 | 0.85% [0.82%, 0.89%] | 0.71% [0.70%, 0.72%] | 0.66% | 0.14% | 0.00% | 7,156 | 7,139 |
| c20M | 105 | 0.06% [0.03%, 0.08%] | 0.05% [0.04%, 0.06%] | 0.07% | 0.00% | 0.00% | 1,904 | 8,391 |

**Fitted model** (cycles per sample)

- k = 4,671 + 3,124 g, x = 4,061 + 1,930 g + 94.5 per frame, g = c (r + 0.0001) / (c (r + 0.0001) + 4,217), r = L2 misses (L3 references) per cycle
- Covariate chosen by leave-one-program-out error: none 7.4%, L1D replacements 5.7%, L2 misses (L3 references) 3.8%, branch misses 8.3%
- Events per 1,000 cycles without a profiler:
  - alu_d4_1k: L1D replacements 0.00284, L2 misses (L3 references) 0.00278, branch misses 0.0457
  - branchy_d4_16384k: L1D replacements 12.3, L2 misses (L3 references) 12.4, branch misses 21.7
  - chase_d120_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307
  - chase_d16_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0306
  - chase_d1_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307
  - chase_d32_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0308
  - chase_d4_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307
  - chase_d4_128k: L1D replacements 73.6, L2 misses (L3 references) 0.76, branch misses 0.099
  - chase_d4_16k: L1D replacements 0.0286, L2 misses (L3 references) 0.00299, branch misses 0.204
  - chase_d4_262144k: L1D replacements 9.37, L2 misses (L3 references) 8.53, branch misses 0.00976
  - chase_d64_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307
  - chase_d8_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307
  - chase_d96_1024k: L1D replacements 25.8, L2 misses (L3 references) 20.7, branch misses 0.0307

**Leave-one-program-out prediction error.** Each program is predicted by a model fitted without it. Decision rule: the proposed model's mean error is at most 10% and lower than every rival's.

| Model | Mean relative error | Mean absolute error (points) | Worst program |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 3.8% | 0.59 | 6.6% |
| constant per-sample cost | 8.9% | 1.93 | 13.3% |
| linear in requested rate | 25.8% | 8.24 | 32.6% |
| power law | 12.3% | 3.01 | 26.9% |
|   with none only | 7.4% | 0.53 | 11.4% |
|   with L1D replacements only | 5.7% | 0.54 | 16.1% |
|   with L2 misses (L3 references) only | 3.8% | 0.59 | 6.6% |
|   with branch misses only | 8.3% | 1.03 | 10.8% |

Decision rule: **met**.

**Leave-one-family-out prediction error (exploratory).** 13 programs, but only 6 families: programs that differ only in stack depth run the same loop on the same memory, so above, a program left out still has its twins in the training set. Here the whole family is left out.

| Model | Mean relative error | Mean absolute error (points) | Worst family |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 17.1% | 2.63 | 57.4% |
| constant per-sample cost | 22.7% | 4.01 | 60.9% |
| linear in requested rate | 69.8% | 15.30 | 197.8% |
| power law | 52253.1% | 9333.46 | 205899.7% |

| Family left out | Cells | Error | Cells at depths the others cover | Their error |
|---|---|---|---|---|
| alu_1k | 10 | 2.3% | 10 | 2.3% |
| branchy_16384k | 10 | 4.7% | 10 | 4.7% |
| chase_1024k | 17 | 57.4% | 10 | 7.1% |
| chase_128k | 10 | 5.2% | 10 | 5.2% |
| chase_16k | 10 | 0.6% | 10 | 0.6% |
| chase_262144k | 10 | 4.1% | 10 | 4.1% |

If the remaining families all have one stack depth, the cost per frame cannot be estimated from them; the last column leaves out the depths they do not cover.

**How well the data fix the parameters (exploratory).** 400 bootstrap samples of blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so their intervals are grid points.

| Parameter | Estimate | 95% interval |
|---|---|---|
| k0 | 4,671 | [4,665, 4,677] |
| k1 | 3,124 | [3,070, 3,173] |
| x0 | 4,061 | [4,058, 4,065] |
| x1 | 1,930 | [1,913, 1,950] |
| m | 94.5 | [94.3, 94.6] |
| h | 4,217 | [4,217, 4,217] |
| r0 | 0.0001 | [0.0001, 0.0001] |

Correlations between the estimates (h and r0 as logarithms; n/a: never moved). Near +1 or -1, only the combination of two parameters is known, not each one.

|  | k0 | k1 | x0 | x1 | m | h | r0 |
|---|---|---|---|---|---|---|---|
| k0 | 1.00 | -0.63 | 0.43 | 0.08 | -0.14 | n/a | -0.27 |
| k1 | -0.63 | 1.00 | -0.16 | 0.09 | 0.01 | n/a | -0.04 |
| x0 | 0.43 | -0.16 | 1.00 | -0.27 | -0.30 | n/a | -0.42 |
| x1 | 0.08 | 0.09 | -0.27 | 1.00 | -0.41 | n/a | 0.02 |
| m | -0.14 | 0.01 | -0.30 | -0.41 | 1.00 | n/a | 0.11 |
| h | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| r0 | -0.27 | -0.04 | -0.42 | 0.02 | 0.11 | n/a | 1.00 |


## 5. Is the cliff the profiler sampling itself?

`cycles` also counts the profiler's kernel work; `cycles:u` does not. If that is the cause, only `cycles` runs away at short periods. k and x come from the `cycles` runs; the `cycles:u` column is a prediction.

| Period | CPU taken, cycles | CPU taken, cycles:u | cycles:u predicted | Profiler core, cycles | Profiler core, cycles:u |
|---|---|---|---|---|---|
| 5,000 | 95.26% [95.21%, 95.32%] | 64.14% [64.12%, 64.17%] | 64.31% | 1.44% | 0.96% |
| 7,500 | 75.39% [75.32%, 75.45%] | 54.38% [54.34%, 54.41%] | 54.54% | 1.13% | 0.82% |
| 10,000 | 62.32% [62.27%, 62.38%] | 47.22% [47.18%, 47.25%] | 47.35% | 0.93% | 0.71% |
| 20,000 | 36.77% [36.72%, 36.81%] | 30.89% [30.86%, 30.92%] | 30.98% | 0.56% | 0.45% |
| 50,000 | 16.51% [16.49%, 16.54%] | 15.18% [15.16%, 15.20%] | 15.23% | 0.26% | 0.23% |
| 100,000 | 8.61% [8.60%, 8.62%] | 8.22% [8.21%, 8.24%] | 8.25% | 0.16% | 0.16% |


## 6. Cost per stack frame

- Compact frames (pad 0 B): x = 4,304 + **100.2 cycles per frame**
- Spread-out frames (pad 512 B): x = 4,285 + **108.4 cycles per frame**

| Pad (B) | Depth | Slowdown | k | x | Uncounted share |
|---|---|---|---|---|---|
| 0 | 1 | 11.11% [11.09%, 11.13%] | 5,549 | 4,398 | 44.2% |
| 0 | 8 | 11.76% [11.73%, 11.79%] | 5,564 | 5,106 | 47.9% |
| 0 | 16 | 12.47% [12.44%, 12.50%] | 5,566 | 5,912 | 51.5% |
| 0 | 32 | 13.83% [13.80%, 13.86%] | 5,562 | 7,521 | 57.5% |
| 0 | 64 | 16.43% [16.40%, 16.47%] | 5,572 | 10,711 | 65.8% |
| 0 | 96 | 18.92% [18.88%, 18.95%] | 5,605 | 13,927 | 71.3% |
| 0 | 120 | 20.65% [20.63%, 20.68%] | 5,608 | 16,336 | 74.4% |
| 512 | 1 | 11.13% [11.11%, 11.15%] | 5,538 | 4,416 | 44.4% |
| 512 | 8 | 11.79% [11.77%, 11.82%] | 5,544 | 5,158 | 48.2% |
| 512 | 16 | 12.57% [12.55%, 12.60%] | 5,568 | 6,013 | 51.9% |
| 512 | 32 | 14.05% [14.02%, 14.08%] | 5,576 | 7,737 | 58.1% |
| 512 | 64 | 16.89% [16.86%, 16.91%] | 5,585 | 11,207 | 66.7% |
| 512 | 96 | 19.59% [19.56%, 19.62%] | 5,621 | 14,692 | 72.3% |
| 512 | 120 | 21.51% [21.48%, 21.54%] | 5,648 | 17,312 | 75.4% |


## 7. Does the working set matter?

Per-sample cost does depend on the working set: a program that evicts the handler from the caches makes each sample dearer. The question is whether the model's covariate captures it, for working sets it was not fitted on.

| Workload | Slowdown | Cycles per sample | Predicted | Measured vs predicted | Cost vs 1 MB | IPC loss |
|---|---|---|---|---|---|---|
| chase_d4_1024k (fitted) | 11.42% [11.38%, 11.45%] | 10,287 | 10,777 | -4.55% [-4.88%, -4.23%] | -0.00% [-0.34%, 0.33%] | 1.77% |
| chase_d4_128k (fitted) | 11.66% [11.26%, 12.07%] | 9,999 | 9,211 | 8.56% [7.95%, 9.19%] | -2.80% [-3.34%, -2.23%] | 2.32% |
| chase_d4_16k (fitted) | 9.48% [9.45%, 9.50%] | 9,118 | 9,122 | -0.05% [-0.24%, 0.16%] | -11.37% [-11.54%, -11.18%] | 0.82% |
| chase_d4_262144k (fitted) | 10.38% [10.34%, 10.42%] | 9,980 | 9,969 | 0.11% [-0.15%, 0.40%] | -2.98% [-3.24%, -2.71%] | 0.94% |
| chase_d4_8192k | 11.35% [11.30%, 11.40%] | 10,540 | 10,767 | -2.11% [-2.34%, -1.89%] | 2.46% [2.22%, 2.69%] | 1.45% |
| chase_d64_1024k (fitted) | 16.41% [16.39%, 16.44%] | 16,282 | 16,444 | -0.99% [-1.17%, -0.79%] | 0.00% [-0.18%, 0.20%] | 2.01% |
| chase_d64_128k | 17.10% [16.58%, 17.68%] | 16,039 | 14,902 | 7.63% [7.27%, 8.10%] | -1.49% [-1.83%, -1.06%] | 3.04% |
| chase_d64_16k | 14.61% [14.58%, 14.64%] | 15,138 | 14,789 | 2.36% [2.26%, 2.47%] | -7.03% [-7.12%, -6.93%] | 1.03% |
| chase_d64_262144k | 15.51% [15.48%, 15.54%] | 15,987 | 15,636 | 2.24% [2.12%, 2.37%] | -1.81% [-1.93%, -1.70%] | 1.26% |
| chase_d64_8192k | 16.31% [16.27%, 16.35%] | 16,611 | 16,434 | 1.07% [0.93%, 1.24%] | 2.02% [1.87%, 2.19%] | 1.58% |
| syscall_d4_1k | 8.74% [8.70%, 8.78%] | 9,185 | 9,122 | 0.69% [0.42%, 0.96%] | -10.71% [-10.95%, -10.47%] | -0.65% |


## 8. Unwinding methods

| Workload | Period | Mode | Slowdown | Profiler's own core | Uncounted share |
|---|---|---|---|---|---|
| chase_d4_1024k | 100,000 | dwarf | 12.70% [12.30%, 13.11%] | 8.69% | 51.4% |
| chase_d4_1024k | 100,000 | fp | 11.36% [11.33%, 11.39%] | 0.16% | 46.0% |
| chase_d4_1024k | 100,000 | lbr | 12.08% [12.05%, 12.12%] | 0.18% | 50.1% |
| chase_d4_1024k | 100,000 | off | 8.69% [8.67%, 8.72%] | 0.07% | 29.9% |
| chase_d4_1024k | 2,000,000 | dwarf | 0.97% [0.95%, 1.00%] | 0.48% | 48.9% |
| chase_d4_1024k | 2,000,000 | fp | 0.86% [0.86%, 0.87%] | 0.00% | 43.7% |
| chase_d4_1024k | 2,000,000 | lbr | 0.93% [0.93%, 0.94%] | 0.00% | 47.8% |
| chase_d4_1024k | 2,000,000 | off | 0.67% [0.66%, 0.67%] | 0.00% | 28.6% |
| chase_d64_1024k | 100,000 | dwarf | 12.67% [12.25%, 13.11%] | 8.69% | 51.5% |
| chase_d64_1024k | 100,000 | fp | 16.39% [16.37%, 16.41%] | 0.61% | 65.9% |
| chase_d64_1024k | 100,000 | lbr | 17.01% [16.99%, 17.04%] | 0.61% | 67.7% |
| chase_d64_1024k | 100,000 | off | 8.69% [8.66%, 8.71%] | 0.07% | 30.1% |
| chase_d64_1024k | 2,000,000 | dwarf | 0.97% [0.95%, 1.00%] | 0.48% | 48.8% |
| chase_d64_1024k | 2,000,000 | fp | 1.20% [1.19%, 1.20%] | 0.04% | 62.3% |
| chase_d64_1024k | 2,000,000 | lbr | 1.26% [1.26%, 1.27%] | 0.04% | 64.0% |
| chase_d64_1024k | 2,000,000 | off | 0.67% [0.66%, 0.67%] | 0.00% | 28.8% |


## 9. Timer-driven and eBPF profilers

| Profiler | Hz | Slowdown | Cycles per sample | Uncounted share | Own core |
|---|---|---|---|---|---|
| bcc | 99 | 0.056% [0.053%, 0.058%] | 8,653 | -0% [-0%, -0%] | 0.000% |
| bpftrace | 99 | 0.096% [0.092%, 0.099%] | 12,493 | -0% [-0%, -0%] | 0.006% |
| perf cpu-clock | 99 | 0.267% [0.264%, 0.270%] | 48,126 | 31% [31%, 31%] | 0.001% |
| perf cycles | 99 | 0.420% [0.415%, 0.424%] | 72,656 | 51% [50%, 51%] | 0.001% |
| bcc | 999 | 0.533% [0.529%, 0.536%] | 8,324 | 0% [0%, 0%] | 0.000% |
| bpftrace | 999 | 1.110% [1.105%, 1.116%] | 14,535 | 0% [0%, 0%] | 0.006% |
| perf cpu-clock | 999 | 0.754% [0.750%, 0.758%] | 12,421 | 12% [12%, 12%] | 0.001% |
| perf cycles | 999 | 1.231% [1.227%, 1.235%] | 19,949 | 50% [50%, 50%] | 0.001% |
| bcc | 4999 | 2.420% [2.411%, 2.430%] | 8,031 | 0% [0%, 0%] | 0.000% |
| bpftrace | 4999 | 3.614% [3.588%, 3.649%] | 9,889 | 0% [0%, 0%] | 0.007% |
| perf cpu-clock | 4999 | 2.637% [2.627%, 2.648%] | 8,828 | 4% [4%, 4%] | 0.067% |
| perf cycles | 4999 | 4.303% [4.294%, 4.315%] | 14,681 | 51% [50%, 51%] | 0.067% |


## 10. The 1M/500K inversion and the uncore clock

| Period | Slowdown, pinned | IPC loss, pinned | Slowdown, auto | IPC loss, auto |
|---|---|---|---|---|
| 100,000 | 10.76% [10.73%, 10.78%] | 0.57% | 10.78% [10.76%, 10.80%] | 0.58% |
| 250,000 | 5.53% [5.50%, 5.57%] | 1.00% | 5.55% [5.51%, 5.60%] | 1.02% |
| 500,000 | 3.45% [3.43%, 3.48%] | 0.89% | 3.45% [3.43%, 3.48%] | 0.89% |
| 750,000 | 2.34% [2.32%, 2.36%] | 0.58% | 2.35% [2.32%, 2.37%] | 0.58% |
| 1,000,000 | 1.76% [1.74%, 1.79%] | 0.43% | 1.76% [1.74%, 1.78%] | 0.42% |
| 2,000,000 | 0.89% [0.87%, 0.91%] | 0.19% | 0.90% [0.88%, 0.92%] | 0.20% |
| 4,000,000 | 0.43% [0.41%, 0.44%] | 0.09% | 0.41% [0.39%, 0.43%] | 0.08% |

- pinned: cost falls steadily with the period
- auto: cost falls steadily with the period

## 11. Predicting programs the model never saw

| Program | Period | Stack depth (frames) | Slowdown | CPU taken | Predicted | Error (points) | Relative error |
|---|---|---|---|---|---|---|---|
| json | 100,000 | 0.1 | 10.90% [10.58%, 11.15%] | 9.17% [9.13%, 9.21%] | 8.91% | -0.26% | -2.8% |
| json | 500,000 | 0.1 | 2.53% [2.28%, 2.77%] | 2.02% [1.99%, 2.05%] | 2.11% | 0.09% | 4.3% |
| json | 2,000,000 | 0.1 | 0.67% [0.22%, 1.24%] | 0.50% [0.47%, 0.52%] | 0.61% | 0.12% | 23.6% |
| sort | 100,000 | 0.9 | 11.03% [10.97%, 11.08%] | 9.94% [9.93%, 9.96%] | 9.67% | -0.28% | -2.8% |
| sort | 500,000 | 0.8 | 2.85% [2.81%, 2.89%] | 2.38% [2.37%, 2.39%] | 2.38% | -0.00% | -0.1% |
| sort | 2,000,000 | 0.8 | 0.71% [0.65%, 0.77%] | 0.59% [0.57%, 0.60%] | 0.66% | 0.07% | 12.4% |
| sqlite | 100,000 | 0.0 | 10.76% [10.43%, 11.09%] | 9.27% [9.23%, 9.30%] | 9.74% | 0.47% | 5.1% |
| sqlite | 500,000 | 0.0 | 2.54% [2.14%, 2.95%] | 2.09% [2.06%, 2.11%] | 2.40% | 0.31% | 14.7% |
| sqlite | 2,000,000 | 0.0 | 0.48% [0.13%, 0.84%] | 0.43% [0.41%, 0.45%] | 0.66% | 0.23% | 52.4% |
| xz (replaced) | 100,000 | 0.0 | 10.34% [10.22%, 10.46%] | 9.02% [9.00%, 9.04%] | 9.72% | 0.70% | 7.8% |
| xz (replaced) | 500,000 | 0.0 | 2.45% [2.32%, 2.59%] | 2.03% [2.01%, 2.06%] | 2.39% | 0.36% | 17.7% |
| xz (replaced) | 2,000,000 | 0.0 | 0.25% [0.17%, 0.34%] | 0.21% [0.18%, 0.24%] | 0.66% | 0.45% | 219.9% |
| xz_long | 100,000 | 0.0 | 10.87% [10.80%, 10.94%] | 9.44% [9.42%, 9.46%] | 9.72% | 0.28% | 3.0% |
| xz_long | 500,000 | 0.0 | 2.91% [2.82%, 3.00%] | 2.39% [2.38%, 2.39%] | 2.39% | 0.01% | 0.3% |
| xz_long | 2,000,000 | 0.0 | 0.86% [0.71%, 1.04%] | 0.56% [0.55%, 0.58%] | 0.66% | 0.10% | 17.1% |

Prediction error, weighted by size: **4.5%** (total error / total CPU taken). Mean error: 0.18% points; unweighted mean relative error: 11.5%, dominated by the cells with the least CPU taken. *Slowdown* also includes cache pollution, which the model does not predict. These programs are built without frame pointers, so perf records only a few frames: they test the per-sample cost, not the cost per frame.

*(replaced)*: the first `xz` runs took 1.6 s, and at 2M measured less CPU taken than any program can lose per sample; `xz_long` (the same work, four times over) replaced them after the main run. Counting the replaced rows too, the weighted error is 6.2%.

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode (0.275% of each CPU, section 14; exploratory).

| Service | Profiler | Throughput loss | Predicted | Predicted + fixed | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.54% [0.36%, 0.73%] | 0.10% | 0.37% | 0.57% [0.45%, 0.70%] | 1.116 [0.981, 1.328] | 1.098 [0.893, 1.315] |
| nginx | perf_999 | 2.00% [1.83%, 2.18%] | 0.98% | 1.26% | 2.22% [2.07%, 2.36%] | 1.090 [0.994, 1.210] | 1.205 [0.963, 1.498] |
| nginx | perf_4999 | 8.31% [8.09%, 8.54%] | 4.73% | 5.00% | 9.18% [9.01%, 9.33%] | 1.253 [1.149, 1.380] | 1.294 [1.065, 1.551] |
| nginx | bpftrace_99 | 0.28% [0.11%, 0.44%] | n/a | n/a | 0.32% [0.23%, 0.42%] | 1.000 [0.934, 1.090] | 1.234 [0.990, 1.540] |
| redis | perf_99 | 0.56% [0.43%, 0.67%] | 0.10% | 0.38% | 0.67% [0.54%, 0.81%] | 1.017 [1.014, 1.020] | 1.176 [0.837, 1.603] |
| redis | perf_999 | 2.12% [1.99%, 2.26%] | 1.04% | 1.31% | 2.36% [2.23%, 2.49%] | 1.057 [1.054, 1.060] | 1.236 [0.846, 1.717] |
| redis | perf_4999 | 7.34% [7.20%, 7.49%] | 4.89% | 5.17% | 8.48% [8.31%, 8.65%] | 1.294 [1.285, 1.302] | 1.324 [1.022, 1.699] |
| redis | bpftrace_99 | 0.35% [0.19%, 0.49%] | n/a | n/a | 0.34% [0.20%, 0.48%] | 1.001 [0.998, 1.004] | 0.871 [0.683, 1.085] |
| postgres | perf_99 | 1.19% [1.01%, 1.37%] | 0.07% | 0.34% | 1.30% [1.14%, 1.47%] | 1.024 [1.017, 1.031] | 1.018 [0.991, 1.045] |
| postgres | perf_999 | 2.39% [2.22%, 2.56%] | 0.68% | 0.96% | 2.56% [2.38%, 2.74%] | 1.066 [1.057, 1.075] | 1.054 [1.027, 1.085] |
| postgres | perf_4999 | 7.32% [7.13%, 7.51%] | 3.25% | 3.52% | 8.19% [7.97%, 8.40%] | 1.278 [1.265, 1.291] | 1.264 [1.197, 1.350] |
| postgres | bpftrace_99 | 0.29% [0.12%, 0.47%] | n/a | n/a | 0.29% [0.13%, 0.46%] | 1.001 [0.996, 1.006] | 0.991 [0.966, 1.017] |
| goapi | perf_99 | 0.72% [0.59%, 0.87%] | 0.07% | 0.35% | 0.65% [0.55%, 0.73%] | 1.017 [1.009, 1.025] | 1.025 [0.980, 1.072] |
| goapi | perf_999 | 2.08% [1.99%, 2.16%] | 0.69% | 0.96% | 2.08% [2.01%, 2.15%] | 1.075 [1.065, 1.084] | 1.077 [1.025, 1.135] |
| goapi | perf_4999 | 6.31% [6.17%, 6.45%] | 3.13% | 3.40% | 6.60% [6.49%, 6.71%] | 1.261 [1.240, 1.284] | 1.299 [1.246, 1.352] |
| goapi | bpftrace_99 | 0.28% [0.17%, 0.40%] | n/a | n/a | 0.29% [0.20%, 0.39%] | 1.004 [0.996, 1.012] | 0.998 [0.956, 1.041] |
| javaapi | perf_99 | 1.00% [0.66%, 1.48%] | 0.07% | 0.35% | 1.11% [0.65%, 1.78%] | 1.022 [1.006, 1.035] | 1.017 [0.908, 1.115] |
| javaapi | perf_999 | 2.02% [1.87%, 2.17%] | 0.70% | 0.98% | 1.99% [1.87%, 2.11%] | 1.082 [1.056, 1.116] | 1.213 [1.035, 1.400] |
| javaapi | perf_4999 | 5.47% [5.22%, 5.84%] | 3.14% | 3.42% | 5.66% [5.27%, 6.28%] | 1.209 [1.175, 1.245] | 1.462 [1.207, 1.762] |
| javaapi | bpftrace_99 | 0.64% [0.27%, 1.07%] | n/a | n/a | 0.88% [0.25%, 1.65%] | 0.991 [0.974, 1.008] | 0.994 [0.893, 1.084] |

**Where the throughput goes.** Shares of the service CPUs at saturation, from counters on those CPUs in every run. *Slower service code*: user cycles beyond what the work needed without a profiler. *Extra kernel work*: kernel cycles the counters saw, the interrupt handler's counted part included. *Uncounted*: cycles no counter saw, mostly the handler's blind spot (idle time would land here too). The three add up to the loss in the first column. The model predicts the handler's time (kernel + uncounted) but not slower service code. *Instructions per request*: if this rises, the service did more work rather than the same work more slowly.

| Service | Profiler | Throughput loss | Slower service code | Extra kernel work | Uncounted | Predicted | IPC loss | Instructions per request |
|---|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.54% [0.36%, 0.73%] | 0.12% [0.06%, 0.18%] | 0.21% [0.12%, 0.31%] | 0.22% [0.07%, 0.36%] | 0.10% | 0.46% [0.23%, 0.70%] | 0.10% [0.01%, 0.22%] |
| nginx | perf_999 | 2.00% [1.83%, 2.18%] | 0.40% [0.34%, 0.46%] | 0.84% [0.72%, 0.96%] | 0.76% [0.62%, 0.91%] | 0.98% | 1.72% [1.50%, 1.94%] | 0.17% [0.04%, 0.31%] |
| nginx | perf_4999 | 8.31% [8.09%, 8.54%] | 1.06% [0.99%, 1.12%] | 3.64% [3.54%, 3.73%] | 3.62% [3.44%, 3.83%] | 4.73% | 4.65% [4.34%, 4.94%] | 0.60% [0.49%, 0.72%] |
| nginx | bpftrace_99 | 0.28% [0.11%, 0.44%] | 0.08% [0.04%, 0.13%] | 0.27% [0.19%, 0.35%] | -0.07% [-0.21%, 0.05%] | n/a | 0.32% [0.17%, 0.49%] | 0.07% [-0.02%, 0.17%] |
| redis | perf_99 | 0.56% [0.43%, 0.67%] | 0.05% [-0.08%, 0.19%] | 0.30% [0.19%, 0.41%] | 0.21% [0.00%, 0.41%] | 0.10% | 0.46% [0.19%, 0.75%] | -0.13% [-0.79%, 0.57%] |
| redis | perf_999 | 2.12% [1.99%, 2.26%] | 0.33% [0.24%, 0.41%] | 1.06% [0.95%, 1.16%] | 0.74% [0.60%, 0.88%] | 1.04% | 1.63% [1.42%, 1.87%] | 0.51% [0.01%, 0.99%] |
| redis | perf_4999 | 7.34% [7.20%, 7.49%] | 0.78% [0.67%, 0.91%] | 3.19% [3.06%, 3.32%] | 3.37% [3.21%, 3.52%] | 4.89% | 3.95% [3.64%, 4.31%] | 1.28% [0.71%, 1.85%] |
| redis | bpftrace_99 | 0.35% [0.19%, 0.49%] | -0.04% [-0.14%, 0.06%] | 0.55% [0.42%, 0.69%] | -0.17% [-0.33%, 0.01%] | n/a | 0.21% [-0.03%, 0.47%] | -0.45% [-1.00%, 0.04%] |
| postgres | perf_99 | 1.19% [1.01%, 1.37%] | 0.20% [0.08%, 0.31%] | 0.71% [0.65%, 0.78%] | 0.28% [0.22%, 0.35%] | 0.07% | 0.33% [0.16%, 0.49%] | 0.03% [-0.06%, 0.12%] |
| postgres | perf_999 | 2.39% [2.22%, 2.56%] | 0.35% [0.23%, 0.47%] | 1.23% [1.15%, 1.33%] | 0.80% [0.73%, 0.87%] | 0.68% | 0.68% [0.49%, 0.85%] | -0.04% [-0.12%, 0.06%] |
| postgres | perf_4999 | 7.32% [7.13%, 7.51%] | 1.05% [0.92%, 1.17%] | 3.47% [3.37%, 3.57%] | 2.80% [2.74%, 2.87%] | 3.25% | 1.97% [1.76%, 2.17%] | 0.03% [-0.07%, 0.12%] |
| postgres | bpftrace_99 | 0.29% [0.12%, 0.47%] | 0.12% [0.02%, 0.23%] | 0.21% [0.13%, 0.30%] | -0.05% [-0.10%, 0.01%] | n/a | 0.14% [0.01%, 0.28%] | 0.08% [-0.01%, 0.17%] |
| goapi | perf_99 | 0.72% [0.59%, 0.87%] | 0.11% [0.02%, 0.21%] | 0.30% [0.27%, 0.32%] | 0.31% [0.23%, 0.40%] | 0.07% | 0.10% [0.00%, 0.18%] | 0.05% [-0.03%, 0.11%] |
| goapi | perf_999 | 2.08% [1.99%, 2.16%] | 0.41% [0.34%, 0.46%] | 0.96% [0.94%, 0.99%] | 0.71% [0.61%, 0.80%] | 0.69% | 0.45% [0.38%, 0.51%] | 0.06% [-0.01%, 0.15%] |
| goapi | perf_4999 | 6.31% [6.17%, 6.45%] | 0.98% [0.86%, 1.09%] | 2.95% [2.93%, 2.98%] | 2.38% [2.27%, 2.48%] | 3.13% | 1.18% [1.09%, 1.28%] | 0.09% [-0.01%, 0.19%] |
| goapi | bpftrace_99 | 0.28% [0.17%, 0.40%] | 0.10% [-0.00%, 0.21%] | 0.21% [0.19%, 0.23%] | -0.03% [-0.11%, 0.05%] | n/a | 0.10% [0.00%, 0.19%] | 0.03% [-0.04%, 0.09%] |
| javaapi | perf_99 | 1.00% [0.66%, 1.48%] | 0.34% [0.05%, 0.75%] | 0.29% [0.25%, 0.35%] | 0.37% [0.31%, 0.43%] | 0.07% | 0.24% [0.10%, 0.43%] | 0.15% [-0.06%, 0.44%] |
| javaapi | perf_999 | 2.02% [1.87%, 2.17%] | 0.24% [0.13%, 0.36%] | 0.85% [0.79%, 0.92%] | 0.92% [0.87%, 0.96%] | 0.70% | 0.34% [0.28%, 0.41%] | -0.06% [-0.17%, 0.04%] |
| javaapi | perf_4999 | 5.47% [5.22%, 5.84%] | 0.80% [0.61%, 1.10%] | 2.27% [2.17%, 2.38%] | 2.40% [2.34%, 2.47%] | 3.14% | 0.84% [0.71%, 1.03%] | 0.10% [-0.04%, 0.30%] |
| javaapi | bpftrace_99 | 0.64% [0.27%, 1.07%] | 0.29% [0.00%, 0.64%] | 0.29% [0.19%, 0.40%] | 0.05% [-0.00%, 0.11%] | n/a | 0.19% [-0.02%, 0.43%] | 0.14% [-0.00%, 0.31%] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose capacity shrinks by the measured throughput loss. *True load*: the offered rate over the mean saturated throughput of the unprofiled runs. The nominal load divides by one calibration run instead, which can be off. *M/M/c* assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation (exploratory): it uses the squared coefficient of variation (SCV) of the service time, estimated from unprofiled latencies at the lowest load.

| Service | Load | Measured ratio | True load | M/M/c | Service-time SCV | M/G/c |
|---|---|---|---|---|---|---|
| nginx | 50% | 1.113 [1.086, 1.142] | 46.0% | 1.149 | 2.85 | 1.185 |
| nginx | 80% | 1.365 [1.199, 1.532] | 73.5% | 1.404 | 2.85 | 1.493 |
| redis | 50% | 1.032 [1.022, 1.044] | 50.1% | 1.173 | 8.47 | 1.233 |
| redis | 80% | 1.316 [1.196, 1.447] | 80.2% | 1.589 | 8.47 | 1.683 |
| postgres | 50% | 1.044 [1.040, 1.047] | 50.6% | 1.143 | 0.64 | 1.135 |
| postgres | 80% | 1.248 [1.226, 1.271] | 80.9% | 1.565 | 0.64 | 1.532 |
| goapi | 50% | 1.096 [1.080, 1.112] | 50.1% | 1.120 | 0.33 | 1.105 |
| goapi | 80% | 1.500 [1.439, 1.568] | 80.1% | 1.423 | 0.33 | 1.368 |
| javaapi | 50% | 1.070 [1.056, 1.083] | 50.1% | 1.102 | 0.09 | 1.085 |
| javaapi | 80% | 1.363 [1.199, 1.554] | 80.2% | 1.347 | 0.09 | 1.281 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 100% | 0.35% | 2 |
| redis | 106% | 0.30% | 1 |
| postgres | 102% | 0.34% | 1 |
| goapi | 99% | 0.32% | 1 |
| javaapi | 100% | 0.28% | 1 |


## 13. Across reboots, without mitigations, and without GHES

*default*: as shipped. *mitigations-off*: CPU security mitigations disabled. *ghes-off*: the platform GHES NMI handler disabled (`ghes.disable=1`). It polls for hardware errors reported by the platform, and on our server it runs on every NMI, adding 1.5-2 us per sample.

| Workload | Config | Boot variant | Boots | Slowdown | k | x |
|---|---|---|---|---|---|---|
| chase_d4_1024k | attach | default | 9 | 0.00% [-0.00%, 0.00%] | n/a | n/a |
| chase_d4_1024k | attach | ghes-off | 7 | 0.00% [-0.00%, 0.01%] | n/a | n/a |
| chase_d4_1024k | c100K | default | 9 | 11.38% [11.33%, 11.43%] | 5,545 | 4,703 |
| chase_d4_1024k | c100K | ghes-off | 7 | 8.05% [8.01%, 8.15%] | 2,462 | 4,651 |
| chase_d4_1024k | c100K_off | default | 9 | 8.69% [8.66%, 8.72%] | 5,234 | 2,246 |
| chase_d4_1024k | c100K_off | ghes-off | 7 | 5.37% [5.36%, 5.38%] | 2,180 | 2,231 |
| chase_d4_1024k | c20M | default | 9 | 0.09% [0.08%, 0.09%] | 7,436 | 5,977 |
| chase_d4_1024k | c20M | ghes-off | 7 | 0.06% [0.06%, 0.06%] | 3,275 | 5,930 |
| chase_d4_1024k | c500K | default | 9 | 3.02% [2.99%, 3.04%] | 6,813 | 5,362 |
| chase_d4_1024k | c500K | ghes-off | 7 | 2.01% [2.00%, 2.01%] | 2,668 | 5,251 |
| chase_d64_1024k | attach | default | 9 | 0.00% [-0.00%, 0.00%] | n/a | n/a |
| chase_d64_1024k | attach | ghes-off | 7 | 0.00% [-0.00%, 0.00%] | n/a | n/a |
| chase_d64_1024k | c100K | default | 9 | 16.41% [16.36%, 16.46%] | 5,574 | 10,702 |
| chase_d64_1024k | c100K | ghes-off | 7 | 13.26% [13.23%, 13.28%] | 2,487 | 10,653 |
| chase_d64_1024k | c100K_off | default | 9 | 8.71% [8.67%, 8.77%] | 5,232 | 2,247 |
| chase_d64_1024k | c100K_off | ghes-off | 7 | 5.37% [5.36%, 5.39%] | 2,185 | 2,235 |
| chase_d64_1024k | c20M | default | 9 | 0.12% [0.12%, 0.12%] | 7,356 | 12,342 |
| chase_d64_1024k | c20M | ghes-off | 7 | 0.10% [0.09%, 0.10%] | 3,436 | 12,293 |
| chase_d64_1024k | c500K | default | 9 | 4.29% [4.27%, 4.31%] | 6,824 | 11,643 |
| chase_d64_1024k | c500K | ghes-off | 7 | 3.29% [3.28%, 3.31%] | 2,696 | 11,530 |

Between-boot SD of the slowdown at c100K: 0.077%; within-boot: 0.055%.
Cost of an attached profiler that never samples: 0.00% [-0.00%, 0.00%].

## 14. The fixed cost of perf's frequency mode (exploratory)

Added after the main run, whose services lost 0.5-1.2% at 99 Hz against 0.1% predicted. `-F` asks the kernel to keep a sample rate, so it re-tunes the period as it runs; `-c` keeps a fixed period. Each `-F` rate is paired with the fixed period giving about the same samples/s.

| Mode | Samples/s | CPU taken | Cycles per sample | Uncounted share |
|---|---|---|---|---|
| -F 4999 | 4,998 | 3.507% [3.500%, 3.512%] | 14,702 | 50% |
| -F 999 | 999 | 0.953% [0.951%, 0.955%] | 19,984 | 50% |
| -F 99 | 99 | 0.343% [0.341%, 0.345%] | 72,543 | 51% |
| -F 10 | 10 | 0.282% [0.279%, 0.284%] | 586,006 | 51% |
| -c 420,000 | 4,910 | 3.147% [3.142%, 3.153%] | 13,431 | 50% |
| -c 2,100,000 | 994 | 0.668% [0.665%, 0.670%] | 14,065 | 49% |
| -c 21,000,000 | 100 | 0.069% [0.067%, 0.072%] | 14,579 | 51% |

**CPU taken beyond the samples.** `-F` run minus its fixed-period partner of the same group, scaled to the `-F` run's sample rate. If `-F` costs only its samples, this is 0; a fixed cost shows as the same value at every rate.

| Mode | Beyond the samples | Groups |
|---|---|---|
| -F 99 | 0.274% [0.272%, 0.277%] | 20 |
| -F 999 | 0.282% [0.280%, 0.285%] | 20 |
| -F 4999 | 0.303% [0.299%, 0.307%] | 20 |
| -F 10 | 0.275% [0.272%, 0.277%] | 20 |

Fixed cost of `-F`, from `-F 10`: **0.275%** of the CPU. Section 12 adds it to the services' predictions.

## 15. Runs that recorded too few samples (exploratory)

Every profiled window records when its samples ran: from the first to the last (as a share of the time perf was enabled) and its longest gap. All experiments with these columns are pooled; `gaps` repeats the shortest periods of `rate`.

| Run | Pattern | Runs | Sample ratio (median) | Span / enabled time | Longest gap (s) | Gap starts at |
|---|---|---|---|---|---|---|
| **rejected** | late start or early end | 11 | 0.34 | 43% | 0.000 | 0% |
| valid | ran throughout | 859 | 1.00 | 100% | 0.000 | 10% |

Rejected share by period: c10K 17.1%, c5K 11.8%, c7.5K 3.2%

## 16. Latency across load (exploratory)

Mean latency at 4,999 Hz over unprofiled, at each load, against the queues of section 12 (capacity shrunk by the measured saturation loss). 50% and 80% come from `services`, the rest from `loadcurve`.

| Service | Load | Mean latency ratio | True load | M/M/c | Service-time SCV | M/G/c | p99 ratio | Runs |
|---|---|---|---|---|---|---|---|---|
| nginx | 30% | 1.011 [1.006, 1.016] | 27.6% | 1.108 | 2.85 | 1.122 | 1.023 [1.011, 1.032] | 10 |
| nginx | 50% | 1.113 [1.086, 1.142] | 46.0% | 1.149 | 2.85 | 1.185 | 1.422 [1.243, 1.624] | 20 |
| nginx | 70% | 1.224 [1.106, 1.326] | 64.4% | 1.259 | 2.85 | 1.326 | 1.317 [1.122, 1.504] | 10 |
| nginx | 80% | 1.365 [1.199, 1.532] | 73.5% | 1.404 | 2.85 | 1.493 | 1.294 [1.065, 1.551] | 20 |
| nginx | 90% | 1.782 [1.408, 2.194] | 82.7% | 1.853 | 2.85 | 1.989 | 1.397 [0.888, 2.020] | 10 |
| redis | 30% | 0.991 [0.987, 0.996] | 30.1% | 1.117 | 8.47 | 1.164 | 1.029 [1.025, 1.033] | 10 |
| redis | 50% | 1.032 [1.022, 1.044] | 50.1% | 1.173 | 8.47 | 1.233 | 1.007 [0.995, 1.021] | 20 |
| redis | 70% | 1.242 [1.118, 1.417] | 70.2% | 1.326 | 8.47 | 1.402 | 1.701 [1.039, 2.766] | 10 |
| redis | 80% | 1.316 [1.196, 1.447] | 80.2% | 1.589 | 8.47 | 1.683 | 1.324 [1.022, 1.699] | 20 |
| redis | 90% | 3.915 [2.882, 4.844] | 90.2% | 4.008 | 8.47 | 4.253 | 2.801 [1.756, 3.877] | 10 |
| postgres | 30% | 1.036 [1.033, 1.039] | 30.3% | 1.097 | 0.64 | 1.094 | 1.058 [1.048, 1.068] | 10 |
| postgres | 50% | 1.044 [1.040, 1.047] | 50.6% | 1.143 | 0.64 | 1.135 | 1.068 [1.059, 1.076] | 20 |
| postgres | 70% | 1.107 [1.097, 1.116] | 70.8% | 1.292 | 0.64 | 1.271 | 1.134 [1.113, 1.155] | 10 |
| postgres | 80% | 1.248 [1.226, 1.271] | 80.9% | 1.565 | 0.64 | 1.532 | 1.264 [1.197, 1.350] | 20 |
| postgres | 90% | 12.311 [5.589, 20.806] | 91.0% | 5.160 | 0.64 | 5.014 | 10.867 [7.168, 14.782] | 10 |
| goapi | 30% | 1.042 [1.034, 1.050] | 30.0% | 1.082 | 0.33 | 1.078 | 1.071 [1.042, 1.101] | 10 |
| goapi | 50% | 1.096 [1.080, 1.112] | 50.1% | 1.120 | 0.33 | 1.105 | 1.422 [1.284, 1.562] | 20 |
| goapi | 70% | 1.211 [1.145, 1.263] | 70.1% | 1.234 | 0.33 | 1.199 | 1.244 [1.120, 1.355] | 10 |
| goapi | 80% | 1.500 [1.439, 1.568] | 80.1% | 1.423 | 0.33 | 1.368 | 1.299 [1.246, 1.352] | 20 |
| goapi | 90% | 2.157 [2.013, 2.287] | 90.1% | 2.698 | 0.33 | 2.557 | 1.356 [1.279, 1.422] | 10 |
| javaapi | 30% | 1.046 [1.036, 1.059] | 30.1% | 1.071 | 0.09 | 1.065 | 1.062 [1.002, 1.135] | 10 |
| javaapi | 50% | 1.070 [1.056, 1.083] | 50.1% | 1.102 | 0.09 | 1.085 | 1.127 [1.060, 1.196] | 20 |
| javaapi | 70% | 1.128 [1.020, 1.247] | 70.2% | 1.196 | 0.09 | 1.155 | 1.097 [0.850, 1.364] | 10 |
| javaapi | 80% | 1.363 [1.199, 1.554] | 80.2% | 1.347 | 0.09 | 1.281 | 1.462 [1.207, 1.762] | 20 |
| javaapi | 90% | 1.696 [1.268, 2.025] | 90.2% | 2.214 | 0.09 | 2.060 | 1.427 [1.071, 1.728] | 10 |


## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| Handler time rises one-for-one with uncounted time (slope 1 +/- 0.1) | slope 1.006 | 1.3e-34 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c20M) | differ by -0.005% | 1.7e-19 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c2M) | differ by -0.012% | 6.7e-17 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c1M) | differ by -0.001% | 9.2e-19 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c500K) | differ by 0.006% | 5.6e-21 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c100K) | differ by 0.108% | 8.5e-22 | **Confirmed** |
| Clock = counters (chase_d64_1024k, c20M) | differ by -0.014% | 6.2e-19 | **Confirmed** |
| Clock = counters (chase_d64_1024k, c500K) | differ by -0.023% | 2.3e-23 | **Confirmed** |
| Clock = counters (chase_d64_1024k, c100K) | differ by 0.133% | 1e-19 | **Confirmed** |
| The ruler costs nothing (chase_d4_1024k) | -0.001% | 4.6e-20 | **Confirmed** |
| The ruler costs nothing (chase_d64_1024k) | 0.001% | 2.5e-18 | **Confirmed** |
| Model predicts the per-sample cost (chase_d64_16k) | 2.4% | 3e-30 | **Confirmed** |
| Model predicts the per-sample cost (chase_d64_128k) | 7.6% | 9.8e-10 | **Confirmed** |
| Model predicts the per-sample cost (chase_d64_262144k) | 2.2% | 2.3e-29 | **Confirmed** |
| Model predicts the per-sample cost (chase_d4_8192k) | -2.1% | 3.8e-24 | **Confirmed** |
| Model predicts the per-sample cost (chase_d64_8192k) | 1.1% | 3.5e-28 | **Confirmed** |
| No blind spot: bcc at 4999 Hz | 0.2% | 8.6e-59 | **Confirmed** |
| No blind spot: bpftrace at 4999 Hz | 0.1% | 4.6e-56 | **Confirmed** |
| No blind spot: perf cpu-clock at 4999 Hz | 3.5% | 2.4e-37 | **Confirmed** |
| nginx: perf_99 costs < 1% throughput | 0.54% | 9.8e-05 | **Confirmed** |
| nginx: bpftrace_99 costs < 1% throughput | 0.28% | 3.6e-08 | **Confirmed** |
| redis: perf_99 costs < 1% throughput | 0.56% | 6.2e-07 | **Confirmed** |
| redis: bpftrace_99 costs < 1% throughput | 0.35% | 6.9e-08 | **Confirmed** |
| postgres: perf_99 costs < 1% throughput | 1.19% | 0.98 | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 0.29% | 9.7e-08 | **Confirmed** |
| goapi: perf_99 costs < 1% throughput | 0.72% | 0.00051 | **Confirmed** |
| goapi: bpftrace_99 costs < 1% throughput | 0.28% | 1.1e-10 | **Confirmed** |
| javaapi: perf_99 costs < 1% throughput | 1.00% | 0.51 | Not confirmed |
| javaapi: bpftrace_99 costs < 1% throughput | 0.64% | 0.052 | Not confirmed |

