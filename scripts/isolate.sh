#!/bin/bash
# Keep the scheduler off the measurement CPUs listed in config/testbed.toml.
#   sudo scripts/isolate.sh          apply; takes effect at the next reboot
#   sudo scripts/isolate.sh undo
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
DROPIN=/etc/default/grub.d/metaprof.cfg

if [ "${1:-}" = undo ]; then
    rm -f "$DROPIN"
    update-grub
    echo "Removed. Reboot to take effect."
    exit
fi
want=$(python3 -c 'from metaprof import config; c = config.load(); print(",".join(map(str, sorted(config.parse_cpus(c["cpus"]["isolated"])))))')
have=$(python3 -c 'from metaprof import config; s = open("/sys/devices/system/cpu/isolated").read().strip(); print(",".join(map(str, sorted(config.parse_cpus(s)))) if s else "")')
if [ "$want" = "$have" ]; then
    echo "CPUs $want are already isolated; nothing to do."
    exit
fi
if grep -q isolcpus= /proc/cmdline && [ ! -f "$DROPIN" ]; then
    echo "The kernel command line already isolates other CPUs ($have)."
    echo "Edit that in /etc/default/grub, or match config/testbed.toml to it."
    exit 1
fi
mkdir -p "$(dirname "$DROPIN")"
# No nohz_full: it would also change how the kernel accounts CPU time.
echo "GRUB_CMDLINE_LINUX_DEFAULT=\"\$GRUB_CMDLINE_LINUX_DEFAULT isolcpus=managed_irq,domain,$want rcu_nocbs=$want\"" > "$DROPIN"
update-grub
echo "CPUs $want will be isolated after a reboot."
