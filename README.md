# Meta-Profiling

How much does a sampling profiler slow down the program it profiles, why, and can the cost be predicted before running it?

This repository measures the cost of `perf record` (and, for comparison, two eBPF profilers) on Linux, tests a model of that cost, and produces a report with every number, confidence interval and figure.

- [What we claim](#what-we-claim)
- [How we measure](#how-we-measure)
- [The cost model](#the-cost-model)
- [The experiments](#the-experiments)
- [Analysis plan](#analysis-plan)
- [Running it](#running-it)
- [Reading the results](#reading-the-results)
- [Limitations](#limitations)
- [Troubleshooting](#troubleshooting)

## What we claim

1. **Standard accounting misses much of the cost.** Perf switches the hardware counters off while its interrupt handler runs, so that time is missing from every counter, including perf's own. Deeper call stacks make the missing part larger.
2. **There is a cliff.** With the `cycles` event, perf also samples its own kernel work. As the sampling period approaches the cost of handling one sample, the program gets almost no CPU.
3. **The cost is predictable.** A small model, fitted to synthetic programs, gives the CPU time taken from the sampling period, the stack depth, and one measured property of the program: how fast it churns the caches. It can be inverted: given an overhead budget, it returns the highest safe sampling rate.
4. **Part of the cost belongs to the platform.** Other interrupt handlers run on every sample. On our server, firmware error polling (GHES) adds about 1 µs to each one.

These are hypotheses until the experiments below have been run.

## How we measure

A profiler cannot be trusted to report its own cost, so we observe it from outside, on both sides.

```
 CPU 6  (isolated)            CPU 7  (isolated)           CPU 14 (isolated, other socket)
 the profiled program   <---  perf record            <--- two `perf stat` rulers:
                              (the profiler)                one counts CPU 6, one counts perf
```

- **The ruler** is `perf stat` in counting mode. It reads counters without taking samples, so it triggers no interrupts. The `stopwatch` experiment checks that it costs nothing.
- **Slowdown** is the drop in user instructions per second on CPU 6 compared with an unprofiled run: `1 - rate(profiled) / rate(unprofiled)`.
- **CPU taken** is the share of cycles the program lost. It splits into **counted** kernel cycles and **uncounted** cycles, which no counter saw. **IPC loss** is what remains: the program's own code running slower because the profiler disturbed its caches. The program's own kernel time (system calls) shrinks as it slows down, and is allowed for.
- **Cache activity.** Unprofiled windows also count L1D replacements, L2 misses (L3 references) and branch misses, per cycle. These are the model's candidate covariates. Profiled windows count one of them, rotated between blocks, because the PMU has no room for more.

### One group of measurements

For one workload, a *group* is:

1. Start the workload and wait for it to finish setting up.
2. Measure it under every configuration in **random order**, 5 s each. Two of these have no profiler: `none` is the baseline, and `none2` is a **placebo** that shows how large a difference appears when nothing differs.
3. For each profiled window: start perf, wait 0.5 s, count for 5 s, stop perf, then check the window.

A *block* is one group of every workload, in random order. Experiments repeat for 15-30 blocks. Because each measurement is compared with the baseline of its own group, slow drift (temperature, memory layout) cancels out.

### When a window is thrown away

A window is invalid if a counter was multiplexed or missing, if perf lost samples or was throttled, if it exited early, or if it took less than 90% or more than 110% of the samples its period implies. The last rule catches perf stopping silently, which it does at very high rates without reporting an error. Invalid windows are retried up to three times. **Every attempt stays in the CSV with its reason**, and the report counts them.

### Controlling the machine

| Setting | Why |
|---|---|
| Isolated CPUs (`isolcpus`) | Other processes would add noise and steal time |
| NMI watchdog off | It holds one hardware counter |
| Sample-rate limits raised, throttling off | The kernel would otherwise slow perf down mid-run |
| Turbo off, `performance` governor | A changing clock would look like overhead |
| Uncore clock pinned | L3 and memory speed otherwise float with load |
| Address randomisation **on** | One fixed memory layout can bias every result the same way; random layouts average out |
| `perf.data` in RAM | Disk writes would stall perf |

`harden` applies these and saves the old values; `restore` puts them back.

## The cost model

Each sample costs `k` cycles of kernel work the counters see and `x` cycles in the interrupt handler, which they do not. A counter with period `c` overflows every `c` *counted* cycles, so in a window of `W` cycles it takes `N = (W - xN) / c` samples. Solving for the share of CPU taken:

| Sampling by | CPU taken | Behaviour |
|---|---|---|
| `cycles`, period c | `(k + x) / (c + x)` | reaches 100% when c falls to k: the cliff |
| `cycles:u`, period c | `(k + x) / (c + k + x)` | no cliff |
| fixed frequency F | `F (k + x) / f_cpu` | linear in F |

The second row is a test of the first: if self-sampling causes the cliff, removing it must remove the cliff.

`k` and `x` are not constants. A sample costs more when the handler has been evicted from the caches since the last one. That depends on the program: in the pilot, a program that barely touches memory kept the handler warm at every rate, while memory-heavy ones evicted it quickly. Eviction is modelled as growing with the program's rate `r` of one cache event (measured without a profiler) plus a background rate `r0`, over the `c` cycles between samples. Unwinding costs `m` cycles per stack frame `d`:

```
g = c (r + r0) / (c (r + r0) + h)        k = k0 + k1 g        x = x0 + x1 g + m d
```

Which event is `r` (L1D replacements, L2 misses, branch misses, or none) is chosen by leave-one-program-out error, using the fitting programs only. When a program's `r` is unknown, the model gives a range from a warm handler (`g = 0`) to a cold one (`g = 1`).

For services, the model links to latency: losing a share of CPU shrinks capacity, and an M/M/c queue turns that into a longer response time, more so at high load.

**The model has to beat** three simpler ones, each predicting a program it was not fitted on: constant cost per sample, cost linear in the requested rate, and a power law.

## The experiments

Each one exists because a reviewer would otherwise ask the question.

| Experiment | The reviewer asks | What we do |
|---|---|---|
| `nmi` | You only *infer* that the missing cycles are in the handler. Where is the proof? | Time the handler with the kernel's own tracepoint, at 3 depths and periods, and check that it rises one-for-one with the uncounted time |
| `stopwatch` | Your counters are the thing in doubt. Why believe them? Does the ruler cost anything? | Repeat with a fixed amount of work and a plain clock, with and without the ruler |
| `selfsample` | Is the cliff really the profiler sampling itself? | Compare `cycles` with `cycles:u` at short periods |
| `rate` | How does cost scale, and does it depend on the program? | 11 periods from 5K to 20M cycles, on 6 programs from cache-friendly to DRAM-bound, one of them (128 KB) in L2 so L1 and L2 misses come apart |
| `depth` | Is it depth, or where the frames are in memory? | 7 depths from 1 to 120, frames packed or 512 B apart |
| `memory` | Does the working set matter, and does the model capture it? | 16 KB to 256 MB at two depths, plus a system-call workload |
| `callgraph` | What about LBR and DWARF? At realistic rates? | Four unwinding methods at a high and a low rate |
| `mechanism` | Does this apply to anything but perf's hardware event? | perf `cpu-clock`, BCC and bpftrace at 99, 999 and 4,999 Hz |
| `uncore` | In earlier data a *shorter* period was sometimes cheaper. Why? | Repeat with the uncore clock pinned and free |
| `heldout` | You fit and tested on toy programs. | Predict the CPU taken from `xz` (run four times over: `xz_long`), `sort`, Python JSON and SQLite, never used in fitting, with counters running during each run |
| `services` | Nobody profiles at 20,000 Hz. What happens in production? | Nginx, Redis, PostgreSQL, a Go API and a Java API at 99-4,999 Hz, at 50%, 80% and 100% load. Counters on the service CPUs in every run split each loss into slower service code, extra kernel work and uncounted time |
| `replicate` | One boot of one machine is n = 1. How much of the cost is the platform's: firmware (GHES) and Meltdown/Spectre fixes? | Repeat key cells over many reboots, alternating boots with GHES off and, optionally, mitigations off |
| `freqmode` *(exploratory)* | Services lost 0.5-1.2% at 99 Hz, against 0.1% predicted. Why? | perf `-F` at 10, 99, 999 and 4,999 Hz against `-c` at the matching fixed periods: whatever `-F` costs beyond its samples is a fixed cost |
| `gaps` *(exploratory)* | 3% of `rate` windows (17% at 5K) were rejected for too few samples. Why? | Repeat the shortest periods; every profiled window records when its samples started, ended and paused |
| `loadcurve` *(exploratory)* | Does the latency model hold beyond 50% and 80% load? | The five services at 30%, 70% and 90% load, with perf at 4,999 Hz |

A **second machine** with a different CPU (ideally AMD Zen or a recent Intel) answers "is this only true of Broadwell?". Nothing else in the design can.

For services, the load generator sends requests at random times fixed in advance, and measures latency from when each request *should* have been sent. A slow service therefore cannot hide its delays by slowing the generator. Every configuration in a block gets the same arrival times.

## Analysis plan

Fixed before collecting data. **Commit and tag this repository before the first real run** (`git tag analysis-plan-v1`): the tag shows that the thresholds were not chosen to fit the results.

**Confirmatory checks.** Each shows that a difference is *smaller* than a margin, using two one-sided tests (TOST), alpha = 0.05. All of them are corrected together (Holm).

| Check | Margin | Experiment |
|---|---|---|
| Handler time per sample rises one-for-one with uncounted time (slope of a line through each block's cells) | slope 1 ± 0.10 | `nmi` |
| Clock and counters give the same slowdown | 0.5 percentage points | `stopwatch` |
| The ruler costs nothing | 0.5 percentage points | `stopwatch` |
| The model predicts the cost per sample of working sets it was not fitted on | 10%, relative | `memory` |
| Timer-driven profilers have no uncounted time | 5% of their cost | `mechanism` |
| Profiling a service at 99 Hz loses no throughput | 1% | `services` |

**Model decision rule.** Leave one program out: fit on the others, choosing the covariate from them alone, and predict the CPU taken from the one left out at every period up to 2M cycles. The mean relative error must be at most 10% and lower than each rival's.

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

**Added after the main run** (tagged `analysis-plan-v1`, 20 blocks), December 2026. Exploratory: no confirmatory check depends on them, and the report marks their sections so:

| Change | Why, from the main run |
|---|---|
| `freqmode` experiment; services' predictions shown with and without its fixed cost | `-F 99` cost 0.42% where a fixed period at the same rate cost 0.09%: about 0.3% of a CPU that the samples do not explain |
| `gaps` experiment; every perf window records its samples' span and longest gap (`span_s`, `max_gap_s`, `gap_at_s`) | 69 of 2,409 `rate` windows took too few samples, all at periods up to 20K; their kernel time was short by the same fraction (correlation 0.98), so sampling really stopped, but not why |
| `heldout`: `xz` replaced by `xz_long` (the same work, four times over); the old rows are shown, marked replaced, and left out of the headline | The 1.6 s `xz` run measured 4,200 cycles per sample at 2M, below the ~8,700 any program costs |
| `loadcurve` experiment | The queueing model was tested at two loads only |

**Intervals and replication.** Windows from the same boot are not independent, so intervals resample boots first, then blocks. With fewer than 5 boots that is impossible, and the report says "within-boot only".

**Exclusions.** Invalid windows as above. In `stopwatch`, `heldout` and `services`, also runs below 80% of their configuration's usual sample rate. `20M` is shown but left out of the fit: at about 100 samples/s, the cost per sample is mostly noise.

A check that comes out "Not confirmed" is a finding. Report it; do not change the margin.

## Running it

### What you need

- **A physical Intel or AMD machine** that you may reboot, with root. Not a VM: its hardware counters are unreliable.
- Ubuntu 22.04 or 24.04, kernel 5.15 or newer, at least 32 GB of RAM (4 GB free in `/dev/shm`).
- Nobody else using it. Total time is about 21 h plus 20 min per reboot, which can be split up.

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

On our server the pilot is done (`results/pilot`, `results/smoke`). After the changes it led to, a short check of what changed comes first (about 45 min):

```bash
sudo python3 -m metaprof doctor
sudo python3 -m metaprof run rate heldout services replicate --blocks 1 --session check
```

In `results/check/report.md`: no `multiplexed` windows (unprofiled windows now count three more events), `heldout` shows CPU taken, `services` has bpftrace rows for `javaapi` and no `did not stop cleanly`, and `replicate` gives the cost of an attached profiler that never samples (one of perf's 99 Hz costs could not be explained by its samples).

### 5. The main run (about 21 hours)

```bash
git tag analysis-plan-v1
sudo nohup python3 -m metaprof run all --session main > /dev/null 2>&1 &
tail -f results/main/run.log
```

It can be interrupted at any time. **Run the same command again and it continues** where it stopped; after a reboot, do step 3 first. Single experiments work too, such as `run rate depth --session main`. `python3 -m metaprof list` shows the time each takes.

### 6. Reboots (about 20 min each)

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

Repeat steps 1-7 there with its own `testbed.toml` and `--session machine2`. Copy `results/machine2` back and compare the fitted models:

```bash
.venv/bin/python -m metaprof compare main machine2
```

### Which steps are necessary?

| Step | Needed for publication? | Without it |
|---|---|---|
| `nmi`, `stopwatch`, `rate`, `depth` | **Essential** | No proof of the main claim, and no model |
| `selfsample`, `heldout`, `services` | **Essential** | The cliff is unexplained, and the results cover toy programs only |
| Reboots, at least 5 (10 is better) | **Essential** | All intervals are "within-boot only" |
| Second machine | **Strongly advised** | Expect "one 2016 CPU" as a main objection |
| `memory`, `callgraph`, `mechanism` | Advised | Narrower scope |
| GHES-off boots | **Strongly advised** | On this server about 40% of the counted cost per sample is firmware; without these boots the cliff's position looks universal |
| `uncore`, mitigations off | Useful | One anomaly and one confounder stay open |

### Trying it without the hardware

On any operating system:

```bash
pip install -r requirements.txt
python -m metaprof run all --simulate --session test
python -m metaprof analyze sim-test
python -m unittest
```

Simulated data come from a known cost model, so the tests can check that the analysis recovers it. Simulated sessions are labelled everywhere and cannot be mixed with real ones.

## Reading the results

`results/<session>/` holds:

| File | Contents |
|---|---|
| `report.md` | Start here. One section per experiment, with the confirmatory checks at the end |
| `figures/*.pdf` | Vector figures, single-column width |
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

## Limitations

State these in the paper.

- **The profiled program uses one CPU** (two for services). Profiling many busy CPUs into one perf process may add contention that we do not measure.
- **Bare-metal x86 Linux only.** VMs and ARM handle these interrupts differently.
- **Tracing the handler has a cost of its own** (about 1.5 points at 100K in the pilot). The report gives it; it affects only the traced runs.
- **Part of the per-sample cost is the platform's.** Other NMI handlers, such as firmware error polling (GHES), run on every sample. The `replicate` boots measure it on our server; other machines differ.
- **The held-out programs are built without frame pointers**, so perf records only a few frames: they test the cost per sample, not per frame. The Go and Java services have deep stacks.
- **The cache covariate is a proxy.** It is one event rate, chosen from three, standing in for how the program evicts the handler.
- **Generator and service share a machine**, on different sockets. They still share its network stack.
- **CPU time per request can undercount timer-driven profilers**, because some kernels leave interrupt time out of it. Throughput and latency are the primary results.
- **The M/M/c link is an approximation.** Real service times are not exponential.
- **The model predicts CPU time taken.** Cache disturbance comes on top, so expect it to be slightly low for real programs.

## Troubleshooting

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
