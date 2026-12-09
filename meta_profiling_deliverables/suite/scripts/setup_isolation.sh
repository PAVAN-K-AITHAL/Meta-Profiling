#!/usr/bin/env bash
# One-time: put the measurement CPUs on the kernel command line, then reboot.
#
#   sudo scripts/setup_isolation.sh             # show the change, ask, apply
#   sudo scripts/setup_isolation.sh --nosmt     # also disable Hyper-Threading
#   sudo scripts/setup_isolation.sh --remove    # take the parameters out again
#   sudo scripts/setup_isolation.sh --print     # only print the new command line
#
# Adds, for ISOLATED_CPUS from config/testbed.env (cores and their HT siblings):
#   isolcpus=domain,managed_irq,<cpus>  no scheduler load balancing, no managed IRQs
#   nohz_full=<cpus>                    no scheduler tick while one task runs
#   rcu_nocbs=<cpus>                    RCU callbacks run elsewhere
#   irqaffinity=<all other cpus>        default IRQ affinity at boot
# Ubuntu/Debian GRUB only (/etc/default/grub + update-grub).
set -euo pipefail
source "$(dirname "$0")/lib.sh"
load_config

MODE=apply NOSMT=0
for a in "$@"; do
    case "$a" in
        --nosmt) NOSMT=1 ;;
        --remove) MODE=remove ;;
        --print) MODE=print ;;
        -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
        *) die "unknown option $a" ;;
    esac
done

GRUB=/etc/default/grub
[[ -f $GRUB ]] || die "$GRUB not found: add the parameters to your boot loader by hand"
current="$(sed -n 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/\1/p' $GRUB)"

# drop any earlier values of the parameters we own
cleaned=""
for tok in $current; do
    case "$tok" in
        isolcpus=*|nohz_full=*|rcu_nocbs=*|irqaffinity=*|nosmt) ;;
        *) cleaned+="${cleaned:+ }$tok" ;;
    esac
done

if [[ $MODE == remove ]]; then
    new="$cleaned"
else
    house="$(non_isolated_cpus)"
    new="$cleaned isolcpus=domain,managed_irq,$ISOLATED_CPUS nohz_full=$ISOLATED_CPUS rcu_nocbs=$ISOLATED_CPUS irqaffinity=$house"
    (( NOSMT )) && new+=" nosmt"
    new="${new# }"
fi

echo "current : $current"
echo "new     : $new"
[[ $MODE == print ]] && exit 0
need_root
if [[ "$current" == "$new" ]]; then echo "nothing to change"; exit 0; fi
read -r -p "Write $GRUB and run update-grub? [y/N] " yn
[[ $yn == [yY] ]] || exit 1

cp -a $GRUB "$GRUB.mp-backup.$(date +%Y%m%d%H%M%S)"
sed -i "s|^GRUB_CMDLINE_LINUX_DEFAULT=.*|GRUB_CMDLINE_LINUX_DEFAULT=\"$new\"|" $GRUB
update-grub
echo
echo "Done. Reboot, then check with:  cat /sys/devices/system/cpu/isolated /sys/devices/system/cpu/nohz_full"
