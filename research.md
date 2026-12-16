# Related work and novelty

Search date: 2026-12-16. Sources searched: web search, Crossref, OpenAlex, arXiv, USENIX, the Linux kernel tree and mailing-list archives. ACM DL, IEEE Xplore and Google Scholar were reached only through their indexed records, not through a logged-in session.

Full bibliographic entries, with a DOI or URL for every work, are in [references.bib](references.bib). The **Read** column says how far each work was checked:

| Code | Meaning |
|---|---|
| T | The relevant sections of the text (or the source code) were read |
| A | The abstract was read and the bibliographic record was checked |
| P | The web or documentation page was opened |
| S | Seen only through search excerpts; read it before citing details |
| M | Bibliographic record checked only; the description is general knowledge |

Before submission, read in full everything marked A, S or M that the paper relies on.

## 1. Summary

Four of the seven findings are weaker as novelty claims than our README suggests.

1. **The GHES cost is already reported and already fixed.** A Linux commit of January 2026 (f2edc1fb9c81, first released in Linux 7.0) says that the GHES check runs on every NMI, costs about 15,000 TSC cycles on an Ice Lake system, and is "enough to disturb efforts to profile system performance". It cuts the check to about 900 cycles. A 2014 patch by Don Zickus had already noticed that the GHES handler ran on every PMU interrupt and slowed perf. We can claim the share of per-sample cost and its effect on a user's slowdown. We cannot claim the discovery.
2. **Uncounted interrupt entry and exit cost was pointed out in 1997.** DCPI measured its handler directly, said that this leaves out interrupt delivery and return, measured about 214 cycles for those in a spin loop, and said the cost should rise under real workloads through cache misses.
3. **The cliff has a documented qualitative form.** The kernel documentation for `perf_cpu_time_max_percent` warns that sampling NMIs can stack up until nothing else runs.
4. **Equivalence tests have been used for computer performance**, in SPARC (2021).

What we did not find anywhere is a validated predictive model of `perf record` cost per sample that covers the counted and uncounted parts, stack depth and the program's cache behaviour. That model, with the external two-sided measurement behind it, should carry the paper. Absence from this search is not proof of absence.

## 2. Key works by area

### 2.1 perf_event and PMU sampling overhead

| Work | What was measured | Platform | Main result | How ours differs | Read |
|---|---|---|---|---|---|
| Anderson et al., DCPI [anderson1997] | Slowdown of a continuous sampling profiler; cycles per sample in the handler and the daemon | DEC Alpha 21064/21164 | 1-3% slowdown at over 5,200 samples/s; handler 202-551 cycles on average, depending on hash-table hits; about 214 cycles of entry and exit that the handler timing misses | Modern x86 and Linux; stack depth; uncounted cost measured on every workload, not only in a spin loop; a predictive model | T |
| Bitzes and Nowak, CERN [nowak2014] | Wall-clock overhead of `perf` in counting, sampling, PEBS and LBR modes, by period and number of events | Intel Ivy Bridge servers, SPEC 2006 and ROOT | Overhead rises as the period falls; multiplexing is a major source; up to about 25%. The authors say separating hardware from software cost needs more detailed instrumentation | We do that separation, and predict the cost. They used 3 runs per configuration and report 0.5-2% variation | T |
| Weaver [weaver2015] | Cost of reading counters from inside a program | Several x86 CPUs, several kernels | perf_event self-monitoring can cost up to ten times more than perfctr or perfmon2 | Counting, not sampling | A |
| Akiyama and Hirofuchi [akiyama2017] | Cost per PEBS record, and a prediction for SPEC CPU 2006 | Intel | About 230-290 ns per PEBS assist; predictions compared with measured run time; cache pollution left for future work | Closest *model* of sampling cost. Ours covers the interrupt path, stacks, and the cache term they left open | A, S |
| Nonell et al. [nonell2018] | PEBS overhead at scale | Xeon Phi, up to 2,048 nodes | 1-10%, driven mainly by the reset value | Fixed-function empirical curves, no decomposition | T |
| Sasongko et al. [sasongko2023] | Accuracy, stability and overhead of PEBS against IBS | Intel and AMD | PEBS samples more finely and accurately; IBS gives more data per sample. OS signal delivery is examined as a cost | Compares hardware facilities; no cost model for `perf record -g` | A |
| Miksits et al. [miksits2024] | Overhead and accuracy of Arm SPE | Ampere | 0.2-3.3% overhead at 94% accuracy or better | Different mechanism | T |
| Moore [moore2002] | Counting against sampling modes | HPC systems | Comparison of the two modes | Background | M |
| Zaparanuks et al. [zaparanuks2009]; Weaver et al. [weaver2013]; Röhl et al. [rohl2014] | Accuracy, overcount and overhead of counter reads | x86 | Counter readings carry infrastructure-dependent error | Supports our use of an external ruler | A |
| Wodislawski and Morrison, PonyTail [ponytail2026] | Slowdown of perf-based PEBS sampling, one sample per 100K cycles, on three latency services | Intel | 13.7% geometric mean; relative overhead falls with service time, not proportionally | Recent, and it reports large costs at a common rate, which supports our motivation. No explanation of the cost | T |
| Volpert et al. [volpert2025]; Craun et al. [craun2024] | eBPF and SystemTap probe cost; eBPF cost on untraced processes | Linux | Measurable cost per probe; untraced processes pay as well | Tracing, not sampling | A |

Two older lines of work come close to our model in spirit. Malony, Reed and Wijshoff [malony1992] and Malony and Shende [malony2005] model and compensate for the perturbation caused by instrumentation (A). Tsafrir [tsafrir2007] varied the timer interrupt rate, measured how much a sort slowed down, found the total linear in the rate (0.5-1.5% at 1000 Hz), and separated direct from indirect cost (A). That is the same two-sided idea applied to timer ticks.

### 2.2 Profiler accuracy and bias

| Work | What was measured | Platform | Main result | How ours differs | Read |
|---|---|---|---|---|---|
| Mytkowicz et al. [mytkowicz2010] | Agreement among four Java profilers | JVM | They often disagree on the hot methods, because samples are not taken at random | Accuracy, not cost | A |
| Burchell et al. [burchell2023] | Precision and accuracy of Java profilers | JVM | Safepoint bias and inaccuracy can mislead developers | Same | A |
| Xu et al. [xu2019]; Chen et al. [chen2010]; Nowak et al. [nowak2015] | Error in PMU samples and ways to correct it | x86 | Hardware samples are not exact at the instruction or block level | Same | A (Nowak: M) |
| Gottschall et al., TIP [gottschall2021]; Dean et al., ProfileMe [dean1997] | Attribution of time to instructions | Simulation and hardware proposals | Time-proportional attribution needs hardware support | Same | A |
| Devsot et al., Blink [devsot2026] | perf error on flat mobile workloads; L1 misses caused by a 4 kHz interrupt | Arm phones | perf can be consistently wrong; a simulated 4 kHz interrupt raised L1 data misses 15-46 times | Shows cache disturbance, not its cost in cycles per sample | T, S |
| Wakart [wakart2016]; async-profiler [asyncprofiler]; Hofer et al. [hofer2015] | Safepoint bias and cheaper stack sampling | JVM | Safepoint sampling is biased and costly; alternatives exist | Java only | P, A |

Our finding that a `cycles` event samples its own handler below the cliff is both an accuracy and a cost effect. We found no paper that measures it.

### 2.3 Continuous and eBPF profiling in production

| Work | What was measured | Main result or claim | How ours differs | Read |
|---|---|---|---|---|
| Ren et al., Google-Wide Profiling [ren2010]; Kanev et al. [kanev2015] | Fleet-wide profiles | GWP reports negligible overhead, achieved by sampling machines and time as well as events | We measure the cost on one machine while it is being sampled | A |
| Meta Strobelight [strobelight2025] | Fleet profiling service | Sampling rates and run probability are tuned per service to bound overhead | Operational control, no cost model | P |
| OpenTelemetry eBPF profiler [otelprofiler] | Project statement | 1% CPU and 250 MB as upper limits in testing | Stated limit, method not given on the page | P |
| Parca [parcafaq] | Project statement | Below 1% CPU observed | Same | P |
| Pyroscope [pyroscope]; Datadog [datadogprofiler] | Product documentation | "Minimal overhead" (Pyroscope); we found no measured figure on the pages opened | Same | P |

No peer-reviewed, controlled measurement of a modern eBPF profiler's cost per sample turned up. Vendor figures are usually the profiler's own CPU use. Our results suggest that such figures miss the uncounted part, but we have not tested those products, so the paper must not say that their figures are wrong.

### 2.4 Stack unwinding

| Work | Main result | How ours differs | Read |
|---|---|---|---|
| Froyd et al. [froyd2005]; Tallent et al. [tallent2009] | Call-path sampling of optimised code at 2-7% overhead | User-level unwinder, Alpha and x86 | A |
| Bastian et al. [bastian2019] | DWARF unwinding is a bottleneck for sampling profilers; compiled tables speed it up | Unwinder speed, not whole-sample cost | A |
| Fedora [fedorafp], Ubuntu [ubuntufp], Gregg [gregg2024] | Keeping frame pointers costs about 1-2% (Gregg: usually below 1%, at worst 10%) | That is the cost of *having* frame pointers. Ours is the cost of *walking* them | P |
| LWN on SFrame [lwnsframe2025] | User-space unwinding moves out of the NMI to the return to user space | Would change our per-frame terms; `perf record --call-graph fp,defer` is an obvious later experiment | P |
| ORC [orcdoc]; LBR call stacks [lwnlbr2014] | In-kernel unwinding tables; hardware-recorded stacks | Alternatives to frame pointers | P |

That cost grows with depth is obvious to any reader. The numbers (about 100 counted cycles per frame, the uncounted part, and the coupling `m` to the program's cache behaviour) are what is new.

### 2.5 NMI and interrupt entry, and mitigations

| Work | Main result | How ours differs | Read |
|---|---|---|---|
| Tsafrir [tsafrir2007] | Timer interrupts cost 0.5-1.5% at 1000 Hz, linear in the rate | Profiling interrupts; counted against uncounted | A |
| Mogul and Borg [mogul1991] | Cache refill after a context switch costs thousands of cycles | Basis of our eviction term | A |
| Moore et al. [moore2003] | Handlers show little instruction-level parallelism | Explains why handlers are slow | A |
| Ren et al. [ren2019]; Behrens et al. [behrens2022] | Mitigations slow core kernel operations; the cost has dropped to about 3% on recent CPUs for OS-heavy work | Neither abstract reports NMI cost under mitigations; check the full text. Our `mitigations` boots would add it for one CPU | A |
| Kernel PTI documentation [ptidoc] | CR3 writes take on the order of a hundred cycles at each entry and exit | Expected size of the PTI term | P |
| de Oliveira et al. [deoliveira2023]; Petrini et al. [petrini2003]; Ferreira et al. [ferreira2008] | OS noise, its tracing, and its effect at scale | Same disturbance, different source | A |

### 2.6 GHES and platform NMI handlers

| Work | Main result | Read |
|---|---|---|
| Zickus, 2014 patch [zickus2014] | "The GHES handler was executed on every PMI", with a global lock; perf "seemed slow" | T |
| Petkov, 2015 series [petkov2015] | Lock contention remained; warnings that the handler ran too long | S |
| Luck and Xue, commit f2edc1fb9c81 [luck2026ghes] | 15,000 TSC cycles on Ice Lake because each check maps and unmaps the status block; about 900 after the fix. In Linux 7.0, not in 6.19 | T |
| Owens, 2026 patches [owens2026] | NMI latency accounting in perf's throttling is inflated by other NMIs | P |

### 2.7 Measurement methodology

| Work | Relevance | Read |
|---|---|---|
| Mytkowicz et al. [mytkowicz2009] | Measurement bias from innocuous setup details | A |
| Georges et al. [georges2007]; Kalibera and Jones [kalibera2013]; Barrett et al. [barrett2017] | Confidence intervals, repetition at the right level, warm-up | A (Barrett: M) |
| Curtsinger and Berger, STABILIZER [curtsinger2013] | Layout randomisation. We do not randomise layout, which a reviewer may raise | A |
| Hoefler and Belli [hoefler2015] | Twelve rules for reporting | A |
| Tullos et al., SPARC [tullos2021] | Combines difference and equivalence tests for computer performance | A |
| Schuirmann [schuirmann1987]; Lakens [lakens2017] | TOST and how to choose its margin | M, A |
| Field and Welsh [field2007]; Davison and Hinkley [davison1997] | Bootstrap for clustered data | A |
| Ernst and Baldassarre [ernst2023] | Registered reports in software engineering | S |
| Zhang et al., Treadmill [zhang2016]; Schroeder et al. [schroeder2006] | Open-loop load testing and how poor testers mislead | A, P |

The usual reference for Holm's correction (S. Holm, "A simple sequentially rejective multiple test procedure", *Scandinavian Journal of Statistics*, 1979) is **UNVERIFIED**: Crossref has no record and JSTOR blocked the page. It is not in references.bib. Check it by hand before citing it.

### 2.8 Queueing models

| Work | Relevance | Read |
|---|---|---|
| Kingman [kingman1961] | Heavy-traffic G/G/1 waiting time | M |
| Allen [allen1990] | Textbook source for the Allen-Cunneen M/G/c approximation. The DOI is that of the formula appendix; check the page | M |
| Whitt [whitt1993] | Two-moment approximations for GI/G/m, more accurate than Allen-Cunneen | A |
| White and Christie [white1958] | Queues with breakdowns: the right family for a server that is interrupted at random | A |
| Li et al. [li2014] | Real servers, including Nginx, do worse than queueing models predict, because of background processes, interrupt routing and power saving | A |
| Dean and Barroso [dean2013] | Why tail latency matters | A |

Li et al. matter most here. That an M/M/c model misses real service latency is an expected result.

## 3. Novelty matrix

| Finding | Rating | Evidence |
|---|---|---|
| Hidden (uncounted) handler time, and its growth with stack depth | **PARTLY KNOWN** | DCPI named and bounded the uncounted entry and exit cost. Weaver's report [weaver2016] describes counters that freeze on an interrupt, so the handler is left out. We found no measurement of the uncounted share on current hardware (44% to 74%), nor of its growth with depth |
| Self-sampling cliff near c ≈ k, with the `cycles:u` test | **PARTLY KNOWN** | The kernel documentation [sysctldoc] describes NMIs stacking up until nothing else runs, and the kernel throttles to prevent it. We found no measured cliff, no prediction of its position, and no `cycles:u` control |
| Cost model with a cache-eviction term, validated on held-out programs | **NOVEL**, as far as we found | Akiyama and Hirofuchi predict PEBS cost and leave cache pollution open; Tsafrir separates direct and indirect cost for ticks; the CERN report says the separation was beyond it. See the warning below |
| GHES as the platform's share of the cost | **KNOWN** as a cause; the quantification is **PARTLY KNOWN** | Zickus 2014; Luck and Xue 2026 give cycles per NMI and name profiling as the victim. New: 53-61% of counted cost per sample on our server, the effect on slowdown, and an on/off boot comparison |
| Fixed cost of `-F` | **PARTLY KNOWN** | Rogers [rogers2023] and Zhang and Kim [zhang2024freq] describe the per-tick loop that stops and restarts the PMU in frequency mode. We found no measured figure for `perf record` (0.28% of a CPU) |
| Services lose more than the model predicts | **PARTLY KNOWN** | Li et al. show services falling short of queueing models; PonyTail shows large losses. The 1.4-2.1x ratio is new, but it is an unexplained residual, not yet a result. The latency part (5 of 25 matches) is **KNOWN** in kind |
| External ruler, preregistration and TOST together | **PARTLY KNOWN** | Each part exists: SPARC for equivalence tests, registered reports in software engineering, open-loop testing in Treadmill. We found no profiling-overhead study that uses them together |

**Warning on the strongest claim.** Our audit ([AUDIT.md](AUDIT.md)) finds that the 3.8% model error depends on leaving out one *program* at a time. Seven of the 13 programs are the same 1 MB pointer chase at different depths. Leaving out that whole family gives 57% error on it. State both numbers, or a careful reviewer will.

## 4. Threats to novelty

**Closest prior work**

1. DCPI [anderson1997], for per-sample cost accounting.
2. Akiyama and Hirofuchi [akiyama2017], for predicting sampling cost from a per-sample cost.
3. Luck and Xue [luck2026ghes], for GHES.
4. Tsafrir [tsafrir2007], for measuring an interrupt's cost from outside and separating direct from indirect cost.
5. The CERN report [nowak2014], for the overhead of `perf` by period.

**What a reviewer could say**

| Objection | Answer available today | What would strengthen it |
|---|---|---|
| "Overhead equals cost per sample times rate; this is obvious." | The linear model has 25.9% error against 3.8% for ours under the same validation | The family-level validation, and `heldout_fp` |
| "One Broadwell server from 2016. Newer CPUs have different entry costs and hardware mitigations." | None | A second machine. This is the largest weakness, and no cheap experiment fixes it |
| "GHES is already fixed upstream." | Yes in Linux 7.0; distributions on older kernels still pay | Say so in the paper. Test a kernel with the fix as a further boot kind |
| "NMI entry was measured in 1997." | On Alpha, in a spin loop, as a lower bound | Cite it and report the change |
| "Why do services lose more than predicted?" | Not explained | The `scope` experiment |
| "PEBS, LBR and deferred unwinding avoid these costs." | Out of scope; plain `perf record` is still the default route for many users | One PEBS configuration |
| "Memory layout was not randomised." | Blocks and boots vary some state, not the link order | State it as a limitation |

## 5. Suggested contributions

- A two-sided external measurement of `perf record` that separates the cycles the kernel counts from those that no counter on the profiled CPU sees. On our server the uncounted part is 44% of the cost with one stack frame and 74% with 120.
- A model that predicts CPU time lost from the sampling period, stack depth and the program's L2 miss rate, with its errors reported for held-out programs and for held-out program families.
- The measured position of the self-sampling cliff, its explanation, and a `cycles:u` control that confirms it.
- A measured breakdown of the cost per sample on a production server. It includes the platform GHES NMI handler (53-61% of the counted part on our kernel; a known problem, fixed in Linux 7.0) and the fixed cost of frequency mode.
- A public, preregistered protocol with placebo runs and equivalence tests, and the cases where the model fails: services lose 1.4-2.1 times more than predicted.

## 6. Positioning paragraph

> Sampling profilers are routinely described as costing about one percent, yet the figure usually comes from the profiler's own CPU use or from run-time comparisons that do not explain it. Anderson et al. showed in 1997 that timing the interrupt handler misses the cost of entering and leaving the interrupt, and later studies of `perf` and PEBS measured total overhead on particular workloads. Kernel developers have since reported individual causes, including the GHES check that ran on every NMI until Linux 7.0 and the per-tick work of frequency mode. We join these pieces. We measure `perf record` from another socket, separate counted from uncounted cost, and fit a model that predicts the loss from the sampling period, the stack depth and the program's cache behaviour. We report where the model holds, where it does not extend to new kinds of program, and by how much it underestimates the loss in five network services.

## 7. Consequences for the planned experiments

- **`tick`.** In Linux 6.8 any frequency-mode event sets `TICK_DEP_BIT_PERF_EVENTS` (`account_freq_event_nohz` in `kernel/events/core.c` [linux68core]), which keeps the tick running on `nohz_full` CPUs. The hypothesis that the fixed cost disappears with `nohz_full` therefore contradicts the source. The addendum states the corrected prediction.
- **`mitigations`.** Expect the uncounted part to fall more than the counted part, since PTI acts at entry and exit. The documentation's figure of about a hundred cycles per CR3 write suggests a modest change.
- **GHES.** Booting a kernel with commit f2edc1fb9c81 would be a better comparison than `ghes.disable=1`, because it is what users will get.
