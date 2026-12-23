#!/bin/bash
# Steps 1-4 of MACHINE2_RUNBOOK.md from one command: install, build, isolate
# the CPUs, reboot, harden, the one-time checks, doctor, and the pilot.
#
#   sudo scripts/machine2_setup.sh start      everything; THE MACHINE REBOOTS once
#   sudo scripts/machine2_setup.sh ebpf       only the private bcc 0.18 folders ([tools])
#   sudo scripts/machine2_setup.sh status     where it is
#   sudo scripts/machine2_setup.sh stop       cancel what is left
#
# `start` does what needs you or the internet while you watch (install, build,
# Docker images, CPU isolation). If the CPUs are not isolated yet, it reboots
# and a one-time systemd service carries on alone after the boot: harden,
# checks, doctor, pilot, analysis. It stops for good at the first failure.
# It never starts the main run: that waits for step 5 of the runbook.
# Everything is logged to results/machine2-setup.log.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
mkdir -p results
LOG=$PWD/results/machine2-setup.log
STATE=$PWD/results/.machine2-setup
UNIT=/etc/systemd/system/metaprof-machine2-setup.service
SESSION=machine2-pilot
export SERVICE_CPUS=8-9 LOADGEN_CPUS=10-11,14-15,26-27,30-31

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

disable_unit() {
    systemctl disable metaprof-machine2-setup.service >/dev/null 2>&1 || true
    rm -f "$UNIT"
    systemctl daemon-reload
}

fail() {
    log "FAILED: $*"
    log "Nothing else will run. Fix the cause, then: sudo scripts/machine2_setup.sh start"
    echo "phase=failed" > "$STATE"; echo "user=$user" >> "$STATE"
    disable_unit
    exit 1
}

as_user() { sudo -u "$user" -H "$@"; }

isolated_ok() {
    local want have
    want=$(python3 -c 'from metaprof import config; c = config.load(); print(",".join(map(str, sorted(config.parse_cpus(c["cpus"]["isolated"])))))')
    have=$(python3 -c 'from metaprof import config; s = open("/sys/devices/system/cpu/isolated").read().strip(); print(",".join(map(str, sorted(config.parse_cpus(s)))) if s else "")')
    [ "$want" = "$have" ]
}

# bpftrace 0.14 and BCC 0.18 as on machine 1, without touching the system's
# bcc 0.31 build: Ubuntu's libbcc 0.18.0 (still on disk) is linked into a private
# folder, and Ubuntu's Python bcc 0.18.0 (deleted from the system) is unpacked
# from its package into another. Both paths come from [tools] in the config.
EBPF_PKG=python3-bpfcc=0.18.0+ds-2
setup_ebpf() {
    local lib py src tmp
    read -r lib py < <(python3 -c 'from metaprof import config; t = config.load().get("tools", {}); print(t.get("ebpf_lib_dir") or "-", t.get("ebpf_python_dir") or "-")')
    src=/lib/x86_64-linux-gnu/libbcc.so.0.18.0
    if [ "$lib" != - ]; then
        [ -f "$src" ] || { log "no $src (package libbpfcc 0.18.0+ds-2)"; return 1; }
        mkdir -p "$lib"
        ln -sfn "$src" "$lib/libbcc.so.0"
        log "eBPF: $lib/libbcc.so.0 -> $src"
    fi
    if [ "$py" != - ] && [ ! -f "$py/bcc/__init__.py" ]; then
        tmp=$(mktemp -d)
        (cd "$tmp" && apt-get download "$EBPF_PKG") >> "$LOG" 2>&1 || { log "apt-get download $EBPF_PKG failed"; return 1; }
        dpkg -x "$tmp"/python3-bpfcc_*.deb "$tmp/x"
        mkdir -p "$py"
        cp -a "$tmp/x/usr/lib/python3/dist-packages/." "$py/"
        rm -r -- "$tmp"
        log "eBPF: unpacked $EBPF_PKG into $py"
    fi
    log "eBPF: $(LD_LIBRARY_PATH=${lib#-} bpftrace --version 2>&1 | tail -1)"
}

# --- after the reboot (or at once, if the CPUs were already isolated) -------
measure() {
    log "Step 3: harden and one-time checks"
    isolated_ok || fail "CPUs are not isolated after the reboot: $(cat /sys/devices/system/cpu/isolated)"
    python3 -m metaprof harden >> "$LOG" 2>&1 || fail "metaprof harden"
    bash scripts/machine2_checks.sh > results/machine2-checks.txt 2>&1 || fail "scripts/machine2_checks.sh"
    cat results/machine2-checks.txt >> "$LOG"
    [ "$(cat /sys/devices/system/cpu/cpufreq/boost 2>/dev/null || echo 0)" = 0 ] \
        || fail "CPU boost is still on: switch off Core Performance Boost in the BIOS"
    if grep -qE '\([0-9.]+%\)' results/machine2-checks.txt; then
        fail "counters are multiplexed (see results/machine2-checks.txt)"
    fi
    log "doctor"
    python3 -m metaprof doctor > results/machine2-doctor.txt 2>&1 || {
        cat results/machine2-doctor.txt >> "$LOG"; fail "metaprof doctor (see results/machine2-doctor.txt)"; }
    cat results/machine2-doctor.txt >> "$LOG"

    log "Step 4: pilot, about 1 hour, session $SESSION"
    echo "phase=pilot" > "$STATE"; echo "user=$user" >> "$STATE"
    python3 -m metaprof run nmi stopwatch selfsample rate depth --blocks 3 --session "$SESSION" \
        >> "$LOG" 2>&1 || fail "the pilot (see results/$SESSION/run.log)"
    chown -R "$user" results
    as_user .venv/bin/python -m metaprof analyze "$SESSION" >> "$LOG" 2>&1 || fail "metaprof analyze $SESSION"
    chown -R "$user" results
    echo "phase=done" > "$STATE"; echo "user=$user" >> "$STATE"
    disable_unit
    log "DONE. Send results/$SESSION/report.md and results/machine2-checks.txt (runbook step 5)."
    log "The main run (step 6) has NOT been started."
}

case "${1:-}" in
start)
    user=${SUDO_USER:-}
    [ -n "$user" ] && [ "$user" != root ] || { echo "run with sudo from your own account, not as root"; exit 1; }
    [ "$(git branch --show-current)" = machine2 ] || { echo "not on the branch machine2: git checkout machine2"; exit 1; }
    [ -z "$(git status --porcelain -- metaprof workloads services config scripts)" ] \
        || { echo "uncommitted changes to the code or config:"; git status --short; exit 1; }
    for opt in ghes.disable mitigations=off nohz_full; do
        grep -q "$opt" /proc/cmdline && { echo "this boot runs with $opt: finish or stop that campaign first"; exit 1; }
    done
    : > "$LOG"
    log "Machine 2 setup, branch machine2 at $(git log -1 --format=%h), for user $user"

    log "Step 1: install"
    scripts/install.sh >> "$LOG" 2>&1 || fail "scripts/install.sh"
    log "Step 1: frame-pointer builds (5-15 min)"
    as_user bash scripts/build_fp.sh >> "$LOG" 2>&1 || fail "scripts/build_fp.sh (logs in workloads/fp/*.log)"
    log "Step 1: Docker images"
    docker compose -f services/docker-compose.yml pull --ignore-buildable >> "$LOG" 2>&1 || fail "docker compose pull"
    docker compose -f services/docker-compose.yml build >> "$LOG" 2>&1 || fail "docker compose build"
    log "$(docker images --format '{{.Repository}}' | grep -cE 'metaprof|nginx|redis|postgres|temurin') service images"

    log "Step 1: private bcc 0.18 for bpftrace and BCC"
    setup_ebpf || fail "setting up the bcc 0.18 folders"

    log "Step 2: CPU isolation"
    if isolated_ok; then
        log "CPUs already isolated: no reboot needed"
        measure
        exit 0
    fi
    scripts/isolate.sh >> "$LOG" 2>&1 || fail "scripts/isolate.sh"
    echo "phase=after-reboot" > "$STATE"; echo "user=$user" >> "$STATE"
    cat > "$UNIT" <<UNITFILE
[Unit]
Description=Meta-Profiling machine 2 setup: checks and pilot after the reboot
After=multi-user.target docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/scripts/machine2_setup.sh resume
TimeoutStartSec=infinity

[Install]
WantedBy=multi-user.target
UNITFILE
    systemctl daemon-reload
    systemctl enable metaprof-machine2-setup.service >/dev/null 2>&1
    chown "$user" "$LOG" "$STATE"
    log "Rebooting in 15 s (Ctrl-C cancels; then: sudo scripts/machine2_setup.sh stop)."
    log "After the boot it carries on alone. Watch with: tail -f results/machine2-setup.log"
    sleep 15
    systemctl reboot
    ;;
resume)   # called by the systemd unit after the reboot
    [ -f "$STATE" ] || exit 0
    # shellcheck disable=SC1090
    . "$STATE"
    [ "${phase:-}" = after-reboot ] || { disable_unit; exit 0; }
    log "Booted again; waiting 2 min for start-up work to finish"
    sleep 120
    measure
    ;;
ebpf)
    LOG=/dev/stdout
    log() { echo "$*"; }
    setup_ebpf
    ;;
status)
    if [ -f "$STATE" ]; then cat "$STATE"; else echo "not started"; fi
    systemctl is-enabled metaprof-machine2-setup.service 2>/dev/null | sed 's/^/after-reboot service: /' || true
    if [ -f "$LOG" ]; then tail -5 "$LOG"; fi
    ;;
stop)
    disable_unit
    if [ -f "$STATE" ]; then sed -i 's/^phase=.*/phase=stopped/' "$STATE"; fi
    echo "Stopped. Nothing runs after the next boot. A pilot already running: sudo pkill -f 'metaprof run'"
    ;;
*)
    sed -n '2,14p' "$0"
    exit 1
    ;;
esac
