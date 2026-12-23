#!/bin/bash
# One-time checks on machine 2 (AMD EPYC 7301), after `metaprof harden`:
# fixed clock, counters without multiplexing, and which NMI handlers run.
#   sudo bash scripts/machine2_checks.sh | tee results/machine2-checks.txt
set -uo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
CPU=$(python3 -c 'from metaprof import config; print(config.load()["cpus"]["workload"])')

echo "== boost (must be 0) and governor (must be performance)"
grep . /sys/devices/system/cpu/cpufreq/boost
echo "policies with boost on: $(grep -l '^1$' /sys/devices/system/cpu/cpufreq/policy*/boost 2>/dev/null | wc -l)"
grep . /sys/devices/system/cpu/cpu"$CPU"/cpufreq/scaling_governor

echo "== clock of busy CPU $CPU (expect about 2.2 GHz, the same in each run)"
for i in 1 2 3; do
    perf stat -e cycles,task-clock -- taskset -c "$CPU" timeout 2 sh -c 'while :; do :; done' 2>&1 | grep -E ' cycles '
done

echo "== counters: a percentage in brackets after a line means multiplexing (bad)"
perf stat -e instructions:u,cycles:u,cycles:k,ref-cycles,L1-dcache-load-misses,cache-references,branch-misses \
    -- taskset -c "$CPU" timeout 2 sh -c 'while :; do :; done' 2>&1 | grep -vE '^\s*$' | tail -10

echo "== NMI handlers called while perf samples (is ghes_notify_nmi among them?)"
T=/sys/kernel/tracing
echo > $T/trace
echo 1 > $T/events/nmi/nmi_handler/enable
perf record -q -e cycles -c 1000000 -a -o /tmp/machine2-nmi.data -- sleep 1 > /dev/null 2>&1
echo 0 > $T/events/nmi/nmi_handler/enable
grep -oE '[a-z_0-9]+\(\) delta_ns' $T/trace | sed 's/() delta_ns//' | sort | uniq -c > /tmp/machine2-nmi.txt
cat /tmp/machine2-nmi.txt
if grep -q ghes_notify_nmi /tmp/machine2-nmi.txt; then
    echo "GHES: on the NMI path -> reboot campaign WITH --ghes-off (MACHINE2_RUNBOOK.md step 8)"
else
    echo "GHES: not on the NMI path -> reboot campaign without --ghes-off (MACHINE2_RUNBOOK.md step 8)"
fi
echo > $T/trace
rm -f /tmp/machine2-nmi.data /tmp/machine2-nmi.txt
