#!/bin/bash
# Repeat the `replicate` experiment (or others) over many reboots, unattended.
#
#   sudo scripts/reboot_campaign.sh start BOOTS [SESSION] [--ghes-off]
#        [--mitigations-off] [--nohz-full] [--run=EXPERIMENT,...]
#   sudo scripts/reboot_campaign.sh status
#   sudo scripts/reboot_campaign.sh stop
#
# THE MACHINE REBOOTS after `start` and after every boot's run. The options
# add boot variants, taken in turn with the default one:
#   --ghes-off         the platform GHES NMI handler off (ghes.disable=1).
#                      Hardware errors go unreported during those boots.
#   --mitigations-off  CPU security mitigations off. Use only on a machine
#                      no one else can run code on.
#   --nohz-full        no scheduler tick on the workload CPU while one task
#                      runs there (nohz_full=CPU, from config/testbed.toml).
# Each boot runs the experiments of --run (default: replicate) that its kind
# allows, after checking that the machine really booted that kind.
# Everything is switched back on at the end, and by `stop`.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
STATE=results/.campaign
UNIT=/etc/systemd/system/metaprof-campaign.service
DROPIN=/etc/default/grub.d/metaprof-variant.cfg

variant() {  # default|ghes-off|mitigations-off|nohz-full, from the next boot
    local param=
    kind=$1
    case "$1" in
        ghes-off) param="ghes.disable=1" ;;
        mitigations-off) param="mitigations=off" ;;
        nohz-full) param="nohz_full=$(python3 -c \
            'from metaprof import config; print(config.load()["cpus"]["workload"])')" ;;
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

nondefault() { grep -qwE 'ghes.disable=1|mitigations=off|nohz_full' /proc/cmdline; }

finish() {
    systemctl disable metaprof-campaign.service >/dev/null 2>&1 || true
    rm -f "$UNIT" "$STATE"
    systemctl daemon-reload
    variant default
    python3 -m metaprof restore || true
}

save() {
    printf 'left=%s\nsession=%s\nvariants="%s"\nboot=%s\nkind=%s\nexps="%s"\n' \
        "$left" "$session" "$variants" "$boot" "$kind" "$exps" > "$STATE"
    sync
}

case "${1:-}" in
start)
    left=${2:?how many boots?}; session=main; variants=default; boot=0; kind=default; exps=replicate
    for arg in "${@:3}"; do
        case "$arg" in
            --ghes-off) variants="$variants ghes-off" ;;
            --mitigations-off) variants="$variants mitigations-off" ;;
            --nohz-full) variants="$variants nohz-full" ;;
            --run=*) exps=${arg#--run=}; exps=${exps//,/ } ;;
            --*) echo "unknown option $arg"; exit 1 ;;
            *) session=$arg ;;
        esac
    done
    [[ "$left" =~ ^[0-9]+$ && "$left" -ge 1 && "$left" -le 60 ]] || { echo "BOOTS must be 1-60"; exit 1; }
    # shellcheck disable=SC2086  # a list of names
    python3 -c 'import sys; from metaprof import experiments as e; e.find(sys.argv[1:])' $exps || { echo "unknown experiment in: $exps"; exit 1; }
    if [[ "$variants" = *nohz-full* ]] && grep -q '^# CONFIG_NO_HZ_FULL is not set' "/boot/config-$(uname -r)" 2>/dev/null; then
        echo "this kernel was built without CONFIG_NO_HZ_FULL"; exit 1
    fi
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
    echo "$left boots of $exps into results/$session, cycling through: $variants."
    echo "Rebooting in 10 s; Ctrl-C now and then 'stop' to cancel."
    sleep 10
    systemctl reboot
    ;;
step)  # run by systemd after each boot
    [ -f "$STATE" ] || { finish; exit; }
    kind=; exps=replicate  # a campaign started by an older version of this script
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
    is=$(python3 -m metaprof bootkind) || is=unknown
    if [ -n "$kind" ] && [ "$is" != "$kind" ]; then
        echo "this boot should be '$kind' but is '$is'" >> "$log"
        ok=0
    else
        # shellcheck disable=SC2086
        { python3 -m metaprof harden && python3 -m metaprof run $exps --session "$session"; } >> "$log" 2>&1 || ok=0
    fi
    if [ "$ok" = 0 ]; then
        echo "campaign stopped: a run failed, see $log" | tee -a "$log"
        left=0
    fi
    if [ "$left" -ge 1 ]; then
        read -ra list <<< "$variants"
        variant "${list[$((boot % ${#list[@]}))]}"
        save  # with the kind to expect: a boot that crashes comes back as the same kind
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
        echo "Stopped. This boot still runs with changed kernel options: reboot now."
    else
        echo "Stopped."
    fi
    ;;
*)
    sed -n '2,21p' "$0"
    exit 1
    ;;
esac
