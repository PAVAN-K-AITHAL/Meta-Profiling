#!/usr/bin/env bash
# Is this machine ready to run the suite? Run as root after harden.sh apply.
#
#   sudo scripts/preflight.sh          # everything
#   sudo scripts/preflight.sh --no-api # skip the Go API checks (E3)
#
# Exit status 1 if anything that would invalidate data is wrong.
set -uo pipefail
source "$(dirname "$0")/lib.sh"
load_config
need_root
NOAPI=0; [[ "${1:-}" == --no-api ]] && NOAPI=1
FAILS=0
fail() { c_fail "$*"; FAILS=$((FAILS + 1)); }
MPWL="$SUITE_DIR/workloads/mpwl"

echo "== Tools"
for t in "$PERF" taskset python3 make gcc; do
    command -v "$t" >/dev/null && c_ok "$t: $(command -v "$t")" || fail "$t not found"
done
"$PERF" --version >/dev/null 2>&1 && c_ok "$($PERF --version)" || fail "perf does not run (install linux-tools-\$(uname -r))"
command -v "$BPFTRACE" >/dev/null && c_ok "$($BPFTRACE --version 2>&1 | head -1)" || fail "$BPFTRACE not found (E0, E2, E4)"
command -v "$BCC_PROFILE" >/dev/null && c_ok "$BCC_PROFILE found" || fail "$BCC_PROFILE not found (E2, E3, E4; apt install bpfcc-tools)"
python3 -c "import numpy, scipy, pandas, matplotlib" 2>/dev/null && c_ok "python: numpy scipy pandas matplotlib" \
    || fail "python packages missing: pip install -r requirements.txt"
if command -v lat_mem_rd >/dev/null || ls /usr/lib/lmbench/bin/*/lat_mem_rd >/dev/null 2>&1; then
    c_ok "lat_mem_rd found (E5)"; else c_warn "lat_mem_rd not found: only needed for optional E5 (apt install lmbench)"; fi
[[ -x "$MPWL" ]] && c_ok "workload binary built" || fail "workloads/mpwl missing: make -C workloads"
[[ -f "$SUITE_DIR/config/calibration.json" ]] && c_ok "calibration.json present" || c_warn "not calibrated yet: run calibrate.py (run_suite.sh does this)"

echo "== Machine state"
"$SUITE_DIR/scripts/harden.sh" check || FAILS=$((FAILS + 1))

echo "== PMU events (counting on cpu$WORKLOAD_CPU)"
out="$(taskset -c "$RULER_CPU" "$PERF" stat -x, -e "$WORKLOAD_EVENTS" -C "$WORKLOAD_CPU" -- sleep 0.2 2>&1)"
missing="$(grep -E '<not (supported|counted)>' <<< "$out" | cut -d, -f3 | tr '\n' ' ')"
[[ -z "$missing" ]] && c_ok "all WORKLOAD_EVENTS supported" || fail "unsupported events: $missing (edit WORKLOAD_EVENTS)"
out="$(taskset -c "$RULER_CPU" "$PERF" stat -x, -e "$PROFILER_EVENTS" -C "$PROFILER_CPU" -- sleep 0.2 2>&1)"
missing="$(grep -E '<not (supported|counted)>' <<< "$out" | cut -d, -f3 | tr '\n' ' ')"
[[ -z "$missing" ]] && c_ok "all PROFILER_EVENTS supported" || fail "unsupported events: $missing (edit PROFILER_EVENTS)"

echo "== Multiplexing: workload counters + a perf record sampling event on the same CPU"
if [[ -x "$MPWL" ]]; then
    tmp="$(mktemp -d)"
    taskset -c "$PROFILER_CPU" "$PERF" record -q -e cycles -c 100000 -g -C "$WORKLOAD_CPU" \
        -o "$tmp/p.data" -- sleep 3 >/dev/null 2>&1 &
    rec=$!
    sleep 1
    taskset -c "$RULER_CPU" "$PERF" stat -x, -o "$tmp/s.csv" -e "$WORKLOAD_EVENTS" \
        -- taskset -c "$WORKLOAD_CPU" "$MPWL" compute 100000000 >/dev/null 2>&1
    wait $rec 2>/dev/null
    # field 5 = percentage of the window the counter was live; anything <100 is multiplexed
    mux="$(awk -F, '$5 != "" && $5+0 < 99.99 && $1 !~ /^#/ {print $3"("$5"%)"}' "$tmp/s.csv" | tr '\n' ' ')"
    [[ -z "$mux" ]] && c_ok "no multiplexing" \
        || fail "counters multiplexed: $mux -> remove events from WORKLOAD_EVENTS (only fixed + 3 GP counters are free)"
    rm -rf "$tmp"
else
    c_warn "skipped (no mpwl)"
fi

echo "== eBPF"
if command -v "$BPFTRACE" >/dev/null; then
    timeout 30 "$BPFTRACE" -e 'profile:hz:99 { @c = count(); } interval:s:1 { exit(); }' >/dev/null 2>&1 \
        && c_ok "bpftrace can attach a profile probe" || fail "bpftrace probe failed (kernel headers / BTF?)"
fi

if (( ! NOAPI )); then
    echo "== Go API (E3)"
    command -v "$HEY" >/dev/null && c_ok "hey found" || fail "hey not found (go install github.com/rakyll/hey@latest)"
    if command -v docker >/dev/null && docker inspect -f '{{.State.Running}}' "$GOAPI_CONTAINER" 2>/dev/null | grep -q true; then
        c_ok "container $GOAPI_CONTAINER running"
        code="$(curl -s -o /dev/null -w '%{http_code}' -X "$GOAPI_METHOD" "$GOAPI_URL")"
        [[ $code == 200 ]] && c_ok "$GOAPI_METHOD $GOAPI_URL -> 200" || fail "$GOAPI_METHOD $GOAPI_URL -> $code"
        code="$(curl -s -o /dev/null -w '%{http_code}' "$GOAPI_URL")"
        [[ $code == 405 ]] && c_ok "GET is rejected (405), as expected: hey must send POST"
    else
        c_warn "container $GOAPI_CONTAINER not running (run_suite.sh starts it for E3)"
    fi
fi

echo
if (( FAILS )); then echo "Preflight: $FAILS problem(s). Fix them before collecting data."; exit 1; fi
echo "Preflight: ready."
