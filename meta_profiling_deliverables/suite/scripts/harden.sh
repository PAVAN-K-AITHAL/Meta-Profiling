#!/usr/bin/env bash
# Per-boot machine state for measurement. Run after every reboot.
#
#   sudo scripts/harden.sh apply   [--record FILE]   set everything, save old values
#   sudo scripts/harden.sh check   [--record FILE]   report only; exit 1 if a hard
#                                                    requirement is not met
#   sudo scripts/harden.sh restore                   put the saved values back
#
# --record writes the final state as KEY=VALUE lines (run_suite.sh stores one in
# every results session, so a reader can verify how the machine was set up).
set -euo pipefail
source "$(dirname "$0")/lib.sh"
load_config

ACTION="${1:-check}"; shift || true
RECORD=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --record) RECORD="$2"; shift 2 ;;
        *) die "unknown option $1" ;;
    esac
done
SAVE=/var/tmp/mp_harden.saved

CPU=/sys/devices/system/cpu
# path | wanted value | hard requirement (1) or best effort (0) | description
SETTINGS=(
    "/proc/sys/kernel/nmi_watchdog|0|1|NMI watchdog off (it holds one PMU counter)"
    "/proc/sys/kernel/perf_event_paranoid|-1|1|perf may count kernel and other users"
    "/proc/sys/kernel/kptr_restrict|0|1|kernel symbols readable (call-graph symbolisation)"
    "/proc/sys/kernel/perf_event_max_sample_rate|$MAX_SAMPLE_RATE|1|sampling budget (also reset per trial)"
    "/proc/sys/kernel/perf_cpu_time_max_percent|$CPU_TIME_MAX_PERCENT|1|sampling CPU-time budget"
    "/proc/sys/kernel/randomize_va_space|0|0|ASLR off"
    "/sys/kernel/mm/transparent_hugepage/enabled|never|0|THP off"
    "/sys/kernel/mm/transparent_hugepage/defrag|never|0|THP defrag off"
    "/proc/sys/kernel/numa_balancing|0|0|automatic NUMA balancing off"
    "/proc/sys/kernel/watchdog_cpumask|$(non_isolated_cpus 2>/dev/null || echo 0)|0|soft-lockup watchdog off isolated CPUs"
)
if [[ -f $CPU/intel_pstate/no_turbo ]]; then
    SETTINGS+=("$CPU/intel_pstate/no_turbo|1|1|Turbo Boost off")
elif [[ -f $CPU/cpufreq/boost ]]; then
    SETTINGS+=("$CPU/cpufreq/boost|0|1|frequency boost off")
fi
for c in $(expand_cpus "$(cat $CPU/online)"); do
    f=$CPU/cpu$c/cpufreq/scaling_governor
    [[ -f $f ]] && SETTINGS+=("$f|performance|1|cpu$c governor")
done

read_val() {   # THP files print "always madvise [never]"
    local v; v="$(cat "$1" 2>/dev/null)" || { echo "<missing>"; return; }
    [[ $v == *"["*"]"* ]] && v="${v#*[}" && v="${v%%]*}"
    echo "$v"
}

FAILS=0
check_one() {  # path want hard desc
    local got; got="$(read_val "$1")"
    if [[ "$got" == "$2" ]]; then c_ok "$4 ($got)"
    elif [[ "$got" == "<missing>" ]]; then c_warn "$4: $1 not present"
    elif [[ $3 == 1 ]]; then c_fail "$4: is '$got', want '$2'"; FAILS=$((FAILS + 1))
    else c_warn "$4: is '$got', want '$2'"
    fi
}

check_isolation() {
    local iso nohz cpu
    iso="$(cat $CPU/isolated 2>/dev/null || true)"
    nohz="$(cat $CPU/nohz_full 2>/dev/null || true)"
    for cpu in $WORKLOAD_CPU $PROFILER_CPU $RULER_CPU; do
        if [[ " $(expand_cpus "$iso") " == *" $cpu "* ]]; then c_ok "cpu$cpu isolated"
        else c_fail "cpu$cpu not isolated (isolated='$iso'): run scripts/setup_isolation.sh and reboot"; FAILS=$((FAILS + 1))
        fi
    done
    [[ -n "$nohz" ]] && c_ok "nohz_full=$nohz" || c_warn "nohz_full not set"
    # IRQs that still land on a measurement CPU
    local bad=0 irq aff
    for irq in /proc/irq/[0-9]*; do
        aff="$(cat "$irq/effective_affinity_list" 2>/dev/null || cat "$irq/smp_affinity_list" 2>/dev/null || true)"
        for cpu in $WORKLOAD_CPU $PROFILER_CPU $RULER_CPU; do
            [[ " $(expand_cpus "$aff") " == *" $cpu "* ]] && [[ "$(expand_cpus "$aff" | wc -w)" -lt 4 ]] && bad=$((bad + 1))
        done
    done
    (( bad == 0 )) && c_ok "no device IRQ pinned to a measurement CPU" || c_warn "$bad IRQ(s) pinned to a measurement CPU (see /proc/interrupts)"
    for svc in irqbalance systemd-timesyncd chrony chronyd ntp ntpd; do
        systemctl is-active --quiet "$svc" 2>/dev/null && c_warn "$svc is running (harden.sh apply stops it)"
    done
    return 0
}

do_apply() {
    need_root
    : > "$SAVE"
    local s path want hard desc
    for s in "${SETTINGS[@]}"; do
        IFS='|' read -r path want hard desc <<< "$s"
        [[ -w $path ]] || continue
        echo "$path|$(read_val "$path")" >> "$SAVE"
        echo "$want" > "$path" 2>/dev/null || c_warn "could not write $path"
    done
    # stop services that move IRQs or slew the clock during a run
    for svc in irqbalance systemd-timesyncd chrony chronyd ntp ntpd; do
        if systemctl is-active --quiet "$svc" 2>/dev/null; then
            systemctl stop "$svc" && echo "service|$svc" >> "$SAVE" && echo "  stopped $svc"
        fi
    done
    # steer every movable IRQ away from the isolated CPUs
    local house irq moved=0
    house="$(non_isolated_cpus)"
    echo "$house" > /proc/irq/default_smp_affinity 2>/dev/null || true
    for irq in /proc/irq/[0-9]*; do
        echo "$house" > "$irq/smp_affinity_list" 2>/dev/null && moved=$((moved + 1)) || true
    done
    echo "  steered $moved IRQs to CPUs $house"
    sync; echo 3 > /proc/sys/vm/drop_caches
    echo "  saved previous values to $SAVE"
}

do_restore() {
    need_root
    [[ -f $SAVE ]] || die "nothing saved ($SAVE)"
    local path val
    while IFS='|' read -r path val; do
        if [[ $path == service ]]; then systemctl start "$val" || true
        else echo "$val" > "$path" 2>/dev/null || c_warn "could not restore $path"
        fi
    done < "$SAVE"
    echo "restored from $SAVE (IRQ affinities are left as they are; a reboot resets them)"
}

do_record() {
    [[ -n $RECORD ]] || return 0
    {
        echo "date=$(date -Is)"
        echo "kernel=$(uname -r)"
        echo "cmdline=$(cat /proc/cmdline)"
        echo "isolated=$(cat $CPU/isolated 2>/dev/null)"
        echo "nohz_full=$(cat $CPU/nohz_full 2>/dev/null)"
        echo "smt=$(cat $CPU/smt/control 2>/dev/null)"
        local s path want hard desc
        for s in "${SETTINGS[@]}"; do
            IFS='|' read -r path want hard desc <<< "$s"
            echo "$path=$(read_val "$path")"
        done
        for svc in irqbalance systemd-timesyncd chrony ntp; do
            echo "service_$svc=$(systemctl is-active "$svc" 2>/dev/null || true)"
        done
        echo "check_failures=$FAILS"
    } > "$RECORD"
    echo "  state recorded in $RECORD"
}

do_check() {
    local s path want hard desc
    for s in "${SETTINGS[@]}"; do
        IFS='|' read -r path want hard desc <<< "$s"
        check_one "$path" "$want" "$hard" "$desc"
    done
    check_isolation
}

case "$ACTION" in
    apply)   do_apply; echo; do_check; do_record ;;
    check)   do_check; do_record ;;
    restore) do_restore ;;
    *) die "usage: $0 apply|check|restore [--record FILE]" ;;
esac
if (( FAILS > 0 )); then echo; echo "$FAILS hard requirement(s) not met."; exit 1; fi
