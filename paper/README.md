# Paper: Who Pays for the Profiler? (redraft, Dec 2026)

`main.tex` (IEEEtran, two-column) + `refs.bib`. Build on Overleaf or with
`latexmk -pdf main.tex`. For double-blind review, change `\anonfalse` to
`\anontrue` near the top of `main.tex`. This hides the authors and the artifact URL.

Every figure and every number in the paper comes from the session
`meta_profiling_deliverables/results/paper_20261128_232001`:

```bash
# from the repository root (Windows: set PYTHONUTF8=1 first)
python paper/scripts/make_figures.py                 # default session
python paper/scripts/make_figures.py <session_dir>   # another session
```

The script reuses `common/analyze_v2.py` (`build_windows`). It writes
`figures/fig_breakdown.pdf`, `fig_depth.pdf`, `fig_h2.pdf`, `fig_h3.pdf` and
`fig_goapi.pdf`, plus `figures/numbers.txt`, which lists every statistic
quoted in the text.

## Pending (red `\pending{}` markers in the PDF)

Each marker is filled by one phase of `run_paper_experiments.sh`. All of them
run with a single command (about 4.5 h, root, on the testbed):

```bash
cd meta_profiling_deliverables
sudo bash run_paper_experiments.sh --session paper_20261128_232001 followup
```

| Marker | Phase | Fills |
|---|---|---|
| H2 sweep on `synth_wl` | `h2synth`, `xcheck2` | H2 rate sweep at depth 3; settles the H2 inversion |
| Direct PMI timing (twice) | `nmi` | `nmi:nmi_handler` time vs. uncounted cycles |
| H5 results | `h5` | perf cycles / cpu-clock / BCC / bpftrace at 99, 999, 4999 Hz |
| Lifecycle results | `lifecycle` | fixed per-launch cost and break-even session length |
| Repository URL | none | anonymized artifact link |

After the run, regenerate `report.md` (the `analyze` step at the end of `followup`
does this), copy the numbers into the marked paragraphs, and add `fig_h5_mechanisms.pdf`.

## Corrections relative to the July pilot draft

| July draft said | Data / code actually shows |
|---|---|
| Ruler = `perf stat` + bpftrace | The July data used the bpftrace ruler only (50K-cycle overflow quanta). The new data uses two-sided `perf stat` |
| H3 by paired t-test | The code used unpaired Welch/Mann-Whitney; the redraft uses paired blocks |
| Cache-miss TOST fails due to "high variance" | It fails because the ratio of means differs from the mean of ratios on a non-stationary workload (0.044% vs 5.3%) |
| `-g` cost is due to `kallsyms_expand_symbol` | The ftrace covered perf start-up (the `/proc/kallsyms` read), not steady-state sampling |
| "30-60% of overhead" (abstract) | No data supported it; it is replaced by measured shares (44-75% uncounted with `-g`) |
| Workload 11.73 G cycles / 5 s | That exceeds the 10.5 G physical maximum at 2.1 GHz; the new baseline counts 10.484 G |
| Go API runner | It sent GET to a POST-only endpoint; the Dec 3 run uses POST, so no July Go API number is used |
| "~40x" process-only underestimate | 44x (9.73% vs 0.22% of a core) |

## Note on `analyze_v2.py`'s "conservation check"

`user_lost - kernel_added - uncounted` is zero by construction, because
`uncounted` is defined as the remainder. It is not evidence, and the paper does
not cite it. The independent checks are the stopwatch agreement and, after the
`nmi` phase, the direct NMI timing.
