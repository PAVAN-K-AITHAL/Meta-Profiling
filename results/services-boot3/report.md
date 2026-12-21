# Report: services-boot3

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
| `services` | goapi throughput | 0.063% | [-0.074%, 0.196%] | yes | 0.314% | 20 |
| `services` | javaapi throughput | -0.186% | [-0.566%, 0.096%] | yes | 0.796% | 20 |
| `services` | nginx throughput | -0.043% | [-0.195%, 0.114%] | yes | 0.358% | 20 |
| `services` | postgres throughput | 0.006% | [-0.183%, 0.185%] | yes | 0.426% | 20 |
| `services` | redis throughput | 0.073% | [-0.018%, 0.163%] | yes | 0.217% | 20 |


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
| nginx | perf_99 | 0.55% [0.34%, 0.75%] | 0.10% | 0.37% | 0.53% [0.46%, 0.61%] | 1.011 [0.900, 1.144] | 1.411 [1.190, 1.628] |
| nginx | perf_999 | 1.88% [1.74%, 2.02%] | 0.99% | 1.27% | 2.00% [1.90%, 2.10%] | 1.061 [0.938, 1.217] | 1.348 [1.125, 1.577] |
| nginx | perf_4999 | 8.03% [7.80%, 8.26%] | 4.78% | 5.05% | 8.96% [8.74%, 9.21%] | 1.254 [1.112, 1.421] | 1.535 [1.338, 1.735] |
| nginx | bpftrace_99 | 0.12% [-0.06%, 0.29%] | n/a | n/a | 0.15% [0.00%, 0.30%] | 1.028 [0.921, 1.147] | 1.280 [1.024, 1.544] |
| redis | perf_99 | 0.68% [0.56%, 0.80%] | 0.11% | 0.38% | 0.65% [0.51%, 0.79%] | 1.014 [1.012, 1.017] | 1.515 [1.050, 2.217] |
| redis | perf_999 | 2.06% [1.94%, 2.19%] | 1.07% | 1.34% | 2.20% [2.07%, 2.33%] | 1.048 [1.045, 1.051] | 1.281 [1.014, 1.595] |
| redis | perf_4999 | 7.27% [7.15%, 7.41%] | 5.04% | 5.31% | 8.30% [8.17%, 8.43%] | 1.228 [1.220, 1.236] | 1.664 [1.356, 2.047] |
| redis | bpftrace_99 | 0.39% [0.29%, 0.50%] | n/a | n/a | 0.36% [0.26%, 0.47%] | 0.998 [0.996, 1.000] | 0.960 [0.837, 1.097] |
| postgres | perf_99 | 1.18% [1.00%, 1.35%] | 0.07% | 0.34% | 1.27% [1.08%, 1.44%] | 1.025 [1.019, 1.032] | 1.017 [0.993, 1.041] |
| postgres | perf_999 | 2.25% [2.10%, 2.39%] | 0.68% | 0.96% | 2.42% [2.29%, 2.54%] | 1.064 [1.059, 1.070] | 1.053 [1.026, 1.082] |
| postgres | perf_4999 | 7.35% [7.18%, 7.51%] | 3.25% | 3.53% | 8.11% [7.90%, 8.32%] | 1.260 [1.250, 1.269] | 1.220 [1.196, 1.247] |
| postgres | bpftrace_99 | 0.37% [0.20%, 0.54%] | n/a | n/a | 0.39% [0.21%, 0.59%] | 0.998 [0.992, 1.004] | 1.019 [0.996, 1.042] |
| goapi | perf_99 | 0.70% [0.62%, 0.78%] | 0.07% | 0.35% | 0.76% [0.67%, 0.87%] | 1.023 [1.013, 1.032] | 1.061 [1.005, 1.117] |
| goapi | perf_999 | 2.20% [2.08%, 2.33%] | 0.69% | 0.96% | 2.21% [2.12%, 2.31%] | 1.070 [1.060, 1.081] | 1.114 [1.053, 1.176] |
| goapi | perf_4999 | 6.66% [6.54%, 6.79%] | 3.12% | 3.39% | 7.04% [6.94%, 7.16%] | 1.271 [1.250, 1.293] | 1.321 [1.233, 1.401] |
| goapi | bpftrace_99 | 0.34% [0.23%, 0.46%] | n/a | n/a | 0.34% [0.27%, 0.41%] | 1.008 [1.000, 1.016] | 1.000 [0.953, 1.047] |
| javaapi | perf_99 | 0.40% [0.01%, 0.70%] | 0.07% | 0.35% | 0.26% [-0.35%, 0.71%] | 1.024 [1.001, 1.048] | 1.134 [0.990, 1.318] |
| javaapi | perf_999 | 2.19% [1.61%, 2.78%] | 0.70% | 0.98% | 2.23% [1.32%, 3.15%] | 1.053 [1.034, 1.070] | 1.097 [0.987, 1.209] |
| javaapi | perf_4999 | 5.25% [4.76%, 5.74%] | 3.14% | 3.41% | 5.26% [4.46%, 6.04%] | 1.182 [1.155, 1.209] | 1.388 [1.170, 1.672] |
| javaapi | bpftrace_99 | 0.10% [-0.38%, 0.57%] | n/a | n/a | 0.00% [-0.76%, 0.72%] | 0.982 [0.962, 1.001] | 1.028 [0.886, 1.194] |

**Where the throughput goes.** Shares of the service CPUs at saturation, from counters on those CPUs in every run. *Slower service code*: user cycles beyond what the work needed without a profiler. *Extra kernel work*: kernel cycles the counters saw, the interrupt handler's counted part included. *Uncounted*: cycles no counter saw, mostly the handler's blind spot (idle time would land here too). The three add up to the loss in the first column. The model predicts the handler's time (kernel + uncounted) but not slower service code. *Instructions per request*: if this rises, the service did more work rather than the same work more slowly.

| Service | Profiler | Throughput loss | Slower service code | Extra kernel work | Uncounted | Predicted | IPC loss | Instructions per request |
|---|---|---|---|---|---|---|---|---|
| nginx | perf_99 | 0.55% [0.34%, 0.75%] | 0.09% [0.03%, 0.15%] | 0.18% [0.10%, 0.27%] | 0.28% [0.14%, 0.42%] | 0.10% | 0.24% [0.12%, 0.35%] | 0.18% [-0.07%, 0.45%] |
| nginx | perf_999 | 1.88% [1.74%, 2.02%] | 0.29% [0.26%, 0.33%] | 0.72% [0.61%, 0.82%] | 0.87% [0.73%, 1.02%] | 0.99% | 1.33% [1.22%, 1.46%] | 0.08% [-0.06%, 0.22%] |
| nginx | perf_4999 | 8.03% [7.80%, 8.26%] | 0.94% [0.87%, 1.02%] | 3.58% [3.43%, 3.72%] | 3.51% [3.38%, 3.64%] | 4.78% | 4.12% [3.80%, 4.51%] | 0.60% [0.42%, 0.78%] |
| nginx | bpftrace_99 | 0.12% [-0.06%, 0.29%] | 0.04% [-0.03%, 0.10%] | 0.09% [-0.04%, 0.21%] | -0.01% [-0.17%, 0.16%] | n/a | 0.20% [-0.00%, 0.40%] | -0.02% [-0.18%, 0.14%] |
| redis | perf_99 | 0.68% [0.56%, 0.80%] | 0.16% [0.02%, 0.29%] | 0.28% [0.14%, 0.42%] | 0.24% [0.08%, 0.40%] | 0.11% | 0.78% [0.50%, 1.08%] | 0.27% [-0.41%, 0.85%] |
| redis | perf_999 | 2.06% [1.94%, 2.19%] | 0.32% [0.21%, 0.41%] | 0.90% [0.77%, 1.03%] | 0.85% [0.72%, 0.98%] | 1.07% | 1.57% [1.32%, 1.81%] | 0.50% [-0.05%, 0.99%] |
| redis | perf_4999 | 7.27% [7.15%, 7.41%] | 0.69% [0.60%, 0.78%] | 3.10% [3.00%, 3.20%] | 3.48% [3.36%, 3.60%] | 5.04% | 3.55% [3.31%, 3.78%] | 1.13% [0.60%, 1.62%] |
| redis | bpftrace_99 | 0.39% [0.29%, 0.50%] | 0.06% [-0.06%, 0.17%] | 0.61% [0.49%, 0.72%] | -0.28% [-0.44%, -0.11%] | n/a | 0.15% [-0.01%, 0.31%] | 0.24% [-0.46%, 0.88%] |
| postgres | perf_99 | 1.18% [1.00%, 1.35%] | 0.22% [0.10%, 0.34%] | 0.69% [0.58%, 0.78%] | 0.27% [0.19%, 0.36%] | 0.07% | 0.36% [0.20%, 0.50%] | 0.04% [-0.07%, 0.15%] |
| postgres | perf_999 | 2.25% [2.10%, 2.39%] | 0.35% [0.26%, 0.42%] | 1.08% [1.00%, 1.15%] | 0.83% [0.76%, 0.91%] | 0.68% | 0.72% [0.60%, 0.83%] | -0.08% [-0.17%, 0.00%] |
| postgres | perf_4999 | 7.35% [7.18%, 7.51%] | 1.09% [0.97%, 1.20%] | 3.36% [3.27%, 3.45%] | 2.90% [2.81%, 3.00%] | 3.25% | 2.15% [2.00%, 2.30%] | -0.07% [-0.19%, 0.04%] |
| postgres | bpftrace_99 | 0.37% [0.20%, 0.54%] | 0.19% [0.08%, 0.31%] | 0.20% [0.09%, 0.30%] | -0.02% [-0.10%, 0.05%] | n/a | 0.23% [0.12%, 0.34%] | 0.12% [0.00%, 0.24%] |
| goapi | perf_99 | 0.70% [0.62%, 0.78%] | 0.16% [0.09%, 0.24%] | 0.29% [0.26%, 0.33%] | 0.24% [0.17%, 0.31%] | 0.07% | 0.23% [0.14%, 0.33%] | -0.02% [-0.10%, 0.05%] |
| goapi | perf_999 | 2.20% [2.08%, 2.33%] | 0.45% [0.34%, 0.55%] | 1.00% [0.96%, 1.04%] | 0.75% [0.67%, 0.83%] | 0.69% | 0.53% [0.43%, 0.63%] | 0.03% [-0.05%, 0.12%] |
| goapi | perf_4999 | 6.66% [6.54%, 6.79%] | 1.12% [1.03%, 1.22%] | 3.06% [3.03%, 3.09%] | 2.48% [2.40%, 2.56%] | 3.12% | 1.45% [1.37%, 1.55%] | 0.01% [-0.08%, 0.09%] |
| goapi | bpftrace_99 | 0.34% [0.23%, 0.46%] | 0.12% [0.03%, 0.22%] | 0.23% [0.20%, 0.26%] | -0.01% [-0.08%, 0.06%] | n/a | 0.15% [0.09%, 0.21%] | 0.01% [-0.07%, 0.09%] |
| javaapi | perf_99 | 0.40% [0.01%, 0.70%] | -0.14% [-0.49%, 0.11%] | 0.26% [0.19%, 0.32%] | 0.28% [0.23%, 0.34%] | 0.07% | -0.03% [-0.22%, 0.12%] | -0.13% [-0.32%, 0.01%] |
| javaapi | perf_999 | 2.19% [1.61%, 2.78%] | 0.48% [-0.01%, 0.98%] | 0.87% [0.78%, 0.96%] | 0.84% [0.77%, 0.90%] | 0.70% | 0.44% [0.16%, 0.72%] | 0.11% [-0.18%, 0.41%] |
| javaapi | perf_4999 | 5.25% [4.76%, 5.74%] | 0.67% [0.27%, 1.03%] | 2.24% [2.14%, 2.35%] | 2.34% [2.28%, 2.40%] | 3.14% | 0.77% [0.53%, 1.00%] | 0.01% [-0.22%, 0.22%] |
| javaapi | bpftrace_99 | 0.10% [-0.38%, 0.57%] | -0.09% [-0.50%, 0.31%] | 0.18% [0.09%, 0.27%] | 0.01% [-0.05%, 0.06%] | n/a | -0.07% [-0.31%, 0.17%] | -0.02% [-0.25%, 0.21%] |

**From CPU time to latency.** Mean latency at 4,999 Hz, against queues whose capacity shrinks by the measured throughput loss. *True load*: the offered rate over the mean saturated throughput of the unprofiled runs. The nominal load divides by one calibration run instead, which can be off. *M/M/c* assumes exponential service times. *M/G/c* is the Allen-Cunneen approximation (exploratory): it uses the squared coefficient of variation (SCV) of the service time, estimated from unprofiled latencies at the lowest load.

| Service | Load | Measured ratio | True load | M/M/c | Service-time SCV | M/G/c |
|---|---|---|---|---|---|---|
| nginx | 50% | 1.201 [1.154, 1.252] | 49.1% | 1.154 | 1.29 | 1.161 |
| nginx | 80% | 1.776 [1.609, 1.930] | 78.6% | 1.541 | 1.29 | 1.565 |
| redis | 50% | 1.027 [1.015, 1.041] | 48.7% | 1.165 | 1.59 | 1.177 |
| redis | 80% | 1.376 [1.287, 1.476] | 77.9% | 1.490 | 1.59 | 1.512 |
| postgres | 50% | 1.043 [1.038, 1.047] | 50.1% | 1.142 | 0.51 | 1.130 |
| postgres | 80% | 1.223 [1.213, 1.233] | 80.1% | 1.533 | 0.51 | 1.485 |
| goapi | 50% | 1.089 [1.076, 1.102] | 50.1% | 1.127 | 0.72 | 1.121 |
| goapi | 80% | 1.495 [1.418, 1.568] | 80.1% | 1.457 | 0.72 | 1.436 |
| javaapi | 50% | 1.071 [1.065, 1.078] | 50.1% | 1.097 | 0.27 | 1.085 |
| javaapi | 80% | 1.314 [1.181, 1.479] | 80.2% | 1.328 | 0.27 | 1.281 |

**Is the test strong enough?** `Busy` is the service CPUs' utilisation at saturation. `Blocks` is how many are needed for an 80% chance of confirming < 1% if the true cost is 0.

| Service | Busy | Placebo SD | Blocks |
|---|---|---|---|
| nginx | 99% | 0.36% | 2 |
| redis | 106% | 0.22% | 1 |
| postgres | 102% | 0.43% | 2 |
| goapi | 99% | 0.31% | 1 |
| javaapi | 100% | 0.80% | 6 |


## 13. Across reboots, without mitigations, and without GHES

*Not run yet: `replicate`.*

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| nginx: perf_99 costs < 1% throughput | 0.55% | 0.00024 | **Confirmed** |
| nginx: bpftrace_99 costs < 1% throughput | 0.12% | 3.3e-09 | **Confirmed** |
| redis: perf_99 costs < 1% throughput | 0.68% | 3.1e-05 | **Confirmed** |
| redis: bpftrace_99 costs < 1% throughput | 0.39% | 3.8e-10 | **Confirmed** |
| postgres: perf_99 costs < 1% throughput | 1.18% | 0.97 | Not confirmed |
| postgres: bpftrace_99 costs < 1% throughput | 0.37% | 5.8e-07 | **Confirmed** |
| goapi: perf_99 costs < 1% throughput | 0.70% | 3.1e-07 | **Confirmed** |
| goapi: bpftrace_99 costs < 1% throughput | 0.34% | 1.3e-09 | **Confirmed** |
| javaapi: perf_99 costs < 1% throughput | 0.40% | 0.0024 | **Confirmed** |
| javaapi: bpftrace_99 costs < 1% throughput | 0.10% | 0.0011 | **Confirmed** |

