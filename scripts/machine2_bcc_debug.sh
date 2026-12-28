#!/bin/bash
# Why did BCC never stop in the main run's `mechanism` experiment?
#
#   sudo bash scripts/machine2_bcc_debug.sh        about 10 minutes; writes
#                                                  results/machine2-bcc-debug.txt
#
# In session `machine2`, all 180 BCC attempts failed with "profiler did not stop
# cleanly": profile-bpfcc was still running 180 s after SIGINT. In `doctor` the
# same tool stopped at once. This script repeats exactly what metaprof does
# (same command, environment, CPUs and workload) and times how long BCC takes
# to exit, then varies one thing at a time:
#
#   A  mechanism's workload (chase, 16 frames, 1 MB), 99 Hz   = the failing case
#   B  doctor's workload    (chase,  4 frames, 1 MB), 99 Hz   = the case that worked
#   C  as A, but BCC stops by itself after 5 s (duration argument, no SIGINT)
#   D  as A, without -f (plain instead of folded output)
#
# While BCC is still running 20 s after SIGINT, its state, kernel stack and
# open files are recorded. Nothing is changed on the machine; the workload and
# BCC are killed at the end of each case.
set -uo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
OUT=results/machine2-bcc-debug.txt
TMP=$(mktemp -d)
LIMIT=180   # metaprof's own limit, in seconds

read -r WCPU PCPU LIB PY < <(python3 -c '
from metaprof import config
c = config.load(); t = c.get("tools", {})
print(c["cpus"]["workload"], c["cpus"]["profiler"], t.get("ebpf_lib_dir") or "-", t.get("ebpf_python_dir") or "-")')
[ "$LIB" = - ] || export LD_LIBRARY_PATH="$LIB${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
[ "$PY" = - ] || export PYTHONPATH="$PY${PYTHONPATH:+:$PYTHONPATH}"
BCC=${BCC_PROFILE:-profile-bpfcc}

exec > >(tee "$OUT") 2>&1
echo "# BCC stop test, $(date '+%F %T'), commit $(git log -1 --format=%h)"
echo "workload CPU $WCPU, profiler CPU $PCPU, LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-} PYTHONPATH=${PYTHONPATH:-}"
echo "$BCC: $(command -v "$BCC")"
python3 -c "import bcc, inspect; print('python bcc:', inspect.getfile(bcc))"
echo "kernel $(uname -r); other profilers running: $(pgrep -ax 'perf|bpftrace|profile' | grep -v "$$" || echo none)"
echo

ms() { echo $(( $(date +%s%N) / 1000000 )); }
secs() { printf '%d.%03d' $(( $1 / 1000 )) $(( $1 % 1000 )); }

state() {   # $1 = pid
    echo "    state: $(ps -o stat=,etime=,pcpu=,rss= -p "$1" 2>/dev/null || echo gone)"
    echo "    wchan: $(cat "/proc/$1/wchan" 2>/dev/null || echo n/a)"
    echo "    kernel stack:"; sed 's/^/      /' "/proc/$1/stack" 2>/dev/null | head -12
    echo "    open files: $(ls -l "/proc/$1/fd" 2>/dev/null | grep -c . ) ($(ls -l "/proc/$1/fd" 2>/dev/null | grep -c perf_event) perf_event)"
    echo "    threads: $(ls "/proc/$1/task" 2>/dev/null | wc -l)"
    if command -v py-spy >/dev/null; then echo "    python stack:"; py-spy dump --pid "$1" 2>&1 | sed 's/^/      /' | head -30; fi
}

run_case() {   # $1 name, $2 depth, $3.. extra BCC arguments
    local name=$1 depth=$2; shift 2
    echo "== $name: chase depth $depth, $BCC -F 99 -C $WCPU $*"
    taskset -c "$WCPU" workloads/synth chase "$depth" 1024 0 > "$TMP/w.out" &
    local wpid=$!
    for _ in $(seq 50); do grep -q READY "$TMP/w.out" && break; sleep 0.1; done
    grep -q READY "$TMP/w.out" || { echo "    workload did not start"; kill "$wpid"; return; }
    local t0 t1 t2 pid code
    t0=$(ms)
    taskset -c "$PCPU" "$BCC" -F 99 -C "$WCPU" "$@" > "$TMP/bcc.out" 2> "$TMP/bcc.err" &
    pid=$!
    # attached = holds a perf_event file descriptor (as metaprof checks it)
    for _ in $(seq 900); do
        ls -l "/proc/$pid/fd" 2>/dev/null | grep -q perf_event && break
        kill -0 "$pid" 2>/dev/null || break; sleep 0.1
    done
    t1=$(ms)
    echo "    attached after $(secs $(( t1 - t0 ))) s"
    if [[ " $* " == *" 5 "* ]]; then
        echo "    waiting for it to stop by itself"
    else
        sleep 5.5
        kill -INT "$pid" 2>/dev/null; echo "    SIGINT sent"
    fi
    t1=$(ms)
    local shown=0
    while kill -0 "$pid" 2>/dev/null; do
        local waited=$(( $(ms) - t1 ))
        if [ "$shown" = 0 ] && (( waited > 20000 )); then state "$pid"; shown=1; fi
        if (( waited > LIMIT * 1000 )); then echo "    STILL RUNNING after $LIMIT s: killed"; kill -9 "$pid"; break; fi
        sleep 0.2
    done
    wait "$pid" 2>/dev/null; code=$?
    t2=$(ms)
    echo "    exited after $(secs $(( t2 - t1 ))) s, code $code"
    echo "    output: $(wc -l < "$TMP/bcc.out") lines, $(wc -c < "$TMP/bcc.out") bytes; first and last lines:"
    { head -2 "$TMP/bcc.out"; echo ...; tail -2 "$TMP/bcc.out"; } | cut -c1-200 | sed 's/^/      /'
    echo "    stderr (last 8 lines, compiler warnings left out):"
    grep -v -e 'macro redefined' -e '__HAVE_BUILTIN_BSWAP' -e '^In file included' -e '^ *#define' -e '^ *\^' \
        -e 'previous definition' -e 'warnings generated' "$TMP/bcc.err" | tail -8 | sed 's/^/      /'
    kill "$wpid" 2>/dev/null; wait "$wpid" 2>/dev/null
    echo
}

run_case "A (mechanism, the failing case)" 16 -f
run_case "B (doctor's workload)" 4 -f
run_case "C (stops by itself after 5 s)" 16 -f 5
run_case "D (without -f)" 16

rm -r -- "$TMP"
echo "# done. Send $OUT (or: git add $OUT && git commit -m 'bcc debug' && git push)"
