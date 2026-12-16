# Audit of the existing experiments

Audited in December 2026: the code at commit `feed02c` and the data in [results/main](results/main) (10,014 measurement attempts, 16 boots). Covers the 15 experiments run so far: `nmi`, `stopwatch`, `selfsample`, `rate`, `depth`, `memory`, `callgraph`, `mechanism`, `uncore`, `heldout`, `services`, `replicate`, `freqmode`, `gaps`, `loadcurve`.

**PASS**: checked and correct. **CONCERN**: correct, but it limits a claim or must be disclosed. **FAIL**: wrong.

## Verdict

The measurements and the arithmetic are sound: a recomputation that shares no code with the analysis reproduces all 112 published numbers checked. Two things are wrong, and one headline is weaker than it reads.

| | Finding | Effect on the paper |
|---|---|---|
| **FAIL** [A8](#a-code) | nginx's load levels are mislabelled: its "90%" was 83% | The M/M/c prediction at that point is 1.85, not 5.68 (measured 1.78). Matches rise from 5 to 8 of 25 |
| **FAIL** [A9](#a-code) | The services' stack depth was read from the first seconds of each run only | The service predictions rest on unrepresentative depths. At worst, part of the "1.4-2.1 times more than predicted" gap is ours: deeper stacks could close it for Java, but not for the other four |
| **CONCERN** [C4](#c-recomputation) | "3.8% error on programs left out" leaves the program's twins in the training set | With the whole family left out: 17.1% overall, 57.4% on the 1 MB chase family. State both |

The central findings stand: the hidden handler time, the cliff, the GHES share and the fixed cost of `-F`.

## A. Code

Line numbers refer to the current files unless a commit is given.

| # | Check | Verdict | Evidence | Impact |
|---|---|---|---|---|
| A1 | Configurations match README section 5 | PASS | [experiments.py](metaprof/experiments.py); every group in the CSVs holds exactly its experiment's configurations | none |
| A2 | Order randomised, seeded by experiment, boot and block | PASS | `seed_for` and `_group` in [runner.py](metaprof/runner.py). Position against configuration, permutation p: callgraph .10, depth .11, freqmode .23, gaps .48, heldout .60, loadcurve .57, mechanism .82, memory .54, nmi .05, rate .38, replicate .92, selfsample .60, services .63, stopwatch .21, uncore .07 | none. `nmi` is borderline, as 1 test in 15 may be |
| A3 | `none` and `none2` in every group | PASS | `Experiment.all_configs`; CSVs | none |
| A4 | 0.5 s settling, 5 s windows, rotating cache event, at most 3 attempts | PASS | `_window` in [backend.py](metaprof/backend.py); `max_attempts` in [testbed.toml](config/testbed.toml). No attempt above 3; no window off by more than 1% | none |
| A5 | CPU pinning | PASS, with a CONCERN for services | `taskset` in [profilers.py](metaprof/profilers.py) and [perfstat.py](metaprof/perfstat.py); preflight checks isolation and siblings. **Service CPUs 1-2 are not isolated, and their siblings (17, 18) are not controlled** | Extra noise in `services` and `loadcurve`. Both sides of each comparison share it. Disclose |
| A6 | Validity rules | **CONCERN, fixed for `heldout`** | The 90-110% sample-count rule covered windows only. `services`, `stopwatch` and `heldout` recorded no expected count and relied on a weaker rule (at least 80% of the configuration's median rate, `_pair` in [data.py](metaprof/analysis/data.py)) | None on published numbers: the 80% rule dropped 0 runs, and `heldout` sample counts are 1.000-1.001 of the expected. `services` and `stopwatch` still rely on the 80% rule |
| A7 | Service load: Poisson arrivals, latency from the intended time, generator not the bottleneck | PASS | [loadgen/main.go](services/loadgen/main.go): exponential gaps, `now.Sub(from)` with the intended arrival; seed = block + 1, so arrivals are identical within a group. Achieved/offered rate 0.985-1.015. Service CPUs 99-106% busy at saturation | none |
| A8 | Load levels are what they are called | **FAIL (nginx), fixed in the analysis** | Loads are a share of one calibration run per session (`svc.capacity`). For nginx that gave 39,291 requests/s; its 20 unprofiled saturation runs averaged 42,739 (+8.8%). Others are within about 1% | See [below](#numbers-that-change) |
| A9 | Stack depth of the services | **FAIL, fixed in the code; old data cannot be repaired** | `mean_depth(limit_lines=200_000)` in `profilers.py` at `feed02c`. At 999 Hz that is the first 1.3-2.2 s for nginx and redis and 5-10 s for the others, which includes warm-up | See [below](#numbers-that-change). `scope` measures the depth again, over whole runs |
| A10 | Uncounted cycles: unprofiled cycle rate minus profiled | PASS | `_pair`, `kind == "window"`, in [data.py](metaprof/analysis/data.py). Tested on a program that spends 90% of its time in the kernel | none |
| A11 | The program's own kernel time is removed from k | CONCERN, small | `own_k = bk * (1 - slowdown)` also scales the scheduler tick, which does not shrink when the program slows | Overstates the CPU taken by at most about 0.3 points at 5K and 0.03 points at 100K |
| A12 | Model equations match README section 4 | PASS | `g`, `kx` and `stolen` in [model.py](metaprof/analysis/model.py): g = c(r+r0)/(c(r+r0)+h), and (k+x)/(c+x), (k+x)/(c+k+x), F(k+x)/f | none |
| A13 | Leave-one-program-out without leakage | PASS as defined; see C4 | `select` chooses the cache event inside each fold. `memory` and `heldout` never enter the fit | Nested correctly, but the programs are not independent |
| A14 | Bootstrap, TOST, Holm | PASS | [stats.py](metaprof/analysis/stats.py). Boots are resampled only with 5 or more; TOST confirms about 5% of the time at the margin; both tested in [test_analysis.py](tests/test_analysis.py) | none |
| A15 | Independence assumed by the `stopwatch` test | CONCERN | It compares clock runs with windows pooled over up to 10 boots, treated as independent | With windows from the same boot only, the differences at 100K are +0.082 and +0.049 points instead of +0.108 and +0.133. Still far inside the 0.5-point margin |
| A16 | Throttling could explain the silently stopped runs | PASS (ruled out) | `harden` sets `perf_cpu_time_max_percent` to 0. `perf_sample_event_took` in Linux 6.8 then returns at once: no "interrupt took too long" message and no lower rate limit. All 85 rejected runs also have 0 THROTTLE records | The cause is still unknown. The paper can say these two are excluded. The message asked for in `gaps` cannot appear on a hardened machine |

## B. Data

| # | Check | Verdict | Evidence | Impact |
|---|---|---|---|---|
| B1 | Completeness | PASS | 10,014 attempts, 85 rejected, 1 cell lost (`gaps`). No missing block, duplicate row or impossible value: `python3 scripts/recompute.py results/main` | none |
| B2 | No valid row breaks a validity rule | PASS | Same script | none |
| B3 | Order effects in the placebo | PASS | `rate`: being measured first shifts `none2` by 0.015 points | none |
| B4 | Boots identical apart from what was varied | PASS | 16 `state_<boot>.json`: one kernel, perf, microcode and set of settings; the GHES tag agrees with each command line; no uncommitted changes | none |
| B5 | Which code wrote which rows | CONCERN, fixed | `state_ebe7350a.json` says `59fa6b6`, but `freqmode`, `gaps`, `loadcurve` and `xz_long` ran on that boot with later code (they first exist in `19bdb8d`). The file is written once per boot | Provenance only. README section 2 is incomplete. Every new row now has a `code` column |
| B6 | The plan came before the data | PASS, with a CONCERN | Commit `59fa6b6` is dated 2026-12-13 01:18:06; the first row 01:23:11; the tag is on the remote. **`analysis-plan-v1` is a lightweight tag, so it has no date or author of its own** | Use `git tag -a` for v1.1 |
| B7 | `services` interrupted | CONCERN | Stopped in block 13 (13 December, 18:18) by a Docker DNS failure; resumed on the same boot on 14 December at 15:22 | Unprofiled throughput before and after differs by at most 0.4%. Disclose |
| B8 | GHES-off boots against the interrupt trace | PASS | Reboots: 1.47 and 1.98 µs per sample. Trace of the same handler: 1.54 and 1.96 µs | Two methods agree |
| B9 | Mean latency at 90% load | CONCERN | PostgreSQL's mean ratio of 12.31 has a median of 6.56 | Report medians next to the means |
| B10 | "New working sets" in the confirmatory check on `memory` | CONCERN | Of the working sets in that check, only 8192 KB is new to the model; the others are in the fit at other depths or periods | Say "one new working set, and new combinations" |
| B11 | Sampling rate reached in services | CONCERN | About 5% below the requested rate at 4,999 Hz | The predictions assume the requested rate and are therefore slightly high: the true gap is slightly larger |

## C. Recomputation

[scripts/recompute.py](scripts/recompute.py) imports nothing from `metaprof`.

| # | Check | Verdict | Evidence | Impact |
|---|---|---|---|---|
| C1 | Published numbers | PASS | **0 of 112 differ by more than rounding.** Handler slope 1.00595, offset 187.4 ns; model errors 3.76 / 8.93 / 25.85 / 12.31%; held-out 4.53%; fixed cost of `-F` 0.2747%; 9 boots 11.379% [11.332, 11.432] | none |
| C2 | Choice of the cache event | PASS | L2 misses win in all 13 folds | none |
| C3 | Rivals fitted fairly | PASS | Same folds, same points | none |
| C4 | What "left out" means | **CONCERN** | 7 of the 13 programs are the same 1 MB pointer chase at different stack depths. Leaving out whole families: section 4 of the [re-analysis](results/main-reanalysis/report.md) | See [below](#numbers-that-change) |
| C5 | Parameter uncertainty | PASS | 400 bootstrap fits: k0, x0, x1 and m within about 1%, k1 within 2%. h and r0 sit on a search grid and barely move. Strongest correlation: k0 with k1, -0.63 | New table. These intervals cover noise, not the choice of programs |

## Numbers that change

`results/main` was not edited or re-analysed in this audit. The corrected analysis is in [results/main-reanalysis](results/main-reanalysis/report.md), a copy. No confirmatory verdict changes.

**Model error when a family is left out (C4)**

| Model | One program left out (published) | One family left out |
|---|---|---|
| **Proposed** | **3.8%** | **17.1%** |
| Constant cost per sample | 8.9% | 22.7% |
| Linear in the rate | 25.8% | 69.8% |
| Power law | 12.3% | not usable |

| Family left out | Error |
|---|---|
| `alu_1k` | 2.3% |
| `branchy_16384k` | 4.7% |
| `chase_16k` | 0.6% |
| `chase_128k` | 5.2% |
| `chase_262144k` | 4.1% |
| **`chase_1024k`** (all stack depths) | **57.4%** (7.1% at depth 4) |

The 57.4% is not a failure of the equations. Without that family, every program in the fit has a stack depth of 4, so the cost per frame m cannot be estimated at all. It means the published figure does not show that m carries over to other programs. The only evidence for that is `memory` at depth 64 (errors of 1-8%). `heldout_fp` is built to test it.

**Queueing model with the real load (A8)**

| nginx, nominal load | Real load | Measured | M/M/c published | M/M/c corrected |
|---|---|---|---|---|
| 30% | 27.6% | 1.011 | 1.111 | 1.108 |
| 50% | 46.0% | 1.113 | 1.164 | 1.149 |
| 70% | 64.4% | 1.224 | 1.333 | 1.259 |
| 80% | 73.5% | 1.365 | 1.645 | 1.404 |
| 90% | 82.7% | 1.782 | 5.681 | 1.853 |

PostgreSQL at 90% also moves, from 3.60 to 5.16 (measured 12.31), because the curve is steep there. Over all services, M/M/c now matches **8 of 25** cases, not 5. The M/G/c version matches 9, with a larger mean error (12.4% against 11.0%), so variable service times do not explain the misses.

**Service predictions with other stack depths (A9).** The true depths were not recorded. The worst case is 127 frames, the most perf records:

| Service at 4,999 Hz | Measured loss | Predicted (published) | Predicted with 127 frames |
|---|---|---|---|
| nginx | 8.31% | 5.00% | 6.19% |
| Redis | 7.34% | 5.17% | 6.01% |
| PostgreSQL | 7.32% | 3.52% | 6.19% |
| Go API | 6.31% | 3.40% | 5.97% |
| Java API | 5.47% | 3.42% | 5.89% |

So the gap survives for the first four services even in the worst case, though it may be much smaller than published. For Java it may not exist. Until `scope` has run, write "up to 1.4-2.1 times".

## Bugs fixed

Each has a regression test in `Regressions`, [tests/test_addendum.py](tests/test_addendum.py). The first two tests were also run against the old code, which fails them.

| Bug | Fix | Test |
|---|---|---|
| A9: stack depth from the first 200,000 lines | `mean_depth` reads the whole run | `test_stack_depth_covers_the_whole_run` |
| A6: no sample-count rule for fixed-work programs | `expected_for_work` | `test_heldout_programs_obey_the_sample_count_rule` |
| B5: one commit recorded per boot | `code` column in every row | `test_every_row_names_the_code_that_wrote_it` |
| A8: nominal load used as the real one | `Report.true_load` | `test_queue_uses_the_real_load` |

Not fixed, because it would change the definition of published quantities: A11.

## README edits to make

The README was left alone. These sentences need changing:

1. **Headline 3 and section 7.4**: give 17.1% (family left out) next to 3.8%.
2. **Headline 4, sections 7.13, 8 and 10**: "firmware" should be "the platform GHES NMI handler". The firmware sets up the error source; the code that runs on every sample is the kernel's.
3. **Section 2**: the follow-ups ran with later code than the state file says (B5).
4. **Sections 7.10, 7.11 and 9**: the stack-depth problem (A9), and Java's gap.
5. **Section 7.12**: 8 of 25, not 5; "wrong in both directions at 90%" no longer holds for nginx. Replace Figure 9 with the one in `results/main-reanalysis/figures`.
6. **Section 6**: link ANALYSIS_PLAN_ADDENDUM.md.

## Limits of this audit

- **Earlier changes to `results/main`.** Before the rule not to touch that folder, this session had already regenerated its `report.md` (one sentence about GHES), `model.json` (formatting) and `figures/`. The CSVs and state files are as committed (`git status results/main` lists no CSV). Nothing in the folder changed during the audit; checksums of all 58 files were compared before and after.
- **Nothing was run on the server.** What the hardware does now, its `CONFIG_HZ`, and whether the cause of the stopped runs is still there cannot be seen from here.
