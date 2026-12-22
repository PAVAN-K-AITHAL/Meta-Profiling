# Report: kernel7

Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from session `main`.

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `replicate` | 10 | 100 | 700 | 0 | 0 |
| `mitigations` | 10 | 100 | 500 | 0 | 0 |


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `replicate` | slowdown | 0.001% | [-0.002%, 0.004%] | yes | 0.011% | 100 |
| `mitigations` | slowdown | -0.001% | [-0.006%, 0.003%] | yes | 0.014% | 100 |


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

*Not run yet: `services`.*

## 13. Across reboots, without mitigations, and without GHES

*default*: as shipped. *mitigations-off*: CPU security mitigations disabled. *ghes-off*: the platform GHES NMI handler disabled (`ghes.disable=1`). It polls for hardware errors reported by the platform, and on our server it runs on every NMI, adding 1.5-2 us per sample.

| Workload | Config | Boot variant | Boots | Slowdown | k | x |
|---|---|---|---|---|---|---|
| chase_d4_1024k | attach | default | 5 | 0.00% [-0.00%, 0.01%] | n/a | n/a |
| chase_d4_1024k | attach | ghes-off | 5 | 0.00% [-0.00%, 0.01%] | n/a | n/a |
| chase_d4_1024k | c100K | default | 5 | 8.22% [8.18%, 8.26%] | 2,574 | 4,639 |
| chase_d4_1024k | c100K | ghes-off | 5 | 8.08% [8.04%, 8.14%] | 2,421 | 4,660 |
| chase_d4_1024k | c100K_off | default | 5 | 5.43% [5.42%, 5.44%] | 2,277 | 2,161 |
| chase_d4_1024k | c100K_off | ghes-off | 5 | 5.24% [5.23%, 5.26%] | 2,119 | 2,156 |
| chase_d4_1024k | c20M | default | 5 | 0.07% [0.07%, 0.08%] | 3,752 | 6,203 |
| chase_d4_1024k | c20M | ghes-off | 5 | 0.11% [0.07%, 0.23%] | 3,698 | 6,495 |
| chase_d4_1024k | c500K | default | 5 | 2.15% [2.12%, 2.18%] | 2,913 | 5,350 |
| chase_d4_1024k | c500K | ghes-off | 5 | 2.14% [2.12%, 2.15%] | 2,703 | 5,439 |
| chase_d64_1024k | attach | default | 5 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d64_1024k | attach | ghes-off | 5 | -0.00% [-0.01%, 0.00%] | n/a | n/a |
| chase_d64_1024k | c100K | default | 5 | 13.45% [13.38%, 13.57%] | 2,599 | 10,619 |
| chase_d64_1024k | c100K | ghes-off | 5 | 13.32% [13.26%, 13.45%] | 2,443 | 10,641 |
| chase_d64_1024k | c100K_off | default | 5 | 5.43% [5.42%, 5.44%] | 2,277 | 2,160 |
| chase_d64_1024k | c100K_off | ghes-off | 5 | 5.25% [5.24%, 5.26%] | 2,120 | 2,159 |
| chase_d64_1024k | c20M | default | 5 | 0.11% [0.10%, 0.11%] | 3,676 | 12,524 |
| chase_d64_1024k | c20M | ghes-off | 5 | 0.15% [0.10%, 0.26%] | 3,645 | 12,789 |
| chase_d64_1024k | c500K | default | 5 | 3.42% [3.39%, 3.46%] | 2,928 | 11,589 |
| chase_d64_1024k | c500K | ghes-off | 5 | 3.41% [3.39%, 3.42%] | 2,719 | 11,663 |

Between-boot SD of the slowdown at c100K: 0.045%; within-boot: 0.037%.
Cost of an attached profiler that never samples: 0.00% [-0.00%, 0.00%].

## 17. What GHES and security mitigations add to each sample (exploratory)

The same two programs on boots of three kinds: as shipped, GHES off (`ghes.disable=1`) and CPU security mitigations off (`mitigations=off`). k is counted, x uncounted, in cycles per sample. Boots: default 5, ghes-off 5. Intervals resample boots, then blocks (at least 5 boots of a kind are needed; with fewer they cover one boot's noise only).

| Workload | Config | Boot kind | k | x | CPU taken |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | default | 2,570 [2,562, 2,579] | 4,638 [4,601, 4,663] | 6.89% [6.85%, 6.92%] |
| chase_d4_1024k | c100K | ghes-off | 2,415 [2,405, 2,425] | 4,661 [4,639, 4,686] | 6.76% [6.73%, 6.79%] |
| chase_d4_1024k | c100K_traced | default | 3,670 [3,653, 3,694] | 4,747 [4,710, 4,774] | 8.04% [7.99%, 8.08%] |
| chase_d4_1024k | c100K_traced | ghes-off | 3,190 [3,174, 3,207] | 4,779 [4,767, 4,792] | 7.61% [7.58%, 7.63%] |
| chase_d4_1024k | c500K | default | 2,907 [2,863, 2,953] | 5,348 [5,269, 5,429] | 1.63% [1.61%, 1.66%] |
| chase_d4_1024k | c500K | ghes-off | 2,688 [2,658, 2,710] | 5,443 [5,415, 5,470] | 1.61% [1.60%, 1.62%] |
| chase_d64_1024k | c100K | default | 2,597 [2,590, 2,607] | 10,610 [10,579, 10,639] | 11.94% [11.91%, 11.97%] |
| chase_d64_1024k | c100K | ghes-off | 2,440 [2,433, 2,447] | 10,609 [10,564, 10,639] | 11.80% [11.76%, 11.82%] |
| chase_d64_1024k | c100K_traced | default | 3,696 [3,679, 3,713] | 10,708 [10,678, 10,734] | 13.01% [12.98%, 13.04%] |
| chase_d64_1024k | c100K_traced | ghes-off | 3,221 [3,207, 3,233] | 10,733 [10,716, 10,748] | 12.60% [12.59%, 12.61%] |
| chase_d64_1024k | c500K | default | 2,914 [2,880, 2,956] | 11,569 [11,470, 11,675] | 2.83% [2.81%, 2.86%] |
| chase_d64_1024k | c500K | ghes-off | 2,727 [2,707, 2,745] | 11,639 [11,594, 11,690] | 2.81% [2.80%, 2.82%] |

**Difference from the boots as shipped** (negative: cheaper)

| Workload | Config | Boot kind | Change in k | Change in x | Change in cost per sample |
|---|---|---|---|---|---|
| chase_d4_1024k | c100K | ghes-off | -155 [-169, -142] | 23 [-14, 68] | -1.8% |
| chase_d4_1024k | c100K_traced | ghes-off | -480 [-510, -453] | 32 [-1, 73] | -5.3% |
| chase_d4_1024k | c500K | ghes-off | -219 [-278, -166] | 96 [5, 182] | -1.5% |
| chase_d64_1024k | c100K | ghes-off | -157 [-171, -145] | -1 [-63, 48] | -1.2% |
| chase_d64_1024k | c100K_traced | ghes-off | -476 [-498, -454] | 24 [-10, 61] | -3.1% |
| chase_d64_1024k | c500K | ghes-off | -187 [-240, -143] | 70 [-68, 197] | -0.8% |

**Inside and outside the handler** (ns per sample). *Handler*: time in perf's NMI handler by the kernel clock. *Uncounted minus handler*: uncounted time that is not inside it (negative: part of the handler is counted). *Other NMI handlers* includes the platform's GHES handler.

| Workload | Boot kind | Handler | Uncounted minus handler | Other NMI handlers |
|---|---|---|---|---|
| chase_d4_1024k | default | 2,470 [2,451, 2,484] | -204 [-206, -203] | 115 [113, 118] |
| chase_d4_1024k | ghes-off | 2,483 [2,476, 2,490] | -202 [-204, -200] | 59 [57, 61] |
| chase_d64_1024k | default | 5,314 [5,298, 5,327] | -203 [-204, -201] | 116 [114, 118] |
| chase_d64_1024k | ghes-off | 5,323 [5,316, 5,330] | -201 [-202, -199] | 60 [58, 63] |


## Confirmatory checks (Holm-corrected)

Each is an equivalence test with a margin fixed in advance. *Confirmed*: shown to lie within the margin. *Not confirmed*: outside it, or too noisy to tell; read the estimate and interval in its section.

| Check | Estimate | p | Verdict |
|---|---|---|---|

