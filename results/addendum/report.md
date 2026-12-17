# Report: addendum

Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from session `main`.

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `gaps` | 1 | 30 | 205 | 28 | 3 |
| `mitigations` | 15 | 150 | 750 | 0 | 0 |
| `scope` | 1 | 50 | 400 | 0 | 0 |
| `tick` | 10 | 50 | 600 | 0 | 0 |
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


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `gaps` | slowdown | 0.004% | [-0.019%, 0.027%] | yes | 0.065% | 30 |
| `mitigations` | slowdown | 0.006% | [-0.033%, 0.046%] | yes | 0.177% | 150 |
| `scope` | goapi throughput | 0.028% | [-0.171%, 0.238%] | yes | 0.345% | 10 |
| `scope` | javaapi throughput | 0.164% | [-0.738%, 1.115%] | yes | 1.571% | 10 |
| `scope` | nginx throughput | -0.042% | [-0.442%, 0.323%] | yes | 0.641% | 10 |
| `scope` | postgres throughput | 0.250% | [0.026%, 0.512%] | **no** | 0.416% | 10 |
| `scope` | redis throughput | 0.180% | [-0.019%, 0.409%] | yes | 0.370% | 10 |
| `tick` | slowdown | 0.000% | [-0.002%, 0.003%] | yes | 0.006% | 50 |
| `heldout_fp` | slowdown | -0.098% | [-0.287%, 0.095%] | yes | 0.872% | 80 |


## 15. Runs that recorded too few samples (exploratory)

Every profiled window records when its samples ran: from the first to the last (as a share of the time perf was enabled) and its longest gap. All experiments with these columns are pooled; `gaps` repeats the shortest periods of `rate`.

| Run | Pattern | Runs | Sample ratio (median) | Span / enabled time | Longest gap (s) | Gap starts at |
|---|---|---|---|---|---|---|
| **rejected** | late start or early end | 28 | 0.20 | 35% | 0.000 | 5% |
| valid | ran throughout | 1067 | 1.00 | 100% | 0.000 | 10% |

Rejected share by period: c5K 31.0%, c10K 17.1%, c20K 14.3%, c7.5K 12.1%

**Diagnostics** (runs since analysis-plan-v1.1). *Warned*: the kernel logged "interrupt took too long" during the window. *Limit lowered*: `perf_event_max_sample_rate` was lower after it. New kernel messages are kept in `kernel.log`. These runs were hardened with `perf_cpu_time_max_percent` = 0, and then the kernel neither logs this message nor lowers the limit: both columns must be 0%, and this mechanism cannot be why a run stopped.

| Run | Runs | Warned | Limit lowered | perf_cpu_time_max_percent | perf record's CPU | Buffer wake-ups/s |
|---|---|---|---|---|---|---|
| **rejected** | 28 | 0% | 0% | 0 | 14.28% | 3.9 |
| valid | 117 | 0% | 0% | 0 | 14.91% | 9.3 |


## 17. What GHES and security mitigations add to each sample (exploratory)

The same two programs on boots of three kinds: as shipped, GHES off (`ghes.disable=1`) and CPU security mitigations off (`mitigations=off`). k is counted, x uncounted, in cycles per sample. Boots: default 5, ghes-off 5, mitigations-off 5. Intervals resample boots, then blocks (at least 5 boots of a kind are needed; with fewer they cover one boot's noise only).

| Workload | Config | Boot kind | k | x | CPU taken |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | default | 5,553 [5,530, 5,576] | 4,700 [4,687, 4,713] | 9.79% [9.77%, 9.82%] |
| chase_d4_1024k | c100K | ghes-off | 2,461 [2,450, 2,469] | 4,649 [4,633, 4,663] | 6.79% [6.77%, 6.81%] |
| chase_d4_1024k | c100K | mitigations-off | 3,520 [3,491, 3,551] | 4,161 [4,144, 4,180] | 7.37% [7.34%, 7.41%] |
| chase_d4_1024k | c100K_traced | default | 6,791 [6,772, 6,809] | 4,737 [4,721, 4,753] | 11.01% [10.99%, 11.02%] |
| chase_d4_1024k | c100K_traced | ghes-off | 3,295 [3,284, 3,306] | 4,685 [4,662, 4,709] | 7.62% [7.59%, 7.65%] |
| chase_d4_1024k | c100K_traced | mitigations-off | 4,855 [4,813, 4,897] | 4,197 [4,183, 4,213] | 8.69% [8.64%, 8.73%] |
| chase_d4_1024k | c500K | default | 6,794 [6,736, 6,857] | 5,336 [5,325, 5,352] | 2.40% [2.39%, 2.42%] |
| chase_d4_1024k | c500K | ghes-off | 2,676 [2,659, 2,692] | 5,247 [5,239, 5,254] | 1.57% [1.56%, 1.57%] |
| chase_d4_1024k | c500K | mitigations-off | 4,623 [4,588, 4,659] | 4,728 [4,713, 4,746] | 1.85% [1.84%, 1.86%] |
| chase_d64_1024k | c100K | default | 5,586 [5,554, 5,611] | 10,685 [10,670, 10,701] | 14.70% [14.67%, 14.72%] |
| chase_d64_1024k | c100K | ghes-off | 2,487 [2,478, 2,497] | 10,645 [10,621, 10,666] | 11.87% [11.85%, 11.89%] |
| chase_d64_1024k | c100K | mitigations-off | 3,569 [3,526, 3,615] | 10,180 [10,149, 10,210] | 12.48% [12.43%, 12.54%] |
| chase_d64_1024k | c100K_traced | default | 6,828 [6,803, 6,848] | 10,719 [10,703, 10,736] | 15.85% [15.83%, 15.87%] |
| chase_d64_1024k | c100K_traced | ghes-off | 3,317 [3,308, 3,324] | 10,677 [10,653, 10,697] | 12.64% [12.62%, 12.67%] |
| chase_d64_1024k | c100K_traced | mitigations-off | 4,913 [4,852, 4,976] | 10,222 [10,190, 10,250] | 13.73% [13.67%, 13.80%] |
| chase_d64_1024k | c500K | default | 6,814 [6,750, 6,876] | 11,612 [11,552, 11,670] | 3.60% [3.58%, 3.62%] |
| chase_d64_1024k | c500K | ghes-off | 2,712 [2,688, 2,729] | 11,482 [11,432, 11,542] | 2.78% [2.77%, 2.79%] |
| chase_d64_1024k | c500K | mitigations-off | 4,648 [4,606, 4,689] | 11,005 [10,954, 11,057] | 3.06% [3.05%, 3.07%] |

**Difference from the boots as shipped** (negative: cheaper)

| Workload | Config | Boot kind | Change in k | Change in x | Change in cost per sample |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | ghes-off | -3,093 [-3,121, -3,066] | -51 [-74, -28] | -30.7% |
| chase_d4_1024k | c100K | mitigations-off | -2,033 [-2,072, -1,988] | -539 [-563, -513] | -25.1% |
| chase_d4_1024k | c100K_traced | ghes-off | -3,496 [-3,523, -3,472] | -52 [-82, -21] | -30.8% |
| chase_d4_1024k | c100K_traced | mitigations-off | -1,935 [-1,985, -1,883] | -541 [-565, -515] | -21.5% |
| chase_d4_1024k | c500K | ghes-off | -4,118 [-4,182, -4,053] | -90 [-109, -73] | -34.7% |
| chase_d4_1024k | c500K | mitigations-off | -2,170 [-2,242, -2,098] | -608 [-633, -585] | -22.9% |
| chase_d64_1024k | c100K | ghes-off | -3,099 [-3,129, -3,061] | -40 [-74, -7] | -19.3% |
| chase_d64_1024k | c100K | mitigations-off | -2,017 [-2,071, -1,949] | -504 [-546, -463] | -15.5% |
| chase_d64_1024k | c100K_traced | ghes-off | -3,511 [-3,537, -3,481] | -42 [-77, -8] | -20.2% |
| chase_d64_1024k | c100K_traced | mitigations-off | -1,915 [-1,984, -1,839] | -497 [-539, -456] | -13.7% |
| chase_d64_1024k | c500K | ghes-off | -4,102 [-4,167, -4,031] | -131 [-232, -25] | -23.0% |
| chase_d64_1024k | c500K | mitigations-off | -2,166 [-2,242, -2,087] | -608 [-707, -506] | -15.1% |

**Inside and outside the handler** (ns per sample). *Handler*: time in perf's NMI handler by the kernel clock. *Uncounted minus handler*: uncounted time that is not inside it (negative: part of the handler is counted). *Other NMI handlers* includes the platform's GHES handler.

| Workload | Boot kind | Handler | Uncounted minus handler | Other NMI handlers |
|---|---|---|---|---|
| chase_d4_1024k | default | 2,472 [2,464, 2,480] | -211 [-213, -210] | 1,510 [1,499, 1,520] |
| chase_d4_1024k | ghes-off | 2,447 [2,434, 2,460] | -211 [-213, -209] | 67 [65, 68] |
| chase_d4_1024k | mitigations-off | 2,188 [2,180, 2,198] | -185 [-188, -181] | 1,136 [1,120, 1,153] |
| chase_d64_1024k | default | 5,325 [5,318, 5,334] | -209 [-210, -209] | 1,517 [1,503, 1,529] |
| chase_d64_1024k | ghes-off | 5,306 [5,294, 5,317] | -210 [-213, -208] | 68 [66, 69] |
| chase_d64_1024k | mitigations-off | 5,063 [5,046, 5,078] | -184 [-188, -180] | 1,149 [1,125, 1,174] |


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


## 19. Is the fixed cost of -F paid at every scheduler tick? (exploratory)

CONFIG_HZ: 1000. Each `-F` run is paired with the fixed period of about the same sample rate, as in section 14. In the kernel source (6.8), any `-F` event forbids the tick to stop, so on `nohz-full` boots `-F` is expected to bring the tick back, and its fixed cost to stay or grow.

**Fixed cost of -F** (CPU taken beyond its samples)

| Boot kind | Mode | Fixed cost | Boots | Groups |
|---|---|---|---|---|
| default | -F 10 | 0.275% [0.273%, 0.277%] | 5 | 25 |
| default | -F 99 | 0.275% [0.272%, 0.277%] | 5 | 25 |
| default | -F 999 | 0.278% [0.275%, 0.282%] | 5 | 25 |
| nohz-full | -F 10 | 0.543% [0.541%, 0.545%] | 5 | 25 |
| nohz-full | -F 99 | 0.542% [0.540%, 0.544%] | 5 | 25 |
| nohz-full | -F 999 | 0.589% [0.585%, 0.595%] | 5 | 25 |

**Scheduler ticks per second** on the workload's CPU

| Config | default | nohz-full |
|---|---|---|
| c2100K | 1,000 | 3 |
| c210M | 1,000 | 3 |
| c21M | 1,000 | 3 |
| none | 1,000 | 4 |
| none2 | 1,000 | 4 |
| perf_10 | 1,000 | 1,000 |
| perf_99 | 1,000 | 1,000 |
| perf_999 | 1,000 | 1,000 |

**Time in the tick's perf code**, by the kernel's function profiler (which slows what it times, so these runs are not used above). *Outer* is the first function of `[tick]` in the testbed file, *inner* the second; n/a: not traceable on this kernel, usually because the compiler inlined it. If the last column matches the fixed cost, the tick explains it.

| Boot kind | Config | Outer calls/s | ns per call | Inner calls/s | ns per call | CPU in outer |
|---|---|---|---|---|---|---|
| default | c21M_traced | 1,000 | 551 | 1,000 | 156 | 0.055% |
| default | perf_10_traced | 1,000 | 3,162 | 1,000 | 2,755 | 0.316% |
| default | perf_999_traced | 1,000 | 3,264 | 1,000 | 2,833 | 0.326% |
| default | perf_99_traced | 1,000 | 3,173 | 1,000 | 2,763 | 0.317% |
| nohz-full | c21M_traced | 3 | 706 | 3 | 196 | 0.000% |
| nohz-full | perf_10_traced | 1,000 | 3,152 | 1,000 | 2,727 | 0.315% |
| nohz-full | perf_999_traced | 1,000 | 3,274 | 1,000 | 2,821 | 0.327% |
| nohz-full | perf_99_traced | 1,000 | 3,174 | 1,000 | 2,746 | 0.317% |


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

