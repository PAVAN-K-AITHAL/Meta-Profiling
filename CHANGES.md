# Changes: audit and addendum (December 2026)

Every file touched for the audit, the literature review and the addendum's experiments. Nothing was run on the server and nothing in `results/main` was edited for this work (see the last section).

## New documents

| File | Why |
|---|---|
| [AUDIT.md](AUDIT.md) | Verdict and evidence for every check of the existing experiments; what changes in the published numbers |
| [research.md](research.md), [references.bib](references.bib) | Literature, novelty, threats to it, suggested contributions |
| [ANALYSIS_PLAN_ADDENDUM.md](ANALYSIS_PLAN_ADDENDUM.md) | Questions, hypotheses, margins and exclusions, to be tagged `analysis-plan-v1.1` before any run |
| [MACHINE1_RUNBOOK.md](MACHINE1_RUNBOOK.md) | New part "Addendum"; two messages updated |
| CHANGES.md | This list |

## Bugs fixed

Details and effects are in [AUDIT.md](AUDIT.md). Tests: class `Regressions` in [tests/test_addendum.py](tests/test_addendum.py).

1. Stack depth was read from the first 200,000 lines of a recording, not from the whole run ([profilers.py](metaprof/profilers.py)).
2. Fixed-work programs had no sample-count rule ([backend.py](metaprof/backend.py)).
3. The commit was recorded once per boot, though one boot ran several versions ([runner.py](metaprof/runner.py), column `code`).
4. The queueing model used the nominal load instead of the real one ([report.py](metaprof/analysis/report.py), `true_load`).

## Code

| File | Change |
|---|---|
| [metaprof/experiments.py](metaprof/experiments.py) | `mitigations`, `scope`, `tick`, `heldout_fp`; `gaps` with diagnostics; the boot kinds each experiment allows |
| [metaprof/profilers.py](metaprof/profilers.py) | Per-task profiling (`-p`); perf record's CPU time, wake-ups and bookkeeping records; bug 1 |
| [metaprof/ftrace.py](metaprof/ftrace.py) (new) | The kernel's function profiler, for `tick` |
| [metaprof/nmitrace.py](metaprof/nmitrace.py) | Reports whether the tracepoint exists; wording |
| [metaprof/perfstat.py](metaprof/perfstat.py) | Context switches and migrations |
| [metaprof/backend.py](metaprof/backend.py) | Kernel-log and limit checks around each window, tick counts, the new programs; bug 2 |
| [metaprof/services.py](metaprof/services.py), [loadgen/main.go](services/loadgen/main.go) | Process ids of a service; standard deviation of latency |
| [metaprof/system.py](metaprof/system.py) | `nohz-full` boots, `CONFIG_HZ`, feature detection and skip reasons |
| [metaprof/runner.py](metaprof/runner.py) | New columns at the end of the CSVs, none renamed or removed; skip reasons saved for the report; simulated boots; bug 3 |
| [metaprof/simulate.py](metaprof/simulate.py) | Known truths for every new experiment and boot kind |
| [metaprof/__main__.py](metaprof/__main__.py) | `doctor` lists what the new experiments need; `analyze --model SESSION`; `bootkind`; experiments a boot kind does not allow are skipped |
| [metaprof/config.py](metaprof/config.py), [config/testbed.toml](config/testbed.toml) | Folder of the frame-pointer builds; `[tick]`: kernel function names and the timer interrupt's row |
| [metaprof/analysis/addendum.py](metaprof/analysis/addendum.py) (new) | Report sections 17-20 and the `gaps` diagnostics |
| [metaprof/analysis/model.py](metaprof/analysis/model.py), [stats.py](metaprof/analysis/stats.py) | Leave one family out; parameter bootstrap; M/G/c; difference between two sets of boots |
| [metaprof/analysis/report.py](metaprof/analysis/report.py) | The new tables, skip reasons, a model from another session, "platform GHES NMI handler" instead of "firmware"; bug 4 |
| [metaprof/analysis/figures.py](metaprof/analysis/figures.py) | Four new figures; M/G/c and the real load in the latency figure; GHES labels |
| [metaprof/analysis/data.py](metaprof/analysis/data.py) | The new text columns and boot kind |
| [scripts/recompute.py](scripts/recompute.py) (new) | Independent recomputation; works on any session |
| [scripts/build_fp.sh](scripts/build_fp.sh) (new), [.gitignore](.gitignore) | Programs with frame pointers, from pinned sources |
| [scripts/reboot_campaign.sh](scripts/reboot_campaign.sh) | `--nohz-full` and `--run=`; checks that each boot is the planned kind |
| [tests/test_addendum.py](tests/test_addendum.py) (new), [tests/test_analysis.py](tests/test_analysis.py) | 28 new tests; the end-to-end test covers the new experiments |

## Results

- **[results/main-reanalysis](results/main-reanalysis/report.md)** (new): a copy of `results/main`, analysed with the corrected code.
- **`results/main`**: unchanged during this work; checksums of all 58 files match. Its `report.md`, `model.json` and figures do show as modified in git. That is from the README rewrite earlier in the same working copy, before the audit: one sentence, number formatting, and extra figures. The measurements (CSVs, state files) are as committed.

## Also uncommitted, from before this work

`README.md` (rewritten) and `Meta-Profiling.pdf`. The README edits that the audit calls for are listed at the end of [AUDIT.md](AUDIT.md) and have **not** been made.
