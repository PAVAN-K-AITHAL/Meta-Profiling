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
3. **The cost is predictable.** A small model, fitted to synthetic programs, gives the CPU time taken from the sampling period and the stack depth. It can be inverted: given an overhead budget, it returns the highest safe sampling rate.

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
- **CPU taken** is the drop in user cycles. It splits into **counted** kernel cycles and **uncounted** cycles, which no counter saw. **IPC loss** is what remains: the program's own code running slower because the profiler disturbed its caches.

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

`k` and `x` are not constants. Rare samples cost more because the handler has left the caches, and unwinding costs `m` cycles per stack frame `d`:

```
g(c) = c / (c + h)          k = k0 + k1 g(c)          x = x0 + x1 g(c) + m d
```

For services, the model links to latency: losing a share of CPU shrinks capacity, and an M/M/c queue turns that into a longer response time, more so at high load.

**The model has to beat** three simpler ones in leave-one-out prediction: constant cost per sample, cost linear in the requested rate, and a power law.

## The experiments

Each one exists because a reviewer would otherwise ask the question.

| Experiment | The reviewer asks | What we do |
|---|---|---|
| `nmi` | You only *infer* that the missing cycles are in the handler. Where is the proof? | Time the handler with the kernel's own tracepoint and compare |
| `stopwatch` | Your counters are the thing in doubt. Why believe them? Does the ruler cost anything? | Repeat with a fixed amount of work and a plain clock, with and without the ruler |
| `selfsample` | Is the cliff really the profiler sampling itself? | Compare `cycles` with `cycles:u` at short periods |
| `rate` | How does cost scale, and does it depend on the program? | 11 periods from 5K to 20M cycles, on 3 programs |
| `depth` | Is it depth, or where the frames are in memory? | 7 depths from 1 to 120, frames packed or 512 B apart |
| `memory` | Does the working set matter? | 16 KB to 256 MB, plus a system-call workload |
| `callgraph` | What about LBR and DWARF? At realistic rates? | Four unwinding methods at a high and a low rate |
| `mechanism` | Does this apply to anything but perf's hardware event? | perf `cpu-clock`, BCC and bpftrace at 99, 999 and 4,999 Hz |
| `uncore` | In earlier data a *shorter* period was sometimes cheaper. Why? | Repeat with the uncore clock pinned and free |
| `heldout` | You fit and tested on toy programs. | Predict `xz`, `sort`, Python JSON and SQLite, never used in fitting |
| `services` | Nobody profiles at 20,000 Hz. What happens in production? | Nginx, Redis, PostgreSQL, a Go API and a Java API at 99-4,999 Hz, at 50%, 80% and 100% load |
| `replicate` | One boot of one machine is n = 1. And what do Meltdown/Spectre fixes do to interrupt cost? | Repeat key cells over many reboots, optionally with mitigations off |

A **second machine** with a different CPU (ideally AMD Zen or a recent Intel) answers "is this only true of Broadwell?". Nothing else in the design can.

For services, the load generator sends requests at random times fixed in advance, and measures latency from when each request *should* have been sent. A slow service therefore cannot hide its delays by slowing the generator. Every configuration in a block gets the same arrival times.

## Analysis plan

Fixed before collecting data. **Commit and tag this repository before the first real run** (`git tag analysis-plan-v1`): the tag shows that the thresholds were not chosen to fit the results.

**Confirmatory checks.** Each shows that a difference is *smaller* than a margin, using two one-sided tests (TOST), alpha = 0.05. All of them are corrected together (Holm).

| Check | Margin | Experiment |
|---|---|---|
| Time in the handler equals uncounted time | 10%, relative | `nmi` |
| Clock and counters give the same slowdown | 0.5 percentage points | `stopwatch` |
| The ruler costs nothing | 0.5 percentage points | `stopwatch` |
| Cost per sample does not depend on the working set | 10%, relative | `memory` |
| Timer-driven profilers have no uncounted time | 5% of their cost | `mechanism` |
| Profiling a service at 99 Hz loses no throughput | 1% | `services` |

**Model decision rule.** Mean leave-one-out error of at most 10%, and lower than all three rivals.

**Reported without a verdict:** everything else, as estimates with 95% intervals.

**Intervals and replication.** Windows from the same boot are not independent, so intervals resample boots first, then blocks. With fewer than 5 boots that is impossible, and the report says "within-boot only".

**Exclusions.** Invalid windows as above. In `stopwatch`, `heldout` and `services`, also runs below 80% of their configuration's usual sample rate. `20M` is shown but left out of the fit: at about 100 samples/s, the cost per sample is mostly noise.

A check that comes out "Not confirmed" is a finding. Report it; do not change the margin.

## Running it

### What you need

- **A physical Intel or AMD machine** that you may reboot, with root. Not a VM: its hardware counters are unreliable.
- Ubuntu 22.04 or 24.04, kernel 5.15 or newer, at least 32 GB of RAM (4 GB free in `/dev/shm`).
- Nobody else using it. Total time is about 24 h, which can be split up.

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

### 5. The main run (about 19 hours)

```bash
git tag analysis-plan-v1
sudo nohup python3 -m metaprof run all --session main > /dev/null 2>&1 &
tail -f results/main/run.log
```

It can be interrupted at any time. **Run the same command again and it continues** where it stopped; after a reboot, do step 3 first. Single experiments work too, such as `run rate depth --session main`. `python3 -m metaprof list` shows the time each takes.

### 6. Reboots (about 20 min each)

```bash
sudo scripts/reboot_campaign.sh start 20 main --mitigations-off
```

> **This reboots the machine 20 times by itself.** Every second boot runs with CPU security mitigations **disabled**, which is unsafe on a machine other people can run code on. Leave out `--mitigations-off` in that case: 10 boots are then enough.

`status` shows progress and `stop` cancels. Mitigations are switched back on at the end.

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
# highest sampling rate that costs at most 1% of a CPU with 40-frame stacks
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
- **Tracing the handler has a cost of its own.** The report gives it; it affects only the traced runs.
- **Generator and service share a machine**, on different sockets. They still share its network stack.
- **CPU time per request can undercount timer-driven profilers**, because some kernels leave interrupt time out of it. Throughput and latency are the primary results.
- **The M/M/c link is an approximation.** Real service times are not exponential.
- **The model predicts CPU time taken.** Cache disturbance comes on top, so expect it to be slightly low for real programs.

## Troubleshooting

| Problem | Fix |
|---|---|
| `CPUs [...] are not isolated` | `sudo scripts/isolate.sh`, then reboot. Check `cat /sys/devices/system/cpu/isolated` |
| `nmi_watchdog is on`, `throttling is on` | Run `harden` again: a reboot resets it |
| `multiplexed` | Something else holds a hardware counter: another profiler, or the watchdog |
| `sample count is 0.xx` often, at 5K-10K | perf cannot keep up. Occasional cases are retried; report it if it persists |
| `tracepoint nmi:nmi_handler not found` | `sudo mount -t tracefs nodev /sys/kernel/tracing` |
| `bcc is not installed, skipping` | `sudo scripts/install.sh`, or set `BCC_PROFILE` to the tool's path |
| `docker compose ...` fails | Is Docker running? The first build needs internet access |
| `generator-bound?` in the report | Give `loadgen` more CPUs, or `services` fewer |
| `uncore frequency cannot be pinned` | The kernel lacks `intel_uncore_frequency`. `uncore` is skipped; mention it in the paper |
