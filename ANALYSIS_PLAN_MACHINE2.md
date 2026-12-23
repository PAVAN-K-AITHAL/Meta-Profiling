# Analysis plan for machine 2 (AMD EPYC 7301)

Written on 23 December 2026, after the 3-block pilot (`results/machine2-pilot`, code `9ae70fe`) and **before the main run** (session `machine2`). To be tagged `analysis-plan-machine2` before that run starts:

```bash
git tag -a analysis-plan-machine2 -m "Analysis plan for machine 2, fixed before its main run"
git push origin analysis-plan-machine2
```

Machine 2 repeats the study of machine 1 on a different CPU family. This plan says which of machine 1's checks are confirmatory here, which are not and why, and what the comparison between the machines may claim. It changes **no margin, no decision rule and no exclusion rule**: those of [README section 6](README.md#6-analysis-plan) and [ANALYSIS_PLAN_ADDENDUM.md](ANALYSIS_PLAN_ADDENDUM.md) apply unchanged. Machine 1's results and verdicts are not reopened.

## What the pilot showed

The pilot was only for finding set-up problems, and it is not merged into the results. Three of its findings shape this plan:

| Finding (pilot, 3 blocks) | Machine 1 (`results/main`) |
|---|---|
| Uncounted cycles per sample, model intercept x0: **16** | 4,061 |
| Counted cycles per sample, model intercept k0: **10,978** | 4,671 |
| Unwinding: about **405 counted** cycles per frame (k from 10,790 at depth 1 to 58,959 at depth 120), 0.4 uncounted | about 100 uncounted cycles per frame |
| Periods of 5K, 7.5K and 10K cycles: **every** attempt in `rate` and `selfsample` throttled or lost samples (189 of 189) | measurable; 5K took 95% of the CPU |

On Zen 1 the NMI handler's time is counted: the counters keep running while perf's handler runs (the CPU has no `perfmon_v2`; this explanation is not verified against the kernel source). At about 11,000 cycles per sample and 2.2 GHz, a period of 10K cycles asks for more than the whole CPU (220,000 samples/s × 11,000 cycles ≈ 2.4 × 10⁹ cycles/s).

## Rules

- Unchanged from machine 1: the experiments, their workloads, configurations, periods (including 5K, 7.5K and 10K) and numbers of blocks; random order within each group; `none` and `none2` in every group; 5 s windows after 0.5 s of settling; at most 3 attempts; every attempt kept in the CSV.
- Unchanged exclusions: lost or throttled samples, a missing or multiplexed counter, a fixed-period window outside 90-110% of the expected samples, and the 80% rule for `stopwatch`, `heldout` and `services`.
- Configurations the machine cannot run are skipped and the report says so: the `lbr` call graphs (Zen 1 has no LBR) and `uncore` (no uncore clock control).
- The cost model is fitted on this machine's own `rate` data (session `machine2`). Machine 1's model is never applied to machine 2.
- bpftrace 0.14.0 and BCC 0.18.0, as on machine 1, through the private folders of `[tools]` in [config/testbed.toml](config/testbed.toml). The state file of every session records which files were loaded.
- "Not confirmed" is a finding. Margins do not change after the data are seen.

## Confirmatory checks

All of them run in one session, so the report corrects them as **one Holm family** at alpha = 0.05. On machine 1, `heldout_fp` was a family of its own. One family is the stricter choice.

| Check | Margin | Experiment | Status on machine 2 |
|---|---|---|---|
| Clock and counters give the same slowdown | 0.5 points | `stopwatch` | **Confirmatory** |
| The ruler costs nothing | 0.5 points | `stopwatch` | **Confirmatory** |
| The model predicts the cost per sample of working sets it was not fitted on | 10%, relative | `memory` | **Confirmatory** |
| Timer-driven and eBPF profilers have no uncounted time | 5% of their cost | `mechanism` | **Confirmatory**, but it does not discriminate here (see below) |
| Profiling a service at 99 Hz loses no throughput | 1% | `services` | **Confirmatory** |
| The model predicts the CPU taken by the frame-pointer programs at 100K | ±10%, relative | `heldout_fp` | **Confirmatory** |
| Handler time rises one-for-one with uncounted time | slope 1 ± 0.10 | `nmi` | **Not applicable**: reported, not interpreted (see below) |

**The model decision rule** (leave one program out, mean relative error at most 10% and lower than every rival's) applies unchanged. The pilot did not meet it (14.4%; linear in rate 5.8%), on 3 blocks and with no valid period below 20K.

### The handler check does not apply

Its premise is that a sample has uncounted time that the handler explains. On machine 2 the uncounted time is close to zero, so the slope of handler time on uncounted time is a ratio of a large number to a tiny one (pilot: 889). The check stays in the report and in the Holm family. Keeping it can only make the other checks harder to confirm. Its verdict is **not** evidence for or against the handler explanation. Whether the handler is the cost is examined, exploratorily, from its traced time against the counted kernel cycles per sample.

### The timer check cannot fail for the usual reason

With almost nothing uncounted for any profiler, "no uncounted time" is expected for timer-driven and eBPF profilers too. A "Confirmed" here shows that machine 2 has no blind spot for them. It does not show that they avoid one that perf has, as it did on machine 1.

## Exploratory

Reported as estimates with 95% intervals, without a verdict:

- the split of the cost per sample into counted (k) and uncounted (x) cycles, and the counted handler (`nmi`: traced handler time against k);
- the cost per stack frame, counted or uncounted (`depth`, `callgraph`);
- where the cliff falls: the shortest measurable period, and the share of invalid windows at each period of `rate` and `selfsample`;
- `freqmode`, `gaps`, `loadcurve`, `scope`, `heldout`;
- `replicate`, `mitigations` and `tick` over reboots. GHES is not on this machine's NMI path (`results/machine2-checks.txt`), so the campaign has no GHES-off boots;
- **the comparison between the machines** (below).

## Comparing the machines

- Exploratory throughout. Two machines differ in vendor, generation, clock, caches and firmware at once, so a difference cannot be put down to one cause.
- What is compared: the **total** cost per sample (k + x) and the CPU taken at the same period and program. The split into k and x depends on the machine, and the paper must say so.
- A claim made from machine 1 alone is said to hold on both machines only if machine 2 confirms it, or, for an estimate, if machine 2's 95% interval contains machine 1's estimate. Otherwise the claim is stated as machine 1's.
- Cells that are invalid on one machine (here: periods up to 10K) are left out of the comparison and listed.
