# Meta-Profiling

How much does a sampling profiler slow down the program it profiles, why, and can the cost be predicted before running it?

This repository measures the cost of `perf record` (and, for comparison, two eBPF profilers) on Linux, explains where the cost comes from, and tests a model that predicts it. It holds the code, the raw data, the analysis and the figures.

**Status (30 December 2026).** All planned experiments are complete on both machines. Machine 1 is a dual Intel Xeon E5-2620 v4, machine 2 an AMD EPYC 7301. Sections 2 to 7.15 describe the main run on machine 1 (10,014 measurement attempts, 85 of them rejected and kept on record); [7.16](#716-the-second-machine-amd-epyc-7301) summarizes machine 2, and `Paper/` compares the two.

## Main findings

1. **Much of the cost is invisible to the hardware counters.** Perf switches the counters off while its interrupt handler runs. At one sample per 100,000 cycles, the uncounted part is 44% of the CPU time taken with 1 stack frame and 74% with 120.
2. **There is a cliff.** With the `cycles` event, perf also samples its own kernel work. At a period of 5,000 cycles it takes 95% of the CPU and the program all but stops. With `cycles:u`, which skips that work, it takes 64%.
3. **The cost is predictable for single programs.** A seven-parameter model, given the sampling period, the stack depth and the program's L2 miss rate, has a mean error of 3.8% on synthetic programs left out of the fit, and a size-weighted error of 4.5% on four real programs.
4. **More than half of the counted cost per sample is firmware, not perf.** Firmware error polling (GHES) runs on every sample and adds 1.5-2.0 µs. Switching it off cuts the slowdown at a 100,000-cycle period from 11.4% to 8.1%.
5. **Frequency mode has a fixed cost.** `perf record -F` takes about 0.28% of a CPU however low the rate. At 99 Hz that is four times what the samples themselves cost.
6. **Services lose more than the model predicts.** At 99 Hz, perf costs five services 0.5-1.2% of their throughput; at 4,999 Hz, 5.5-8.3%, which is 1.4-2.1 times the prediction. We can say where the loss goes, but not yet why it is larger.

## Contents

1. [Questions](#1-questions)
2. [Experimental setup](#2-experimental-setup)
3. [Methodology](#3-methodology)
4. [The cost model](#4-the-cost-model)
5. [Experiments and procedure](#5-experiments-and-procedure)
6. [Analysis plan](#6-analysis-plan)
7. [Results](#7-results)
8. [Discussion](#8-discussion)
9. [Limitations](#9-limitations)
10. [Running it](#10-running-it)
11. [Reading the results](#11-reading-the-results)
12. [Troubleshooting](#12-troubleshooting)

## 1. Questions

A sampling profiler interrupts a program at regular intervals and records where it was, usually with its call stack. Each interrupt takes CPU time from the program. People choose sampling rates by habit ("99 Hz is free") because the cost is hard to see: the obvious instrument, the hardware counters, is the one the profiler is using.

| | Question | Answered in |
|---|---|---|
| Q1 | How much CPU does profiling take, and do the counters show all of it? | [7.2](#72-the-missing-time-is-in-the-interrupt-handler), [7.3](#73-the-counters-agree-with-a-clock) |
| Q2 | What sets the cost: rate, stack depth, the program's memory use, the unwinding method? | [7.4](#74-cost-against-sampling-rate)-[7.7](#77-working-set-and-unwinding-method) |
| Q3 | Can the cost be predicted for a program that has not been profiled? | [7.4](#74-cost-against-sampling-rate), [7.9](#79-real-programs-the-model-never-saw) |
| Q4 | What do real services lose, in throughput and latency? | [7.10](#710-real-services), [7.12](#712-latency) |
| Q5 | How much of the cost belongs to the platform, and does it hold across reboots? | [7.13](#713-reboots-and-firmware) |
| Q6 | Which findings hold on a processor of another vendor? | [7.16](#716-the-second-machine-amd-epyc-7301) |

## 2. Experimental setup

### Machine

| | |
|---|---|
| CPU | 2 × Intel Xeon E5-2620 v4 (Broadwell), 8 cores and 16 threads each, at 2.10 GHz |
| Caches | 32 KB L1D and 256 KB L2 per core; 20 MB L3 per socket |
| NUMA | 2 nodes: CPUs 0-7 and 16-23; CPUs 8-15 and 24-31 |
| Kernel | Linux 6.8.0-149-generic, microcode 0xb000040 |
| Profilers | perf 6.8.12, BCC `profile` 0.18.0, bpftrace 0.14.0 |
| Security mitigations | On, as shipped (PTI, retpolines, MDS buffer clearing) |

Every boot's full state (kernel, microcode, mitigations, settings, git commit) is in `results/main/state_<boot>.json`. It was identical on all 16 boots, apart from the GHES setting that was varied on purpose and the commit: the first boot ran the earlier, tagged version of the code.

### Who runs where

```
 socket 0                                                  socket 1
 CPU 6  (isolated)            CPU 7  (isolated)            CPU 14 (isolated)
 the profiled program   <---  the profiler           <---  two `perf stat` rulers:
                                                           one counts CPU 6, one counts the profiler

 CPUs 1-2: the service under test (services only)          CPUs 9-13: the load generator
```

The profiler shares the program's L3 cache, as it would in normal use. The ruler is on the other socket, where it cannot disturb either. The isolated cores' hyper-thread siblings are isolated and left idle too.

### Controlling the machine

| Setting | Why |
|---|---|
| Isolated CPUs (`isolcpus`) | Other processes would add noise and steal time |
| Device interrupts moved off the isolated CPUs | They would be counted as overhead |
| NMI watchdog off | It holds one hardware counter |
| Sample-rate limits raised, throttling off | The kernel would otherwise slow perf down mid-run |
| Turbo off, `performance` governor, no deep idle states | A changing clock would look like overhead |
| Uncore clock pinned at 2.7 GHz | L3 and memory speed otherwise float with load |
| Transparent huge pages off | Page size would vary between runs |
| Address randomisation **on** | One fixed memory layout can bias every result the same way; random layouts average out |
| `perf.data` in RAM | Disk writes would stall perf |

`harden` applies these and saves the old values; `restore` puts them back.

### Workloads

**Synthetic** ([synth.c](workloads/synth.c), built with frame pointers). Stack depth, stack layout, memory use and instruction mix are set independently, which no real program allows. Names read `mode_depth_memory`: `chase_d4_1024k` chases pointers over 1 MB with 4 stack frames.

| Mode | What it does |
|---|---|
| `alu` | Integer arithmetic, no memory |
| `chase` | Dependent loads in random order over 16 KB to 256 MB, so from L1 to DRAM |
| `branchy` | Loads with an unpredictable branch, over 16 MB |
| `syscall` | A system call in a loop, so samples land in the kernel |

**Held-out programs**, never used to fit the model, each doing a fixed amount of work (about 4.6 to 6.5 s): `xz` compression (four times over), `sort`, a Python JSON round trip, and SQLite in memory.

**Services**, in Docker, one at a time, on two CPUs:

| Service | Request | Capacity (requests/s) | Frames per sample |
|---|---|---|---|
| nginx 1.27 | A small static page | 39,291 | 74 |
| Redis 7.4 (single-threaded) | 90% GET, 10% SET, 128-byte values | 70,946 | 90 |
| PostgreSQL 16 | An indexed aggregate query over 400,000 rows | 12,112 | 9 |
| Go API | 200 SHA-256 hashes, returned as JSON | 6,191 | 13 |
| Java 21 API | Sort, filter and join 2,000 integers, with frame pointers on | 3,211 | 17 |

The load generator sends requests over 32 connections at random (Poisson) times fixed in advance, and measures latency from when each request *should* have been sent. A slow service therefore cannot hide its delays by slowing the generator. Every configuration in a block gets the same arrival times. At saturation, each connection instead sends as fast as it gets answers.

### Profilers

| Profiler | Triggered by | Used as |
|---|---|---|
| `perf record -c N` | Every N cycles (hardware counter) | The main subject: the period is exact |
| `perf record -F N` | N times a second; the kernel adjusts the period | How people usually run perf |
| `perf record -e cpu-clock` | A timer, not a hardware counter | Comparison |
| BCC `profile`, `bpftrace` | A timer; stacks are counted in the kernel | Comparison |

Stacks are unwound with frame pointers unless stated otherwise. Perf gets a 4 MB buffer per CPU.

## 3. Methodology

A profiler cannot be trusted to report its own cost, so we observe it from outside, on both sides.

### What is measured

**The ruler** is `perf stat` in counting mode. It reads counters without taking samples, so it triggers no interrupts. The `stopwatch` experiment checks that it costs nothing.

| Quantity | Meaning |
|---|---|
| **Slowdown** | Drop in the program's instructions per second, compared with an unprofiled run |
| **CPU taken** | Share of cycles the program lost = counted + uncounted |
| **Counted** (`k` per sample) | Extra kernel cycles that the counters saw |
| **Uncounted** (`x` per sample) | Cycles that no counter saw |
| **IPC loss** | The program's own code running slower because the profiler disturbed its caches. Slowdown combines this with CPU taken |
| **Throughput loss** | For services: drop in requests per second at saturation. It uses no hardware counter |

The program's own kernel time (system calls) shrinks as it slows down, and is allowed for.

**Cache activity.** Unprofiled windows also count L1D replacements, L2 misses (L3 references) and branch misses, per cycle. These are the model's candidate inputs. Profiled windows count one of them, rotated between blocks, because the CPU has no counters to spare.

### One group of measurements

For one workload, a *group* is:

1. Start the workload and wait for it to finish setting up.
2. Measure it under every configuration in **random order**, 5 s each. Two of these have no profiler: `none` is the baseline, and `none2` is a **placebo** that shows how large a difference appears when nothing differs.
3. For each profiled window: start perf, wait 0.5 s, count for 5 s, stop perf, then check the window.

A *block* is one group of every workload, in random order. Experiments repeat for 10-30 blocks (5 per boot for the reboots). Because each measurement is compared with the baseline of its own group, slow drift (temperature, memory layout) cancels out. Service runs last 10 s after a 2 s warm-up; held-out programs run to completion.

### When a window is thrown away

A window is invalid if a counter was multiplexed or missing, if perf lost samples or was throttled, if it exited early, or if it took less than 90% or more than 110% of the samples its period implies. The last rule catches perf stopping silently, which it does at very high rates without reporting an error. Invalid windows get up to three attempts in all. **Every attempt stays in the CSV with its reason**, and the report counts them.

### Statistics

Intervals are 95% bootstrap intervals. Windows from the same boot are not independent, so where there are at least 5 boots (only in `replicate`) the bootstrap resamples boots first, then blocks. **Every other interval covers variation within one boot only.**

To show that an effect is negligible, we test that it is *smaller* than a margin fixed in advance (two one-sided tests, TOST), and correct all such tests together (Holm).

## 4. The cost model

Each sample costs `k` cycles of kernel work the counters see and `x` cycles in the interrupt handler, which they do not. A counter with period `c` overflows every `c` *counted* cycles, so in a window of `W` cycles it takes `N = (W - xN) / c` samples. Solving for the share of CPU taken:

| Sampling by | CPU taken | Behaviour |
|---|---|---|
| `cycles`, period c | `(k + x) / (c + x)` | reaches 100% when c falls to k: the cliff |
| `cycles:u`, period c | `(k + x) / (c + k + x)` | no cliff |
| fixed frequency F | `F (k + x) / f_cpu` | linear in F |

The second row is a test of the first: if self-sampling causes the cliff, removing it must remove the cliff.

`k` and `x` are not constants. A sample costs more when the handler has been evicted from the caches since the last one, and that depends on the program. Eviction is modelled as growing with the program's rate `r` of one cache event (measured without a profiler) plus a background rate `r0`, over the `c` cycles between samples. Unwinding costs `m` cycles per stack frame `d`:

```
g = c (r + r0) / (c (r + r0) + h)        k = k0 + k1 g        x = x0 + x1 g + m d
```

`g` runs from 0 (the handler is still in the caches) to 1 (it has been evicted). Fitted to this machine, with `r` the L2 misses per cycle:

| | k0 | k1 | x0 | x1 | m | h | r0 |
|---|---|---|---|---|---|---|---|
| Cycles | 4,671 | 3,124 | 4,061 | 1,930 | 94.5 per frame | 4,217 (scale) | 0.0001 per cycle |

Which event is `r` (L1D replacements, L2 misses, branch misses, or none) is chosen by leave-one-program-out error, using the fitting programs only. When a program's `r` is unknown, the model gives a range from `g = 0` to `g = 1`.

For services, the model links to latency: losing a share of CPU shrinks capacity, and an M/M/c queue turns that into a longer response time, more so at high load.

**The model has to beat** three simpler ones, each predicting a program it was not fitted on: constant cost per sample, cost linear in the requested rate, and a power law.

## 5. Experiments and procedure

Each experiment answers a question a reviewer would otherwise ask.

| Experiment | The reviewer asks | What we do | Blocks |
|---|---|---|---|
| `nmi` | You only *infer* that the missing cycles are in the handler. Where is the proof? | Time the handler with the kernel's own tracepoint, under six combinations of depth and period, and check that it rises one-for-one with the uncounted time | 15 |
| `stopwatch` | Your counters are the thing in doubt. Why believe them? Does the ruler cost anything? | Repeat with a fixed amount of work and a plain clock, with and without the ruler | 20 |
| `selfsample` | Is the cliff really the profiler sampling itself? | Compare `cycles` with `cycles:u` at short periods | 20 |
| `rate` | How does cost scale, and does it depend on the program? | 11 periods from 5K to 20M cycles, on 6 programs from cache-friendly to DRAM-bound | 30 |
| `depth` | Is it depth, or where the frames are in memory? | 7 depths from 1 to 120, frames packed or 512 B apart | 20 |
| `memory` | Does the working set matter, and does the model capture it? | 16 KB to 256 MB at two depths, plus a system-call workload | 20 |
| `callgraph` | What about LBR and DWARF? At realistic rates? | Four unwinding methods at a high and a low rate | 20 |
| `mechanism` | Does this apply to anything but perf's hardware event? | perf `cpu-clock`, BCC and bpftrace at 99, 999 and 4,999 Hz | 20 |
| `uncore` | In earlier data a *shorter* period was sometimes cheaper. Why? | Repeat with the uncore clock pinned and free | 20 |
| `heldout` | You fit and tested on toy programs. | Predict the CPU taken from `xz`, `sort`, JSON and SQLite, with counters running during each run | 20 |
| `services` | Nobody profiles at 20,000 Hz. What happens in production? | Five services at 99-4,999 Hz, at 50%, 80% and 100% load, with each loss split by cause | 20 |
| `replicate` | One boot is n = 1. How much of the cost is the platform's? | Repeat key cells over 16 boots, alternating boots with GHES off | 5 per boot |
| `freqmode` *(exploratory)* | Services lost 0.5-1.2% at 99 Hz, against 0.1% predicted. Why? | perf `-F` at 10-4,999 Hz against `-c` at the matching fixed periods | 20 |
| `gaps` *(exploratory)* | Why were some of the fastest `rate` windows short of samples? | Repeat the shortest periods, recording when samples started, ended and paused | 10 |
| `loadcurve` *(exploratory)* | Does the latency model hold beyond 50% and 80% load? | The five services at 30%, 70% and 90% load, with perf at 4,999 Hz | 10 |

### What was run, in order

| Stage | When (December 2026) | What | Data |
|---|---|---|---|
| 1. Smoke test and pilot | before the plan | 3 blocks, to find set-up problems. Not used in the results | `results/smoke`, `results/pilot` |
| 2. Check | before the plan | 1 block of what the pilot had changed. Not used in the results | `results/check` |
| 3. Plan fixed | | Tag `analysis-plan-v1` | |
| 4. Main run | 13-14 | `nmi` to `replicate`, on one boot. `services` stopped on a Docker network failure and was resumed on the same boot the next day | `results/main` |
| 5. Follow-ups | 15 | `freqmode`, `gaps`, `loadcurve`, and `xz` repeated with a longer run, still on that boot | `results/main` |
| 6. Reboots | 15-16 | `replicate` on 15 more boots, by script: 8 as shipped, 7 with GHES off | `results/main` |

## 6. Analysis plan

Fixed before the main run. The tag `analysis-plan-v1` shows that the thresholds were not chosen to fit the results.

**Confirmatory checks.** Each shows that a difference is *smaller* than a margin, at alpha = 0.05. All of them are corrected together.

| Check | Margin | Experiment |
|---|---|---|
| Handler time per sample rises one-for-one with uncounted time (slope of a line through each block's cells) | slope 1 ± 0.10 | `nmi` |
| Clock and counters give the same slowdown | 0.5 percentage points | `stopwatch` |
| The ruler costs nothing | 0.5 percentage points | `stopwatch` |
| The model predicts the cost per sample of working sets it was not fitted on | 10%, relative | `memory` |
| Timer-driven profilers have no uncounted time | 5% of their cost | `mechanism` |
| Profiling a service at 99 Hz loses no throughput | 1% | `services` |

**Model decision rule.** Leave one program out: fit on the others, choosing the cache event from them alone, and predict the CPU taken from the one left out at every period up to 2M cycles. The mean relative error must be at most 10% and lower than each rival's.

**Reported without a verdict:** everything else, as estimates with 95% intervals. That includes the held-out programs' prediction error (headline: total error / total CPU taken) and the handler's offset (the time it runs before the counters stop).

**Changed after the pilot** (3 blocks) **and the check** (1 block), December 2026, before this plan was tagged. A paper must say so:

| Was | Now | Why, from the pilot or the check |
|---|---|---|
| Handler time equals uncounted time, ±10% | Slope 1 ± 0.10 | The handler ran a steady 185 ns longer at every depth and period: part of it runs before the counters stop. A fixed offset fails a relative test at low cost per sample without contradicting the claim |
| Cost per sample independent of working set | The model predicts it | It is not independent (16 KB: 11% cheaper), and the model now explains why |
| Model fitted on one program, leave-one-point-out | Five programs, leave-one-program-out, cache covariate | Fitted on one program, the model was off by 15% on average (35% at worst) for a program that barely uses memory |
| Held-out programs compared on slowdown | On CPU taken, with counters during each run | Slowdown includes cache pollution, which the model does not predict |
| Model fitted on five programs | Six: `chase` 128 KB added to `rate` | In the five, L1 and L2 misses rise and fall together, so the model cannot tell which drives the cost. The pilot overpredicted 128 KB, which fits in L2, by 17% |
| Held-out error as the mean relative error | Total error / total CPU taken; error in points kept | Check: the plain mean came out at 42%, nearly all from the 2M period, where the CPU taken (~0.5%) is about one block's noise (0.4%); `xz` alone showed 372%. Weighted, it was 7.2% |
| Service CPUs counted only in unprofiled runs | Counted in every run; each loss split into slower service code, extra kernel work and uncounted time | Check: the model underpredicted every service by 1.5-2x (nginx at 4,999 Hz: 8.2% lost, 4.5% predicted), and the data could not say where the rest went |
| Java API warmed up 60 s after a restart | 180 s | Check: its throughput still rose over the next minute, so whichever config ran first looked dearer (3.3% at 99 Hz) |

**Added after the main run**, December 2026. Exploratory: no confirmatory check depends on them, and the report marks their sections so:

| Change | Why, from the main run |
|---|---|
| `freqmode` experiment; services' predictions shown with and without its fixed cost | `-F 99` cost 0.42% where a fixed period at the same rate cost 0.09%: about 0.3% of a CPU that the samples do not explain |
| `gaps` experiment; every perf window records its samples' span and longest gap (`span_s`, `max_gap_s`, `gap_at_s`) | 69 of 2,409 `rate` windows took too few samples, all at periods up to 20K; their kernel time was short by the same fraction (correlation 0.98), so sampling really stopped, but not why |
| `heldout`: `xz` replaced by `xz_long` (the same work, four times over); the old rows are shown, marked replaced, and left out of the headline | The 1.6 s `xz` run measured 4,200 cycles per sample at 2M, below the ~8,700 any program costs |
| `loadcurve` experiment | The queueing model was tested at two loads only |

**Exclusions.** Invalid windows as above. In `stopwatch`, `heldout` and `services`, also runs below 80% of their configuration's usual sample rate. `20M` is shown but left out of the fit: at about 100 samples/s, the cost per sample is mostly noise.

A check that comes out "Not confirmed" is a finding. Report it; do not change the margin.

## 7. Results

All numbers are from [results/main/report.md](results/main/report.md), which has the full tables. Brackets are 95% intervals. Periods are in cycles: 100K means one sample per 100,000 cycles, about 20,000 samples/s at 2.1 GHz.

### 7.1 Data quality

- **The placebo shows no effect.** Two unprofiled runs compared with each other differ by 0.00-0.02% in the synthetic workloads, 0.15% in the held-out programs and at most 0.05% in service throughput. All 18 intervals contain 0.
- **85 of 10,014 attempts were rejected**, all for taking too few samples and all at periods of 20K or less. After retries, one cell was lost, in `gaps`, which was there to study those failures.

### 7.2 The missing time is in the interrupt handler

<img src="results/main/figures/handler.png" width="440" alt="Time in the interrupt handler against uncounted time; the points follow the diagonal">

*Figure 1. Time in perf's interrupt handler, from the kernel's own tracepoint, against time no counter saw. Dashed: equal.*

Across three handler configurations and two stack depths, handler time rises one-for-one with uncounted time: slope **1.006** (margin 1 ± 0.10: confirmed). The handler runs a constant 187 ns longer, as expected if part of it runs before the counters stop.

### 7.3 The counters agree with a clock

Timing a fixed amount of work with a plain clock gives the same slowdown as the counters, within 0.13 points, at every period tested (margin 0.5: confirmed). The ruler itself costs 0.00% [-0.03%, 0.03%].

### 7.4 Cost against sampling rate

<img src="results/main/figures/rate.png" width="440" alt="CPU taken against sampling period, measured and modelled, on log scales">

*Figure 2. CPU taken from `chase_d4_1024k` at 11 periods, with the fitted model.*

| Period | Samples/s | Slowdown | CPU taken | Predicted |
|---|---|---|---|---|
| 5K | 221,579 | 99.72% | 95.25% | 97.32% |
| 10K | 144,856 | 67.14% | 62.89% | 64.33% |
| 100K | 20,008 | 11.42% | 9.83% | 10.26% |
| 1M | 2,084 | 1.58% | 1.23% | 1.32% |
| 2M | 1,045 | 0.86% | 0.63% | 0.68% |
| 20M | 105 | 0.09% | 0.07% | 0.07% |

The cost depends on the program. At 100K, the six programs lose 8.6-10.2% of the CPU. Counted cycles per sample stay near 4,600 for the program that barely touches memory, and rise from about 4,550 to 7,200 for the memory-heavy ones as samples get further apart.

**The model meets its decision rule.** Predicting each program from a fit to the others:

| Model | Mean relative error | Mean error (points) | Worst program |
|---|---|---|---|
| **Proposed** | **3.8%** | 0.59 | 6.6% |
| Constant cost per sample | 8.9% | 1.93 | 13.3% |
| Power law | 12.3% | 3.01 | 26.9% |
| Linear in requested rate | 25.8% | 8.24 | 32.6% |

Of the candidate events, L2 misses predict best (3.8%), then L1D replacements (5.7%), no event at all (7.4%) and branch misses (8.3%). Two qualifications: in absolute points, the version with no event is slightly better (0.53), because the cache term helps mostly where the cost is small; and 7 of the 13 programs are the same 1 MB workload at different depths, so leaving one out is an easy test for them.

### 7.5 The cliff is the profiler sampling itself

<img src="results/main/figures/selfsample.png" width="440" alt="CPU taken by cycles and cycles:u at short periods; only cycles approaches 100 percent">

*Figure 3. The same program sampled on `cycles` and on `cycles:u`. Dashed: `cycles:u` as predicted from the `cycles` runs.*

At 5K, `cycles` takes 95.3% of the CPU and `cycles:u` 64.1%. The second was predicted from the first, through the model's equations, to within 0.2 points at every period.

### 7.6 Cost per stack frame

| | |
|---|---|
| <img src="results/main/figures/depth.png" width="420" alt="Uncounted cycles per sample rise linearly with stack depth"> | <img src="results/main/figures/breakdown.png" width="420" alt="Cost split into profiler process, counted kernel work and uncounted handler time, by stack depth"> |

*Figure 4. Left: uncounted cycles per sample against stack depth. Right: where the cost goes at the 100K period.*

Each frame adds **100 uncounted cycles**, or 108 when frames are 512 bytes apart. Counted work per sample hardly changes (5,549 to 5,608 cycles), so deeper stacks make the cost larger and less visible: the uncounted share grows from 44% at 1 frame to 74% at 120.

### 7.7 Working set and unwinding method

**Working set.** A sample costs 11% less in a 16 KB program than in a 1 MB one. The model predicts the cost for five combinations of size and depth it was not fitted on to within 7.6% (margin 10%: confirmed). Its weak spot is 128 KB, where a sample costs about 8% more than predicted.

**Unwinding method.** Slowdown, with the profiler's own core in brackets:

| Method | 4 frames, 100K | 64 frames, 100K | 4 frames, 2M | 64 frames, 2M |
|---|---|---|---|---|
| No stack | 8.69% (0.07%) | 8.69% (0.07%) | 0.67% (0.00%) | 0.67% (0.00%) |
| Frame pointers | 11.36% (0.16%) | 16.39% (0.61%) | 0.86% (0.00%) | 1.20% (0.04%) |
| LBR | 12.08% (0.18%) | 17.01% (0.61%) | 0.93% (0.00%) | 1.26% (0.04%) |
| DWARF | 12.70% (8.69%) | 12.67% (8.69%) | 0.97% (0.48%) | 0.97% (0.48%) |

DWARF costs the program the same at any depth, because perf copies a fixed piece of the stack and unwinds it later. The price appears on the profiler's core, and later when the stacks are unwound, which we did not measure. LBR was not cheaper than frame pointers at either depth.

**Uncore clock.** Earlier data had shown a shorter period costing less than a longer one. It did not recur: cost falls steadily with the period, whether the uncore clock is pinned or free.

### 7.8 Other profilers, and the fixed cost of `-F`

Slowdown of the same program (`chase_d16_1024k`) at three rates:

| Profiler | 99 Hz | 999 Hz | 4,999 Hz | Uncounted share at 4,999 Hz |
|---|---|---|---|---|
| BCC `profile` | 0.06% | 0.53% | 2.42% | 0% |
| bpftrace | 0.10% | 1.11% | 3.61% | 0% |
| perf `cpu-clock` | 0.27% | 0.75% | 2.64% | 4% |
| perf `cycles` | 0.42% | 1.23% | 4.30% | 51% |

Timer-driven profilers leave the counters running, so nothing is hidden (within 5% at 4,999 Hz: confirmed).

Perf's cost at 99 Hz is far more than 99 samples should take. To find out why, we compared `-F` with fixed periods giving the same number of samples *(exploratory)*:

<img src="results/main/figures/freqmode.png" width="440" alt="CPU taken by perf -F levels off near 0.28 percent at low rates, while perf -c keeps falling">

*Figure 5. CPU taken by frequency mode and by fixed periods.*

| Rate | `-F` | `-c`, same rate | `-F` beyond its samples |
|---|---|---|---|
| 10 Hz | 0.282% | not run | 0.275% |
| 99 Hz | 0.343% | 0.069% | 0.274% |
| 999 Hz | 0.953% | 0.668% | 0.282% |
| 4,999 Hz | 3.507% | 3.147% | 0.303% |

The extra is nearly the same at every rate, so it is a **fixed cost of about 0.28% of a CPU**, which a fixed period avoids.

### 7.9 Real programs the model never saw

<img src="results/main/figures/heldout.png" width="440" alt="Predicted against measured CPU taken for four real programs, close to the diagonal">

*Figure 6. Predicted against measured CPU taken, at periods of 2M, 500K and 100K. Dashed: equal.*

| Program | 100K: measured / predicted | 500K | 2M |
|---|---|---|---|
| `xz` (long run) | 9.44% / 9.72% | 2.39% / 2.39% | 0.56% / 0.66% |
| `sort` | 9.94% / 9.67% | 2.38% / 2.38% | 0.59% / 0.66% |
| JSON | 9.17% / 8.91% | 2.02% / 2.11% | 0.50% / 0.61% |
| SQLite | 9.27% / 9.74% | 2.09% / 2.40% | 0.43% / 0.66% |

Weighted by size, the error is **4.5%**, or 0.18 points on average. At 2M the prediction is always too high, by 0.07-0.23 points; because the cost there is so small, that is up to 52% in relative terms.

The first `xz` runs took only 1.6 s and measured less CPU taken at 2M (0.21%) than any sample can cost. We replaced them with a run four times as long *after* seeing that result. Counting the old runs too, the error is **6.2%**; quote both.

### 7.10 Real services

<img src="results/main/figures/services.png" width="440" alt="Throughput loss of five services under four profiler settings">

*Figure 7. Throughput lost at saturation. Grey band: the ±1% margin.*

| Service | perf 99 Hz | perf 999 Hz | perf 4,999 Hz | bpftrace 99 Hz |
|---|---|---|---|---|
| nginx | 0.54% [0.36, 0.73] | 2.00% | 8.31% | 0.28% [0.11, 0.44] |
| Redis | 0.56% [0.43, 0.67] | 2.12% | 7.34% | 0.35% [0.19, 0.49] |
| PostgreSQL | **1.19%** [1.01, 1.37] | 2.39% | 7.32% | 0.29% [0.12, 0.47] |
| Go API | 0.72% [0.59, 0.87] | 2.08% | 6.31% | 0.28% [0.17, 0.40] |
| Java API | **1.00%** [0.66, 1.48] | 2.02% | 5.47% | **0.64%** [0.27, 1.07] |

Seven of ten "less than 1% at 99 Hz" checks are confirmed. The three in bold are not: PostgreSQL's loss is above 1%, and Java's is too close to it or too variable to tell.

### 7.11 Where the services' loss goes

<img src="results/main/figures/service_split.png" width="440" alt="Throughput loss at 4,999 Hz split into slower service code, extra kernel work and uncounted time, with the prediction marked">

*Figure 8. Loss at 4,999 Hz by cause. Black line: the model plus the fixed cost of `-F`.*

| Service | 99 Hz: lost / predicted | 999 Hz | 4,999 Hz |
|---|---|---|---|
| nginx | 0.54% / 0.37% | 2.00% / 1.26% | 8.31% / 5.00% |
| Redis | 0.56% / 0.38% | 2.12% / 1.31% | 7.34% / 5.17% |
| PostgreSQL | 1.19% / 0.34% | 2.39% / 0.96% | 7.32% / 3.52% |
| Go API | 0.72% / 0.35% | 2.08% / 0.96% | 6.31% / 3.40% |
| Java API | 1.00% / 0.35% | 2.02% / 0.98% | 5.47% / 3.42% |

Predictions include the fixed cost. **The model underestimates every service at every rate**, by a factor of 1.4-2.1 at 4,999 Hz. Slower service code, which the model does not try to predict, explains only part of it (0.8-1.1 points). The kernel and uncounted time alone is still 1.3-1.8 times the prediction.

### 7.12 Latency

<img src="results/main/figures/latency.png" width="820" alt="Mean latency ratio against load for five services, with the M/M/c prediction">

*Figure 9. Mean latency with perf at 4,999 Hz over latency without it. Logarithmic scale.*

- **Up to 70% load**, mean latency rises by at most 24%.
- **At 80%**, it rises by 25-50%.
- **At 90%**, the five services range from 1.7 to 12.3 times. PostgreSQL's mean is pulled up by two runs at 33 and 41 times (median 6.6; every run at least 3.3).
- **The queueing model gives the shape, not the number.** Its prediction falls inside the measured interval in 5 of 25 cases. It is too high in every service up to 70% load, and wrong in both directions at 90%.
- **The 90% points are noisy.** One unprofiled Java run was 20 times slower than its twin.

### 7.13 Reboots and firmware

Results hold across reboots. At 100K, the slowdown of `chase_d4_1024k` is 11.38% [11.33%, 11.43%] over 9 boots, with a standard deviation of 0.08 points between boots. The boot used for every other experiment gave 11.35%. A profiler that is attached but never samples costs 0.00%.

<img src="results/main/figures/ghes.png" width="440" alt="Cycles per sample with GHES on and off; only the counted part shrinks">

*Figure 10. Cycles per sample with firmware error polling (GHES) on, 9 boots, and off, 7 boots.*

| Stack, period | Slowdown, GHES on | GHES off | Counted cycles per sample, on → off | Uncounted, on → off |
|---|---|---|---|---|
| 4 frames, 100K | 11.38% | 8.05% | 5,545 → 2,462 | 4,703 → 4,651 |
| 4 frames, 500K | 3.02% | 2.01% | 6,813 → 2,668 | 5,362 → 5,251 |
| 4 frames, 20M | 0.09% | 0.06% | 7,436 → 3,275 | 5,977 → 5,930 |
| 64 frames, 100K | 16.41% | 13.26% | 5,574 → 2,487 | 10,702 → 10,653 |
| 64 frames, 500K | 4.29% | 3.29% | 6,824 → 2,696 | 11,643 → 11,530 |

GHES accounts for **53-61% of the counted cycles per sample**: 1.5 µs at 100K, and 1.9-2.0 µs at longer periods. The kernel tracepoint in `nmi`, an independent measurement, put the time in handlers other than perf's at 1.54-1.57 µs and 1.96 µs. The uncounted part changes by about 2% or less, so it belongs to perf's own handler.

### 7.14 Runs that stopped sampling *(exploratory)*

At the shortest periods, some runs recorded far too few samples: 17% of `rate` attempts at 5K, and 11 of the 190 attempts in `gaps`. Perf reported no lost or throttled samples in any of them. In the `gaps` runs, the samples covered only 43% of the enabled time (median), and all but one had no noticeable pause in the middle, while valid runs covered all of it. The timing fits sampling that starts normally, then stops and does not resume. We do not know the cause.

### 7.15 Confirmatory checks

| Claim | Checks | Confirmed |
|---|---|---|
| The uncounted time is the handler | 1 | 1 |
| Clock and counters agree | 8 | 8 |
| The ruler costs nothing | 2 | 2 |
| The model predicts new working sets | 5 | 5 |
| Timer-driven profilers hide nothing | 3 | 3 |
| Services lose less than 1% at 99 Hz | 10 | 7 |

### 7.16 The second machine (AMD EPYC 7301)

The study was repeated under a plan fixed in advance ([ANALYSIS_PLAN_MACHINE2.md](ANALYSIS_PLAN_MACHINE2.md)): 12,839 attempts on 16 boots. The planned report is in `results/machine2`, the repeated BCC runs in `results/machine2-bcc`.

| | Machine 1 (Intel) | Machine 2 (AMD) |
|---|---|---|
| Confirmatory checks confirmed | 30 of 33 | 12 of 33 |
| Uncounted share of a sample at a period of 100K, 1 to 120 frames | 44-74% | 0.5-0.2% |
| Cost of one stack frame | 100 cycles, uncounted | 406 cycles, counted |
| Fixed cost of `-F` | 0.275% of a CPU | 2.167% of a CPU |
| Services with perf at 99 Hz | lose 0.5-1.2% | lose 1.8-2.8% |
| Cost per sample saved without mitigations | 15-25% | 26-48% |

- **The counters keep running in perf's interrupt handler on this processor**, so fixed periods hide almost nothing. The kernel source agrees. In frequency mode about half of the cost at 99 Hz is still hidden, because the adjustment at each scheduler tick stops the counters.
- **The planned model fails**, because it puts the cost of a stack frame into the uncounted part. With a counted cost per frame (`scripts/counted_frames_model.py`, exploratory, results in `results/machine2/counted_frames_model.md`) the error for the real programs with deep stacks falls from 17.6% to 2.9%. The decision rule is still not met.
- **Periods of 10K cycles or less cannot be measured here**: a sample costs about 11,000 counted cycles.
- **The BCC runs were repeated.** All of them had failed in the main session, because the background launch left SIGINT ignored; `profilers.py` now resets it.
- **The kernel changed after the main run**, from 6.8.0-149 to 6.8.0-163 (a regular update). The slowdown at 100K differs by 0.1 points between them.

## 8. Discussion

**Why the hidden cost matters.** Anyone who judges perf's overhead from hardware counters, or from the profile itself, misses the part spent in its interrupt handler. Deep stacks are both dearer and harder to see, so the error is largest for the programs where profiles are most useful. Measuring from outside, against an unprofiled run, avoids this.

**Why cost per sample is not a constant.** When samples are far apart, the program has time to push the handler out of the caches, so each sample costs more. The folk rule, "cost per sample times rate", misses both this and the self-sampling at the other end, and predicts worst of the four models (25.8% error).

**How much is perf, and how much is the machine.** On this server, firmware polling costs more per sample than the rest of the counted work. Published costs per sample may therefore differ between machines for reasons unrelated to the profiler or the program. It also means our values of `k0` and `k1` describe this server as shipped. With GHES off, the model's equations put the cliff at a shorter period; we have not measured that. Switching GHES off is a measuring tool, not advice: it silences hardware error reports.

**Why services lose more.** Adding the fixed cost of `-F` explains part of the gap at 99 Hz: about 60% of it for nginx and Redis, 42% for the Go API, 30% for Java and 25% for PostgreSQL. Most of the rest is time in the kernel and in the handler. Services differ from the programs we fitted in several ways (two CPUs, frequent system calls, context switches, interrupts from the network), and these experiments do not separate them. Until they do, read the model's answer for a service as a lower estimate.

**What causes the fixed cost.** It appears with `-F` and not with `-c`, at every rate. A likely cause is the kernel re-tuning the sampling period on each timer tick, but we have not tested that.

**Practical advice**, for machines like this one:

- **99 Hz is cheap but not free**: 0.5-1.2% of a service's throughput here.
- **On a CPU with a fixed clock, prefer `-c` to `-F` at low rates.** For about 99 samples/s at 2.1 GHz, `-c 21000000` took 0.07% of the CPU where `-F 99` took 0.34%. We tested this on one synthetic program, not on services.
- **If perf's cost at 99 Hz matters, consider a timer-driven eBPF profiler.** bpftrace cost every service less (0.3-0.6%).
- **Avoid periods near the cost of one sample** (about 5,000-10,000 cycles here), or use `cycles:u`.
- **Leave headroom.** Profiling at a high rate does most harm to latency when the service is already near capacity.
- **For a given budget**, `advise` inverts the model (see [Reading the results](#11-reading-the-results)). For at most 1% of a CPU with 40-frame stacks, it gives 1,193 samples/s, not counting the fixed cost of `-F`.

## 9. Limitations

**Scope**

- **Two machines, with CPUs of 2016 and 2017.** The numbers differ between them (7.16) and will differ on others. A recent CPU of either vendor is the main missing piece.
- **In the main run, only `replicate` covers several boots.** Every other interval describes one boot.
- **CPU security mitigations were on in all boots of the main run.** Their effect was measured later (`results/addendum`, `results/machine2`).
- **The follow-ups are exploratory.** `freqmode`, `gaps`, `loadcurve` and the longer `xz` run were designed after seeing the main results.
- **The profiled program uses one CPU** (two for services). Profiling many busy CPUs into one perf process may add contention that we do not measure.
- **Bare-metal x86 Linux only.** VMs and ARM handle these interrupts differently.

**Method**

- **Tracing the handler has a cost of its own** (1.3 points of slowdown at 100K). It affects only the traced runs.
- **The held-out programs are built without frame pointers**, so perf records only a few frames: they test the cost per sample, not per frame. The services do have deep stacks: 9 to 90 recorded frames on average.
- **The cache covariate is a proxy.** It is one event rate, chosen from three, standing in for how the program evicts the handler.
- **Generator and service share a machine**, on different sockets. They still share its network stack.
- **CPU time per request can undercount timer-driven profilers**, because some kernels leave interrupt time out of it. Throughput and latency are the primary results.
- **The M/M/c link is an approximation.** Real service times are not exponential, and it missed most measured latencies (7.12).
- **The model predicts CPU time taken.** Cache disturbance comes on top, and for services the prediction itself is too low (7.11).

## 10. Running it

### What you need

- **A physical Intel or AMD machine** that you may reboot, with root. Not a VM: its hardware counters are unreliable.
- Ubuntu 22.04 or 24.04, kernel 5.15 or newer, at least 32 GB of RAM (4 GB free in `/dev/shm`).
- Nobody else using it. Total time is about 24 h plus 13 min per reboot, which can be split up.

### 1. Install and describe the machine

```bash
git clone <this repository> && cd Meta-Profiling
sudo scripts/install.sh
lscpu -e=CPU,CORE,SOCKET,NODE
```

Edit [config/testbed.toml](config/testbed.toml) to match. It is set up for our dual Xeon E5-2620 v4. The rules:

- `workload` and `profiler`: two physical cores on one socket.
- `ruler`: a core on the other socket, if there is one.
- `isolated`: those three **plus their hyper-thread siblings** (same CORE number).
- `services` and `loadgen`: not isolated, on different sockets, with more CPUs for `loadgen`.

### 2. Isolate the CPUs (once)

```bash
sudo scripts/isolate.sh
sudo reboot
```

### 3. Harden and check (after every reboot)

```bash
sudo python3 -m metaprof harden
sudo python3 -m metaprof doctor
```

`doctor` checks the settings, then makes one real measurement of each kind. **Do not continue until every line says `ok`.** A `skip` only means an optional tool is missing.

### 4. Pilot (about 1 hour)

```bash
sudo python3 -m metaprof run nmi stopwatch selfsample rate depth --blocks 3 --session pilot
sudo chown -R $USER results
.venv/bin/python -m metaprof analyze pilot
```

Read `results/pilot/report.md`. The placebo effects should be close to 0 and few windows should be invalid. Use the pilot only to find set-up problems, **do not merge it into the final data**. Then tag the plan.

### 5. The main run (about 24 hours)

```bash
git tag analysis-plan-v1              # already done in this repository
sudo nohup python3 -m metaprof run all --session main > /dev/null 2>&1 &
tail -f results/main/run.log
```

It can be interrupted at any time. **Run the same command again and it continues** where it stopped; after a reboot, do step 3 first. Single experiments work too, such as `run rate depth --session main`. `python3 -m metaprof list` shows the time each takes.

### 6. Reboots (about 13 min each)

```bash
sudo scripts/reboot_campaign.sh start 15 main --ghes-off
```

> **This reboots the machine 15 times by itself.** Boots take turns: as shipped, then with firmware error polling off (`ghes.disable=1`, so hardware errors go unreported during that boot). That gives 8 normal boots and 7 without GHES. Add `--mitigations-off` for a third kind, with CPU security mitigations **disabled**: only on a machine no one else can run code on, and with 21 boots.

`status` shows progress and `stop` cancels. Everything is switched back on at the end. Only `replicate` runs in a boot that is not as shipped; `run` refuses the rest.

### 7. Analyse and clean up

```bash
sudo chown -R $USER results
.venv/bin/python -m metaprof analyze main
sudo python3 -m metaprof restore
sudo scripts/isolate.sh undo          # optional; needs a reboot
```

### 8. The second machine

Done: see [7.16](#716-the-second-machine-amd-epyc-7301). [MACHINE1_RUNBOOK.md](MACHINE1_RUNBOOK.md) records the commands used for the follow-ups and reboots on the first. For the AMD EPYC 7301 server, follow [MACHINE2_RUNBOOK.md](MACHINE2_RUNBOOK.md) on the branch `machine2`.

To repeat it, follow steps 1-7 there with its own `testbed.toml` and `--session machine2`. Then compare the fitted models:

```bash
.venv/bin/python -m metaprof compare main machine2
```

### Which steps are necessary?

| Step | Needed for publication? | Without it | Machine 1 |
|---|---|---|---|
| `nmi`, `stopwatch`, `rate`, `depth` | **Essential** | No proof of the main claim, and no model | Done |
| `selfsample`, `heldout`, `services` | **Essential** | The cliff is unexplained, and the results cover toy programs only | Done |
| Reboots, at least 5 (10 is better) | **Essential** | All intervals are "within-boot only" | Done: 9 as shipped |
| Second machine | **Strongly advised** | Expect "one 2016 CPU" as a main objection | **Not done** |
| `memory`, `callgraph`, `mechanism` | Advised | Narrower scope | Done |
| GHES-off boots | **Strongly advised** | On this server 53-61% of the counted cost per sample is firmware; without these boots it looks like perf's | Done: 7 boots |
| `uncore` | Useful | One anomaly stays open | Done |
| Mitigations off | Useful | One confounder stays open | Not done |

### Trying it without the hardware

On any operating system:

```bash
pip install -r requirements.txt
python -m metaprof run all --simulate --session test
python -m metaprof analyze sim-test
python -m unittest
```

Simulated data come from a known cost model, so the tests can check that the analysis recovers it. Simulated sessions are labelled everywhere and cannot be mixed with real ones.

## 11. Reading the results

`results/<session>/` holds:

| File | Contents |
|---|---|
| `report.md` | Start here. One section per experiment, with the confirmatory checks at the end |
| `figures/` | Each figure as PDF (for a paper) and PNG (used above), single-column width |
| `model.json` | The fitted model |
| `<experiment>.csv` | Every attempt, valid or not. Columns are described in [runner.py](metaprof/runner.py) |
| `state_<boot>.json` | Kernel, CPU, microcode, settings and git commit, for each boot |

Read the report in this order:

1. **Data quality.** More than a few percent invalid, or any "cells lost"? Find out why first.
2. **Placebo.** If intervals regularly miss 0, the set-up is biased and nothing else can be trusted.
3. **Confirmatory checks**, then the section behind each one.

To use the model on its own:

```bash
.venv/bin/python -m metaprof advise main --budget 1 --depth 40
# highest sampling rate that costs at most 1% of a CPU with 40-frame stacks,
# assuming a cold handler. --events N gives a sharper answer, where N is the
# program's covariate per 1,000 cycles (model.json names it):
#   perf stat -e L1-dcache-load-misses,cycles -p PID -- sleep 10
```

### Layout

```
config/testbed.toml   CPU numbers and timings: the only file to edit
metaprof/             experiments.py  what is run
                      runner.py       order, retries, resume
                      backend.py      how one measurement is made
                      profilers.py, perfstat.py, nmitrace.py, services.py, system.py
                      simulate.py     stand-in for the hardware
                      analysis/       statistics, model, report, figures
workloads/            synthetic workload (C) and the held-out programs
services/             the five services and the load generator
scripts/              install, isolate, reboot campaign
tests/                python -m unittest
```

## 12. Troubleshooting

| Problem | Fix |
|---|---|
| `CPUs [...] are not isolated` | `sudo scripts/isolate.sh`, then reboot. Check `cat /sys/devices/system/cpu/isolated` |
| `nmi_watchdog is on`, `throttling is on` | Run `harden` again: a reboot resets it |
| `multiplexed` | Something else holds a hardware counter: another profiler, or the watchdog. Unprofiled windows use all four general-purpose counters |
| `sample count is 0.xx` often, at 5K-20K | Retried automatically. Section 15 of the report shows whether sampling paused or ran short |
| `tracepoint nmi:nmi_handler not found` | `sudo mount -t tracefs nodev /sys/kernel/tracing` |
| `bcc is not installed, skipping` | `sudo scripts/install.sh`, or set `BCC_PROFILE` to the tool's path |
| `docker compose ...` fails | Is Docker running? The first build needs internet access |
| `generator-bound?` in the report | Give `loadgen` more CPUs, or `services` fewer |
| `did not stop cleanly` with bpftrace | Check that this version prints `@n:` lines in `/dev/shm/metaprof/profiler.log` |
| `uncore frequency cannot be pinned` | The kernel lacks `intel_uncore_frequency`. `uncore` is skipped; mention it in the paper |
