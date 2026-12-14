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

**To cancel**: `sudo scripts/reboot_campaign.sh stop`. If it then says "This boot still runs with ghes or mitigations off", reboot once.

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
| `This boot is 'ghes-off': only replicate may run in it` | A campaign boot. Let the campaign finish, or `stop` it and reboot |
| `docker compose build ...` in the log, then `using the images already built` | The registry was unreachable; the run went on with step 2's images. Nothing to do |
| `docker compose ...` fails and no images exist | Repeat step 2 with internet access, then run step 3's command again |
| `multiplexed` | Something else holds a hardware counter (another profiler, the watchdog). Run `harden` again |
| `only N of M req/s reached without a profiler` (in `loadcurve`, at 90%) | The service could not keep up with 90% of its capacity in that run; it is retried. If every attempt fails, report it: 90% is then above the service's real capacity |
| `CPUs [...] are not isolated` after a reboot | The kernel command line lost `isolcpus`: `sudo scripts/isolate.sh`, reboot |
| The machine does not come back during the campaign | Power-cycle it; the campaign counts the crashed boot as used and continues. If it keeps failing, `stop` from a normal boot |
