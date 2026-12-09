# Paper: Profiling the Profiler (redraft, Dec 2026)

`main.tex` (IEEEtran, two-column) + `refs.bib`. Build on Overleaf or with
`latexmk -pdf main.tex`. Figures are regenerated from the raw CSV with:

```bash
python paper/scripts/make_figures.py \
  meta_profiling_deliverables/results/archive_bpftrace/hypotheses_dummy_20260715_161841.csv
```

That script also writes `figures/numbers.txt`, which holds every statistic quoted in the paper.

## Corrections relative to the July pilot draft

| July draft said | Data / code actually shows |
|---|---|
| Ruler = `perf stat` + bpftrace | July data used the bpftrace ruler only (50K-cycle overflow quanta) |
| `isolcpus=6,7,14,15,22,23,30,31` | `isolcpus=6,7,14,15` (HT siblings schedulable). The hardening script does move IRQs and stop NTP, but no record shows it was run for the July campaign |
| H3 by paired t-test | Code used unpaired Welch/Mann-Whitney; redraft re-analyzes as paired |
| H4 = TOST | Dummy-workload H4 is a one-sided non-inferiority test; that is the correct test for a ratio >= 0 |
| Cache-miss TOST fails due to "high variance" | It fails because of ratio-of-means vs mean-of-ratios on a non-stationary workload (0.044% vs 5.3%) |
| `-g` cost is due to `kallsyms_expand_symbol` symbol resolution | The ftrace covered perf start-up (`/proc/kallsyms` read); `-g` cost seen by the ruler is drain/wake-up cost |
| "30-60% of overhead" (abstract) | No data supports this number; removed |
| Workload 11.73 G cycles / 5 s | Exceeds the 10.5 G physical maximum at 2.1 GHz; 1000-run value is 10.006 G |
| GWP/DCPI "Google's DCPI"; bperf, Tintin titles | DCPI is DEC (SOSP'97); titles fixed (see refs.bib) |

## Pending (red `\pending{}` markers in the PDF)

Each item is produced by one experiment in `../meta_profiling_deliverables/suite/` (see its README):

1. Re-run H1-H3 with the counting-mode `perf stat` ruler, measuring workload-side cost too: **E1**.
2. Go API H4 under constant work (two-sided TOST + per-request cost): **E3**. The July Go API runner sent GET to the POST-only `/compute` endpoint, so no earlier Go API number may be used.
3. Throttle/lost-sample counts per window (explains the H2 plateau): recorded in every trial (`prof_lost`, `prof_throttle`, `throttled_sysctl`).
4. Direct measurement of perf start-up cost: **E4**.
5. Ruler audit (noise floor, ruler perturbation, bpftrace coupling) for the "Auditing the Ruler" section: **E0**.
6. Deployment configurations and eBPF comparison: **E2**. Corrected July replication: **E5** (optional).
7. Artifact URL.
