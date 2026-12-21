# Report: services-boot4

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
| `services` | goapi throughput | -0.031% | [-0.151%, 0.078%] | yes | 0.267% | 20 |
| `services` | javaapi throughput | -0.004% | [-0.287%, 0.236%] | yes | 0.629% | 20 |
| `services` | nginx throughput | -0.021% | [-0.182%, 0.138%] | yes | 0.378% | 20 |
| `services` | postgres throughput | 0.037% | [-0.070%, 0.153%] | yes | 0.263% | 20 |
| `services` | redis throughput | -0.061% | [-0.212%, 0.093%] | yes | 0.350% | 20 |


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
| nginx | perf_99 | 0.61% [0.41%, 0.80%] | 0.10% | 0.37% | 0.68% [0.58%, 0.79%] | 1.037 [0.951, 1.140] | 1.132 [0.888, 1.383] |
| nginx | perf_999 | 2.10% [1.84%, 2.38%] | 0.99% | 1.27% | 2.21% [2.07%, 2.37%] | 1.059 [0.988, 1.132] | 1.049 [0.816, 1.349] |
| nginx | perf_4999 | 7.91% [7.72%, 8.11%] | 4.77% | 5.05% | 8.95% [8.83%, 9.08%] | 1.299 [1.182, 1.427] | 1.348 [1.106, 1.637] |
| nginx | bpftrace_99 | 0.26% [0.03%, 0.48%] | n/a | n/a | 0.29% [0.22%, 0.36%] | 1.075 [0.970, 1.197] | 1.096 [0.835, 1.442] |
| redis | perf_99 | 0.62% [0.48%, 0.77%] | 0.11% | 0.38% | 0.75% [0.62%, 0.87%] | 1.016 [1.012, 1.020] | 1.138 [0.898, 1.419] |
| redis | perf_999 | 2.06% [1.96%, 2.16%] | 1.07% | 1.34% | 2.32% [2.20%, 2.44%] | 1.060 [1.056, 1.064] | 1.833 [1.326, 2.472] |
| redis | perf_4999 | 7.02% [6.91%, 7.15%] | 5.02% | 5.30% | 8.13% [7.97%, 8.27%] | 1.278 [1.264, 1.294] | 1.923 [1.485, 2.526] |
| redis | bpftrace_99 | 0.39% [0.27%, 0.51%] | n/a | n/a | 0.47% [0.33%, 0.60%] | 1.004 [1.001, 1.007] | 1.236 [0.976, 1.526] |
| postgres | perf_99 | 1.15% [0.99%, 1.31%] | 0.07% | 0.34% | 1.18% [1.01%, 1.34%] | 1.022 [1.014, 1.029] | 1.032 [1.005, 1.062] |
| postgres | perf_999 | 2.23% [2.09%, 2.38%] | 0.68% | 0.96% | 2.35% [2.18%, 2.50%] | 1.057 [1.049, 1.065] | 1.067 [1.035, 1.100] |
| postgres | perf_4999 | 7.23% [7.05%, 7.40%] | 3.25% | 3.52% | 7.99% [7.78%, 8.21%] | 1.225 [1.210, 1.242] | 1.219 [1.173, 1.263] |
| postgres | bpftrace_99 | 0.34% [0.20%, 0.49%] | n/a | n/a | 0.29% [0.13%, 0.45%] | 1.003 [0.995, 1.011] | 0.997 [0.970, 1.025] |
| goapi | perf_99 | 0.58% [0.44%, 0.70%] | 0.07% | 0.35% | 0.61% [0.54%, 0.68%] | 1.022 [1.013, 1.031] | 1.090 [1.019, 1.178] |
| goapi | perf_999 | 1.96% [1.78%, 2.12%] | 0.69% | 0.96% | 1.96% [1.87%, 2.05%] | 1.059 [1.048, 1.072] | 1.083 [1.037, 1.132] |
| goapi | perf_4999 | 6.25% [6.12%, 6.37%] | 3.12% | 3.39% | 6.54% [6.45%, 6.63%] | 1.227 [1.211, 1.243] | 1.242 [1.179, 1.310] |
| goapi | bpftrace_99 | 0.30% [0.16%, 0.43%] | n/a | n/a | 0.29% [0.21%, 0.39%] | 1.009 [0.999, 1.019] | 0.992 [0.948, 1.036] |
| javaapi | perf_99 | 0.56% [0.32%, 0.76%] | 0.07% | 0.35% | 0.41% [-0.02%, 0.70%] | 1.018 [1.009, 1.028] | 1.078 [0.980, 1.184] |
| javaapi | perf_999 | 2.03% [1.74%, 2.37%] | 0.70% | 0.98% | 1.96% [1.44%, 2.62%] | 1.064 [1.051, 1.080] | 1.290 [1.152, 1.457] |
| javaapi | perf_4999 | 5.18% [4.86%, 5.53%] | 3.14% | 3.41% | 5.34% [4.74%, 6.01%] | 1.168 [1.148, 1.196] | 1.374 [1.225, 1.553] |
| javaapi | bpftrace_99 | 0.75% [0.18%, 1.39%] | n/a | n/a | 1.16% [0.18%, 2.27%] | 0.980 [0.974, 0.986] | 1.032 [0.961, 1.102] |

**Where the throughput goes.** Shares of the service CPUs at saturation, from counters on those CPUs in every run. *Slower service code*: user cycles beyond what the work needed without a profiler. *Extra kernel work*: kernel cycles the counters saw, the interrupt handler's counted part included. *Uncounted*: cycles no counter saw, mostly the handler's blind spot (idle time would land here too). The three add up to the loss in the first column. The model predicts the handler's time (kernel + uncounted) but not slower service code. *Instructions per request*: if this rises, the service did more work rather than the same work more slowly.

| Service | Profiler | Throughput loss | Slower service code | Extra kernel work | Uncounted | Predicted | IPC loss | Instructions per request |
|---|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.61% [0.41%, 0.80%] | 0.10% [0.05%, 0.16%] | 0.32% [0.24%, 0.42%] | 0.18% [-0.03%, 0.40%] | 0.10% | 0.29% [0.14%, 0.46%] | 0.19% [0.01%, 0.39%] |
| nginx | perf_999 | 2.10% [1.84%, 2.38%] | 0.33% [0.27%, 0.39%] | 0.92% [0.81%, 1.04%] | 0.85% [0.66%, 1.03%] | 0.99% | 1.42% [1.22%, 1.66%] | 0.15% [0.02%, 0.30%] |
| nginx | perf_4999 | 7.91% [7.72%, 8.11%] | 0.95% [0.91%, 1.00%] | 3.64% [3.54%, 3.73%] | 3.32% [3.16%, 3.48%] | 4.77% | 4.08% [3.87%, 4.30%] | 0.65% [0.50%, 0.82%] |
| nginx | bpftrace_99 | 0.26% [0.03%, 0.48%] | 0.08% [0.03%, 0.13%] | 0.22% [0.15%, 0.29%] | -0.04% [-0.23%, 0.14%] | n/a | 0.26% [0.11%, 0.43%] | 0.11% [-0.06%, 0.30%] |
| redis | perf_99 | 0.62% [0.48%, 0.77%] | 0.08% [-0.01%, 0.18%] | 0.36% [0.26%, 0.46%] | 0.17% [-0.00%, 0.34%] | 0.11% | 0.48% [0.17%, 0.79%] | 0.08% [-0.47%, 0.62%] |
| redis | perf_999 | 2.06% [1.96%, 2.16%] | 0.23% [0.13%, 0.32%] | 0.97% [0.84%, 1.09%] | 0.86% [0.73%, 1.01%] | 1.07% | 1.43% [1.18%, 1.69%] | 0.03% [-0.67%, 0.66%] |
| redis | perf_4999 | 7.02% [6.91%, 7.15%] | 0.67% [0.58%, 0.75%] | 2.96% [2.85%, 3.07%] | 3.39% [3.23%, 3.57%] | 5.02% | 3.63% [3.30%, 3.97%] | 0.82% [0.23%, 1.33%] |
| redis | bpftrace_99 | 0.39% [0.27%, 0.51%] | 0.04% [-0.03%, 0.11%] | 0.62% [0.51%, 0.74%] | -0.27% [-0.38%, -0.16%] | n/a | 0.36% [0.11%, 0.64%] | -0.11% [-0.65%, 0.36%] |
| postgres | perf_99 | 1.15% [0.99%, 1.31%] | 0.16% [0.06%, 0.26%] | 0.69% [0.60%, 0.79%] | 0.30% [0.21%, 0.39%] | 0.07% | 0.27% [0.15%, 0.37%] | 0.02% [-0.08%, 0.14%] |
| postgres | perf_999 | 2.23% [2.09%, 2.38%] | 0.28% [0.19%, 0.38%] | 1.13% [1.06%, 1.21%] | 0.82% [0.73%, 0.91%] | 0.68% | 0.53% [0.42%, 0.63%] | -0.01% [-0.13%, 0.12%] |
| postgres | perf_4999 | 7.23% [7.05%, 7.40%] | 1.01% [0.91%, 1.12%] | 3.36% [3.26%, 3.47%] | 2.85% [2.77%, 2.94%] | 3.25% | 1.93% [1.82%, 2.03%] | 0.00% [-0.12%, 0.12%] |
| postgres | bpftrace_99 | 0.34% [0.20%, 0.49%] | 0.16% [0.06%, 0.26%] | 0.24% [0.17%, 0.31%] | -0.06% [-0.13%, 0.02%] | n/a | 0.14% [0.05%, 0.24%] | 0.14% [0.04%, 0.26%] |
| goapi | perf_99 | 0.58% [0.44%, 0.70%] | 0.03% [-0.07%, 0.12%] | 0.25% [0.21%, 0.28%] | 0.30% [0.24%, 0.38%] | 0.07% | 0.11% [0.04%, 0.18%] | -0.08% [-0.17%, 0.01%] |
| goapi | perf_999 | 1.96% [1.78%, 2.12%] | 0.30% [0.17%, 0.42%] | 0.89% [0.85%, 0.93%] | 0.77% [0.69%, 0.85%] | 0.69% | 0.38% [0.30%, 0.46%] | -0.01% [-0.13%, 0.10%] |
| goapi | perf_4999 | 6.25% [6.12%, 6.37%] | 1.01% [0.92%, 1.10%] | 2.84% [2.80%, 2.87%] | 2.40% [2.33%, 2.48%] | 3.12% | 1.26% [1.19%, 1.34%] | 0.05% [-0.04%, 0.13%] |
| goapi | bpftrace_99 | 0.30% [0.16%, 0.43%] | 0.06% [-0.04%, 0.16%] | 0.20% [0.16%, 0.23%] | 0.04% [-0.04%, 0.12%] | n/a | 0.10% [0.02%, 0.18%] | -0.03% [-0.11%, 0.04%] |
| javaapi | perf_99 | 0.56% [0.32%, 0.76%] | -0.01% [-0.20%, 0.12%] | 0.23% [0.16%, 0.31%] | 0.34% [0.30%, 0.38%] | 0.07% | 0.02% [-0.13%, 0.13%] | -0.04% [-0.10%, 0.02%] |
| javaapi | perf_999 | 2.03% [1.74%, 2.37%] | 0.38% [0.12%, 0.70%] | 0.81% [0.72%, 0.90%] | 0.83% [0.76%, 0.90%] | 0.70% | 0.34% [0.17%, 0.53%] | 0.10% [-0.04%, 0.27%] |
| javaapi | perf_4999 | 5.18% [4.86%, 5.53%] | 0.70% [0.45%, 0.98%] | 2.19% [2.13%, 2.26%] | 2.28% [2.22%, 2.34%] | 3.14% | 0.75% [0.56%, 0.95%] | 0.07% [-0.06%, 0.20%] |
| javaapi | bpftrace_99 | 0.75% [0.18%, 1.39%] | 0.50% [0.04%, 1.03%] | 0.26% [0.14%, 0.39%] | -0.01% [-0.06%, 0.04%] | n/a | 0.28% [-0.02%, 0.61%] | 0.29% [0.05%, 0.59%] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose capacity shrinks by the measured throughput loss. *True load*: the offered rate over the mean saturated throughput of the unprofiled runs. The nominal load divides by one calibration run instead, which can be off. *M/M/c* assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation (exploratory): it uses the squared coefficient of variation (SCV) of the service time, estimated from unprofiled latencies at the lowest load.

| Service | Load | Measured ratio | True load | M/M/c | Service-time SCV | M/G/c |
|---|---|---|---|---|---|---|
| nginx | 50% | 1.216 [1.180, 1.252] | 49.4% | 1.153 | 1.36 | 1.161 |
| nginx | 80% | 1.731 [1.498, 2.005] | 79.1% | 1.550 | 1.36 | 1.578 |
| redis | 50% | 1.029 [1.015, 1.042] | 50.0% | 1.164 | 1.60 | 1.175 |
| redis | 80% | 1.441 [1.352, 1.536] | 80.1% | 1.544 | 1.60 | 1.567 |
| postgres | 50% | 1.042 [1.038, 1.045] | 49.3% | 1.137 | 0.51 | 1.125 |
| postgres | 80% | 1.192 [1.172, 1.214] | 78.8% | 1.467 | 0.51 | 1.424 |
| goapi | 50% | 1.084 [1.072, 1.096] | 49.7% | 1.117 | 0.67 | 1.111 |
| goapi | 80% | 1.396 [1.349, 1.443] | 79.5% | 1.398 | 0.67 | 1.376 |
| javaapi | 50% | 1.079 [1.064, 1.097] | 48.7% | 1.093 | 0.25 | 1.081 |
| javaapi | 80% | 1.272 [1.185, 1.391] | 78.0% | 1.277 | 0.25 | 1.235 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 99% | 0.38% | 2 |
| redis | 106% | 0.35% | 2 |
| postgres | 102% | 0.26% | 1 |
| goapi | 99% | 0.27% | 1 |
| javaapi | 100% | 0.63% | 4 |


## 13. Across reboots, without mitigations, and without GHES

*Not run yet: `replicate`.*

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| nginx: perf_99 costs < 1% throughput | 0.61% | 0.00064 | **Confirmed** |
| nginx: bpftrace_99 costs < 1% throughput | 0.26% | 1.8e-06 | **Confirmed** |
| redis: perf_99 costs < 1% throughput | 0.62% | 3.7e-05 | **Confirmed** |
| redis: bpftrace_99 costs < 1% throughput | 0.39% | 3.8e-09 | **Confirmed** |
| postgres: perf_99 costs < 1% throughput | 1.15% | 0.95 | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 0.34% | 3.2e-08 | **Confirmed** |
| goapi: perf_99 costs < 1% throughput | 0.58% | 3.3e-06 | **Confirmed** |
| goapi: bpftrace_99 costs < 1% throughput | 0.30% | 5.7e-09 | **Confirmed** |
| javaapi: perf_99 costs < 1% throughput | 0.56% | 0.00056 | **Confirmed** |
| javaapi: bpftrace_99 costs < 1% throughput | 0.75% | 0.22 | Not confirmed |

