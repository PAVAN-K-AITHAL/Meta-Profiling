# Report: check

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `rate` | 1 | 5 | 66 | 1 | 0 |
| `heldout` | 1 | 4 | 20 | 0 | 0 |
| `services` | 1 | 15 | 90 | 0 | 0 |
| `replicate` | 1 | 2 | 14 | 0 | 0 |

Invalid attempts by reason (all are kept in the CSVs):

- `rate`: 1 x sample count is 0.06x the expected

**Intervals below are within-boot only** (most boots in any experiment: 1; 5 are needed). Run `scripts/reboot_campaign.sh`.


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `rate` | slowdown | -0.013% | [-0.059%, 0.023%] | yes | 0.052% | 5 |
| `heldout` | slowdown | -0.063% | [-0.385%, 0.266%] | yes | 0.411% | 4 |
| `services` | goapi throughput | -0.193% | [n/a, n/a] | too few runs | n/a | 1 |
| `services` | javaapi throughput | 0.917% | [n/a, n/a] | too few runs | n/a | 1 |
| `services` | nginx throughput | -0.840% | [n/a, n/a] | too few runs | n/a | 1 |
| `services` | postgres throughput | 0.745% | [n/a, n/a] | too few runs | n/a | 1 |
| `services` | redis throughput | -0.031% | [n/a, n/a] | too few runs | n/a | 1 |
| `replicate` | slowdown | -0.009% | [-0.013%, -0.005%] | too few runs | 0.006% | 2 |


## 2. Is the uncounted time really the interrupt handler?

*Not run yet: `nmi`.*

## 3. Do the counters agree with a plain clock?

*Not run yet: `stopwatch`.*

## 4. Cost versus sampling rate, and the model

**alu_d4_1k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,062 | 99.98% [n/a, n/a] | 95.36% [n/a, n/a] | n/a | 99.51% | 1.41% | 4,560 | 4,478 |
| c7.5K | 175,738 | 79.11% [n/a, n/a] | 75.20% [n/a, n/a] | n/a | 15.80% | 1.13% | 4,544 | 4,422 |
| c10K | 145,298 | 65.45% [n/a, n/a] | 62.20% [n/a, n/a] | n/a | 8.62% | 0.92% | 4,549 | 4,420 |
| c20K | 85,759 | 38.72% [n/a, n/a] | 36.80% [n/a, n/a] | n/a | 3.04% | 0.56% | 4,560 | 4,430 |
| c50K | 38,483 | 17.39% [n/a, n/a] | 16.53% [n/a, n/a] | n/a | 1.03% | 0.25% | 4,558 | 4,442 |
| c100K | 20,066 | 9.02% [n/a, n/a] | 8.57% [n/a, n/a] | n/a | 0.49% | 0.16% | 4,539 | 4,412 |
| c200K | 10,248 | 4.62% [n/a, n/a] | 4.39% [n/a, n/a] | n/a | 0.24% | 0.09% | 4,541 | 4,433 |
| c500K | 4,153 | 1.88% [n/a, n/a] | 1.79% [n/a, n/a] | n/a | 0.09% | 0.04% | 4,542 | 4,469 |
| c1M | 2,086 | 0.95% [n/a, n/a] | 0.90% [n/a, n/a] | n/a | 0.05% | 0.00% | 4,602 | 4,472 |
| c2M | 1,045 | 0.47% [n/a, n/a] | 0.45% [n/a, n/a] | n/a | 0.02% | 0.00% | 4,425 | 4,498 |
| c20M | 105 | 0.04% [n/a, n/a] | 0.03% [n/a, n/a] | n/a | 0.00% | 0.00% | 2,165 | 4,598 |

**branchy_d4_16384k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,277 | 99.96% [n/a, n/a] | 95.32% [n/a, n/a] | n/a | 99.11% | 1.44% | 4,556 | 4,468 |
| c7.5K | 174,904 | 80.32% [n/a, n/a] | 75.65% [n/a, n/a] | n/a | 19.23% | 1.22% | 4,584 | 4,479 |
| c10K | 144,860 | 66.59% [n/a, n/a] | 62.58% [n/a, n/a] | n/a | 10.76% | 1.02% | 4,588 | 4,463 |
| c20K | 85,549 | 39.74% [n/a, n/a] | 37.31% [n/a, n/a] | n/a | 3.90% | 0.63% | 4,646 | 4,490 |
| c50K | 38,060 | 20.59% [n/a, n/a] | 19.44% [n/a, n/a] | n/a | 1.43% | 0.29% | 5,655 | 5,048 |
| c100K | 19,931 | 10.78% [n/a, n/a] | 10.26% [n/a, n/a] | n/a | 0.58% | 0.17% | 5,665 | 5,117 |
| c200K | 10,200 | 5.97% [n/a, n/a] | 5.51% [n/a, n/a] | n/a | 0.48% | 0.10% | 5,925 | 5,401 |
| c500K | 4,138 | 3.54% [n/a, n/a] | 2.61% [n/a, n/a] | n/a | 0.96% | 0.04% | 6,915 | 6,298 |
| c1M | 2,081 | 1.83% [n/a, n/a] | 1.34% [n/a, n/a] | n/a | 0.50% | 0.00% | 6,947 | 6,567 |
| c2M | 1,044 | 0.89% [n/a, n/a] | 0.70% [n/a, n/a] | n/a | 0.19% | 0.00% | 6,708 | 7,299 |
| c20M | 105 | 0.09% [n/a, n/a] | 0.05% [n/a, n/a] | n/a | 0.04% | 0.00% | -53 | 10,571 |

**chase_d4_1024k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,184 | 99.81% [n/a, n/a] | 95.33% [n/a, n/a] | n/a | 95.91% | 1.41% | 4,558 | 4,472 |
| c7.5K | 175,051 | 80.50% [n/a, n/a] | 75.83% [n/a, n/a] | n/a | 19.34% | 1.12% | 4,608 | 4,469 |
| c10K | 144,987 | 67.03% [n/a, n/a] | 62.81% [n/a, n/a] | n/a | 11.39% | 0.93% | 4,625 | 4,450 |
| c20K | 85,480 | 41.93% [n/a, n/a] | 38.89% [n/a, n/a] | n/a | 4.99% | 0.55% | 5,023 | 4,510 |
| c50K | 38,412 | 20.08% [n/a, n/a] | 18.09% [n/a, n/a] | n/a | 2.44% | 0.26% | 5,325 | 4,543 |
| c100K | 20,009 | 11.41% [n/a, n/a] | 9.82% [n/a, n/a] | n/a | 1.77% | 0.16% | 5,573 | 4,711 |
| c200K | 10,214 | 6.79% [n/a, n/a] | 5.57% [n/a, n/a] | n/a | 1.30% | 0.09% | 6,313 | 5,119 |
| c500K | 4,146 | 3.00% [n/a, n/a] | 2.40% [n/a, n/a] | n/a | 0.62% | 0.03% | 6,777 | 5,339 |
| c1M | 2,084 | 1.58% [n/a, n/a] | 1.23% [n/a, n/a] | n/a | 0.35% | 0.00% | 6,986 | 5,424 |
| c2M | 1,045 | 0.85% [n/a, n/a] | 0.63% [n/a, n/a] | n/a | 0.22% | 0.00% | 7,142 | 5,541 |
| c20M | 105 | 0.09% [n/a, n/a] | 0.07% [n/a, n/a] | n/a | 0.02% | 0.00% | 7,523 | 5,936 |

**chase_d4_16k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 221,242 | 99.97% [n/a, n/a] | 95.37% [n/a, n/a] | n/a | 99.43% | 1.44% | 4,561 | 4,470 |
| c7.5K | 175,351 | 82.18% [n/a, n/a] | 76.20% [n/a, n/a] | n/a | 25.18% | 1.13% | 4,656 | 4,448 |
| c10K | 145,034 | 68.42% [n/a, n/a] | 63.14% [n/a, n/a] | n/a | 14.34% | 0.93% | 4,676 | 4,446 |
| c20K | 85,689 | 40.74% [n/a, n/a] | 37.50% [n/a, n/a] | n/a | 5.20% | 0.56% | 4,718 | 4,450 |
| c50K | 38,484 | 18.11% [n/a, n/a] | 16.74% [n/a, n/a] | n/a | 1.65% | 0.25% | 4,672 | 4,441 |
| c100K | 20,061 | 9.44% [n/a, n/a] | 8.72% [n/a, n/a] | n/a | 0.79% | 0.15% | 4,664 | 4,439 |
| c200K | 10,247 | 4.84% [n/a, n/a] | 4.47% [n/a, n/a] | n/a | 0.39% | 0.09% | 4,681 | 4,462 |
| c500K | 4,152 | 1.98% [n/a, n/a] | 1.82% [n/a, n/a] | n/a | 0.17% | 0.04% | 4,645 | 4,549 |
| c1M | 2,086 | 1.01% [n/a, n/a] | 0.92% [n/a, n/a] | n/a | 0.09% | 0.00% | 4,692 | 4,596 |
| c2M | 1,045 | 0.53% [n/a, n/a] | 0.48% [n/a, n/a] | n/a | 0.05% | 0.00% | 4,879 | 4,735 |
| c20M | 105 | 0.05% [n/a, n/a] | 0.05% [n/a, n/a] | n/a | 0.00% | 0.00% | 4,298 | 4,841 |

**chase_d4_262144k**

| Period | Samples/s | Slowdown | CPU taken | Predicted | IPC loss | Profiler's own core | k | x |
|---|---|---|---|---|---|---|---|---|
| c5K | 220,865 | 99.07% [n/a, n/a] | 95.22% [n/a, n/a] | n/a | 80.60% | 1.41% | 4,547 | 4,486 |
| c7.5K | 174,860 | 79.84% [n/a, n/a] | 75.68% [n/a, n/a] | n/a | 17.15% | 1.12% | 4,586 | 4,482 |
| c10K | 144,489 | 66.11% [n/a, n/a] | 62.44% [n/a, n/a] | n/a | 9.83% | 0.95% | 4,553 | 4,500 |
| c20K | 85,295 | 40.15% [n/a, n/a] | 37.60% [n/a, n/a] | n/a | 4.11% | 0.62% | 4,673 | 4,563 |
| c50K | 38,345 | 18.95% [n/a, n/a] | 17.81% [n/a, n/a] | n/a | 1.39% | 0.30% | 5,094 | 4,638 |
| c100K | 20,012 | 10.21% [n/a, n/a] | 9.52% [n/a, n/a] | n/a | 0.77% | 0.18% | 5,275 | 4,692 |
| c200K | 10,225 | 5.35% [n/a, n/a] | 5.07% [n/a, n/a] | n/a | 0.30% | 0.10% | 5,494 | 4,903 |
| c500K | 4,142 | 2.85% [n/a, n/a] | 2.46% [n/a, n/a] | n/a | 0.41% | 0.04% | 6,563 | 5,877 |
| c1M | 2,081 | 1.40% [n/a, n/a] | 1.35% [n/a, n/a] | n/a | 0.06% | 0.00% | 6,923 | 6,643 |
| c2M | 1,044 | 0.54% [n/a, n/a] | 0.75% [n/a, n/a] | n/a | -0.21% | 0.00% | 7,955 | 7,065 |
| c20M | 105 | -0.19% [n/a, n/a] | 0.03% [n/a, n/a] | n/a | -0.22% | 0.00% | -1,700 | 8,395 |

*The model needs `rate` and `depth`.*

## 5. Is the cliff the profiler sampling itself?

*Not run yet: `selfsample`.*

## 6. Cost per stack frame

*Not run yet: `depth`.*

## 7. Does the working set matter?

*Not run yet: `memory`.*

## 8. Unwinding methods

*Not run yet: `callgraph`.*

## 9. Timer-driven and eBPF profilers

*Not run yet: `mechanism`.*

## 10. The 1M/500K inversion and the uncore clock

*Not run yet: `uncore`.*

## 11. Predicting programs the model never saw

*Needs the model (`rate` and `depth`).*

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

| Service | Profiler | Throughput loss | Predicted | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.20% [n/a, n/a] | n/a | 0.32% [n/a, n/a] | 1.134 [n/a, n/a] | 0.600 [n/a, n/a] |
| nginx | perf_999 | 2.15% [n/a, n/a] | n/a | 2.11% [n/a, n/a] | 1.070 [n/a, n/a] | 0.746 [n/a, n/a] |
| nginx | perf_4999 | 8.23% [n/a, n/a] | n/a | 9.91% [n/a, n/a] | 1.308 [n/a, n/a] | 1.860 [n/a, n/a] |
| nginx | bpftrace_99 | -0.01% [n/a, n/a] | n/a | 0.15% [n/a, n/a] | 1.279 [n/a, n/a] | 1.352 [n/a, n/a] |
| redis | perf_99 | 0.22% [n/a, n/a] | n/a | 0.30% [n/a, n/a] | 1.014 [n/a, n/a] | 1.672 [n/a, n/a] |
| redis | perf_999 | 1.69% [n/a, n/a] | n/a | 2.23% [n/a, n/a] | 1.052 [n/a, n/a] | 0.810 [n/a, n/a] |
| redis | perf_4999 | 7.05% [n/a, n/a] | n/a | 8.46% [n/a, n/a] | 1.319 [n/a, n/a] | 8.293 [n/a, n/a] |
| redis | bpftrace_99 | 0.09% [n/a, n/a] | n/a | 0.44% [n/a, n/a] | 1.003 [n/a, n/a] | 1.798 [n/a, n/a] |
| postgres | perf_99 | 1.19% [n/a, n/a] | n/a | 1.03% [n/a, n/a] | 1.020 [n/a, n/a] | 0.988 [n/a, n/a] |
| postgres | perf_999 | 2.50% [n/a, n/a] | n/a | 2.41% [n/a, n/a] | 1.044 [n/a, n/a] | 0.980 [n/a, n/a] |
| postgres | perf_4999 | 7.02% [n/a, n/a] | n/a | 7.45% [n/a, n/a] | 1.235 [n/a, n/a] | 1.163 [n/a, n/a] |
| postgres | bpftrace_99 | 0.33% [n/a, n/a] | n/a | 0.30% [n/a, n/a] | 1.026 [n/a, n/a] | 0.986 [n/a, n/a] |
| goapi | perf_99 | 0.41% [n/a, n/a] | n/a | 0.15% [n/a, n/a] | 0.998 [n/a, n/a] | 1.004 [n/a, n/a] |
| goapi | perf_999 | 1.42% [n/a, n/a] | n/a | 1.58% [n/a, n/a] | 1.068 [n/a, n/a] | 1.161 [n/a, n/a] |
| goapi | perf_4999 | 6.62% [n/a, n/a] | n/a | 6.82% [n/a, n/a] | 1.178 [n/a, n/a] | 1.098 [n/a, n/a] |
| goapi | bpftrace_99 | 0.01% [n/a, n/a] | n/a | 0.06% [n/a, n/a] | 0.994 [n/a, n/a] | 0.967 [n/a, n/a] |
| javaapi | perf_99 | 3.30% [n/a, n/a] | n/a | 5.59% [n/a, n/a] | 1.019 [n/a, n/a] | 0.847 [n/a, n/a] |
| javaapi | perf_999 | 1.89% [n/a, n/a] | n/a | 1.81% [n/a, n/a] | 1.079 [n/a, n/a] | 1.027 [n/a, n/a] |
| javaapi | perf_4999 | 5.04% [n/a, n/a] | n/a | 5.39% [n/a, n/a] | 1.146 [n/a, n/a] | 0.990 [n/a, n/a] |
| javaapi | bpftrace_99 | 0.28% [n/a, n/a] | n/a | 0.22% [n/a, n/a] | 0.990 [n/a, n/a] | 0.861 [n/a, n/a] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against an M/M/c queue whose capacity shrinks by the measured throughput loss:

| Service | Load | Measured ratio | Predicted ratio |
|---|---|---|---|
| nginx | 50% | 1.405 [n/a, n/a] | 1.162 |
| nginx | 80% | 2.490 [n/a, n/a] | 1.634 |
| redis | 50% | 1.059 [n/a, n/a] | 1.164 |
| redis | 80% | 2.614 [n/a, n/a] | 1.544 |
| postgres | 50% | 1.038 [n/a, n/a] | 1.135 |
| postgres | 80% | 1.196 [n/a, n/a] | 1.491 |
| goapi | 50% | 1.055 [n/a, n/a] | 1.126 |
| goapi | 80% | 1.262 [n/a, n/a] | 1.449 |
| javaapi | 50% | 1.059 [n/a, n/a] | 1.093 |
| javaapi | 80% | 1.168 [n/a, n/a] | 1.306 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 99% | n/a | n/a |
| redis | 106% | n/a | n/a |
| postgres | 102% | n/a | n/a |
| goapi | 99% | n/a | n/a |
| javaapi | 100% | n/a | n/a |


## 13. Across reboots, without mitigations, and without GHES

*default*: as shipped. *mitigations-off*: CPU security mitigations disabled. *ghes-off*: firmware error-source polling disabled (`ghes.disable=1`); on our server it runs on every NMI, adding about 1 us per sample.

| Workload | Config | Boot variant | Boots | Slowdown | k | x |
|---|---|---|---|---|---|---|
| chase_d4_1024k | attach | default | 1 | -0.01% [n/a, n/a] | n/a | n/a |
| chase_d4_1024k | c100K | default | 1 | 11.42% [n/a, n/a] | 5,573 | 4,761 |
| chase_d4_1024k | c100K_off | default | 1 | 8.79% [n/a, n/a] | 5,316 | 2,273 |
| chase_d4_1024k | c20M | default | 1 | 0.10% [n/a, n/a] | 9,228 | 5,964 |
| chase_d4_1024k | c500K | default | 1 | 3.00% [n/a, n/a] | 6,776 | 5,360 |
| chase_d64_1024k | attach | default | 1 | 0.02% [n/a, n/a] | n/a | n/a |
| chase_d64_1024k | c100K | default | 1 | 16.56% [n/a, n/a] | 5,712 | 10,701 |
| chase_d64_1024k | c100K_off | default | 1 | 8.95% [n/a, n/a] | 5,454 | 2,271 |
| chase_d64_1024k | c20M | default | 1 | 0.12% [n/a, n/a] | 6,869 | 12,508 |
| chase_d64_1024k | c500K | default | 1 | 4.34% [n/a, n/a] | 6,765 | 11,858 |

Cost of an attached profiler that never samples: 0.00% [-0.01%, 0.02%].

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| nginx: perf_99 costs < 1% throughput | 0.20% | nan | Not confirmed |
| nginx: bpftrace_99 costs < 1% throughput | -0.01% | nan | Not confirmed |
| redis: perf_99 costs < 1% throughput | 0.22% | nan | Not confirmed |
| redis: bpftrace_99 costs < 1% throughput | 0.09% | nan | Not confirmed |
| postgres: perf_99 costs < 1% throughput | 1.19% | nan | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 0.33% | nan | Not confirmed |
| goapi: perf_99 costs < 1% throughput | 0.41% | nan | Not confirmed |
| goapi: bpftrace_99 costs < 1% throughput | 0.01% | nan | Not confirmed |
| javaapi: perf_99 costs < 1% throughput | 3.30% | nan | Not confirmed |
| javaapi: bpftrace_99 costs < 1% throughput | 0.28% | nan | Not confirmed |

