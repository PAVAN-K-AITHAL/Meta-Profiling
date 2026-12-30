# External sources

These facts come from outside the repository. Each was checked against the source named here on 2026-12-19, in response to a review.

**Update.** At the authors' request the reference list now holds only published papers, so the keys below other than anderson1997 are no longer in `references.bib`. The text keeps only two of these facts, without a reference and without the patch's numbers: that the GHES handler runs on every counter interrupt and that Linux 7.0 made its check cheaper. The rows are kept as the record of where those facts come from.

| Fact used in the paper | Reference key | Where it was verified |
|---|---|---|
| DCPI: over 5,200 samples/s per 333 MHz processor, 1-3% slowdown for most workloads | anderson1997 | Abstract of the TOCS version, 15(4):357-390 (EPFL Infoscience record 99339) |
| Zickus 2014: "the GHES handler was executed on every PMI"; perf was slow on a machine with GHES enabled | zickus2014 | LKML, "Re: [PATCH 1/5] x86, nmi: Add new nmi type 'external'", 7 May 2014, quoting the patch (lkml.iu.edu/hypermail/linux/kernel/1405.0/04006.html) |
| Patch by Tony Luck: GHES check about 15,000 TSC cycles on an Icelake system, about 900 cycles after | luck2026ghes | Patch text "ACPI: APEI: GHES: Improve ghes_notify_nmi() status check", From: Tony Luck (LKML, 3 Nov 2025; reposted as patch 1/3 of Xue's series) |
| Xue's series applies the same idea to ghes_notify_sea() (Arm); cover letter: NMI handler from ~15,000 TSC cycles to ~900 | xue2025ghes | "[PATCH 0/3] ACPI: APEI: GHES: Performance improvements for error notification handlers", Shuai Xue, 3 Dec 2025 (patchew.org) |
| Commit f2edc1fb9c81, author Tony Luck, first released in Linux 7.0 | luck2026ghes | Commit page on a kernel mirror; release from research.md ("In Linux 7.0, not in 6.19") |
| Deferred unwinding of user stacks; core merged in Linux 6.17 | rostedt2025unwind | "[PATCH v7 00/18] perf: Deferred unwinding of user space stack traces" (LKML, Apr 2025); "[GIT PULL] unwind_deferred: Inclusion for v6.17" (LKML, Jul 2025) |
| Fedora 38 and Ubuntu 24.04 build with frame pointers | fedora2023fp, canonical2023fp | Fedora wiki Changes/fno-omit-frame-pointer; Canonical blog "Ubuntu performance engineering with frame pointers by default" |
| Throttling: "the NMIs can become stacked up next to each other so much that nothing else is allowed to execute" | linuxdoc_sysctl | docs.kernel.org/admin-guide/sysctl/kernel.html, entry perf_cpu_time_max_percent |
| Allen-Cunneen approximation | allen1990 | A.O. Allen, Probability, Statistics, and Queueing Theory with Computer Science Applications, 2nd ed., Academic Press, 1990 |

## Added on 2026-12-30 for the AMD server

Checked in the source files of Linux v6.8 (github.com/torvalds/linux, tag v6.8). The paper refers to them as "the source code of Linux 6.8", without a reference.

| Fact used in the paper | Where it was verified |
|---|---|
| Intel: perf's handler stops all counters | `intel_pmu_handle_irq()` calls `__intel_pmu_disable_all()` before it processes the overflow (arch/x86/events/intel/core.c) |
| Older AMD processors: the handler leaves the counters running | `amd_pmu_handle_irq()` calls the generic `x86_pmu_handle_irq()`, and neither disables the counters (arch/x86/events/amd/core.c, arch/x86/events/core.c) |
| AMD processors with PerfMonV2 (feature flag `X86_FEATURE_PERFMON_V2`, since Zen 4): the handler stops the counters | `amd_pmu_v2_handle_irq()` calls `amd_pmu_core_disable_all()`; it is installed only if the flag is set (arch/x86/events/amd/core.c). The feature came with Zen 4 (Phoronix on the patches merged in Linux 5.19); a later kernel commit notes that not every Zen 4 processor sets the flag |
| The period adjustment of frequency mode stops the counters on every processor | `perf_adjust_freq_unthr_context()` calls `perf_pmu_disable()` and `perf_pmu_enable()` around each event (kernel/events/core.c) |
| AMD EPYC 7301 was introduced in 2017 | WikiChip, page on the EPYC 7301: launched on June 20, 2017 |
