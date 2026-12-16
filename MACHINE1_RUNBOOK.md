# Finishing the experiments on machine 1

Everything left to run on the current server (dual Xeon E5-2620 v4), in order. About **4 hours of follow-up runs, then 5-7 hours of unattended reboots**. Do it on the same machine, with the same [config/testbed.toml](config/testbed.toml), and do not edit the code while it runs.

| Step | What | Time | Attended? |
|---|---|---|---|
| 1 | Update, harden, check | 10 min | yes |
| 2 | Build the service images while the internet works | 5-15 min | yes |
| 3 | Follow-up experiments | about 4 h | no |
| 4 | Analyse, check, and push the data | 15 min | yes |
| 5 | Reboot campaign | 5-7 h | no, but the machine is unusable |
| 6 | Final analysis and push | 15 min | yes |

All commands run from the repository folder on the server.

---

## 1. Update, harden, check

```bash
git pull
git log -1 --oneline          # must be the commit that added this file
cat /proc/cmdline             # must NOT contain ghes.disable=1 or mitigations=off
sudo python3 -m metaprof harden
sudo python3 -m metaprof doctor
```

Every `doctor` line must say `ok` (a `skip` only means an optional tool is missing). If `/proc/cmdline` shows `ghes.disable=1` or `mitigations=off`, an earlier campaign did not finish: run `sudo scripts/reboot_campaign.sh stop`, reboot, and start again.

## 2. Build the service images

During the main run, a DNS outage stopped `services` halfway because every container start rebuilt its image from Docker Hub. The code now builds once per experiment and carries on with the existing images if the registry cannot be reached, but the images must exist first:

```bash
export SERVICE_CPUS=1-2 LOADGEN_CPUS=9-13
sudo -E docker compose -f services/docker-compose.yml pull --ignore-buildable
sudo -E docker compose -f services/docker-compose.yml build
sudo docker images | grep -E 'metaprof|nginx|redis|postgres|temurin'   # six images
```

## 3. Follow-up experiments (about 4 hours)

They go into the **`main`** session on purpose: their predictions use the model fitted on `main`, and `loadcurve` uses the service capacities measured there.

```bash
sudo bash -c 'nohup python3 -m metaprof run freqmode gaps heldout loadcurve --session main \
     > results/followup-console.log 2>&1 &'
tail -f results/main/run.log        # Ctrl-C stops watching, not the run
```

| Experiment | Time | What it answers |
|---|---|---|
| `freqmode` | about 25 min | Does `perf -F` cost a fixed ~0.3% of a CPU beyond its samples? (`-F` 10/99/999/4999 against matching fixed periods) |
| `gaps` | about 40 min | Why 3% of the fastest-rate windows took too few samples: did sampling pause, or start late / end early? |
| `heldout` | about 15 min | Only `xz_long` runs (xz four times over, ~6 s); the other programs are already done. The log says "up to 53 min": that counts all four programs |
| `loadcurve` | about 2.5-3 h | Latency at 30%, 70% and 90% load, for the queueing model |

**Expected in the log:** some `invalid: gaps ... sample count is 0.xx` lines. That is what `gaps` is there to catch; they are retried automatically.

**If it stops** (power cut, Docker failure, Ctrl-C): run the same command again and it continues from the last finished group. After a reboot, do `sudo python3 -m metaprof harden` first. If the console log ends with `Failed: loadcurve`, read the line above it, fix the cause (usually Docker), and run the same command again.

**Do not** run these during a reboot campaign: `run` refuses in a boot with GHES or mitigations off.

## 4. Analyse, check, and push the data

```bash
sudo chown -R $USER results
python3 -m metaprof analyze main
```

In `results/main/report.md`, check:

- **Data quality**: `freqmode`, `gaps`, `loadcurve` listed, `Cells lost after retries` 0 (a few lost in `gaps` is acceptable).
- **Section 11**: `xz_long` rows, and `xz (replaced)` rows below them.
- **Section 12**: a `Predicted + fixed` column.
- **Section 14**: the `-F` table, and "CPU taken beyond the samples" for -F 10, 99, 999 and 4999.
- **Section 15**: a table of runs by pattern. `rejected` rows say whether sampling paused or ran short. If there are none, no window was rejected this time: note that, it is a result too.
- **Section 16**: every service at 30, 50, 70, 80 and 90%.

Then commit the data, so nothing is lost if a reboot goes wrong:

```bash
git add results/main results/followup-console.log
git commit -m "Add follow-up results (freqmode, gaps, xz_long, loadcurve)"
git push
```

## 5. Reboot campaign (5-7 hours, unattended)

So far every result comes from one boot. The campaign reboots the machine by itself and repeats the `replicate` experiment once per boot (about 10 minutes each), alternating boot types. **Nobody may use the machine until it finishes.**

First decide whether boots with **CPU security mitigations disabled** are acceptable. They are only safe on a machine that nobody else can run code on, and they answer whether Meltdown/Spectre fixes inflate the cost.

```bash
# Recommended: 7 boots each of default, GHES off, and mitigations off
sudo scripts/reboot_campaign.sh start 21 main --ghes-off --mitigations-off

# If mitigations may not be switched off: 8 default boots and 7 with GHES off
sudo scripts/reboot_campaign.sh start 15 main --ghes-off
```

It reboots 10 seconds after `start` (Ctrl-C in those 10 s cancels). Each boot waits 2 minutes, hardens the machine, runs `replicate`, switches the boot type and reboots.

**Watching it** (over SSH, between reboots):

```bash
sudo scripts/reboot_campaign.sh status     # boots left, boot type
tail results/main/campaign.log
```

**If it stops itself** ("campaign stopped: a run failed" in `campaign.log`), it has already switched everything back. Read the log, fix the cause, and start again with the number of boots still wanted; the boots already done are kept.

**To cancel**: `sudo scripts/reboot_campaign.sh stop`. If it then says "This boot still runs with changed kernel options", reboot once.

**When it ends**, the machine is back to its normal boot. Check that `cat /proc/cmdline` contains neither `ghes.disable=1` nor `mitigations=off`.

## 6. Final analysis and push

```bash
sudo chown -R $USER results
python3 -m metaprof analyze main
```

In `results/main/report.md`, check:

- **Data quality**: `replicate` shows about 16-22 boots, and the "within-boot only" warning is gone. Only `replicate` spans boots; the other experiments stay single-boot by design, and the paper says so.
- **Section 13**: rows for `default`, `ghes-off` and (if used) `mitigations-off`, each with 5 or more boots, and a line giving the between-boot and within-boot spread at c100K.

```bash
git add results/main
git commit -m "Add reboot campaign results"
git push
```

That completes machine 1.

---

## Troubleshooting

| Message | Cause and fix |
|---|---|
| `This boot is 'ghes-off': none of the chosen experiments may run in it` | A campaign boot. Let the campaign finish, or `stop` it and reboot |
| `docker compose build ...` in the log, then `using the images already built` | The registry was unreachable; the run went on with step 2's images. Nothing to do |
| `docker compose ...` fails and no images exist | Repeat step 2 with internet access, then run step 3's command again |
| `multiplexed` | Something else holds a hardware counter (another profiler, the watchdog). Run `harden` again |
| `only N of M req/s reached without a profiler` (in `loadcurve`, at 90%) | The service could not keep up with 90% of its capacity in that run; it is retried. If every attempt fails, report it: 90% is then above the service's real capacity |
| `CPUs [...] are not isolated` after a reboot | The kernel command line lost `isolcpus`: `sudo scripts/isolate.sh`, reboot |
| The machine does not come back during the campaign | Power-cycle it; the campaign counts the crashed boot as used and continues. If it keeps failing, `stop` from a normal boot |

---

# Addendum: the remaining experiments

Everything above is done. This part runs the five experiments of [ANALYSIS_PLAN_ADDENDUM.md](ANALYSIS_PLAN_ADDENDUM.md): about **3.5 hours on a normal boot, then about 4.5 hours of unattended reboots**. All data go into a new session, `addendum`. Nothing writes to `results/main`.

| Step | What | Boot kind | Blocks | Time | Attended? |
|---|---|---|---|---|---|
| A1 | Update, tag the plan, build the programs | normal | | 30 min | yes |
| A2 | `heldout_fp`, `gaps`, `scope` | normal | 20, 10, 10 | 3.3 h (53 min, 24 min, 2 h) | no |
| A3 | Analyse, check, push | normal | | 15 min | yes |
| A4 | Campaign: `mitigations` and `tick` | 4 kinds, 5 boots each | 5 per boot | about 4.5 h | no, the machine is unusable |
| A5 | Final analysis and push | normal | | 15 min | yes |

This order needs the fewest reboots: everything that can run on one boot does, and one campaign serves both per-boot experiments. Run times are upper limits; the campaign's assumes the 5 minutes per reboot of the last one.

## A1. Update, tag, build

```bash
git pull
git status --short            # must be empty, or every row is marked as run with changed code
cat /proc/cmdline             # no ghes.disable=1, mitigations=off or nohz_full

# Before any measurement: fix the plan. -a records who and when
git tag -a analysis-plan-v1.1 -m "Addendum: mitigations, scope, tick, heldout_fp, gaps diagnostics"
git push origin analysis-plan-v1.1

# Programs with frame pointers: downloads pinned sources, 5-15 min. WITHOUT sudo
bash scripts/build_fp.sh

# The load generator changed (it now reports the spread of latency)
export SERVICE_CPUS=1-2 LOADGEN_CPUS=9-13
sudo -E docker compose -f services/docker-compose.yml build

sudo python3 -m metaprof harden
sudo python3 -m metaprof doctor
```

`doctor` has a new list, "For the addendum's experiments". `absent` is not an error: that part is skipped, and the report says why. Check these:

| Line | If `absent` |
|---|---|
| `heldout_fp  frame-pointer builds` | Run `bash scripts/build_fp.sh`. Its logs are in `workloads/fp/*.log` |
| `tick  tick functions traceable` | Usually one was inlined by the compiler. `tick` still runs. If both are missing, look for the names with `sudo grep -e 'perf.*tick' -e 'perf.*freq' /sys/kernel/tracing/available_filter_functions` and put them in `[tick]` in `config/testbed.toml`, then commit |
| `tick  CONFIG_HZ readable` | Note the value by hand: `grep CONFIG_HZ= /boot/config-$(uname -r)` |
| `tick  CONFIG_NO_HZ_FULL` | Leave `--nohz-full` out in step A4 |
| `mitigations  tracepoint nmi:nmi_handler` | The traced runs are skipped, the rest still works |

## A2. Experiments on the normal boot

```bash
sudo bash -c 'nohup python3 -m metaprof run heldout_fp gaps scope --session addendum \
     > results/addendum-console.log 2>&1 &'
tail -f results/addendum/run.log
```

If it stops, run the same command again: it continues from the last finished group. `invalid: gaps ...` lines are expected.

| Experiment | Purpose |
|---|---|
| `heldout_fp` | Tests the cost per stack frame on real programs. The only confirmatory checks of the addendum |
| `gaps` | What the kernel and perf report when sampling stops silently |
| `scope` | Whether context switches explain why services lose more than predicted |

## A3. Analyse, check, push

```bash
sudo chown -R $USER results
python3 -m metaprof analyze addendum --model main     # the model comes from main, which is only read
python3 scripts/recompute.py results/addendum         # the raw data, checked by independent code
git add results/addendum results/addendum-console.log
git commit -m "Add addendum results (heldout_fp, gaps, scope)"
git push
```

`--model main` is needed every time: this session has no `rate` and `depth` of its own to fit a model on.

In the output of `recompute.py`, lines that start with `!` are valid rows that break a rule. There should be none.

## A4. Reboot campaign

**First decide about `--mitigations-off`.** Those boots have no protection against Meltdown, Spectre and similar attacks. Use them only if nobody else can run code on the machine.

```bash
# Recommended: 5 boots each of as shipped, GHES off, mitigations off, nohz_full
sudo scripts/reboot_campaign.sh start 20 addendum --ghes-off --mitigations-off --nohz-full \
     --run=mitigations,tick

# If mitigations must stay on
sudo scripts/reboot_campaign.sh start 15 addendum --ghes-off --nohz-full --run=mitigations,tick
```

Five boots per kind is the minimum for intervals that cover reboots. With time to spare, use 28 boots (7 per kind).

| Boot kind | Runs | Time per boot, with the reboot |
|---|---|---|
| as shipped | `mitigations`, `tick` | 20 min |
| `--ghes-off`, `--mitigations-off` | `mitigations` | 12 min |
| `--nohz-full` | `tick` | 13 min |

Every boot now checks that it really is the planned kind. If not, the campaign stops, switches everything back, and writes `this boot should be '...' but is '...'` to `results/addendum/campaign.log`. The usual cause is a kernel option that another file in `/etc/default/grub.d` overrides.

`status` and `stop` work as in step 5. Afterwards, `cat /proc/cmdline` must contain none of `ghes.disable=1`, `mitigations=off` and `nohz_full`.

**Optional: more boots for `replicate` with mitigations off**, into `main`, as first planned in step 5 (21 boots, about 4.5 h). `mitigations` covers the same question, so do this only if the paper needs it in `replicate`:

```bash
sudo scripts/reboot_campaign.sh start 21 main --ghes-off --mitigations-off
```

## A5. Final analysis

```bash
sudo chown -R $USER results
python3 -m metaprof analyze addendum --model main
python3 scripts/recompute.py results/addendum
git add results/addendum && git commit -m "Add addendum campaign results" && git push
```

## How to read the report

`results/addendum/report.md`:

| Section | What to look at | What it means |
|---|---|---|
| Data quality | Boots per experiment | `mitigations`: 15. `tick`: 10. Others: 1 |
| 15 (`gaps`) | The *Diagnostics* table, rejected against valid | *Warned* and *Limit lowered* must be 0% on a hardened machine. A difference in perf's CPU time or wake-ups points at perf record; also read `kernel.log` in the session folder. No difference: the cause was not found |
| 17 (`mitigations`) | *Difference from the boots as shipped* | *Change in k* for ghes-off: expect -3,000 to -4,200 cycles. *Change in x* for mitigations-off: what the mitigations cost per sample. An interval that contains 0 means no effect was shown |
| 18 (`scope`) | *Per task minus per CPU*, then *Closes the gap* | `yes` for `-C`: a cost per context switch explains why services lose more than predicted. `no`: it does not, and the gap stays open |
| 18 (`scope`) | *Predicted* | Compare with the 4,999 Hz predictions in `results/main`. A clear rise means that the old stack depths were too short ([AUDIT.md](AUDIT.md), A9) |
| 19 (`tick`) | *Scheduler ticks per second*, row `none`, on nohz-full | Must be near 0. If not, `nohz_full` did not take effect: do not interpret those boots |
| 19 (`tick`) | *Fixed cost of -F*, against *CPU in outer* | About equal: the fixed cost is the tick's perf work. On nohz-full the cost should stay or grow, not vanish |
| 20 (`heldout_fp`) | *Relative error* against *Without m* | *Without m* clearly worse: real programs confirm the cost per frame. About equal: their stacks were too short to tell |
| Confirmatory checks | Four rows | *Not confirmed* is a result too. Do not change the margin |

## If something goes wrong

| Message | Cause and fix |
|---|---|
| `skipping everything: no frame-pointer build of ...` | Run `bash scripts/build_fp.sh`, then repeat step A2 |
| `run without sudo` from `build_fp.sh` | GNU coreutils refuses to be configured as root |
| `python failed: see ...python.log` | Read the end of that log; usually a missing package. `heldout_fp` needs all three programs |
| `this boot should be ... but is ...` | See step A4 |
| `this kernel was built without CONFIG_NO_HZ_FULL` | Leave out `--nohz-full`. The report then covers normal boots only |
| `needs the target's process ids` | `docker top` found nothing: the service's container is not running |
