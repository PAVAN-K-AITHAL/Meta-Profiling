# Addendum to the analysis plan (v1.1)

Extends the plan in [README section 6](README.md#6-analysis-plan), tagged `analysis-plan-v1`. Written in December 2026, after the results in `results/main` were known and **before any run of the experiments below**. To be tagged `analysis-plan-v1.1` before the first of those runs:

```bash
git tag -a analysis-plan-v1.1 -m "Addendum: mitigations, scope, tick, heldout_fp, gaps diagnostics"
git push origin analysis-plan-v1.1
```

Use `-a`: an annotated tag records who made it and when. The first tag did not ([AUDIT.md](AUDIT.md), B6).

## Summary

| Experiment | Question | Status | Where it runs |
|---|---|---|---|
| `heldout_fp` | Does the cost per stack frame hold for real programs? | **Confirmatory**: 4 checks at 100K. The rest exploratory | One normal boot, 20 blocks |
| `scope` | Do context switches explain why services lose more than predicted? | Exploratory | One normal boot, 10 blocks |
| `gaps` with diagnostics | What do the kernel and perf report when sampling stops? | Exploratory | One normal boot, 10 blocks |
| `mitigations` | What do GHES and the security mitigations add to each sample? | Exploratory | At least 5 boots each: as shipped, GHES off, mitigations off; 5 blocks per boot |
| `tick` | Is the fixed cost of `-F` the work perf does at each scheduler tick? | Exploratory | At least 5 boots each: as shipped, `nohz_full`; 5 blocks per boot |

All runs go into a new session, `addendum`. The cost model comes from `results/main` and is **not refitted** (`analyze addendum --model main`). `results/main` is not changed.

The four confirmatory checks are Holm-corrected together at alpha = 0.05. They are a family of their own: the verdicts of v1 are already reported and are not reopened.

## Rules for every experiment

- Unchanged from v1: random order within each group, `none` and `none2` in every group, 5 s windows after 0.5 s of settling, at most 3 attempts, and intervals that resample boots when there are at least 5 and blocks otherwise.
- **Excluded**: windows with lost or throttled samples, a missing or multiplexed counter, or (fixed periods) under 90% or over 110% of the expected samples. New: this last rule now covers fixed-work programs too, so it applies to `heldout_fp`.
- Service runs keep the v1 rule: below 80% of the configuration's usual sample rate is excluded.
- Every attempt stays in the CSV. Rejected ones are counted in the report.
- If the machine lacks something an experiment needs, the affected configurations are skipped and the report gives the reason.
- "Not confirmed" is a finding. Margins do not change after the data are seen.

## `heldout_fp`: confirmatory

**Question.** In `heldout`, the distribution's binaries have no frame pointers, so perf recorded short stacks and the per-frame term m was hardly tested. The audit adds that the published 3.8% error says little about m either (C4).

**Method.** xz 5.4.7, GNU sort 9.4, and Python 3.12.8 with SQLite 3.45.3, built by [scripts/build_fp.sh](scripts/build_fp.sh) from pinned sources with `-fno-omit-frame-pointer`. Same inputs and work as `heldout`. Periods 2M, 500K and 100K; 20 blocks.

**Hypothesis.** The model fitted on `results/main` predicts the CPU taken from each program.

**Checks.** For `xz_fp`, `sort_fp`, `json_fp` and `sqlite_fp` at 100K: the relative difference between measured and predicted CPU taken lies within **±10%** (TOST). The margin is the one v1 set for the model.

**Exploratory.** The other periods, where noise is large relative to the cost, and the error of the same model with m set to 0. If that error is no larger, these programs did not test m, and the paper must say so whatever the checks show.

**Known limits.** The system's C library may lack frame pointers, which ends some stacks early. Python-to-Python calls add no C frame since Python 3.11. Both make stacks shorter than the source suggests; the model uses the depth perf recorded.

## `scope`: exploratory

**Question.** Services lose 1.4-2.1 times more than the model predicts. The model was fitted on programs that run alone and hardly ever switch.

**Method.** Five services at saturation; perf at 99, 999 and 4,999 Hz, per CPU (`-C`, as before) and per task (`-p`, children inherited). Context switches and migrations are counted in every run, and perf's MMAP, COMM, FORK and EXIT records in every profiled one. Stack depth is now read from the whole run.

**Hypotheses.**
1. `-p` costs more than `-C`, and more so in services that switch often, because a per-task event is taken off and put back at each switch.
2. A fixed cost per switch explains the gap.

**Test.** Gap = measured loss minus prediction. The cost per switch is the slope through the origin of gap against switches per second per CPU, estimated on four services and applied to the fifth, in turn. **The covariate closes the gap if it at least halves the mean absolute gap.** Otherwise it does not, whatever its slope. Reported separately for `-C` and `-p`.

**Limits.** Five services are few, and their switch rates go together with much else (system calls, network work). A good fit would not prove that switches are the cause. Part of the gap may come from the wrong stack depths found in the audit (A9): compare the new predictions with the old first.

## `mitigations`: exploratory

**Question.** Which part of k (counted) and x (uncounted) cycles per sample comes from the platform GHES NMI handler, and which from the CPU's security mitigations?

**Method.** The 4-frame and the 64-frame program at 500K and 100K, and at 100K with the NMI handlers traced, on three kinds of boot.

**Hypotheses.**
1. GHES off lowers k by 1.5-2 µs per sample (3,000-4,200 cycles) and leaves x alone. `replicate` has already shown this; here it is repeated.
2. Mitigations off lowers x more than k, because page-table isolation and buffer clearing act at entry and exit, outside the counted span.
3. The mitigations' part does not depend on stack depth.

**Analysis.** Differences from the boots as shipped, with intervals that resample the boots of each kind separately.

**Excluded.** A boot whose actual kind is not the planned one; the campaign checks this and stops. With fewer than 5 boots of a kind, the intervals describe single boots and no claim is made.

## `tick`: exploratory

**Question.** `-F` costs about 0.28% of a CPU beyond its samples. Is that the work perf does at every scheduler tick to adjust the period?

**Method.** `-F` at 10, 99 and 999 Hz against fixed periods of about the same sample rate (210M, 21M, 2.1M). Scheduler ticks are counted in every run. In separate, traced runs the kernel's function profiler times the functions named in `[tick]` in [config/testbed.toml](config/testbed.toml). `CONFIG_HZ` is recorded.

**Hypotheses.**
1. On normal boots, the time in those functions matches the fixed cost, and the cost does not depend on the sampling rate.
2. On `nohz_full` boots, **the fixed cost does not disappear.**

**Why hypothesis 2 is not the original one.** The first idea was that the cost would vanish with `nohz_full`. The kernel source says otherwise. In Linux 6.8, `account_freq_event_nohz` in `kernel/events/core.c` sets `TICK_DEP_BIT_PERF_EVENTS` as soon as any `-F` event exists, which forbids every CPU to stop its tick. So on a `nohz_full` CPU, `-c` should run without ticks while `-F` brings them back. The fixed cost should stay the same or *grow*, because it now includes the whole tick and not only perf's part. If it does vanish, this reading of the source is wrong.

**Not testable here.** Whether the cost scales with the tick *rate*: `CONFIG_HZ` is fixed when the kernel is built. The time per tick from the function profiler is the substitute.

**Reading rules.**
- If unprofiled runs on a `nohz_full` boot still show more than about 10 ticks per second, the setting did not take effect. Do not interpret those boots.
- `nohz_full` also makes each kernel entry slightly dearer. Compare each run only with the unprofiled run of its own group, as the analysis does; do not compare k or x across the two kinds of boot.
- Traced runs are used only for the time per call, never for the fixed cost.

## `gaps` with diagnostics: exploratory

**Question.** Why do some runs at periods of 20K or less stop sampling without any report?

**Method.** The same cells as `gaps` in v1. Around every window, the kernel log is compared and `perf_cpu_time_max_percent` and `perf_event_max_sample_rate` are read. perf record's CPU time and its buffer wake-ups are recorded. New kernel messages go to `kernel.log` in the session.

**Already excluded.** The obvious suspect is the kernel slowing perf down after "interrupt took too long". That cannot have happened: `harden` sets `perf_cpu_time_max_percent` to 0, and then the kernel neither logs the message nor lowers the limit ([AUDIT.md](AUDIT.md), A16). On a hardened machine these two columns must be 0%. Anything else means that the hardening failed.

**What is left to see.** Any other kernel message, a starved or overloaded perf record (CPU time, wake-ups), or nothing. If nothing differs between rejected and valid runs, report that the cause was not found.

## Analysis upgrades

These need no new data. They are exploratory and are applied to a copy of the v1 data, `results/main-reanalysis`:

- **Leave one family out**: programs that differ only in stack depth are left out together.
- **Parameter uncertainty**: intervals and correlations for the seven parameters, from 400 bootstrap samples of blocks.
- **M/G/c**: the Allen-Cunneen approximation next to M/M/c, with the variability of service times estimated from unprofiled runs at the lowest load.
- **Real load**: offered rate over the measured saturated throughput, instead of the nominal percentage.
