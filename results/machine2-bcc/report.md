# Report: machine2-bcc

Cost model, frame offset and, unless measured here, the fixed cost of `-F`: from session `machine2`.

## Data quality

| Experiment | Boots | Groups | Attempts | Invalid attempts | Cells lost after retries |
|---|---|---|---|---|---|
| `mechanism` | 1 | 20 | 280 | 0 | 0 |

**Intervals below are within-boot only** (most boots in any experiment: 1; 5 are needed). Run `scripts/reboot_campaign.sh`.


## 1. Placebo: what does "no difference" look like?

Two unprofiled runs per group, compared as if one were profiled. The interval should contain 0 in about 95% of rows; its width is the smallest effect this set-up can resolve.

| Experiment | Effect | Mean | 95% CI | Contains 0 | SD | n |
|---|---|---|---|---|---|---|
| `mechanism` | slowdown | 0.000% | [-0.002%, 0.003%] | yes | 0.006% | 20 |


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

| Profiler | Hz | Slowdown | Cycles per sample | Uncounted share | Own core |
|---|---|---|---|---|---|
| bcc | 99 | 0.126% [0.123%, 0.128%] | 18,952 | 0% [0%, 0%] | 0.000% |
| bpftrace | 99 | 0.198% [0.195%, 0.201%] | 24,546 | 2% [2%, 2%] | 0.009% |
| perf cpu-clock | 99 | 1.563% [1.560%, 1.567%] | 321,166 | 48% [48%, 48%] | 0.001% |
| perf cycles | 99 | 2.445% [2.441%, 2.449%] | 504,957 | 52% [52%, 52%] | 0.001% |
| bcc | 999 | 1.149% [1.144%, 1.153%] | 16,917 | 0% [0%, 0%] | 0.000% |
| bpftrace | 999 | 2.504% [2.425%, 2.570%] | 22,942 | 7% [7%, 7%] | 0.010% |
| perf cpu-clock | 999 | 2.629% [2.625%, 2.634%] | 47,659 | 32% [32%, 32%] | 0.001% |
| perf cycles | 999 | 3.588% [3.581%, 3.594%] | 67,364 | 39% [39%, 39%] | 0.001% |
| bcc | 4999 | 5.432% [5.416%, 5.448%] | 16,568 | 0% [0%, 0%] | 0.000% |
| bpftrace | 4999 | 7.205% [6.990%, 7.388%] | 18,360 | 2% [2%, 2%] | 0.010% |
| perf cpu-clock | 4999 | 7.014% [7.001%, 7.027%] | 23,211 | 13% [13%, 13%] | 0.112% |
| perf cycles | 4999 | 8.320% [8.311%, 8.328%] | 28,396 | 19% [19%, 19%] | 0.112% |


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
| No blind spot: bcc at 4999 Hz | 0.3% | 1.2e-52 | **Confirmed** |
| No blind spot: bpftrace at 4999 Hz | 2.3% | 2.8e-19 | **Confirmed** |
| No blind spot: perf cpu-clock at 4999 Hz | 13.4% | 1 | Not confirmed |

