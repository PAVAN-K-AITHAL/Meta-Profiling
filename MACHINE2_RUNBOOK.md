# Running the experiments on machine 2 (AMD EPYC 7301)

Everything to run on the second server, in order. All commands run from the repository folder on the server, on the branch **`machine2`**. Results go into new sessions (`machine2-pilot`, `machine2`); nothing touches machine 1's data.

| Step | What | Time | Attended? |
|---|---|---|---|
| 1 | Get the branch, install, build | 30 min | yes |
| 2 | Isolate the CPUs, reboot | 5 min | yes |
| 3 | Harden and the one-time checks | 10 min | yes |
| 4 | Pilot | about 1 h | no |
| 5 | **Stop: send the pilot report** | | |
| 6 | Main run | about 26 h | no |
| 7 | Analyse and push | 15 min | yes |
| 8 | Reboot campaign | about 5 h | no, the machine is unusable |
| 9 | Final analysis, comparison, push | 15 min | yes |

Nobody else may use the server from step 4 to step 9. The main run can be stopped and resumed (step 6).

## The machine, and what this branch changes

AMD EPYC 7301 (Zen 1, family 17h): one socket, 16 cores and 32 threads, four dies (NUMA nodes) with two cores per L3. Ubuntu 22.04.5, kernel 6.8.0-149, perf 6.8.12, the same as machine 1.

| On machine 1 (Intel) | Here (AMD) | What the branch does |
|---|---|---|
| Ruler on the other socket | One socket | The ruler (CPU 12) sits on another die with its own L3 ([config/testbed.toml](config/testbed.toml)) |
| Turbo off through `intel_pstate` | `acpi-cpufreq`, boost on by default | `harden` already writes `cpufreq/boost = 0` and the `performance` governor; `doctor` now **checks** both |
| LBR call stacks | No branch stack on Zen 1 | The `lbr` configurations of `callgraph` and of `doctor` are skipped and the report says so |
| `cache-references` = L2 misses to L3 | The kernel maps the generic events to AMD events | The report names the event ("cache-references (AMD mapping)") instead of the Intel meaning |
| Uncore clock pinned | No such control | `uncore` skips itself (unchanged behaviour) |
| GHES on the NMI path | Unknown | Checked once in step 3; decides the reboot campaign |
| Ubuntu's bpftrace 0.14 and BCC 0.18 | A source-built bcc 0.31 replaced Ubuntu's libbcc link and Python module; bpftrace 0.14 crashes with it (two LLVM copies) | bpftrace and BCC start with private folders first in `LD_LIBRARY_PATH` and `PYTHONPATH` (`[tools]` in [config/testbed.toml](config/testbed.toml)), so they load Ubuntu's 0.18.0 as on machine 1. Nothing system-wide changes. `doctor` checks and records which files they load |

The CPU layout ([config/testbed.toml](config/testbed.toml)):

| Role | CPUs |
|---|---|
| Profiled program / profiler (same L3) | 4 / 5 |
| Ruler (another die and L3) | 12 |
| Isolated (those three and their siblings) | 4,5,12,20,21,28 |
| Services (not isolated) | 8-9 |
| Load generator | 10-11,14-15,26-27,30-31 |
| Left to the OS | 0-3,16-19 and the rest |

**What to expect.** Zen 1 has no `perfmon_v2`. Without it, perf may not freeze the counters during its handler, so the "uncounted" part of the cost may be close to zero here. The `nmi` experiment answers this in the pilot, which is why step 5 is a stop.

---

## Shortcut: steps 1-4 in one command

```bash
git clone -b machine2 https://github.com/PAVAN-K-AITHAL/Meta-Profiling.git
cd Meta-Profiling
sudo scripts/machine2_setup.sh start
```

[scripts/machine2_setup.sh](scripts/machine2_setup.sh) runs the steps in order:

1. install, frame-pointer builds, Docker images;
2. CPU isolation, then **one reboot**;
3. after the boot, by itself: `harden`, the one-time checks, `doctor`;
4. the pilot and its analysis.

It stops at the first failure and says why. It never starts the main run.

| To | Command |
|---|---|
| Watch | `tail -f results/machine2-setup.log` |
| Where it is | `sudo scripts/machine2_setup.sh status` |
| Cancel | `sudo scripts/machine2_setup.sh stop` |

At the end the log says `DONE`, and you continue with step 5. If it says `FAILED`, fix the cause and run `start` again. It repeats the steps that are already done, and skips the reboot once the CPUs are isolated.

The steps below are the same, by hand.

## 1. Get the branch, install, build

```bash
git fetch origin
git checkout machine2
git log -1 --oneline                  # the commit that added this file
git status --short                    # must be empty
cat /proc/cmdline                     # no isolcpus, ghes.disable, mitigations=off or nohz_full yet

sudo scripts/install.sh               # adds bpftrace and BCC, the Python environment, the synthetic programs
sudo scripts/machine2_setup.sh ebpf   # private bcc 0.18 folders for bpftrace and BCC; prints "bpftrace v0.14.0"
bash scripts/build_fp.sh              # programs with frame pointers, WITHOUT sudo, 5-15 min

export SERVICE_CPUS=8-9 LOADGEN_CPUS=10-11,14-15,26-27,30-31
sudo -E docker compose -f services/docker-compose.yml pull --ignore-buildable
sudo -E docker compose -f services/docker-compose.yml build
sudo docker images | grep -E 'metaprof|nginx|redis|postgres|temurin'    # six images
```

## 2. Isolate the CPUs (once)

```bash
sudo scripts/isolate.sh
sudo reboot
```

After the reboot: `cat /sys/devices/system/cpu/isolated` must print `4-5,12,20-21,28`.

## 3. Harden, and the one-time checks

`harden` is needed **after every reboot**. The checks of [scripts/machine2_checks.sh](scripts/machine2_checks.sh) are needed once; their output is saved in `results/machine2-checks.txt` for the paper.

```bash
sudo python3 -m metaprof harden
mkdir -p results
sudo bash scripts/machine2_checks.sh | tee results/machine2-checks.txt
```

Every line of the output must match its heading. In particular:

- **boost** `0` (and no policies with boost on), **governor** `performance` on CPU 4 (`doctor` below checks CPUs 5 and 12 too). If boost stays at `1`, switch off *Core Performance Boost* in the BIOS.
- **clock**: about 2.2 GHz, and the same in all three runs.
- **counters**: no percentages in brackets. `ref-cycles` may say `<not supported>`; that is fine.
- **NMI handlers**: the last line says whether **`ghes_notify_nmi`** runs on the NMI path. It decides step 8.

Then the full check, which also makes one real measurement of each kind:

```bash
sudo python3 -m metaprof doctor
```

Every line must say `ok`. These two are expected and fine:

- `skip   ... this CPU cannot record LBR call stacks`
- `absent callgraph LBR call stacks`

Also expected: `warn  uncore frequency cannot be pinned`.

## 4. Pilot (about 1 hour)

```bash
sudo python3 -m metaprof run nmi stopwatch selfsample rate depth --blocks 3 --session machine2-pilot
sudo chown -R $USER results
.venv/bin/python -m metaprof analyze machine2-pilot
```

## 5. Stop: send the pilot report

Send `results/machine2-pilot/report.md` and `results/machine2-checks.txt`. Do not start step 6 until they have been read. Two decisions depend on them:

- **Section 2 of the report** shows whether the uncounted time exists on Zen 1. That shapes what this machine adds to the paper.
- **Which checks are confirmatory.** As on machine 1, the confirmatory checks and their margins for machine 2 must be fixed *before* the main run. Otherwise every machine 2 result is exploratory. If they are fixed, commit them before step 6:

```bash
git add ANALYSIS_PLAN_MACHINE2.md && git commit -m "Analysis plan for machine 2" && git push origin machine2
```

The pilot is only for finding set-up problems. It is not merged into the results.

## 6. Main run (about 26 hours)

```bash
sudo python3 -m metaprof harden       # if the machine rebooted since step 3
sudo bash -c 'nohup python3 -m metaprof run all --session machine2 > results/machine2-console.log 2>&1 &'
tail -f results/machine2/run.log      # Ctrl-C stops watching, not the run
```

What the log will say along the way:

- `callgraph: skipping ...lbr...` and `uncore: uncore frequency is not controllable here, skipped`: expected.
- Some `invalid: ... sample count is 0.xx` lines at the shortest periods: retried automatically. `gaps` is there to study them.

**If it stops** (power cut, Docker failure, Ctrl-C), run `harden` again if the machine rebooted, then the same `run all` command. It continues from the last finished group.

## 7. Analyse and push

```bash
sudo chown -R $USER results
.venv/bin/python -m metaprof analyze machine2
git add results/machine2 results/machine2-console.log results/machine2-checks.txt
git commit -m "Add machine 2 (AMD EPYC 7301) main run"
git push origin machine2
```

In `results/machine2/report.md`, the Data quality table should list every experiment except `uncore`, with `Cells lost after retries` at 0 (a few in `gaps` are acceptable).

## 8. Reboot campaign (about 5 hours, unattended)

The machine reboots by itself and repeats the per-boot experiments in each boot, cycling through the boot kinds. Mitigations-off boots are safe only because nobody else can run code on this server.

```bash
# If step 3 showed NO ghes_notify_nmi: 5 boots each of default, mitigations off, nohz_full
sudo scripts/reboot_campaign.sh start 15 machine2 --mitigations-off --nohz-full --run=replicate,mitigations,tick

# If ghes_notify_nmi DID appear: add GHES-off boots, 5 of each of four kinds
sudo scripts/reboot_campaign.sh start 20 machine2 --ghes-off --mitigations-off --nohz-full --run=replicate,mitigations,tick
```

It reboots 10 seconds after `start` (Ctrl-C in those 10 s cancels).

**Watching it**, over SSH between reboots:

```bash
sudo scripts/reboot_campaign.sh status
tail results/machine2/campaign.log
```

**To cancel**: `sudo scripts/reboot_campaign.sh stop`. If it then says "This boot still runs with changed kernel options", reboot once.

**When it ends**, `cat /proc/cmdline` must contain none of `ghes.disable=1`, `mitigations=off` or `nohz_full`.

## 9. Final analysis, comparison, push

```bash
sudo chown -R $USER results
.venv/bin/python -m metaprof analyze machine2
.venv/bin/python -m metaprof compare main machine2 | tee results/machine2/compare.txt
git add results/machine2
git commit -m "Add machine 2 reboot campaign and comparison"
git push origin machine2
```

`compare` reads machine 1's `results/main/model.json`, which is on this branch too.

In the report, check:

- **Section 13**: rows for each boot kind with 5 boots, and the between-boot spread.
- **Section 17**: k and x per boot kind.

Afterwards, if the server is needed for other work:

```bash
sudo python3 -m metaprof restore      # boost, governor, watchdog... back as they were
sudo scripts/isolate.sh undo          # then reboot
```

---

## Troubleshooting

| Message | Cause and fix |
|---|---|
| `CPU boost is on in .../boost` | Run `harden`. If it comes back, switch off Core Performance Boost in the BIOS |
| `CPU N uses the schedutil governor, not performance` | Run `harden` (after every reboot) |
| `multiplexed` in the log, or brackets in step 3 | Something else holds a counter: the NMI watchdog (`harden` switches it off) or another profiler (`pgrep -a perf`) |
| `CPUs [...] are not isolated` | The kernel command line lost `isolcpus`: `sudo scripts/isolate.sh`, reboot |
| `workload and profiler should share an L3` | `config/testbed.toml` was changed: CPUs 4 and 5 must stay together |
| `docker compose ...` fails and no images exist | Repeat the image commands of step 1 with internet access |
| `This boot is 'mitigations-off': none of the chosen experiments may run in it` | A campaign boot. Let the campaign finish, or `stop` it and reboot |
| `bpftrace crashes at start` / `: CommandLine Error: Option 'help-list' registered more than once` | bpftrace loads the system's bcc 0.31 (its own LLVM) next to LLVM 11. `sudo scripts/machine2_setup.sh ebpf`, then check `[tools]` in the config. The `/opt/metaprof/bcc-0.18` folders must exist |
| `bpftrace loads ..., not .../libbcc.so.0.18.0` or `BCC imports the Python module ...egg` | The redirect is not applied: same fix. `doctor` prints the files actually loaded (`info` lines at the end) |
| `bpftrace -e 'BEGIN { ... }'` fails with `Could not resolve symbol: /proc/self/exe:BEGIN_trigger` | Ubuntu's bpftrace binary lacks that symbol. Harmless: metaprof uses only `profile` and `interval` probes |
| `warn c5K throttled (N)` or `warn c5K lost samples (N)` in `doctor` | The 5,000-cycle period overloads this machine: the kernel throttles, or `perf record` cannot empty its 4 MB buffer in time. On machine 1 this never happened (0 of 218 `c5K` rows in `rate`). It is a result, not a setup fault: the experiments record it per row (`valid`, `reason`, `lost`, `throttled`). Check in the pilot report how many `c5K`/`c7.5K` rows are invalid |
| `<tool> exited at start (code N): ...` | bpftrace or BCC died before attaching; the message is its own error output |
| `mechanism ... bcc_* ... profiler did not stop cleanly` | BCC kept running 180 s after SIGINT (main run: all 60 BCC cells). Cause: `nohup ... &` inside `bash -c` left SIGINT ignored; `profilers.py` now resets it, and the experiment was repeated in the session `machine2-bcc`. Diagnose with `sudo bash scripts/machine2_bcc_debug.sh`, which writes `results/machine2-bcc-debug.txt` |
| `container metaprof-<service> exited (N)` while starting | The container exited again right after a restart (main run: `services` block 15, `scope` block 2). The start is now retried up to 3 times (`warning: ... exited while starting` in the console log); a run that stopped this way continues with the same `run` command |
| The machine does not come back during the campaign | Power-cycle it; the campaign counts the crashed boot as used and continues |
