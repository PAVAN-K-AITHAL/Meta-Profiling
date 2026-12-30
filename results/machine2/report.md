# Report: machine2

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `nmi` | 1 | 30 | 180 | 0 | 0 |
| `stopwatch` | 1 | 40 | 360 | 0 | 0 |
| `selfsample` | 1 | 20 | 400 | 180 | 60 |
| `rate` | 1 | 180 | 3421 | 1621 | 540 |
| `depth` | 1 | 280 | 840 | 0 | 0 |
| `memory` | 1 | 220 | 660 | 0 | 0 |
| `callgraph` | 1 | 40 | 320 | 0 | 0 |
| `mechanism` | 1 | 20 | 400 | 180 | 60 |
| `heldout` | 1 | 80 | 400 | 0 | 0 |
| `services` | 1 | 300 | 1800 | 0 | 0 |
| `replicate` | 11 | 110 | 770 | 0 | 0 |
| `freqmode` | 1 | 20 | 180 | 0 | 0 |
| `gaps` | 1 | 30 | 362 | 272 | 90 |
| `loadcurve` | 1 | 150 | 450 | 0 | 0 |
| `mitigations` | 11 | 110 | 550 | 0 | 0 |
| `scope` | 1 | 50 | 406 | 6 | 0 |
| `tick` | 11 | 55 | 660 | 0 | 0 |
| `heldout_fp` | 1 | 80 | 400 | 0 | 0 |

Invalid attempts by reason (all are kept in the CSVs):

- `gaps`: 100 x lost samples
- `gaps`: 172 x throttled
- `mechanism`: 180 x ProfilerError
- `rate`: 647 x lost samples
- `rate`: 974 x throttled
- `scope`: 6 x ProfilerError
- `selfsample`: 60 x lost samples
- `selfsample`: 120 x throttled


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `nmi` | slowdown | 0.001% | [-0.002%, 0.003%] | yes | 0.007% | 30 |
| `stopwatch` | slowdown | -0.027% | [-0.140%, 0.084%] | yes | 0.358% | 40 |
| `selfsample` | slowdown | -0.001% | [-0.003%, 0.000%] | yes | 0.004% | 20 |
| `rate` | slowdown | -0.001% | [-0.004%, 0.002%] | yes | 0.021% | 180 |
| `depth` | slowdown | -0.000% | [-0.001%, 0.001%] | yes | 0.007% | 280 |
| `memory` | slowdown | 0.009% | [-0.002%, 0.024%] | yes | 0.099% | 220 |
| `callgraph` | slowdown | -0.000% | [-0.002%, 0.002%] | yes | 0.007% | 40 |
| `mechanism` | slowdown | 0.001% | [-0.006%, 0.007%] | yes | 0.015% | 20 |
| `heldout` | slowdown | 0.080% | [-0.126%, 0.283%] | yes | 0.951% | 80 |
| `services` | goapi throughput | -0.128% | [-0.287%, 0.029%] | yes | 0.362% | 20 |
| `services` | javaapi throughput | 0.084% | [-0.433%, 0.628%] | yes | 1.278% | 20 |
| `services` | nginx throughput | 0.075% | [-0.556%, 0.665%] | yes | 1.428% | 20 |
| `services` | postgres throughput | 0.040% | [-0.130%, 0.209%] | yes | 0.395% | 20 |
| `services` | redis throughput | -0.047% | [-0.202%, 0.107%] | yes | 0.365% | 20 |
| `replicate` | slowdown | -0.001% | [-0.003%, 0.002%] | yes | 0.010% | 110 |
| `freqmode` | slowdown | -0.001% | [-0.004%, 0.003%] | yes | 0.008% | 20 |
| `gaps` | slowdown | 0.003% | [-0.009%, 0.014%] | yes | 0.033% | 30 |
| `mitigations` | slowdown | -0.000% | [-0.002%, 0.002%] | yes | 0.009% | 110 |
| `scope` | goapi throughput | -0.141% | [-0.259%, -0.024%] | **no** | 0.205% | 10 |
| `scope` | javaapi throughput | 0.195% | [-1.157%, 1.458%] | yes | 2.242% | 10 |
| `scope` | nginx throughput | 0.338% | [0.009%, 0.669%] | **no** | 0.575% | 10 |
| `scope` | postgres throughput | 0.178% | [-0.120%, 0.487%] | yes | 0.505% | 10 |
| `scope` | redis throughput | -0.053% | [-0.213%, 0.097%] | yes | 0.272% | 10 |
| `tick` | slowdown | 0.001% | [-0.001%, 0.003%] | yes | 0.006% | 55 |
| `heldout_fp` | slowdown | -0.135% | [-0.304%, 0.021%] | yes | 0.744% | 80 |


## 2. Is the uncounted time really the interrupt handler?

*Uncounted*: cycles missing from every counter on the profiled CPU, per sample. *Handler*: time in perf's NMI handler per sample, by the kernel clock. If the uncounted time is the handler, the handler time rises one-for-one with it as depth and period change (slope 1). Part of the handler runs before the counters stop, so a fixed offset is expected (the intercept).

| Workload | Config | Uncounted (ns/sample) | Handler (ns/sample) | Relative difference | Other NMI handlers (ns/sample) | irq_work per NMI |
|---|---|---|---|---|---|---|
| chase_d4_1024k | c100K_off_traced | 30 [29, 30] | 2,222 [2,219, 2,226] | 7409.70% [7312.67%, 7514.68%] | 119 | 0.00 |
| chase_d4_1024k | c100K_traced | 36 [36, 37] | 4,668 [4,662, 4,674] | 12795.68% [12583.35%, 13025.95%] | 116 | 0.00 |
| chase_d4_1024k | c1M_traced | 23 [22, 24] | 5,254 [5,237, 5,271] | 22910.67% [22243.31%, 23545.42%] | 134 | 0.00 |
| chase_d64_1024k | c100K_off_traced | 30 [29, 31] | 2,213 [2,209, 2,217] | 7271.22% [7104.77%, 7434.46%] | 119 | 0.00 |
| chase_d64_1024k | c100K_traced | 54 [53, 55] | 15,724 [15,720, 15,729] | 28858.42% [28225.50%, 29488.93%] | 114 | 0.00 |
| chase_d64_1024k | c1M_traced | 33 [33, 34] | 16,284 [16,274, 16,295] | 48811.78% [47581.70%, 50006.41%] | 134 | 0.00 |

Slope: **388.805** [368.167, 409.765]; offset: **-5,620 ns** [-6,287, -4,985] per sample, from 15 blocks.

Tracing itself changes the slowdown by 2.267%.


## 3. Do the counters agree with a plain clock?

| Workload | Period | Slowdown by clock | by counters | Difference |
|---|---|---|---|---|
| chase_d4_1024k | c20M | 0.02% [-0.18%, 0.24%] | 0.13% | -0.104% |
| chase_d4_1024k | c2M | 1.08% [0.91%, 1.25%] | 1.18% | -0.106% |
| chase_d4_1024k | c1M | 2.09% [1.95%, 2.22%] | 2.28% | -0.186% |
| chase_d4_1024k | c500K | 4.15% [3.93%, 4.38%] | 4.33% | -0.179% |
| chase_d4_1024k | c100K | 14.38% [14.20%, 14.56%] | 15.02% | -0.643% |
| chase_d64_1024k | c20M | 0.26% [0.11%, 0.41%] | 0.25% | 0.007% |
| chase_d64_1024k | c500K | 9.28% [9.14%, 9.42%] | 9.34% | -0.057% |
| chase_d64_1024k | c100K | 38.66% [38.54%, 38.81%] | 38.96% | -0.291% |

- Slowdown caused by the ruler alone (chase_d4_1024k): -0.07% [-0.30%, 0.16%]
- Slowdown caused by the ruler alone (chase_d64_1024k): 0.00% [-0.14%, 0.13%]

## 4. Cost versus sampling rate, and the model

**alu_d4_1k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,895 | 57.98% [57.48%, 58.69%] | 55.17% [54.67%, 55.89%] | 55.25% | 6.29% | 1.15% | 11,026 | 19 |
| c50K | 43,979 | 23.40% [23.20%, 23.67%] | 22.26% [22.06%, 22.53%] | 23.79% | 1.47% | 0.48% | 11,113 | 23 |
| c100K | 21,995 | 11.77% [11.65%, 11.90%] | 11.19% [11.08%, 11.33%] | 12.19% | 0.65% | 0.27% | 11,175 | 22 |
| c200K | 10,999 | 5.89% [5.84%, 5.96%] | 5.61% [5.56%, 5.67%] | 6.17% | 0.30% | 0.16% | 11,196 | 19 |
| c500K | 4,400 | 2.38% [2.36%, 2.40%] | 2.26% [2.24%, 2.29%] | 2.49% | 0.12% | 0.06% | 11,292 | 21 |
| c1M | 2,200 | 1.21% [1.20%, 1.22%] | 1.15% [1.14%, 1.16%] | 1.25% | 0.06% | 0.00% | 11,502 | 23 |
| c2M | 1,100 | 0.62% [0.61%, 0.63%] | 0.59% [0.58%, 0.60%] | 0.62% | 0.03% | 0.00% | 11,818 | 23 |
| c20M | 110 | 0.06% [0.06%, 0.07%] | 0.06% [0.06%, 0.06%] | 0.06% | 0.00% | 0.00% | 12,014 | 33 |

**branchy_d4_16384k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,918 | 58.48% [58.14%, 58.98%] | 55.48% [55.14%, 55.98%] | 55.25% | 6.78% | 1.18% | 11,090 | 15 |
| c50K | 43,986 | 23.99% [23.91%, 24.07%] | 22.63% [22.55%, 22.70%] | 23.79% | 1.77% | 0.49% | 11,301 | 15 |
| c100K | 21,996 | 12.31% [12.27%, 12.33%] | 11.53% [11.50%, 11.55%] | 12.19% | 0.88% | 0.29% | 11,520 | 15 |
| c200K | 10,999 | 6.50% [6.46%, 6.56%] | 5.97% [5.93%, 6.03%] | 6.17% | 0.57% | 0.16% | 11,923 | 16 |
| c500K | 4,400 | 2.85% [2.84%, 2.86%] | 2.61% [2.60%, 2.62%] | 2.49% | 0.25% | 0.06% | 13,037 | 17 |
| c1M | 2,200 | 1.51% [1.50%, 1.51%] | 1.38% [1.37%, 1.39%] | 1.25% | 0.13% | 0.00% | 13,788 | 18 |
| c2M | 1,100 | 0.78% [0.77%, 0.78%] | 0.71% [0.71%, 0.72%] | 0.62% | 0.06% | 0.00% | 14,239 | 19 |
| c20M | 110 | 0.19% [0.18%, 0.19%] | 0.18% [0.17%, 0.19%] | 0.06% | 0.01% | 0.00% | 35,982 | 170 |

**chase_d4_1024k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,751 | 61.00% [60.72%, 61.46%] | 56.45% [56.15%, 56.93%] | 55.25% | 10.51% | 1.16% | 11,271 | 45 |
| c50K | 43,956 | 26.88% [26.76%, 27.05%] | 23.42% [23.30%, 23.60%] | 23.79% | 4.53% | 0.48% | 11,674 | 49 |
| c100K | 21,986 | 15.08% [15.01%, 15.16%] | 12.09% [12.02%, 12.18%] | 12.19% | 3.42% | 0.27% | 12,035 | 60 |
| c200K | 10,997 | 9.04% [9.00%, 9.08%] | 6.39% [6.35%, 6.44%] | 6.17% | 2.84% | 0.16% | 12,737 | 51 |
| c500K | 4,400 | 4.34% [4.31%, 4.36%] | 2.73% [2.71%, 2.75%] | 2.49% | 1.66% | 0.06% | 13,616 | 34 |
| c1M | 2,200 | 2.28% [2.25%, 2.30%] | 1.38% [1.37%, 1.39%] | 1.25% | 0.91% | 0.00% | 13,781 | 41 |
| c2M | 1,100 | 1.18% [1.16%, 1.20%] | 0.70% [0.69%, 0.71%] | 0.62% | 0.49% | 0.00% | 13,964 | 47 |
| c20M | 110 | 0.13% [0.12%, 0.13%] | 0.07% [0.07%, 0.07%] | 0.06% | 0.06% | 0.00% | 14,362 | 53 |

**chase_d4_128k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,854 | 60.20% [59.84%, 60.78%] | 55.95% [55.61%, 56.50%] | 55.25% | 9.71% | 1.15% | 11,178 | 26 |
| c50K | 43,971 | 24.39% [24.19%, 24.69%] | 22.55% [22.41%, 22.76%] | 23.79% | 2.39% | 0.48% | 11,249 | 31 |
| c100K | 21,992 | 12.26% [12.16%, 12.41%] | 11.33% [11.26%, 11.44%] | 12.19% | 1.05% | 0.27% | 11,302 | 33 |
| c200K | 10,998 | 6.17% [6.11%, 6.25%] | 5.70% [5.66%, 5.75%] | 6.17% | 0.50% | 0.16% | 11,363 | 31 |
| c500K | 4,400 | 2.50% [2.48%, 2.53%] | 2.31% [2.29%, 2.33%] | 2.49% | 0.20% | 0.06% | 11,511 | 30 |
| c1M | 2,200 | 1.28% [1.26%, 1.29%] | 1.18% [1.17%, 1.19%] | 1.25% | 0.10% | 0.00% | 11,740 | 32 |
| c2M | 1,100 | 0.66% [0.65%, 0.67%] | 0.61% [0.60%, 0.61%] | 0.62% | 0.05% | 0.00% | 12,115 | 38 |
| c20M | 110 | 0.07% [0.07%, 0.07%] | 0.06% [0.06%, 0.06%] | 0.06% | 0.01% | 0.00% | 12,786 | 57 |

**chase_d4_16k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,873 | 58.64% [58.31%, 59.14%] | 55.21% [54.89%, 55.70%] | 55.25% | 7.68% | 1.15% | 11,032 | 23 |
| c50K | 43,975 | 23.57% [23.44%, 23.78%] | 22.18% [22.06%, 22.38%] | 23.79% | 1.79% | 0.48% | 11,070 | 28 |
| c100K | 21,993 | 11.83% [11.77%, 11.93%] | 11.14% [11.08%, 11.24%] | 12.19% | 0.78% | 0.27% | 11,114 | 29 |
| c200K | 10,999 | 5.94% [5.91%, 6.00%] | 5.59% [5.56%, 5.64%] | 6.17% | 0.38% | 0.15% | 11,162 | 19 |
| c500K | 4,400 | 2.42% [2.40%, 2.44%] | 2.27% [2.26%, 2.29%] | 2.49% | 0.15% | 0.06% | 11,330 | 19 |
| c1M | 2,200 | 1.23% [1.22%, 1.24%] | 1.16% [1.15%, 1.17%] | 1.25% | 0.08% | 0.00% | 11,545 | 21 |
| c2M | 1,100 | 0.64% [0.63%, 0.64%] | 0.60% [0.59%, 0.60%] | 0.62% | 0.04% | 0.00% | 11,888 | 28 |
| c20M | 110 | 0.07% [0.07%, 0.08%] | 0.07% [0.06%, 0.08%] | 0.06% | 0.00% | 0.00% | 13,478 | 50 |

**chase_d4_262144k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c20K | 109,534 | 57.51% [57.07%, 58.09%] | 55.84% [55.44%, 56.37%] | 55.25% | 3.82% | 1.16% | 11,131 | 84 |
| c50K | 43,927 | 24.68% [24.55%, 24.88%] | 22.87% [22.74%, 23.07%] | 23.79% | 2.36% | 0.48% | 11,372 | 81 |
| c100K | 21,975 | 12.84% [12.75%, 12.95%] | 11.80% [11.71%, 11.91%] | 12.19% | 1.19% | 0.28% | 11,700 | 110 |
| c200K | 10,996 | 6.67% [6.62%, 6.72%] | 6.00% [5.95%, 6.06%] | 6.17% | 0.71% | 0.16% | 11,939 | 65 |
| c500K | 4,399 | 3.00% [2.97%, 3.02%] | 2.55% [2.53%, 2.58%] | 2.49% | 0.46% | 0.06% | 12,706 | 63 |
| c1M | 2,200 | 1.67% [1.64%, 1.69%] | 1.37% [1.35%, 1.40%] | 1.25% | 0.30% | 0.00% | 13,649 | 71 |
| c2M | 1,100 | 0.88% [0.86%, 0.91%] | 0.72% [0.70%, 0.74%] | 0.62% | 0.16% | 0.00% | 14,400 | 78 |
| c20M | 110 | 0.13% [0.12%, 0.15%] | 0.11% [0.09%, 0.13%] | 0.06% | 0.02% | 0.00% | 21,870 | 134 |

**Fitted model** (cycles per sample)

- k = -17,515 + 29,983 g, x = -43 + 63 g + 1.0 per frame, g = c / (c + 1,000)
- Covariate chosen by leave-one-program-out error: none 12.5%, L1-dcache-load-misses (AMD mapping) 13.2%, cache-references (AMD mapping) 12.8%, branch misses 13.1%
- Events per 1,000 cycles without a profiler:
  - alu_d4_1k: L1-dcache-load-misses (AMD mapping) 0.00172, cache-references (AMD mapping) 0.0783, branch misses 0.116
  - branchy_d4_16384k: L1-dcache-load-misses (AMD mapping) 13.2, cache-references (AMD mapping) 26.5, branch misses 23.3
  - chase_d120_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d16_1024k: L1-dcache-load-misses (AMD mapping) 31.2, cache-references (AMD mapping) 47.5, branch misses 0.0929
  - chase_d1_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d32_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d4_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.0911
  - chase_d4_128k: L1-dcache-load-misses (AMD mapping) 69, cache-references (AMD mapping) 135, branch misses 0.163
  - chase_d4_16k: L1-dcache-load-misses (AMD mapping) 0.0447, cache-references (AMD mapping) 0.123, branch misses 0.27
  - chase_d4_262144k: L1-dcache-load-misses (AMD mapping) 3.89, cache-references (AMD mapping) 14, branch misses 0.0851
  - chase_d64_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.6, branch misses 0.0902
  - chase_d8_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107
  - chase_d96_1024k: L1-dcache-load-misses (AMD mapping) 31.1, cache-references (AMD mapping) 47.5, branch misses 0.107

**Leave-one-program-out prediction error.** Each program is predicted by a model fitted without it. Decision rule: the proposed model's mean error is at most 10% and lower than every rival's.

| Model | Mean relative error | Mean absolute error (points) | Worst program |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 14.6% | 3.37 | 79.8% |
| constant per-sample cost | 28.4% | 6.38 | 76.8% |
| linear in requested rate | 5.7% | 0.73 | 8.7% |
| power law | 7.4% | 0.95 | 30.5% |
|   with none only | 12.5% | 3.02 | 79.8% |
|   with L1D replacements only | 13.2% | 3.34 | 79.0% |
|   with L2 misses (L3 references) only | 12.8% | 3.34 | 79.0% |
|   with branch misses only | 13.1% | 3.58 | 79.6% |

Decision rule: **NOT met**.

**Leave-one-family-out prediction error (exploratory).** 13 programs, but only 6 families: programs that differ only in stack depth run the same loop on the same memory, so above, a program left out still has its twins in the training set. Here the whole family is left out.

| Model | Mean relative error | Mean absolute error (points) | Worst family |
|---|---|---|---|
| proposed (covariate chosen inside each fold) | 15.2% | 3.41 | 28.3% |
| constant per-sample cost | 27.5% | 6.05 | 33.2% |
| linear in requested rate | 43.5% | 15.74 | 137.2% |
| power law | 241584.3% | 130437.72 | 845531.1% |

| Family left out | Cells | Error | Cells at depths the others cover | Their error |
|---|---|---|---|---|
| alu_1k | 7 | 8.5% | 7 | 8.5% |
| branchy_16384k | 7 | 7.9% | 7 | 7.9% |
| chase_1024k | 14 | 28.3% | 7 | 9.7% |
| chase_128k | 7 | 19.6% | 7 | 19.6% |
| chase_16k | 7 | 8.6% | 7 | 8.6% |
| chase_262144k | 7 | 5.3% | 7 | 5.3% |

If the remaining families all have one stack depth, the cost per frame cannot be estimated from them; the last column leaves out the depths they do not cover.

**How well the data fix the parameters (exploratory).** 400 bootstrap samples of blocks, refitted each time with the chosen covariate. h and r0 are searched on a grid, so their intervals are grid points.

| Parameter | Estimate | 95% interval |
|---|---|---|
| k0 | -17,515 | [-26,931, 11,823] |
| k1 | 29,983 | [6,992, 39,386] |
| x0 | -42.6 | [-65.3, 18.2] |
| x1 | 62.6 | [23.9, 85.6] |
| m | 0.963 | [0.909, 1.05] |
| h | 1,000 | [750, 10,000,000] |
| r0 | 1 | [1, 1] |

Correlations between the estimates (h and r0 as logarithms; n/a: never moved). Near +1 or -1, only the combination of two parameters is known, not each one.

|  | k0 | k1 | x0 | x1 | m | h | r0 |
|---|---|---|---|---|---|---|---|
| k0 | 1.00 | -1.00 | 0.99 | -0.97 | 0.09 | 0.94 | n/a |
| k1 | -1.00 | 1.00 | -0.98 | 0.98 | -0.09 | -0.90 | n/a |
| x0 | 0.99 | -0.98 | 1.00 | -0.98 | 0.10 | 0.94 | n/a |
| x1 | -0.97 | 0.98 | -0.98 | 1.00 | -0.11 | -0.86 | n/a |
| m | 0.09 | -0.09 | 0.10 | -0.11 | 1.00 | 0.08 | n/a |
| h | 0.94 | -0.90 | 0.94 | -0.86 | 0.08 | 1.00 | n/a |
| r0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |


## 5. Is the cliff the profiler sampling itself?

`cycles` also counts the profiler's kernel work; `cycles:u` does not. If that is the cause, only `cycles` runs away at short periods. k and x come from the `cycles` runs; the `cycles:u` column is a prediction.

| Period | CPU taken, cycles | CPU taken, cycles:u | cycles:u predicted | Profiler core, cycles | Profiler core, cycles:u |
|---|---|---|---|---|---|
| 20,000 | 57.05% [55.83%, 58.43%] | 36.24% [35.75%, 36.75%] | 36.35% | 1.18% | 0.76% |
| 50,000 | 22.80% [22.30%, 23.33%] | 18.55% [18.23%, 18.90%] | 18.58% | 0.48% | 0.41% |
| 100,000 | 11.46% [11.20%, 11.72%] | 10.24% [10.03%, 10.45%] | 10.28% | 0.28% | 0.27% |


## 6. Cost per stack frame

- Compact frames (pad 0 B): x = 67 + **0.4 cycles per frame**
- Spread-out frames (pad 512 B): x = 66 + **0.4 cycles per frame**

| Pad (B) | Depth | Slowdown | k | x | Uncounted share |
|---|---|---|---|---|---|
| 0 | 1 | 13.84% [13.79%, 13.89%] | 10,779 | 55 | 0.5% |
| 0 | 8 | 16.66% [16.59%, 16.75%] | 13,631 | 68 | 0.5% |
| 0 | 16 | 19.88% [19.86%, 19.90%] | 16,847 | 85 | 0.5% |
| 0 | 32 | 26.26% [26.17%, 26.36%] | 23,324 | 86 | 0.4% |
| 0 | 64 | 39.15% [39.08%, 39.24%] | 36,441 | 90 | 0.2% |
| 0 | 96 | 51.78% [51.73%, 51.84%] | 49,280 | 102 | 0.2% |
| 0 | 120 | 61.34% [61.25%, 61.44%] | 59,029 | 113 | 0.2% |
| 512 | 1 | 13.98% [13.87%, 14.11%] | 10,942 | 53 | 0.5% |
| 512 | 8 | 16.72% [16.64%, 16.82%] | 13,683 | 65 | 0.5% |
| 512 | 16 | 19.91% [19.85%, 20.03%] | 16,869 | 85 | 0.5% |
| 512 | 32 | 26.26% [26.21%, 26.29%] | 23,261 | 87 | 0.4% |
| 512 | 64 | 39.24% [39.16%, 39.33%] | 36,417 | 89 | 0.2% |
| 512 | 96 | 51.87% [51.81%, 51.90%] | 49,262 | 100 | 0.2% |
| 512 | 120 | 61.42% [61.36%, 61.47%] | 58,992 | 111 | 0.2% |


## 7. Does the working set matter?

Per-sample cost does depend on the working set: a program that evicts the handler from the caches makes each sample dearer. The question is whether the model's covariate captures it, for working sets it was not fitted on.

| Workload | Slowdown | Cycles per sample | Predicted | Measured vs predicted | Cost vs 1 MB | IPC loss |
|---|---|---|---|---|---|---|
| chase_d4_1024k (fitted) | 15.11% [14.99%, 15.25%] | 12,165 | 12,194 | -0.24% [-1.22%, 1.03%] | 0.00% [-0.99%, 1.27%] | 3.37% |
| chase_d4_128k (fitted) | 12.34% [12.18%, 12.54%] | 11,437 | 12,194 | -6.21% [-7.63%, -4.48%] | -5.99% [-7.41%, -4.25%] | 1.03% |
| chase_d4_16k (fitted) | 11.98% [11.80%, 12.18%] | 11,264 | 12,194 | -7.63% [-9.12%, -6.02%] | -7.41% [-8.90%, -5.79%] | 0.81% |
| chase_d4_262144k (fitted) | 12.88% [12.76%, 13.05%] | 11,848 | 12,194 | -2.84% [-3.90%, -1.39%] | -2.61% [-3.68%, -1.16%] | 1.20% |
| chase_d4_8192k | 14.53% [14.47%, 14.58%] | 11,977 | 12,194 | -1.78% [-1.94%, -1.63%] | -1.55% [-1.71%, -1.40%] | 2.93% |
| chase_d64_1024k (fitted) | 39.14% [39.03%, 39.28%] | 36,520 | 12,252 | 198.08% [197.16%, 199.22%] | -0.00% [-0.31%, 0.38%] | 4.19% |
| chase_d64_128k | 36.85% [36.68%, 37.02%] | 35,859 | 12,252 | 192.68% [191.53%, 193.96%] | -1.81% [-2.20%, -1.38%] | 1.58% |
| chase_d64_16k | 36.34% [36.29%, 36.40%] | 35,504 | 12,252 | 189.79% [189.45%, 190.09%] | -2.78% [-2.90%, -2.68%] | 1.35% |
| chase_d64_262144k | 37.28% [37.21%, 37.37%] | 36,189 | 12,252 | 195.37% [194.73%, 196.28%] | -0.91% [-1.12%, -0.60%] | 1.78% |
| chase_d64_8192k | 40.45% [40.30%, 40.62%] | 36,465 | 12,252 | 197.64% [196.41%, 198.98%] | -0.15% [-0.56%, 0.30%] | 6.36% |
| syscall_d4_1k | 13.63% [13.42%, 13.87%] | 13,517 | 12,194 | 10.85% [9.42%, 12.55%] | 11.11% [9.67%, 12.82%] | 0.88% |


## 8. Unwinding methods

*Skipped on this machine: `callgraph`, `c100K_lbr`: this CPU cannot record call stacks from the last branch record (LBR).*

*Skipped on this machine: `callgraph`, `c2M_lbr`: this CPU cannot record call stacks from the last branch record (LBR).*

| Workload | Period | Mode | Slowdown | Profiler's own core | Uncounted share |
|---|---|---|---|---|---|
| chase_d4_1024k | 100,000 | dwarf | 19.90% [19.24%, 20.57%] | 15.73% | 0.3% |
| chase_d4_1024k | 100,000 | fp | 15.03% [14.99%, 15.06%] | 0.27% | 0.4% |
| chase_d4_1024k | 100,000 | off | 9.07% [9.04%, 9.11%] | 0.11% | 0.7% |
| chase_d4_1024k | 2,000,000 | dwarf | 1.43% [1.39%, 1.47%] | 0.83% | 0.2% |
| chase_d4_1024k | 2,000,000 | fp | 1.16% [1.15%, 1.17%] | 0.00% | 0.3% |
| chase_d4_1024k | 2,000,000 | off | 0.74% [0.74%, 0.75%] | 0.00% | 0.5% |
| chase_d64_1024k | 100,000 | dwarf | 19.85% [19.08%, 20.66%] | 15.60% | 0.3% |
| chase_d64_1024k | 100,000 | fp | 39.12% [39.10%, 39.15%] | 1.18% | 0.2% |
| chase_d64_1024k | 100,000 | off | 9.11% [9.08%, 9.14%] | 0.11% | 0.7% |
| chase_d64_1024k | 2,000,000 | dwarf | 1.44% [1.39%, 1.50%] | 0.83% | 0.3% |
| chase_d64_1024k | 2,000,000 | fp | 2.44% [2.43%, 2.45%] | 0.06% | 0.2% |
| chase_d64_1024k | 2,000,000 | off | 0.74% [0.74%, 0.75%] | 0.00% | 0.5% |


## 9. Timer-driven and eBPF profilers

| Profiler | Hz | Slowdown | Cycles per sample | Uncounted share | Own core |
|---|---|---|---|---|---|
| bpftrace | 99 | 0.196% [0.190%, 0.202%] | 22,274 | 2% [2%, 2%] | 0.010% |
| perf cpu-clock | 99 | 1.555% [1.547%, 1.561%] | 314,960 | 49% [49%, 49%] | 0.001% |
| perf cycles | 99 | 2.452% [2.443%, 2.461%] | 505,495 | 53% [53%, 53%] | 0.001% |
| bpftrace | 999 | 2.571% [2.481%, 2.652%] | 22,312 | 7% [7%, 8%] | 0.010% |
| perf cpu-clock | 999 | 2.652% [2.635%, 2.670%] | 47,261 | 33% [32%, 33%] | 0.001% |
| perf cycles | 999 | 3.596% [3.582%, 3.611%] | 66,868 | 39% [39%, 39%] | 0.001% |
| bpftrace | 4999 | 7.332% [7.087%, 7.548%] | 18,396 | 2% [2%, 3%] | 0.011% |
| perf cpu-clock | 4999 | 7.019% [6.979%, 7.071%] | 23,186 | 13% [13%, 13%] | 0.111% |
| perf cycles | 4999 | 8.321% [8.298%, 8.345%] | 28,301 | 19% [19%, 19%] | 0.111% |


## 10. The 1M/500K inversion and the uncore clock

*Not run yet: `uncore`.*

## 11. Predicting programs the model never saw

| Program | Period | Stack depth (frames) | Slowdown | CPU taken | Predicted | Error (points) | Relative error |
|---|---|---|---|---|---|---|---|
| json | 100,000 | 0.0 | 11.71% [11.25%, 12.23%] | 10.17% [10.14%, 10.21%] | 12.19% | 2.01% | 19.8% |
| json | 500,000 | 0.0 | 2.05% [1.63%, 2.46%] | 2.13% [2.12%, 2.14%] | 2.49% | 0.35% | 16.5% |
| json | 2,000,000 | 0.0 | 0.61% [0.13%, 1.12%] | 0.52% [0.51%, 0.53%] | 0.62% | 0.10% | 19.4% |
| sort | 100,000 | 1.3 | 11.73% [11.56%, 11.95%] | 10.80% [10.65%, 11.00%] | 12.19% | 1.39% | 12.8% |
| sort | 500,000 | 1.3 | 2.61% [2.54%, 2.67%] | 2.35% [2.25%, 2.45%] | 2.49% | 0.13% | 5.6% |
| sort | 2,000,000 | 1.2 | 0.72% [0.60%, 0.84%] | 0.58% [0.49%, 0.68%] | 0.62% | 0.04% | 6.8% |
| sqlite | 100,000 | 0.0 | 11.03% [10.58%, 11.48%] | 9.66% [9.61%, 9.68%] | 12.19% | 2.53% | 26.2% |
| sqlite | 500,000 | 0.0 | 2.47% [1.79%, 3.15%] | 2.11% [2.11%, 2.12%] | 2.49% | 0.37% | 17.5% |
| sqlite | 2,000,000 | 0.0 | 1.19% [0.41%, 2.14%] | 0.46% [0.45%, 0.47%] | 0.62% | 0.16% | 34.8% |
| xz_long | 100,000 | 0.0 | 11.44% [11.31%, 11.58%] | 9.49% [9.41%, 9.56%] | 12.19% | 2.70% | 28.5% |
| xz_long | 500,000 | 0.0 | 3.06% [2.93%, 3.20%] | 2.18% [2.14%, 2.21%] | 2.49% | 0.31% | 14.2% |
| xz_long | 2,000,000 | 0.0 | 0.91% [0.78%, 1.03%] | 0.51% [0.50%, 0.53%] | 0.62% | 0.11% | 21.3% |

Prediction error, weighted by size: **20.0%** (total error / total CPU taken). Mean error: 0.85% points; unweighted mean relative error: 18.6%, dominated by the cells with the least CPU taken. *Slowdown* also includes cache pollution, which the model does not predict. These programs are built without frame pointers, so perf records only a few frames: they test the per-sample cost, not the cost per frame.

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode (2.166% of each CPU, section 14; exploratory).

| Service | Profiler | Throughput loss | Predicted | Predicted + fixed | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 2.13% [1.66%, 2.63%] | 0.06% | 2.22% | 2.60% [2.16%, 3.08%] | 1.092 [0.938, 1.312] | 1.189 [1.044, 1.349] |
| nginx | perf_999 | 3.91% [3.62%, 4.21%] | 0.57% | 2.74% | 4.55% [4.23%, 4.87%] | 1.134 [0.986, 1.300] | 1.208 [1.066, 1.373] |
| nginx | perf_4999 | 13.23% [12.87%, 13.54%] | 2.84% | 5.01% | 16.51% [15.97%, 16.89%] | 1.828 [1.553, 2.168] | 2.046 [1.810, 2.384] |
| nginx | bpftrace_99 | 1.75% [1.22%, 2.22%] | n/a | n/a | 1.85% [1.25%, 2.44%] | 1.071 [0.918, 1.265] | 1.065 [0.942, 1.193] |
| redis | perf_99 | 1.94% [1.73%, 2.16%] | 0.06% | 2.22% | 2.16% [1.95%, 2.38%] | 1.051 [1.046, 1.055] | 1.020 [0.935, 1.102] |
| redis | perf_999 | 4.57% [4.33%, 4.83%] | 0.57% | 2.74% | 5.14% [4.91%, 5.37%] | 1.140 [1.133, 1.147] | 1.326 [1.171, 1.503] |
| redis | perf_4999 | 15.51% [15.32%, 15.75%] | 2.84% | 5.01% | 19.43% [19.20%, 19.71%] | 2.634 [2.529, 2.736] | 4.651 [3.977, 5.376] |
| redis | bpftrace_99 | 0.45% [0.29%, 0.62%] | n/a | n/a | 0.57% [0.40%, 0.75%] | 1.012 [1.007, 1.016] | 1.002 [0.908, 1.108] |
| postgres | perf_99 | 2.78% [2.66%, 2.89%] | 0.06% | 2.22% | 3.04% [2.91%, 3.17%] | 1.066 [1.059, 1.072] | 1.050 [1.011, 1.088] |
| postgres | perf_999 | 4.02% [3.82%, 4.22%] | 0.57% | 2.73% | 4.46% [4.27%, 4.65%] | 1.110 [1.103, 1.118] | 1.091 [1.055, 1.123] |
| postgres | perf_4999 | 8.80% [8.66%, 8.94%] | 2.82% | 4.99% | 10.05% [9.88%, 10.23%] | 1.341 [1.328, 1.356] | 1.308 [1.261, 1.355] |
| postgres | bpftrace_99 | 1.05% [0.57%, 1.66%] | n/a | n/a | 1.08% [0.59%, 1.68%] | 1.015 [1.004, 1.028] | 1.003 [0.970, 1.037] |
| goapi | perf_99 | 1.97% [1.80%, 2.15%] | 0.06% | 2.22% | 2.00% [1.84%, 2.17%] | 1.043 [1.038, 1.048] | 1.087 [1.046, 1.125] |
| goapi | perf_999 | 3.19% [3.05%, 3.33%] | 0.57% | 2.73% | 3.26% [3.12%, 3.41%] | 1.086 [1.079, 1.095] | 1.153 [1.087, 1.219] |
| goapi | perf_4999 | 7.70% [7.57%, 7.82%] | 2.83% | 4.99% | 8.27% [8.12%, 8.42%] | 1.258 [1.247, 1.270] | 1.358 [1.308, 1.408] |
| goapi | bpftrace_99 | 0.19% [0.01%, 0.34%] | n/a | n/a | 0.19% [0.04%, 0.33%] | 1.003 [0.995, 1.010] | 1.038 [0.975, 1.104] |
| javaapi | perf_99 | 1.77% [1.38%, 2.12%] | 0.06% | 2.22% | 1.93% [1.29%, 2.56%] | 1.061 [1.045, 1.082] | 1.274 [1.145, 1.431] |
| javaapi | perf_999 | 2.95% [2.55%, 3.23%] | 0.57% | 2.73% | 3.05% [2.46%, 3.42%] | 1.103 [1.093, 1.117] | 1.331 [1.219, 1.473] |
| javaapi | perf_4999 | 7.15% [6.69%, 7.69%] | 2.83% | 4.99% | 7.72% [6.97%, 8.63%] | 1.333 [1.259, 1.449] | 2.654 [1.560, 4.259] |
| javaapi | bpftrace_99 | 0.32% [-0.18%, 0.80%] | n/a | n/a | 0.33% [-0.42%, 1.10%] | 1.013 [1.003, 1.029] | 1.242 [1.074, 1.475] |

**Where the throughput goes.** Shares of the service CPUs at saturation, from counters on those CPUs in every run. *Slower service code*: user cycles beyond what the work needed without a profiler. *Extra kernel work*: kernel cycles the counters saw, the interrupt handler's counted part included. *Uncounted*: cycles no counter saw, mostly the handler's blind spot (idle time would land here too). The three add up to the loss in the first column. The model predicts the handler's time (kernel + uncounted) but not slower service code. *Instructions per request*: if this rises, the service did more work rather than the same work more slowly.

| Service | Profiler | Throughput loss | Slower service code | Extra kernel work | Uncounted | Predicted | IPC loss | Instructions per request |
|---|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 2.13% [1.66%, 2.63%] | 24.89% [6.41%, 57.01%] | 113.26% [29.33%, 258.59%] | -136.03% [-313.52%, -33.79%] | 0.06% | 0.16% [-0.29%, 0.62%] | 147.28% [36.91%, 340.87%] |
| nginx | perf_999 | 3.91% [3.62%, 4.21%] | 24.51% [6.41%, 55.94%] | 115.34% [31.24%, 261.22%] | -135.93% [-313.19%, -33.87%] | 0.57% | 0.65% [0.28%, 1.01%] | 146.22% [36.86%, 337.70%] |
| nginx | perf_4999 | 13.23% [12.87%, 13.54%] | 23.56% [6.60%, 53.03%] | 127.28% [41.37%, 276.58%] | -137.61% [-316.43%, -34.61%] | 2.84% | 3.14% [2.70%, 3.55%] | 148.94% [38.44%, 342.61%] |
| nginx | bpftrace_99 | 1.75% [1.22%, 2.22%] | 13.48% [2.94%, 30.45%] | 59.09% [12.99%, 132.75%] | -70.82% [-161.35%, -14.13%] | n/a | 0.80% [0.23%, 1.39%] | 77.54% [15.58%, 177.71%] |
| redis | perf_99 | 1.94% [1.73%, 2.16%] | 8.17% [0.06%, 24.24%] | 77.03% [1.03%, 228.75%] | -83.27% [-250.95%, 0.70%] | 0.06% | -0.66% [-3.03%, 0.83%] | 25.16% [0.44%, 73.38%] |
| redis | perf_999 | 4.57% [4.33%, 4.83%] | 8.25% [0.24%, 24.13%] | 79.96% [3.65%, 232.29%] | -83.64% [-251.83%, 0.58%] | 0.57% | 0.25% [-2.18%, 1.75%] | 25.97% [1.12%, 74.47%] |
| redis | perf_4999 | 15.51% [15.32%, 15.75%] | 8.24% [0.72%, 23.15%] | 91.50% [14.46%, 245.30%] | -84.24% [-252.90%, 0.22%] | 2.84% | 2.38% [0.04%, 3.83%] | 29.71% [4.13%, 79.62%] |
| redis | bpftrace_99 | 0.45% [0.29%, 0.62%] | 7.81% [-0.48%, 24.02%] | 75.52% [-2.98%, 229.25%] | -82.88% [-252.84%, 3.97%] | n/a | -0.97% [-3.32%, 0.38%] | 21.56% [-4.37%, 70.06%] |
| postgres | perf_99 | 2.78% [2.66%, 2.89%] | 3.08% [0.28%, 8.59%] | 3.55% [1.38%, 7.82%] | -3.86% [-13.54%, 1.01%] | 0.06% | 0.73% [0.56%, 0.90%] | 4.94% [-0.19%, 15.09%] |
| postgres | perf_999 | 4.02% [3.82%, 4.22%] | 3.36% [0.55%, 8.84%] | 4.54% [2.32%, 8.90%] | -3.88% [-13.56%, 0.99%] | 0.57% | 1.25% [1.02%, 1.48%] | 4.96% [-0.15%, 15.11%] |
| postgres | perf_4999 | 8.80% [8.66%, 8.94%] | 3.83% [1.14%, 9.08%] | 8.74% [6.46%, 13.24%] | -3.77% [-13.42%, 1.08%] | 2.82% | 2.45% [2.25%, 2.66%] | 4.88% [-0.21%, 14.97%] |
| postgres | bpftrace_99 | 1.05% [0.57%, 1.66%] | 0.46% [-5.28%, 7.61%] | 0.44% [-3.89%, 5.87%] | 0.15% [-12.10%, 10.00%] | n/a | 0.91% [0.39%, 1.53%] | 0.04% [-10.05%, 12.72%] |
| goapi | perf_99 | 1.97% [1.80%, 2.15%] | 9.60% [0.16%, 20.64%] | 4.38% [1.09%, 8.28%] | -12.00% [-26.94%, 0.79%] | 0.06% | 0.19% [0.13%, 0.26%] | 12.92% [0.07%, 27.99%] |
| goapi | perf_999 | 3.19% [3.05%, 3.33%] | 9.70% [0.36%, 20.59%] | 5.53% [2.09%, 9.61%] | -12.04% [-26.97%, 0.78%] | 0.57% | 0.40% [0.34%, 0.47%] | 13.00% [0.14%, 28.09%] |
| goapi | perf_4999 | 7.70% [7.57%, 7.82%] | 9.71% [0.73%, 20.17%] | 9.99% [6.18%, 14.51%] | -12.00% [-26.96%, 0.85%] | 2.83% | 0.95% [0.89%, 1.03%] | 13.02% [0.14%, 28.11%] |
| goapi | bpftrace_99 | 0.19% [0.01%, 0.34%] | 3.29% [-6.50%, 15.78%] | 1.21% [-2.12%, 5.45%] | -4.31% [-21.06%, 8.80%] | n/a | 0.12% [0.07%, 0.17%] | 4.30% [-8.82%, 21.05%] |
| javaapi | perf_99 | 1.77% [1.38%, 2.12%] | 12.82% [-0.07%, 25.99%] | 2.97% [0.96%, 5.06%] | -14.01% [-28.92%, 0.85%] | 0.06% | 0.08% [-0.18%, 0.32%] | 14.98% [-0.18%, 30.32%] |
| javaapi | perf_999 | 2.95% [2.55%, 3.23%] | 12.75% [0.12%, 25.63%] | 4.22% [2.13%, 6.41%] | -14.02% [-28.92%, 0.81%] | 0.57% | 0.17% [-0.08%, 0.35%] | 14.95% [-0.14%, 30.22%] |
| javaapi | perf_4999 | 7.15% [6.69%, 7.69%] | 12.81% [0.65%, 25.29%] | 8.25% [5.70%, 10.96%] | -13.90% [-28.78%, 0.93%] | 2.83% | 0.67% [0.38%, 1.01%] | 15.12% [0.00%, 30.40%] |
| javaapi | bpftrace_99 | 0.32% [-0.18%, 0.80%] | 5.55% [-9.70%, 22.98%] | 0.97% [-1.23%, 3.48%] | -6.20% [-26.12%, 11.25%] | n/a | 0.06% [-0.29%, 0.44%] | 6.36% [-11.21%, 26.41%] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose capacity shrinks by the measured throughput loss. *True load*: the offered rate over the mean saturated throughput of the unprofiled runs. The nominal load divides by one calibration run instead, which can be off. *M/M/c* assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation (exploratory): it uses the squared coefficient of variation (SCV) of the service time, estimated from unprofiled latencies at the lowest load.

| Service | Load | Measured ratio | True load | M/M/c | Service-time SCV | M/G/c |
|---|---|---|---|---|---|---|
| nginx | 50% | 1.227 [1.204, 1.251] | 50.4% | 1.298 | 0.56 | 1.272 |
| nginx | 80% | 3.162 [2.877, 3.466] | 80.7% | 2.964 | 0.56 | 2.800 |
| redis | 50% | 1.066 [1.061, 1.071] | 50.0% | 1.449 | 0.81 | 1.436 |
| redis | 80% | 3.240 [2.951, 3.536] | 80.0% | 4.434 | 0.81 | 4.368 |
| postgres | 50% | 1.067 [1.061, 1.073] | 49.5% | 1.173 | 0.32 | 1.152 |
| postgres | 80% | 1.338 [1.322, 1.357] | 79.2% | 1.662 | 0.32 | 1.571 |
| goapi | 50% | 1.105 [1.094, 1.116] | 50.0% | 1.150 | 0.22 | 1.128 |
| goapi | 80% | 1.474 [1.438, 1.511] | 80.0% | 1.569 | 0.22 | 1.479 |
| javaapi | 50% | 1.108 [1.089, 1.131] | 50.0% | 1.138 | 0.13 | 1.115 |
| javaapi | 80% | 2.410 [1.364, 4.063] | 80.0% | 1.503 | 0.13 | 1.411 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 98% | 1.43% | 18 |
| redis | 106% | 0.36% | 2 |
| postgres | 102% | 0.40% | 2 |
| goapi | 99% | 0.36% | 2 |
| javaapi | 100% | 1.28% | 14 |


## 13. Across reboots, without mitigations, and without GHES

*default*: as shipped. *mitigations-off*: CPU security mitigations disabled. *ghes-off*: the platform GHES NMI handler disabled (`ghes.disable=1`). It polls for hardware errors reported by the platform, and on our server it runs on every NMI, adding 1.5-2 us per sample.

| Workload | Config | Boot variant | Boots | Slowdown | k | x |
|---|---|---|---|---|---|---|
| chase_d4_1024k | attach | default | 6 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d4_1024k | attach | mitigations-off | 5 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d4_1024k | c100K | default | 6 | 14.95% [14.90%, 15.01%] | 11,846 | 47 |
| chase_d4_1024k | c100K | mitigations-off | 5 | 9.26% [9.21%, 9.32%] | 6,050 | 106 |
| chase_d4_1024k | c100K_off | default | 6 | 9.00% [8.95%, 9.05%] | 6,423 | 37 |
| chase_d4_1024k | c100K_off | mitigations-off | 5 | 4.83% [4.78%, 4.87%] | 2,254 | 80 |
| chase_d4_1024k | c20M | default | 6 | 0.13% [0.12%, 0.14%] | 14,188 | 57 |
| chase_d4_1024k | c20M | mitigations-off | 5 | 0.09% [0.08%, 0.09%] | 7,635 | 149 |
| chase_d4_1024k | c500K | default | 6 | 4.32% [4.27%, 4.36%] | 13,436 | 28 |
| chase_d4_1024k | c500K | mitigations-off | 5 | 2.94% [2.89%, 3.00%] | 6,836 | 147 |
| chase_d64_1024k | attach | default | 6 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d64_1024k | attach | mitigations-off | 5 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d64_1024k | c100K | default | 6 | 38.89% [38.80%, 38.99%] | 36,107 | 76 |
| chase_d64_1024k | c100K | mitigations-off | 5 | 29.78% [29.72%, 29.83%] | 26,742 | 121 |
| chase_d64_1024k | c100K_off | default | 6 | 9.02% [8.97%, 9.08%] | 6,437 | 39 |
| chase_d64_1024k | c100K_off | mitigations-off | 5 | 4.84% [4.79%, 4.89%] | 2,259 | 87 |
| chase_d64_1024k | c20M | default | 6 | 0.25% [0.24%, 0.26%] | 37,858 | 76 |
| chase_d64_1024k | c20M | mitigations-off | 5 | 0.20% [0.19%, 0.21%] | 28,513 | 132 |
| chase_d64_1024k | c500K | default | 6 | 9.34% [9.28%, 9.40%] | 37,706 | 53 |
| chase_d64_1024k | c500K | mitigations-off | 5 | 7.22% [7.15%, 7.31%] | 27,521 | 166 |

Between-boot SD of the slowdown at c100K: 0.071%; within-boot: 0.059%.
Cost of an attached profiler that never samples: -0.00% [-0.01%, 0.00%].

## 14. The fixed cost of perf's frequency mode (exploratory)

Added after the main run, whose services lost 0.5-1.2% at 99 Hz against 0.1% predicted. `-F` asks the kernel to keep a sample rate, so it re-tunes the period as it runs; `-c` keeps a fixed period. Each `-F` rate is paired with the fixed period giving about the same samples/s.

| Mode | Samples/s | CPU taken | Cycles per sample | Uncounted share |
|---|---|---|---|---|
| -F 4999 | 4,998 | 6.427% [6.418%, 6.436%] | 28,289 | 19% |
| -F 999 | 998 | 3.037% [3.034%, 3.041%] | 66,947 | 39% |
| -F 99 | 98 | 2.251% [2.248%, 2.256%] | 504,847 | 53% |
| -F 10 | 10 | 2.175% [2.171%, 2.180%] | 4,916,667 | 55% |
| -c 420,000 | 5,237 | 4.390% [4.380%, 4.399%] | 18,440 | 0% |
| -c 2,100,000 | 1,048 | 0.899% [0.897%, 0.903%] | 18,885 | 0% |
| -c 21,000,000 | 105 | 0.092% [0.090%, 0.096%] | 19,354 | 0% |

**CPU taken beyond the samples.** `-F` run minus its fixed-period partner of the same group, scaled to the `-F` run's sample rate. If `-F` costs only its samples, this is 0; a fixed cost shows as the same value at every rate.

| Mode | Beyond the samples | Groups |
|---|---|---|
| -F 99 | 2.165% [2.163%, 2.167%] | 20 |
| -F 999 | 2.180% [2.178%, 2.182%] | 20 |
| -F 4999 | 2.238% [2.234%, 2.241%] | 20 |
| -F 10 | 2.166% [2.163%, 2.171%] | 20 |

Fixed cost of `-F`, from `-F 10`: **2.166%** of the CPU. Section 12 adds it to the services' predictions.

## 15. Runs that recorded too few samples (exploratory)

Every profiled window records when its samples ran: from the first to the last (as a share of the time perf was enabled) and its longest gap. All experiments with these columns are pooled; `gaps` repeats the shortest periods of `rate`.

| Run | Pattern | Runs | Sample ratio (median) | Span / enabled time | Longest gap (s) | Gap starts at |
|---|---|---|---|---|---|---|
| **rejected** | late start or early end | 935 | n/a | 16% | 0.547 | 1% |
| **rejected** | paused | 1137 | n/a | 16% | 0.611 | 1% |
| **rejected** | ran throughout | 1 | n/a | 100% | 0.003 | 83% |
| valid | paused | 112 | 0.97 | 99% | 0.743 | 0% |
| valid | ran throughout | 3978 | 1.00 | 100% | 0.000 | 10% |

Rejected share by period: c10K 100.0%, c5K 100.0%, c7.5K 100.0%, c20K 1.3%

**Diagnostics** (runs since analysis-plan-v1.1). *Warned*: the kernel logged "interrupt took too long" during the window. *Limit lowered*: `perf_event_max_sample_rate` was lower after it. New kernel messages are kept in `kernel.log`. These runs were hardened with `perf_cpu_time_max_percent` = 0, and then the kernel neither logs this message nor lowers the limit: both columns must be 0%, and this mechanism cannot be why a run stopped.

| Run | Runs | Warned | Limit lowered | perf_cpu_time_max_percent | perf record's CPU | Buffer wake-ups/s |
|---|---|---|---|---|---|---|
| **rejected** | 272 | 0% | 0% | 0 | 18.58% | 0.9 |
| valid | 30 | 0% | 0% | 0 | 19.76% | 6.5 |


## 16. Latency across load (exploratory)

Mean latency at 4,999 Hz over unprofiled, at each load, against the queues of section 12 (capacity shrunk by the measured saturation loss). 50% and 80% come from `services`, the rest from `loadcurve`.

| Service | Load | Mean latency ratio | True load | M/M/c | Service-time SCV | M/G/c | p99 ratio | Runs |
|---|---|---|---|---|---|---|---|---|
| nginx | 30% | 1.031 [1.021, 1.041] | 30.2% | 1.192 | 0.56 | 1.184 | 1.052 [1.036, 1.069] | 10 |
| nginx | 50% | 1.227 [1.204, 1.251] | 50.4% | 1.298 | 0.56 | 1.272 | 2.423 [2.280, 2.573] | 20 |
| nginx | 70% | 1.729 [1.547, 1.914] | 70.6% | 1.709 | 0.56 | 1.640 | 1.830 [1.587, 2.113] | 10 |
| nginx | 80% | 3.162 [2.877, 3.466] | 80.7% | 2.964 | 0.56 | 2.800 | 2.046 [1.810, 2.384] | 20 |
| nginx | 90% | 195.408 [164.956, 223.755] | 90.7% | n/a | 0.56 | n/a | 35.535 [30.655, 40.242] | 10 |
| redis | 30% | 1.023 [1.020, 1.026] | 30.0% | 1.285 | 0.81 | 1.278 | 1.064 [1.060, 1.067] | 10 |
| redis | 50% | 1.066 [1.061, 1.071] | 50.0% | 1.449 | 0.81 | 1.436 | 1.053 [1.045, 1.061] | 20 |
| redis | 70% | 1.470 [1.435, 1.513] | 70.0% | 2.069 | 0.81 | 2.042 | 1.471 [1.304, 1.671] | 10 |
| redis | 80% | 3.240 [2.951, 3.536] | 80.0% | 4.434 | 0.81 | 4.368 | 4.651 [3.977, 5.376] | 20 |
| redis | 90% | 1,188.530 [1,120.108, 1,254.634] | 90.0% | n/a | 0.81 | n/a | 275.817 [233.891, 325.996] | 10 |
| postgres | 30% | 1.045 [1.037, 1.052] | 29.7% | 1.118 | 0.32 | 1.111 | 1.061 [1.044, 1.075] | 10 |
| postgres | 50% | 1.067 [1.061, 1.073] | 49.5% | 1.173 | 0.32 | 1.152 | 1.103 [1.085, 1.121] | 20 |
| postgres | 70% | 1.161 [1.146, 1.176] | 69.3% | 1.348 | 0.32 | 1.295 | 1.216 [1.171, 1.261] | 10 |
| postgres | 80% | 1.338 [1.322, 1.357] | 79.2% | 1.662 | 0.32 | 1.571 | 1.308 [1.261, 1.355] | 20 |
| postgres | 90% | 23.709 [16.512, 31.548] | 89.1% | 4.952 | 0.32 | 4.584 | 20.241 [17.552, 22.705] | 10 |
| goapi | 30% | 1.049 [1.042, 1.055] | 30.0% | 1.102 | 0.22 | 1.095 | 1.078 [1.059, 1.097] | 10 |
| goapi | 50% | 1.105 [1.094, 1.116] | 50.0% | 1.150 | 0.22 | 1.128 | 1.360 [1.277, 1.443] | 20 |
| goapi | 70% | 1.256 [1.212, 1.297] | 70.0% | 1.301 | 0.22 | 1.247 | 1.384 [1.261, 1.512] | 10 |
| goapi | 80% | 1.474 [1.438, 1.511] | 80.0% | 1.569 | 0.22 | 1.479 | 1.358 [1.308, 1.408] | 20 |
| goapi | 90% | 3.138 [2.874, 3.416] | 90.0% | 4.243 | 0.22 | 3.902 | 1.604 [1.515, 1.698] | 10 |
| javaapi | 30% | 1.069 [1.056, 1.081] | 30.0% | 1.094 | 0.13 | 1.087 | 1.062 [0.992, 1.117] | 10 |
| javaapi | 50% | 1.108 [1.089, 1.131] | 50.0% | 1.138 | 0.13 | 1.115 | 1.231 [1.147, 1.338] | 20 |
| javaapi | 70% | 1.198 [1.053, 1.344] | 70.0% | 1.272 | 0.13 | 1.217 | 1.458 [1.018, 1.953] | 10 |
| javaapi | 80% | 2.410 [1.364, 4.063] | 80.0% | 1.503 | 0.13 | 1.411 | 2.654 [1.560, 4.259] | 20 |
| javaapi | 90% | 26.509 [2.358, 59.017] | 90.0% | 3.346 | 0.13 | 3.056 | 8.503 [1.677, 18.250] | 10 |


## 17. What GHES and security mitigations add to each sample (exploratory)

The same two programs on boots of three kinds: as shipped, GHES off (`ghes.disable=1`) and CPU security mitigations off (`mitigations=off`). k is counted, x uncounted, in cycles per sample. Boots: default 6, mitigations-off 5. Intervals resample boots, then blocks (at least 5 boots of a kind are needed; with fewer they cover one boot's noise only).

| Workload | Config | Boot kind | k | x | CPU taken |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | default | 11,867 [11,812, 11,942] | 40 [38, 45] | 11.90% [11.85%, 11.98%] |
| chase_d4_1024k | c100K | mitigations-off | 6,089 [6,063, 6,114] | 114 [109, 119] | 6.20% [6.17%, 6.22%] |
| chase_d4_1024k | c100K_traced | default | 13,696 [13,640, 13,780] | 46 [43, 52] | 13.74% [13.68%, 13.82%] |
| chase_d4_1024k | c100K_traced | mitigations-off | 6,884 [6,852, 6,912] | 145 [140, 153] | 7.02% [6.98%, 7.05%] |
| chase_d4_1024k | c500K | default | 13,457 [13,379, 13,531] | 25 [23, 29] | 2.70% [2.68%, 2.71%] |
| chase_d4_1024k | c500K | mitigations-off | 6,875 [6,848, 6,904] | 133 [125, 141] | 1.40% [1.40%, 1.41%] |
| chase_d64_1024k | c100K | default | 36,101 [35,999, 36,234] | 59 [53, 69] | 36.14% [36.04%, 36.28%] |
| chase_d64_1024k | c100K | mitigations-off | 26,780 [26,765, 26,797] | 125 [121, 130] | 26.87% [26.85%, 26.89%] |
| chase_d64_1024k | c100K_traced | default | 37,878 [37,772, 38,016] | 58 [51, 68] | 37.91% [37.81%, 38.06%] |
| chase_d64_1024k | c100K_traced | mitigations-off | 27,558 [27,534, 27,579] | 153 [149, 158] | 27.67% [27.64%, 27.69%] |
| chase_d64_1024k | c500K | default | 37,702 [37,598, 37,821] | 56 [43, 87] | 7.55% [7.53%, 7.57%] |
| chase_d64_1024k | c500K | mitigations-off | 27,577 [27,550, 27,608] | 164 [150, 175] | 5.55% [5.54%, 5.55%] |

**Difference from the boots as shipped** (negative: cheaper)

| Workload | Config | Boot kind | Change in k | Change in x | Change in cost per sample |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | mitigations-off | -5,777 [-5,861, -5,711] | 73 [66, 80] | -47.9% |
| chase_d4_1024k | c100K_traced | mitigations-off | -6,812 [-6,904, -6,743] | 99 [90, 108] | -48.8% |
| chase_d4_1024k | c500K | mitigations-off | -6,582 [-6,669, -6,495] | 107 [98, 117] | -48.0% |
| chase_d64_1024k | c100K | mitigations-off | -9,321 [-9,457, -9,204] | 66 [54, 74] | -25.6% |
| chase_d64_1024k | c100K_traced | mitigations-off | -10,320 [-10,458, -10,203] | 95 [82, 104] | -27.0% |
| chase_d64_1024k | c500K | mitigations-off | -10,125 [-10,249, -9,998] | 108 [64, 129] | -26.5% |

**Inside and outside the handler** (ns per sample). *Handler*: time in perf's NMI handler by the kernel clock. *Uncounted minus handler*: uncounted time that is not inside it (negative: part of the handler is counted). *Other NMI handlers* includes the platform's GHES handler.

| Workload | Boot kind | Handler | Uncounted minus handler | Other NMI handlers |
|---|---|---|---|---|
| chase_d4_1024k | default | 4,598 [4,574, 4,634] | -4,577 [-4,611, -4,554] | 117 [116, 118] |
| chase_d4_1024k | mitigations-off | 2,432 [2,420, 2,443] | -2,366 [-2,375, -2,355] | 27 [26, 27] |
| chase_d64_1024k | default | 15,578 [15,529, 15,647] | -15,552 [-15,617, -15,505] | 115 [114, 116] |
| chase_d64_1024k | mitigations-off | 11,839 [11,830, 11,848] | -11,770 [-11,777, -11,761] | 26 [26, 26] |


## 18. Do context switches explain the services' extra loss? (exploratory)

Each service at saturation, profiled per CPU (`-C`, as in section 12) and per task (`-p`, children inherited). Per-task events are switched in and out with the task, so if switches cost something, `-p` should lose more, and most where the service switches most. *Predicted* is the model plus the fixed cost of `-F`. *Bookkeeping* counts perf's MMAP, COMM, FORK and EXIT records per run.

| Service | Hz | Scope | Throughput loss | Predicted | Gap | Switches/s per CPU, unprofiled | Switches/s per CPU, profiled | Migrations/s | Bookkeeping |
|---|---|---|---|---|---|---|---|---|---|
| nginx | 99 | -C | 2.17% [1.89%, 2.38%] | 2.22% | -0.06% | 151 | 144 | 4.3 | 6,683 |
| nginx | 99 | -p | 1.17% [0.94%, 1.39%] | 2.22% | -1.05% | 151 | 140 | 4.6 | 125 |
| nginx | 999 | -C | 4.13% [3.95%, 4.32%] | 2.74% | 1.40% | 151 | 132 | 4.3 | 6,691 |
| nginx | 999 | -p | 3.22% [3.04%, 3.45%] | 2.74% | 0.48% | 151 | 137 | 4.4 | 125 |
| nginx | 4999 | -C | 13.56% [13.35%, 13.77%] | 5.01% | 8.55% | 151 | 111 | 4.1 | 6,680 |
| nginx | 4999 | -p | 12.59% [12.36%, 12.83%] | 5.01% | 7.59% | 151 | 106 | 4.2 | 125 |
| redis | 99 | -C | 2.02% [1.76%, 2.32%] | 2.22% | -0.20% | 909 | 903 | 6.4 | 6,743 |
| redis | 99 | -p | 1.25% [1.06%, 1.43%] | 2.22% | -0.97% | 909 | 902 | 6.3 | 110 |
| redis | 999 | -C | 4.82% [4.65%, 4.99%] | 2.74% | 2.08% | 909 | 904 | 7.7 | 6,750 |
| redis | 999 | -p | 3.74% [3.57%, 3.91%] | 2.74% | 1.00% | 909 | 890 | 6.6 | 110 |
| redis | 4999 | -C | 15.59% [15.41%, 15.77%] | 5.01% | 10.58% | 909 | 888 | 7.4 | 6,744 |
| redis | 4999 | -p | 14.74% [14.51%, 14.96%] | 5.01% | 9.72% | 909 | 875 | 7.2 | 110 |
| postgres | 99 | -C | 2.84% [2.67%, 3.02%] | 2.22% | 0.61% | 2,177 | 2,100 | 12.4 | 6,743 |
| postgres | 99 | -p | 12.87% [12.60%, 13.16%] | 2.22% | 10.65% | 2,177 | 1,897 | 13.5 | 298 |
| postgres | 999 | -C | 4.19% [3.87%, 4.47%] | 2.73% | 1.45% | 2,177 | 2,077 | 11.8 | 6,766 |
| postgres | 999 | -p | 14.00% [13.76%, 14.23%] | 2.73% | 11.27% | 2,177 | 1,864 | 12.5 | 298 |
| postgres | 4999 | -C | 8.67% [8.42%, 8.89%] | 4.99% | 3.68% | 2,177 | 1,976 | 12.4 | 6,767 |
| postgres | 4999 | -p | 17.43% [17.22%, 17.62%] | 4.99% | 12.44% | 2,177 | 1,791 | 11.8 | 297 |
| goapi | 99 | -C | 1.96% [1.71%, 2.19%] | 2.22% | -0.26% | 463 | 455 | 23.0 | 6,658 |
| goapi | 99 | -p | 1.33% [1.13%, 1.55%] | 2.22% | -0.90% | 463 | 444 | 21.8 | 106 |
| goapi | 999 | -C | 3.01% [2.82%, 3.19%] | 2.73% | 0.27% | 463 | 448 | 22.3 | 6,656 |
| goapi | 999 | -p | 2.50% [2.30%, 2.72%] | 2.73% | -0.23% | 463 | 436 | 21.4 | 107 |
| goapi | 4999 | -C | 7.70% [7.42%, 7.94%] | 4.99% | 2.70% | 463 | 439 | 22.5 | 6,660 |
| goapi | 4999 | -p | 6.93% [6.64%, 7.21%] | 4.99% | 1.93% | 463 | 427 | 20.9 | 106 |
| javaapi | 99 | -C | 1.83% [0.57%, 3.15%] | 2.22% | -0.39% | 1,165 | 1,160 | 52.2 | 6,688 |
| javaapi | 99 | -p | 3.00% [2.03%, 3.92%] | 2.22% | 0.77% | 1,165 | 1,004 | 53.0 | 142 |
| javaapi | 999 | -C | 2.91% [1.82%, 4.04%] | 2.73% | 0.17% | 1,165 | 1,159 | 53.9 | 6,673 |
| javaapi | 999 | -p | 4.19% [3.20%, 5.15%] | 2.73% | 1.45% | 1,165 | 1,000 | 52.2 | 142 |
| javaapi | 4999 | -C | 6.57% [5.71%, 7.27%] | 4.99% | 1.57% | 1,165 | 1,122 | 58.5 | 6,664 |
| javaapi | 4999 | -p | 7.95% [7.10%, 8.57%] | 4.99% | 2.96% | 1,165 | 973 | 56.1 | 142 |

**Per task minus per CPU**, same group (positive: `-p` costs more)

| Service | Hz | Extra loss | Groups |
|---|---|---|---|
| goapi | 99 | -0.63% [-0.91%, -0.38%] | 10 |
| goapi | 999 | -0.51% [-0.73%, -0.33%] | 10 |
| goapi | 4999 | -0.77% [-0.98%, -0.57%] | 10 |
| javaapi | 99 | 1.16% [0.16%, 2.08%] | 10 |
| javaapi | 999 | 1.28% [0.28%, 2.25%] | 10 |
| javaapi | 4999 | 1.39% [1.14%, 1.60%] | 10 |
| nginx | 99 | -1.00% [-1.27%, -0.76%] | 10 |
| nginx | 999 | -0.91% [-1.09%, -0.73%] | 10 |
| nginx | 4999 | -0.96% [-1.28%, -0.63%] | 10 |
| postgres | 99 | 10.04% [9.85%, 10.22%] | 10 |
| postgres | 999 | 9.81% [9.51%, 10.13%] | 10 |
| postgres | 4999 | 8.76% [8.63%, 8.92%] | 10 |
| redis | 99 | -0.77% [-1.06%, -0.49%] | 10 |
| redis | 999 | -1.08% [-1.27%, -0.90%] | 10 |
| redis | 4999 | -0.86% [-1.16%, -0.62%] | 10 |

**Context switches as a covariate.** The gap is modelled as a fixed cost per context switch, estimated on four services and applied to the fifth. Rule set in the addendum: the covariate closes the gap if it at least halves the mean absolute gap.

| Scope | Mean gap without it (points) | With it (points) | Cycles per switch | Closes the gap |
|---|---|---|---|---|
| -C | 2.27% | 2.50% | 28,845 | no |
| -p | 4.23% | 3.95% | 93,359 | no |


## 19. Is the fixed cost of -F paid at every scheduler tick? (exploratory)

CONFIG_HZ: 1000. Each `-F` run is paired with the fixed period of about the same sample rate, as in section 14. In the kernel source (6.8), any `-F` event forbids the tick to stop, so on `nohz-full` boots `-F` is expected to bring the tick back, and its fixed cost to stay or grow.

**Fixed cost of -F** (CPU taken beyond its samples)

| Boot kind | Mode | Fixed cost | Boots | Groups |
|---|---|---|---|---|
| default | -F 10 | 2.167% [2.165%, 2.170%] | 6 | 30 |
| default | -F 99 | 2.168% [2.165%, 2.171%] | 6 | 30 |
| default | -F 999 | 2.185% [2.183%, 2.187%] | 6 | 30 |
| nohz-full | -F 10 | 2.723% [2.722%, 2.724%] | 5 | 25 |
| nohz-full | -F 99 | 2.725% [2.722%, 2.727%] | 5 | 25 |
| nohz-full | -F 999 | 2.733% [2.731%, 2.736%] | 5 | 25 |

**Scheduler ticks per second** on the workload's CPU

| Config | default | nohz-full |
|---|---|---|
| c2100K | 1,000 | 5 |
| c210M | 1,000 | 5 |
| c21M | 1,000 | 5 |
| none | 1,000 | 5 |
| none2 | 1,000 | 5 |
| perf_10 | 1,000 | 999 |
| perf_99 | 1,000 | 999 |
| perf_999 | 1,000 | 999 |

**Time in the tick's perf code**, by the kernel's function profiler (which slows what it times, so these runs are not used above). *Outer* is the first function of `[tick]` in the testbed file, *inner* the second; n/a: not traceable on this kernel, usually because the compiler inlined it. If the last column matches the fixed cost, the tick explains it.

| Boot kind | Config | Outer calls/s | ns per call | Inner calls/s | ns per call | CPU in outer |
|---|---|---|---|---|---|---|
| default | c21M_traced | 1,000 | 1,119 | 1,000 | 359 | 0.112% |
| default | perf_10_traced | 1,000 | 22,393 | 1,000 | 21,667 | 2.239% |
| default | perf_999_traced | 1,000 | 22,458 | 1,000 | 21,708 | 2.246% |
| default | perf_99_traced | 1,000 | 22,412 | 1,000 | 21,676 | 2.241% |
| nohz-full | c21M_traced | 4 | 1,288 | 4 | 370 | 0.001% |
| nohz-full | perf_10_traced | 1,000 | 22,415 | 1,000 | 21,673 | 2.241% |
| nohz-full | perf_999_traced | 1,000 | 22,500 | 1,000 | 21,726 | 2.250% |
| nohz-full | perf_99_traced | 1,000 | 22,430 | 1,000 | 21,672 | 2.243% |


## 20. Held-out programs with frame pointers

The programs of section 11 rebuilt with frame pointers, so perf records their whole stacks and the per-frame term m is tested on real programs. *Without m*: the same model with the stack depth set to 0. The check at 100K per program is confirmatory; the rest is exploratory.

| Program | Period | Stack depth (frames) | CPU taken | Predicted | Relative error | Without m |
|---|---|---|---|---|---|---|
| json_fp | 100,000 | 14.5 | 16.47% [16.42%, 16.52%] | 12.20% | -25.9% | -26.0% |
| json_fp | 500,000 | 14.6 | 3.43% [3.42%, 3.44%] | 2.49% | -27.4% | -27.5% |
| json_fp | 2,000,000 | 14.6 | 0.88% [0.87%, 0.89%] | 0.62% | -29.1% | -29.1% |
| sort_fp | 100,000 | 7.5 | 13.38% [13.26%, 13.52%] | 12.19% | -8.8% | -8.9% |
| sort_fp | 500,000 | 7.4 | 2.82% [2.74%, 2.88%] | 2.49% | -11.7% | -11.7% |
| sort_fp | 2,000,000 | 7.4 | 0.76% [0.69%, 0.81%] | 0.62% | -17.5% | -17.6% |
| sqlite_fp | 100,000 | 13.4 | 15.42% [15.27%, 15.51%] | 12.20% | -20.9% | -21.0% |
| sqlite_fp | 500,000 | 13.2 | 3.18% [3.01%, 3.27%] | 2.49% | -21.7% | -21.8% |
| sqlite_fp | 2,000,000 | 13.2 | 0.66% [0.49%, 0.74%] | 0.62% | -5.2% | -5.3% |
| xz_fp | 100,000 | 8.3 | 13.58% [13.54%, 13.61%] | 12.19% | -10.2% | -10.2% |
| xz_fp | 500,000 | 8.3 | 3.03% [3.02%, 3.06%] | 2.49% | -18.0% | -18.0% |
| xz_fp | 2,000,000 | 8.3 | 0.72% [0.71%, 0.73%] | 0.62% | -13.4% | -13.5% |

Prediction error, weighted by size: **17.6%**; without the per-frame term 17.7%. The larger the difference, the more these programs say about m.

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| Handler time rises one-for-one with uncounted time (slope 1 +/- 0.1) | slope 388.805 | 1 | Not confirmed |
| Clock = counters (chase_d4_1024k, c20M) | differ by -0.104% | 0.0011 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c2M) | differ by -0.106% | 0.00013 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c1M) | differ by -0.186% | 0.00023 | **Confirmed** |
| Clock = counters (chase_d4_1024k, c500K) | differ by -0.179% | 0.0064 | Not confirmed |
| Clock = counters (chase_d4_1024k, c100K) | differ by -0.643% | 0.92 | Not confirmed |
| Clock = counters (chase_d64_1024k, c20M) | differ by 0.007% | 1.9e-06 | **Confirmed** |
| Clock = counters (chase_d64_1024k, c500K) | differ by -0.057% | 3e-06 | **Confirmed** |
| Clock = counters (chase_d64_1024k, c100K) | differ by -0.291% | 0.0051 | Not confirmed |
| The ruler costs nothing (chase_d4_1024k) | -0.074% | 0.0011 | **Confirmed** |
| The ruler costs nothing (chase_d64_1024k) | 0.002% | 3.7e-07 | **Confirmed** |
| Model predicts the per-sample cost (chase_d64_128k) | 192.7% | 1 | Not confirmed |
| Model predicts the per-sample cost (chase_d64_8192k) | 197.6% | 1 | Not confirmed |
| Model predicts the per-sample cost (chase_d64_16k) | 189.8% | 1 | Not confirmed |
| Model predicts the per-sample cost (chase_d64_262144k) | 195.4% | 1 | Not confirmed |
| Model predicts the per-sample cost (chase_d4_8192k) | -1.8% | 1.5e-27 | **Confirmed** |
| No blind spot: bpftrace at 4999 Hz | 2.4% | 2.1e-18 | **Confirmed** |
| No blind spot: perf cpu-clock at 4999 Hz | 13.4% | 1 | Not confirmed |
| nginx: perf_99 costs < 1% throughput | 2.13% | 1 | Not confirmed |
| nginx: bpftrace_99 costs < 1% throughput | 1.75% | 1 | Not confirmed |
| redis: perf_99 costs < 1% throughput | 1.94% | 1 | Not confirmed |
| redis: bpftrace_99 costs < 1% throughput | 0.45% | 3.1e-06 | **Confirmed** |
| postgres: perf_99 costs < 1% throughput | 2.78% | 1 | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 1.05% | 0.57 | Not confirmed |
| goapi: perf_99 costs < 1% throughput | 1.97% | 1 | Not confirmed |
| goapi: bpftrace_99 costs < 1% throughput | 0.19% | 4.5e-09 | **Confirmed** |
| javaapi: perf_99 costs < 1% throughput | 1.77% | 1 | Not confirmed |
| javaapi: bpftrace_99 costs < 1% throughput | 0.32% | 0.0072 | Not confirmed |
| Model predicts the CPU taken (xz_fp, 100K) | 11.3% | 1 | Not confirmed |
| Model predicts the CPU taken (sort_fp, 100K) | 9.7% | 0.3 | Not confirmed |
| Model predicts the CPU taken (json_fp, 100K) | 35.0% | 1 | Not confirmed |
| Model predicts the CPU taken (sqlite_fp, 100K) | 26.4% | 1 | Not confirmed |

