#!/bin/bash
# Repeat the `replicate` experiment over many reboots, unattended.
#
#   sudo scripts/reboot_campaign.sh start BOOTS [SESSION] [--ghes-off] [--mitigations-off]
#   sudo scripts/reboot_campaign.sh status
#   sudo scripts/reboot_campaign.sh stop
#
# THE MACHINE REBOOTS after `start` and after every boot's run. The options
# add boot variants, taken in turn with the default one:
#   --ghes-off         firmware error-source polling off (ghes.disable=1).
#                      Hardware errors go unreported during those boots.
#   --mitigations-off  CPU security mitigations off. Use only on a machine
#                      no one else can run code on.
# Everything is switched back on at the end, and by `stop`.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
STATE=results/.campaign
UNIT=/etc/systemd/system/metaprof-campaign.service
DROPIN=/etc/default/grub.d/metaprof-variant.cfg

variant() {  # default|ghes-off|mitigations-off, from the next boot
    local param=
    case "$1" in
        ghes-off) param="ghes.disable=1" ;;
        mitigations-off) param="mitigations=off" ;;
    esac
    if [ -n "$param" ]; then
        mkdir -p "$(dirname "$DROPIN")"
        echo "GRUB_CMDLINE_LINUX_DEFAULT=\"\$GRUB_CMDLINE_LINUX_DEFAULT $param\"" > "$DROPIN"
    elif [ -f "$DROPIN" ]; then
        rm -f "$DROPIN"
    else
        return 0
    fi
    update-grub >/dev/null 2>&1
}

nondefault() { grep -qwE 'ghes.disable=1|mitigations=off' /proc/cmdline; }

finish() {
    systemctl disable metaprof-campaign.service >/dev/null 2>&1 || true
    rm -f "$UNIT" "$STATE"
    systemctl daemon-reload
    variant default
    python3 -m metaprof restore || true
}

save() {
    printf 'left=%s\nsession=%s\nvariants="%s"\nboot=%s\n' "$left" "$session" "$variants" "$boot" > "$STATE"
    sync
}

case "${1:-}" in
start)
    left=${2:?how many boots?}; session=main; variants=default; boot=0
    for arg in "${@:3}"; do
        case "$arg" in
            --ghes-off) variants="$variants ghes-off" ;;
            --mitigations-off) variants="$variants mitigations-off" ;;
            --*) echo "unknown option $arg"; exit 1 ;;
            *) session=$arg ;;
        esac
    done
    [[ "$left" =~ ^[0-9]+$ && "$left" -ge 1 && "$left" -le 60 ]] || { echo "BOOTS must be 1-60"; exit 1; }
    python3 -m metaprof harden
    mkdir -p results
    save
    variant default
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
    echo "$left boots into results/$session, cycling through: $variants."
    echo "Rebooting in 10 s; Ctrl-C now and then 'stop' to cancel."
    sleep 10
    systemctl reboot
    ;;
step)  # run by systemd after each boot
    [ -f "$STATE" ] || { finish; exit; }
    . "$STATE"
    [ "$left" -ge 1 ] || { finish; exit; }
    # Count down first: a boot that crashes is still used up, so the machine
    # can never be left rebooting for ever.
    left=$((left - 1)); boot=$((boot + 1))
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
        read -ra list <<< "$variants"
        variant "${list[$((boot % ${#list[@]}))]}"
        systemctl reboot
    else
        finish
        if nondefault; then systemctl reboot; fi  # leave the machine as it was found
    fi
    ;;
status)
    if [ -f "$STATE" ]; then cat "$STATE"; else echo "no campaign in progress"; fi
    ;;
stop)
    systemctl stop metaprof-campaign.service 2>/dev/null || true
    finish
    if nondefault; then
        echo "Stopped. This boot still runs with ghes or mitigations off: reboot now."
    else
        echo "Stopped."
    fi
    ;;
*)
    sed -n '2,15p' "$0"
    exit 1
    ;;
esac
