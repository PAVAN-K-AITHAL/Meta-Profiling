#!/bin/bash
# Repeat the `replicate` experiment over many reboots, unattended.
#
#   sudo scripts/reboot_campaign.sh start BOOTS [SESSION] [--mitigations-off]
#   sudo scripts/reboot_campaign.sh status
#   sudo scripts/reboot_campaign.sh stop
#
# THE MACHINE REBOOTS after `start` and after every boot's run. With
# --mitigations-off, every second boot runs with CPU security mitigations
# disabled: use it only on a machine no one else can run code on. They are
# enabled again at the end, and by `stop`.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
STATE=results/.campaign
UNIT=/etc/systemd/system/metaprof-campaign.service
OFF=/etc/default/grub.d/metaprof-mitigations.cfg

mitigations() {  # on|off, from the next boot
    if [ "$1" = off ]; then
        mkdir -p "$(dirname "$OFF")"
        echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT mitigations=off"' > "$OFF"
    elif [ -f "$OFF" ]; then
        rm -f "$OFF"
    else
        return 0
    fi
    update-grub >/dev/null 2>&1
}

finish() {
    systemctl disable metaprof-campaign.service >/dev/null 2>&1 || true
    rm -f "$UNIT" "$STATE"
    systemctl daemon-reload
    mitigations on
    python3 -m metaprof restore || true
}

save() { printf 'left=%s\nsession=%s\nalternate=%s\n' "$left" "$session" "$alternate" > "$STATE"; sync; }

case "${1:-}" in
start)
    left=${2:?how many boots?}; session=main; alternate=0
    for arg in "${@:3}"; do
        case "$arg" in
            --mitigations-off) alternate=1 ;;
            *) session=$arg ;;
        esac
    done
    [[ "$left" =~ ^[0-9]+$ && "$left" -ge 1 && "$left" -le 60 ]] || { echo "BOOTS must be 1-60"; exit 1; }
    python3 -m metaprof harden
    sleep 1
    mkdir -p results
    save
    cat > "$UNIT" <<UNITFILE
[Unit]
Description=Meta-Profiling reboot campaign
After=multi-user.target

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/scripts/reboot_campaign.sh step
TimeoutStartSec=4h

[Install]
WantedBy=multi-user.target
UNITFILE
    systemctl daemon-reload
    systemctl enable metaprof-campaign.service
    echo "$left boots into results/$session. Rebooting in 10 s; Ctrl-C now and then 'stop' to cancel."
    sleep 10
    systemctl reboot
    ;;
step)  # run by systemd after each boot
    [ -f "$STATE" ] || { finish; exit; }
    . "$STATE"
    [ "$left" -ge 1 ] || { finish; exit; }
    # Count down first: a boot that crashes is still used up, so the machine
    # can never be left rebooting for ever.
    left=$((left - 1))
    save
    sleep 120  # let start-up work finish
    log=results/$session/campaign.log
    mkdir -p "results/$session"
    ok=1
    { python3 -m metaprof harden && python3 -m metaprof run replicate --session "$session"; } >> "$log" 2>&1 || ok=0
    if [ "$ok" = 0 ]; then
        echo "campaign stopped: a run failed, see $log" | tee -a "$log"
        left=0
    fi
    if [ "$left" -ge 1 ]; then
        if [ "$alternate" = 1 ] && ! grep -qw mitigations=off /proc/cmdline; then
            mitigations off
        else
            mitigations on
        fi
        systemctl reboot
    else
        finish
        # leave the machine as it was found
        if [ "$alternate" = 1 ] && grep -qw mitigations=off /proc/cmdline; then systemctl reboot; fi
    fi
    ;;
status)
    if [ -f "$STATE" ]; then cat "$STATE"; else echo "no campaign in progress"; fi
    ;;
stop)
    systemctl stop metaprof-campaign.service 2>/dev/null || true
    finish
    if grep -qw mitigations=off /proc/cmdline; then
        echo "Stopped. This boot still runs WITHOUT mitigations: reboot now."
    else
        echo "Stopped."
    fi
    ;;
*)
    sed -n '2,12p' "$0"
    exit 1
    ;;
esac
