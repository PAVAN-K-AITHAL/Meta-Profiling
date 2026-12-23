# Outline

Words: target, and as written (approximate, captions included, tables not).

| Section | Content | Figures, tables | Target | Written |
|---|---|---|---|---|
| Abstract | Purpose, method, findings, conclusion | | 250 | 241 |
| 1 Introduction | Sampling is everywhere and its cost is stated from habit. Counters stop in perf's handler, so they miss much of the cost. Five questions, five contributions, outline | | 700 | 690 |
| 2 Background | Counter overflow and NMI; frozen counters; `-c` and `-F`; unwinding; timer-driven profilers; the GHES handler | | 500 | 470 |
| 3 Related work | By theme, then recent articles of this journal, then how we differ | | 900 | 860 |
| 4 Methodology | The external ruler; definitions of k, x, cost per sample, CPU time taken, slowdown; groups and blocks; validity; statistics; plans and deviations | | 1,200 | 1,130 |
| 5 Cost model | Derivation of the cliff; eviction and frames; fitting, selection, rivals; link to latency | | 800 | 790 |
| 6 Experimental setup | Server, workloads, profilers, list of experiments | Tables 1-3 | 600 | 500 |
| 7 Results | Data quality, then Q1 to Q5, confirmatory before exploratory | Figs. 1-10, Tables 4-11 | 3,300 | 3,680 |
| 8 Discussion | Hidden cost; varying cost; platform; fixed cost; `-p` against `-C`; services as a lower bound; advice | | 800 | 780 |
| 9 Limitations | One machine, two kernels, settings, services, inference, boots, analysis decisions | | 500 | 600 |
| 10 Conclusions | Findings, the open question, next steps | | 250 | 230 |
| End matter | Placeholders for the authors | | | 130 |
| Appendix A (separate PDF) | Changes to the analysis | Tables A.1, A.2 | 60 | } 270 |
| Appendix B | Hypotheses and outcomes; calibration for each service | Tables B.1, B.2 | 200 | |

**Left out on purpose.** The figure of service losses (`services.pdf`) tells its series apart by colour only; Table 10 carries the same data. The figures `ghes.pdf` and `heldout.pdf` repeat Table 11 with Fig. 10, and Table 9. Operating instructions from the README are not part of the paper.
