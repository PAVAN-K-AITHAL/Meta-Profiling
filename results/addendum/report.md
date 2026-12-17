# Report: addendum

Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from session `main`.

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `gaps` | 1 | 30 | 205 | 28 | 3 |
| `scope` | 1 | 50 | 400 | 0 | 0 |
| `heldout_fp` | 1 | 80 | 400 | 0 | 0 |

Invalid attempts by reason (all are kept in the CSVs):

- `gaps`: 2 x sample count is 0.00x the expected
- `gaps`: 5 x sample count is 0.05x the expected
- `gaps`: 1 x sample count is 0.09x the expected
- `gaps`: 1 x sample count is 0.10x the expected
- `gaps`: 2 x sample count is 0.13x the expected
- `gaps`: 1 x sample count is 0.16x the expected
- `gaps`: 1 x sample count is 0.19x the expected
- `gaps`: 2 x sample count is 0.20x the expected
- `gaps`: 1 x sample count is 0.30x the expected
- `gaps`: 1 x sample count is 0.31x the expected
- `gaps`: 1 x sample count is 0.33x the expected
- `gaps`: 1 x sample count is 0.34x the expected
- `gaps`: 1 x sample count is 0.45x the expected
- `gaps`: 1 x sample count is 0.48x the expected
- `gaps`: 1 x sample count is 0.58x the expected
- `gaps`: 1 x sample count is 0.59x the expected
- `gaps`: 1 x sample count is 0.67x the expected
- `gaps`: 1 x sample count is 0.70x the expected
- `gaps`: 1 x sample count is 0.75x the expected
- `gaps`: 1 x sample count is 0.78x the expected
- `gaps`: 1 x sample count is 0.79x the expected

**Intervals below are within-boot only** (most boots in any experiment: 1; 5 are needed). Run `scripts/reboot_campaign.sh`.


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `gaps` | slowdown | 0.004% | [-0.019%, 0.027%] | yes | 0.065% | 30 |
| `scope` | goapi throughput | 0.028% | [-0.171%, 0.238%] | yes | 0.345% | 10 |
| `scope` | javaapi throughput | 0.164% | [-0.738%, 1.115%] | yes | 1.571% | 10 |
| `scope` | nginx throughput | -0.042% | [-0.442%, 0.323%] | yes | 0.641% | 10 |
| `scope` | postgres throughput | 0.250% | [0.026%, 0.512%] | **no** | 0.416% | 10 |
| `scope` | redis throughput | 0.180% | [-0.019%, 0.409%] | yes | 0.370% | 10 |
| `heldout_fp` | slowdown | -0.098% | [-0.287%, 0.095%] | yes | 0.872% | 80 |


## 15. Runs that recorded too few samples (exploratory)

Every profiled window records when its samples ran: from the first to the last (as a share of the time perf was enabled) and its longest gap. All experiments with these columns are pooled; `gaps` repeats the shortest periods of `rate`.

| Run | Pattern | Runs | Sample ratio (median) | Span / enabled time | Longest gap (s) | Gap starts at |
|---|---|---|---|---|---|---|
| **rejected** | late start or early end | 28 | 0.20 | 35% | 0.000 | 5% |
| valid | ran throughout | 117 | 1.00 | 100% | 0.000 | 10% |

Rejected share by period: c5K 31.0%, c10K 17.1%, c20K 14.3%, c7.5K 12.1%

**Diagnostics** (runs since analysis-plan-v1.1). *Warned*: the kernel logged "interrupt took too long" during the window. *Limit lowered*: `perf_event_max_sample_rate` was lower after it. New kernel messages are kept in `kernel.log`. These runs were hardened with `perf_cpu_time_max_percent` = 0, and then the kernel neither logs this message nor lowers the limit: both columns must be 0%, and this mechanism cannot be why a run stopped.

| Run | Runs | Warned | Limit lowered | perf_cpu_time_max_percent | perf record's CPU | Buffer wake-ups/s |
|---|---|---|---|---|---|---|
| **rejected** | 28 | 0% | 0% | 0 | 14.28% | 3.9 |
| valid | 117 | 0% | 0% | 0 | 14.91% | 9.3 |


## 18. Do context switches explain the services' extra loss? (exploratory)

Each service at saturation, profiled per CPU (`-C`, as in section 12) and per task (`-p`, children inherited). Per-task events are switched in and out with the task, so if switches cost something, `-p` should lose more, and most where the service switches most. *Predicted* is the model plus the fixed cost of `-F`. *Bookkeeping* counts perf's MMAP, COMM, FORK and EXIT records per run.

| Service | Hz | Scope | Throughput loss | Predicted | Gap | Switches/s per CPU, unprofiled | Switches/s per CPU, profiled | Migrations/s | Bookkeeping |
|---|---|---|---|---|---|---|---|---|---|
| nginx | 99 | -C | 0.44% [0.09%, 0.73%] | 0.37% | 0.07% | 117 | 101 | 3.9 | 8,113 |
| nginx | 99 | -p | 0.75% [0.46%, 1.01%] | 0.37% | 0.38% | 117 | 106 | 3.9 | 137 |
| nginx | 999 | -C | 1.77% [1.44%, 2.07%] | 1.27% | 0.50% | 117 | 94 | 3.8 | 8,148 |
| nginx | 999 | -p | 2.18% [1.88%, 2.48%] | 1.27% | 0.91% | 117 | 98 | 3.8 | 137 |
| nginx | 4999 | -C | 7.93% [7.52%, 8.32%] | 5.07% | 2.86% | 117 | 93 | 3.7 | 8,062 |
| nginx | 4999 | -p | 7.82% [7.49%, 8.06%] | 5.07% | 2.75% | 117 | 77 | 3.8 | 137 |
| redis | 99 | -C | 0.64% [0.41%, 0.91%] | 0.38% | 0.25% | 1,029 | 1,021 | 6.9 | 8,211 |
| redis | 99 | -p | 0.76% [0.60%, 0.93%] | 0.38% | 0.37% | 1,029 | 1,030 | 6.8 | 122 |
| redis | 999 | -C | 2.07% [1.84%, 2.38%] | 1.36% | 0.71% | 1,029 | 1,021 | 6.0 | 8,158 |
| redis | 999 | -p | 2.14% [1.98%, 2.30%] | 1.36% | 0.79% | 1,029 | 1,006 | 6.2 | 122 |
| redis | 4999 | -C | 6.92% [6.71%, 7.15%] | 5.32% | 1.60% | 1,029 | 1,016 | 6.2 | 8,158 |
| redis | 4999 | -p | 7.03% [6.85%, 7.27%] | 5.32% | 1.71% | 1,029 | 1,006 | 6.4 | 122 |
| postgres | 99 | -C | 1.19% [0.92%, 1.44%] | 0.34% | 0.84% | 3,075 | 3,044 | 3.1 | 8,200 |
| postgres | 99 | -p | 5.79% [5.65%, 5.94%] | 0.34% | 5.44% | 3,075 | 2,903 | 3.0 | 304 |
| postgres | 999 | -C | 2.47% [2.23%, 2.74%] | 0.96% | 1.51% | 3,075 | 3,007 | 3.1 | 8,202 |
| postgres | 999 | -p | 6.95% [6.77%, 7.11%] | 0.96% | 5.99% | 3,075 | 2,865 | 2.8 | 304 |
| postgres | 4999 | -C | 7.35% [7.14%, 7.57%] | 3.53% | 3.81% | 3,075 | 2,856 | 2.9 | 8,146 |
| postgres | 4999 | -p | 11.24% [11.06%, 11.41%] | 3.53% | 7.70% | 3,075 | 2,739 | 3.4 | 303 |
| goapi | 99 | -C | 0.70% [0.48%, 0.88%] | 0.35% | 0.35% | 503 | 497 | 24.4 | 8,102 |
| goapi | 99 | -p | 0.92% [0.70%, 1.13%] | 0.35% | 0.58% | 503 | 490 | 22.0 | 119 |
| goapi | 999 | -C | 2.06% [1.88%, 2.25%] | 0.96% | 1.09% | 503 | 494 | 24.6 | 8,072 |
| goapi | 999 | -p | 2.18% [1.92%, 2.44%] | 0.96% | 1.22% | 503 | 470 | 21.3 | 119 |
| goapi | 4999 | -C | 6.21% [5.97%, 6.43%] | 3.37% | 2.84% | 503 | 480 | 24.2 | 8,145 |
| goapi | 4999 | -p | 6.28% [6.03%, 6.50%] | 3.37% | 2.91% | 503 | 464 | 20.3 | 118 |
| javaapi | 99 | -C | 0.69% [-0.20%, 1.58%] | 0.35% | 0.34% | 1,180 | 1,167 | 42.8 | 8,126 |
| javaapi | 99 | -p | 2.02% [1.11%, 2.89%] | 0.35% | 1.67% | 1,180 | 1,100 | 42.7 | 155 |
| javaapi | 999 | -C | 1.54% [0.94%, 1.99%] | 0.97% | 0.56% | 1,180 | 1,143 | 45.9 | 8,107 |
| javaapi | 999 | -p | 2.79% [2.11%, 3.32%] | 0.97% | 1.82% | 1,180 | 1,080 | 46.0 | 154 |
| javaapi | 4999 | -C | 5.11% [4.49%, 5.74%] | 3.38% | 1.73% | 1,180 | 1,113 | 48.0 | 8,078 |
| javaapi | 4999 | -p | 6.26% [5.57%, 6.93%] | 3.38% | 2.88% | 1,180 | 1,037 | 44.3 | 154 |

**Per task minus per CPU**, same group (positive: `-p` costs more)

| Service | Hz | Extra loss | Groups |
|---|---|---|---|
| goapi | 99 | 0.23% [0.08%, 0.35%] | 10 |
| goapi | 999 | 0.12% [-0.10%, 0.39%] | 10 |
| goapi | 4999 | 0.08% [-0.05%, 0.22%] | 10 |
| javaapi | 99 | 1.33% [0.50%, 2.23%] | 10 |
| javaapi | 999 | 1.25% [1.05%, 1.46%] | 10 |
| javaapi | 4999 | 1.15% [0.65%, 1.71%] | 10 |
| nginx | 99 | 0.31% [0.08%, 0.52%] | 10 |
| nginx | 999 | 0.40% [0.13%, 0.70%] | 10 |
| nginx | 4999 | -0.11% [-0.36%, 0.11%] | 10 |
| postgres | 99 | 4.60% [4.42%, 4.77%] | 10 |
| postgres | 999 | 4.48% [4.26%, 4.67%] | 10 |
| postgres | 4999 | 3.89% [3.77%, 4.02%] | 10 |
| redis | 99 | 0.12% [-0.11%, 0.37%] | 10 |
| redis | 999 | 0.08% [-0.14%, 0.27%] | 10 |
| redis | 4999 | 0.11% [-0.13%, 0.35%] | 10 |

**Context switches as a covariate.** The gap is modelled as a fixed cost per context switch, estimated on four services and applied to the fifth. Rule set in the addendum: the covariate closes the gap if it at least halves the mean absolute gap.

| Scope | Mean gap without it (points) | With it (points) | Cycles per switch | Closes the gap |
|---|---|---|---|---|
| -C | 1.27% | 0.94% | 15,631 | no |
| -p | 2.47% | 1.02% | 41,378 | **yes** |


## 20. Held-out programs with frame pointers

The programs of section 11 rebuilt with frame pointers, so perf records their whole stacks and the per-frame term m is tested on real programs. *Without m*: the same model with the stack depth set to 0. The check at 100K per program is confirmatory; the rest is exploratory.

| Program | Period | Stack depth (frames) | CPU taken | Predicted | Relative error | Without m |
|---|---|---|---|---|---|---|
| json_fp | 100,000 | 15.5 | 10.67% [10.60%, 10.77%] | 10.03% | -6.1% | -17.9% |
| json_fp | 500,000 | 15.6 | 2.34% [2.32%, 2.36%] | 2.31% | -1.2% | -13.3% |
| json_fp | 2,000,000 | 15.6 | 0.61% [0.60%, 0.63%] | 0.67% | 8.5% | -3.4% |
| sort_fp | 100,000 | 7.7 | 10.98% [10.96%, 11.00%] | 10.20% | -7.1% | -12.8% |
| sort_fp | 500,000 | 7.7 | 2.65% [2.63%, 2.67%] | 2.50% | -5.7% | -11.1% |
| sort_fp | 2,000,000 | 7.7 | 0.67% [0.65%, 0.69%] | 0.69% | 2.9% | -2.5% |
| sqlite_fp | 100,000 | 13.9 | 10.87% [10.84%, 10.90%] | 10.91% | 0.4% | -9.9% |
| sqlite_fp | 500,000 | 13.9 | 2.50% [2.48%, 2.52%] | 2.66% | 6.5% | -3.6% |
| sqlite_fp | 2,000,000 | 13.9 | 0.55% [0.54%, 0.56%] | 0.73% | 32.4% | 20.5% |
| xz_fp | 100,000 | 8.6 | 10.54% [10.53%, 10.56%] | 10.39% | -1.4% | -8.0% |
| xz_fp | 500,000 | 8.6 | 2.69% [2.68%, 2.70%] | 2.54% | -5.4% | -11.2% |
| xz_fp | 2,000,000 | 8.6 | 0.65% [0.64%, 0.66%] | 0.70% | 7.4% | 1.2% |

Prediction error, weighted by size: **4.3%**; without the per-frame term 11.5%. The larger the difference, the more these programs say about m.

## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|
| Model predicts the CPU taken (xz_fp, 100K) | 1.4% | 3.7e-30 | **Confirmed** |
| Model predicts the CPU taken (sort_fp, 100K) | 7.7% | 2e-15 | **Confirmed** |
| Model predicts the CPU taken (json_fp, 100K) | 6.4% | 8.2e-08 | **Confirmed** |
| Model predicts the CPU taken (sqlite_fp, 100K) | -0.4% | 2.3e-23 | **Confirmed** |

