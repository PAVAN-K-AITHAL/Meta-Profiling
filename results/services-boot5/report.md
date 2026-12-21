# Report: services-boot5

Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from session `main`.

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `services` | 1 | 300 | 1800 | 0 | 0 |

**Intervals below are within-boot only** (most boots in any experiment: 1; 5 are needed). Run `scripts/reboot_campaign.sh`.


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `services` | goapi throughput | -0.022% | [-0.173%, 0.121%] | yes | 0.336% | 20 |
| `services` | javaapi throughput | 0.110% | [-0.276%, 0.518%] | yes | 0.913% | 20 |
| `services` | nginx throughput | 0.133% | [-0.065%, 0.337%] | yes | 0.474% | 20 |
| `services` | postgres throughput | 0.022% | [-0.117%, 0.146%] | yes | 0.304% | 20 |
| `services` | redis throughput | 0.043% | [-0.072%, 0.145%] | yes | 0.256% | 20 |


## 2. Is the uncounted time really the interrupt handler?

*Not run yet: `nmi`.*

## 3. Do the counters agree with a plain clock?

*Not run yet: `stopwatch`.*

## 4. Cost versus sampling rate, and the model

*Not run yet: `rate`.*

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

*Not run yet: `heldout`.*

## 12. Real services

*Throughput loss* is measured at saturation and uses no PMU counter. Latency ratios are at 80% of capacity, from intended arrival times (1 = no change).

*Predicted + fixed*: the model plus the fixed cost of perf's frequency mode (0.275% of each CPU, section 14; exploratory).

| Service | Profiler | Throughput loss | Predicted | Predicted + fixed | CPU per request | p50 ratio | p99 ratio |
|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.53% [0.39%, 0.67%] | 0.10% | 0.37% | 0.54% [0.41%, 0.69%] | 0.980 [0.940, 1.021] | 1.238 [1.056, 1.443] |
| nginx | perf_999 | 1.92% [1.76%, 2.07%] | 0.99% | 1.27% | 2.00% [1.90%, 2.12%] | 0.998 [0.948, 1.050] | 1.255 [1.015, 1.525] |
| nginx | perf_4999 | 8.25% [8.05%, 8.46%] | 4.77% | 5.05% | 9.22% [8.97%, 9.49%] | 1.221 [1.119, 1.341] | 1.360 [1.188, 1.550] |
| nginx | bpftrace_99 | 0.15% [-0.04%, 0.37%] | n/a | n/a | 0.16% [0.08%, 0.24%] | 1.033 [0.963, 1.111] | 1.277 [1.074, 1.513] |
| redis | perf_99 | 0.59% [0.50%, 0.68%] | 0.11% | 0.38% | 0.59% [0.48%, 0.70%] | 1.014 [1.011, 1.017] | 1.377 [1.044, 1.777] |
| redis | perf_999 | 1.96% [1.85%, 2.07%] | 1.07% | 1.34% | 2.15% [2.02%, 2.29%] | 1.049 [1.046, 1.053] | 1.324 [1.063, 1.611] |
| redis | perf_4999 | 7.02% [6.91%, 7.13%] | 5.04% | 5.31% | 8.02% [7.89%, 8.15%] | 1.236 [1.229, 1.244] | 1.220 [1.006, 1.448] |
| redis | bpftrace_99 | 0.37% [0.26%, 0.48%] | n/a | n/a | 0.31% [0.21%, 0.40%] | 0.999 [0.997, 1.001] | 1.232 [0.897, 1.637] |
| postgres | perf_99 | 1.08% [0.96%, 1.19%] | 0.07% | 0.34% | 1.17% [1.03%, 1.30%] | 1.026 [1.020, 1.032] | 1.035 [0.999, 1.076] |
| postgres | perf_999 | 2.41% [2.23%, 2.59%] | 0.68% | 0.96% | 2.55% [2.38%, 2.72%] | 1.058 [1.051, 1.065] | 1.063 [1.031, 1.097] |
| postgres | perf_4999 | 7.15% [6.97%, 7.35%] | 3.25% | 3.53% | 7.92% [7.72%, 8.13%] | 1.236 [1.223, 1.250] | 1.231 [1.183, 1.280] |
| postgres | bpftrace_99 | 0.23% [0.08%, 0.40%] | n/a | n/a | 0.26% [0.11%, 0.40%] | 0.999 [0.995, 1.003] | 0.998 [0.962, 1.029] |
| goapi | perf_99 | 0.60% [0.46%, 0.76%] | 0.07% | 0.35% | 0.61% [0.52%, 0.71%] | 1.020 [1.013, 1.027] | 1.022 [0.974, 1.075] |
| goapi | perf_999 | 1.85% [1.72%, 1.98%] | 0.69% | 0.97% | 1.82% [1.75%, 1.89%] | 1.054 [1.043, 1.065] | 1.041 [0.993, 1.090] |
| goapi | perf_4999 | 5.74% [5.62%, 5.85%] | 3.13% | 3.41% | 6.04% [5.95%, 6.13%] | 1.224 [1.211, 1.238] | 1.213 [1.156, 1.274] |
| goapi | bpftrace_99 | 0.22% [0.10%, 0.32%] | n/a | n/a | 0.24% [0.18%, 0.31%] | 1.007 [0.998, 1.017] | 0.999 [0.953, 1.050] |
| javaapi | perf_99 | 0.71% [0.41%, 0.93%] | 0.07% | 0.35% | 0.66% [0.22%, 0.93%] | 1.018 [0.998, 1.037] | 1.090 [0.897, 1.369] |
| javaapi | perf_999 | 2.00% [1.64%, 2.30%] | 0.70% | 0.98% | 2.06% [1.44%, 2.67%] | 1.078 [1.049, 1.113] | 1.420 [1.083, 1.886] |
| javaapi | perf_4999 | 5.32% [4.93%, 5.72%] | 3.13% | 3.41% | 5.65% [4.98%, 6.33%] | 1.180 [1.164, 1.195] | 1.210 [1.097, 1.318] |
| javaapi | bpftrace_99 | 0.31% [-0.04%, 0.72%] | n/a | n/a | 0.35% [-0.25%, 1.01%] | 0.975 [0.960, 0.987] | 0.971 [0.864, 1.066] |

**Where the throughput goes.** Shares of the service CPUs at saturation, from counters on those CPUs in every run. *Slower service code*: user cycles beyond what the work needed without a profiler. *Extra kernel work*: kernel cycles the counters saw, the interrupt handler's counted part included. *Uncounted*: cycles no counter saw, mostly the handler's blind spot (idle time would land here too). The three add up to the loss in the first column. The model predicts the handler's time (kernel + uncounted) but not slower service code. *Instructions per request*: if this rises, the service did more work rather than the same work more slowly.

| Service | Profiler | Throughput loss | Slower service code | Extra kernel work | Uncounted | Predicted | IPC loss | Instructions per request |
|---|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.53% [0.39%, 0.67%] | 0.01% [-0.04%, 0.06%] | 0.20% [0.13%, 0.28%] | 0.32% [0.21%, 0.44%] | 0.10% | 0.13% [-0.12%, 0.36%] | -0.08% [-0.26%, 0.12%] |
| nginx | perf_999 | 1.92% [1.76%, 2.07%] | 0.23% [0.18%, 0.28%] | 0.75% [0.67%, 0.85%] | 0.94% [0.81%, 1.06%] | 0.99% | 1.09% [0.92%, 1.26%] | 0.03% [-0.10%, 0.15%] |
| nginx | perf_4999 | 8.25% [8.05%, 8.46%] | 0.97% [0.91%, 1.04%] | 3.69% [3.56%, 3.82%] | 3.59% [3.49%, 3.69%] | 4.77% | 4.48% [4.15%, 4.83%] | 0.39% [0.24%, 0.54%] |
| nginx | bpftrace_99 | 0.15% [-0.04%, 0.37%] | -0.01% [-0.05%, 0.02%] | 0.10% [0.01%, 0.19%] | 0.07% [-0.07%, 0.24%] | n/a | 0.09% [-0.02%, 0.19%] | -0.15% [-0.29%, -0.03%] |
| redis | perf_99 | 0.59% [0.50%, 0.68%] | -0.02% [-0.14%, 0.11%] | 0.24% [0.15%, 0.32%] | 0.37% [0.20%, 0.52%] | 0.11% | -0.13% [-0.55%, 0.21%] | 0.01% [-0.76%, 1.11%] |
| redis | perf_999 | 1.96% [1.85%, 2.07%] | 0.08% [-0.01%, 0.18%] | 0.83% [0.73%, 0.94%] | 1.04% [0.91%, 1.17%] | 1.07% | 0.79% [0.51%, 1.08%] | -0.25% [-0.64%, 0.16%] |
| redis | perf_4999 | 7.02% [6.91%, 7.13%] | 0.54% [0.43%, 0.65%] | 2.94% [2.84%, 3.03%] | 3.54% [3.41%, 3.68%] | 5.04% | 2.81% [2.48%, 3.18%] | 0.82% [0.31%, 1.32%] |
| redis | bpftrace_99 | 0.37% [0.26%, 0.48%] | -0.05% [-0.15%, 0.06%] | 0.53% [0.45%, 0.61%] | -0.11% [-0.27%, 0.03%] | n/a | -0.17% [-0.40%, 0.07%] | -0.14% [-0.65%, 0.45%] |
| postgres | perf_99 | 1.08% [0.96%, 1.19%] | 0.13% [0.05%, 0.21%] | 0.62% [0.54%, 0.69%] | 0.33% [0.25%, 0.41%] | 0.07% | 0.27% [0.17%, 0.36%] | -0.02% [-0.15%, 0.09%] |
| postgres | perf_999 | 2.41% [2.23%, 2.59%] | 0.39% [0.28%, 0.50%] | 1.22% [1.12%, 1.32%] | 0.80% [0.72%, 0.87%] | 0.68% | 0.64% [0.55%, 0.74%] | 0.07% [-0.07%, 0.21%] |
| postgres | perf_4999 | 7.15% [6.97%, 7.35%] | 0.95% [0.82%, 1.07%] | 3.31% [3.20%, 3.41%] | 2.89% [2.78%, 3.02%] | 3.25% | 1.85% [1.73%, 1.99%] | -0.03% [-0.22%, 0.13%] |
| postgres | bpftrace_99 | 0.23% [0.08%, 0.40%] | 0.14% [0.04%, 0.24%] | 0.17% [0.07%, 0.27%] | -0.07% [-0.15%, 0.01%] | n/a | 0.14% [0.05%, 0.24%] | 0.11% [-0.02%, 0.24%] |
| goapi | perf_99 | 0.60% [0.46%, 0.76%] | 0.03% [-0.09%, 0.15%] | 0.25% [0.21%, 0.29%] | 0.33% [0.24%, 0.42%] | 0.07% | 0.09% [0.01%, 0.18%] | -0.05% [-0.15%, 0.04%] |
| goapi | perf_999 | 1.85% [1.72%, 1.98%] | 0.21% [0.12%, 0.30%] | 0.81% [0.78%, 0.84%] | 0.83% [0.73%, 0.93%] | 0.69% | 0.28% [0.20%, 0.36%] | -0.01% [-0.11%, 0.07%] |
| goapi | perf_4999 | 5.74% [5.62%, 5.85%] | 0.69% [0.60%, 0.78%] | 2.54% [2.50%, 2.58%] | 2.50% [2.41%, 2.60%] | 3.13% | 0.97% [0.88%, 1.05%] | -0.07% [-0.15%, 0.01%] |
| goapi | bpftrace_99 | 0.22% [0.10%, 0.32%] | 0.00% [-0.10%, 0.09%] | 0.19% [0.15%, 0.22%] | 0.03% [-0.05%, 0.11%] | n/a | 0.06% [-0.01%, 0.13%] | -0.06% [-0.14%, 0.03%] |
| javaapi | perf_99 | 0.71% [0.41%, 0.93%] | 0.03% [-0.20%, 0.19%] | 0.36% [0.27%, 0.45%] | 0.32% [0.28%, 0.37%] | 0.07% | 0.08% [-0.06%, 0.18%] | -0.05% [-0.17%, 0.06%] |
| javaapi | perf_999 | 2.00% [1.64%, 2.30%] | 0.27% [-0.00%, 0.49%] | 0.88% [0.80%, 0.97%] | 0.85% [0.79%, 0.90%] | 0.70% | 0.39% [0.20%, 0.59%] | -0.09% [-0.21%, 0.01%] |
| javaapi | perf_4999 | 5.32% [4.93%, 5.72%] | 0.78% [0.45%, 1.12%] | 2.25% [2.18%, 2.33%] | 2.29% [2.25%, 2.34%] | 3.13% | 0.85% [0.66%, 1.04%] | 0.06% [-0.13%, 0.28%] |
| javaapi | bpftrace_99 | 0.31% [-0.04%, 0.72%] | 0.04% [-0.22%, 0.32%] | 0.25% [0.17%, 0.35%] | 0.02% [-0.04%, 0.08%] | n/a | 0.05% [-0.14%, 0.26%] | -0.01% [-0.11%, 0.12%] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose capacity shrinks by the measured throughput loss. *True load*: the offered rate over the mean saturated throughput of the unprofiled runs. The nominal load divides by one calibration run instead, which can be off. *M/M/c* assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation (exploratory): it uses the squared coefficient of variation (SCV) of the service time, estimated from unprofiled latencies at the lowest load.

| Service | Load | Measured ratio | True load | M/M/c | Service-time SCV | M/G/c |
|---|---|---|---|---|---|---|
| nginx | 50% | 1.134 [1.100, 1.176] | 46.3% | 1.149 | 1.09 | 1.151 |
| nginx | 80% | 1.525 [1.401, 1.658] | 74.0% | 1.411 | 1.09 | 1.417 |
| redis | 50% | 1.038 [1.022, 1.058] | 49.2% | 1.161 | 1.63 | 1.172 |
| redis | 80% | 1.241 [1.174, 1.308] | 78.8% | 1.495 | 1.63 | 1.518 |
| postgres | 50% | 1.045 [1.041, 1.049] | 49.5% | 1.136 | 0.50 | 1.124 |
| postgres | 80% | 1.207 [1.188, 1.229] | 79.3% | 1.477 | 0.50 | 1.433 |
| goapi | 50% | 1.085 [1.066, 1.105] | 50.1% | 1.107 | 0.65 | 1.101 |
| goapi | 80% | 1.375 [1.327, 1.426] | 80.2% | 1.371 | 0.65 | 1.349 |
| javaapi | 50% | 1.078 [1.060, 1.101] | 50.8% | 1.100 | 0.27 | 1.087 |
| javaapi | 80% | 1.223 [1.166, 1.273] | 81.2% | 1.362 | 0.27 | 1.312 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 99% | 0.47% | 2 |
| redis | 106% | 0.26% | 1 |
| postgres | 102% | 0.30% | 1 |
| goapi | 99% | 0.34% | 1 |
| javaapi | 100% | 0.91% | 8 |


## 13. Across reboots, without mitigations, and without GHES

*Not run yet: `replicate`.*

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| nginx: perf_99 costs < 1% throughput | 0.53% | 2.3e-06 | **Confirmed** |
| nginx: bpftrace_99 costs < 1% throughput | 0.15% | 1.1e-07 | **Confirmed** |
| redis: perf_99 costs < 1% throughput | 0.59% | 1.9e-08 | **Confirmed** |
| redis: bpftrace_99 costs < 1% throughput | 0.37% | 4.1e-10 | **Confirmed** |
| postgres: perf_99 costs < 1% throughput | 1.08% | 0.88 | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 0.23% | 8.7e-09 | **Confirmed** |
| goapi: perf_99 costs < 1% throughput | 0.60% | 3.7e-05 | **Confirmed** |
| goapi: bpftrace_99 costs < 1% throughput | 0.22% | 8.4e-12 | **Confirmed** |
| javaapi: perf_99 costs < 1% throughput | 0.71% | 0.026 | Not confirmed |
| javaapi: bpftrace_99 costs < 1% throughput | 0.31% | 0.0011 | **Confirmed** |

