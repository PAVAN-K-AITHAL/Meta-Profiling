#!/bin/bash
# Every remaining server run, from one command, unattended:
#   1. services in fresh boots on the current 6.x kernel (services-boot3..5)
#   2. a mainline 7.x kernel and a perf built from the same source
#   3. the kernel7 reboot campaign: 10 boots, as shipped and GHES off,
#      running replicate and mitigations
#   4. the analysis of every new session
#
#   sudo scripts/full_run.sh start [--blocks N] [--first 3] [--count 3]
#                                  [--boots 10] [--kernel 7.0.5] [--push]
#   sudo scripts/full_run.sh status
#   sudo scripts/full_run.sh stop
#
# `start` does everything that can fail while you watch: checks, Docker
# images, kernel download, perf build, kernel install. Then THE MACHINE
# REBOOTS and carries on alone. GRUB keeps booting the current kernel until
# 7.x has booted once and passed every check; the first 7.x boot is a
# one-time `grub-reboot`, so a power cycle brings back the current kernel.
# At the end GRUB points at the current kernel again; 7.x stays installed.
# --push commits and pushes the new results as the user who ran `sudo`.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
STATE=$PWD/results/.fullrun
LOG=$PWD/results/fullrun.log
UNIT=/etc/systemd/system/metaprof-fullrun.service
GRUBD=/etc/default/grub.d/zz-metaprof-kernel.cfg
K7=/opt/metaprof-k7
SUB="Advanced options for Ubuntu"
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

save() {
    printf 'phase=%s\nn=%s\nfirst=%s\ncount=%s\nblocks=%s\nboots=%s\nold=%s\nkver=%s\nkbase=%s\nuser=%s\npush=%s\n' \
        "$phase" "$n" "$first" "$count" "$blocks" "$boots" "$old" "$kver" "$kbase" "$user" "$push" > "$STATE"
    sync
}

entry() {  # the GRUB menu path of a kernel, with or without the submenu
    if grep -qF "submenu '$SUB'" /boot/grub/grub.cfg; then echo "$SUB>Ubuntu, with Linux $1"
    else echo "Ubuntu, with Linux $1"; fi
}

has_entry() { grep -qF "menuentry 'Ubuntu, with Linux $1'" /boot/grub/grub.cfg; }

disable_unit() {
    systemctl disable metaprof-fullrun.service >/dev/null 2>&1 || true
    rm -f "$UNIT"
    systemctl daemon-reload
}

fail() {  # stop for good, leave the machine booting the old kernel
    log "FAILED: $*"
    log "Nothing else will run. Fix the cause, then 'sudo scripts/full_run.sh stop' and start again"
    log "(already finished services sessions can be skipped with --first)."
    phase=failed; save
    disable_unit
    [ -n "${old:-}" ] && grub-set-default "$(entry "$old")" || true
    python3 -m metaprof restore >/dev/null 2>&1 || true
    exit 1
}

secure_boot_on() {
    if command -v mokutil >/dev/null; then
        mokutil --sb-state 2>/dev/null | grep 'SecureBoot enabled' >/dev/null
    else
        local v
        v=$(ls /sys/firmware/efi/efivars/SecureBoot-* 2>/dev/null | head -1)
        [ -n "$v" ] && [ "$(od -An -tu1 -j4 -N1 "$v" | tr -d ' ')" = 1 ]
    fi
}

checks() {  # harden, then doctor; up to 3 tries: its single c5K sample is flaky
    local i
    python3 -m metaprof harden || return 1
    for i in 1 2 3; do
        python3 -m metaprof doctor && return 0
        echo "doctor failed (try $i of 3)"
        sleep 20
    done
    return 1
}

ghes_active() {  # built in, GHES has no /sys/module/ghes: go by the kernel log
    { dmesg; journalctl -k -b --no-pager; } 2>/dev/null | grep 'GHES: APEI firmware first mode is enabled' >/dev/null
}

clean_cmdline() { ! grep -qwE 'ghes.disable=1|mitigations=off|nohz_full=[^ ]*' /proc/cmdline; }

# ---- the 7.x kernel and its perf -----------------------------------------
pick_kernel() {  # sets kdir (mainline folder), debs, kver, kbase
    local base=https://kernel.ubuntu.com/mainline list v page
    if [ -n "$want" ]; then
        list="v${want#v}"
    else
        list=$(curl -fsSL "$base/" | grep -oE 'href="v7\.[0-9]+(\.[0-9]+)?/' \
               | sed 's/href="//; s#/$##' | sort -Vru | head -6)
    fi
    [ -n "$list" ] || { echo "no 7.x kernel found at $base"; return 1; }
    for v in $list; do
        page=$(curl -fsSL "$base/$v/amd64/" 2>/dev/null) || continue
        debs=$(grep -oE 'linux-(image-unsigned|modules)-[0-9][^"<>]*-generic_[^"<>]*_amd64\.deb' <<< "$page" | sort -u)
        [ "$(wc -l <<< "$debs")" = 2 ] || continue
        kdir="$base/$v/amd64"
        kver=$(grep -oE 'linux-image-unsigned-[^_]*' <<< "$debs" | sed 's/linux-image-unsigned-//')
        kbase=${v#v}
        return 0
    done
    echo "none of these has an amd64 build: $list"; return 1
}

fetch() {  # URL SUMSFILE: download unless a verified copy is here; a partial one is replaced
    local f=${1##*/} try
    for try in 1 2 3; do
        if [ -s "$f" ] && grep -E "^[0-9a-f]{64}  $f\$" "$2" | sha256sum -c --quiet - >/dev/null 2>&1; then
            return 0
        fi
        rm -f "$f"
        [ "$try" -lt 3 ] || break
        curl -fsSL "$1" -o "$f.part" && mv "$f.part" "$f"
    done
    echo "download or checksum failed: $f"; return 1
}

fix_runparts() {  # FILE...: mainline maintainer scripts give run-parts two hook folders;
    # Ubuntu 22.04's run-parts takes one ("missing operand"). One call per folder.
    perl -0pi -e 's{DEB_MAINT_PARAMS="\$\*" run-parts (--report --exit-on-error --arg=\$version) \\\n\s*--arg=\$image_path (/\S+) (/\S+)\n}{set -e\n[ ! -d $2 ] || DEB_MAINT_PARAMS="\$*" run-parts $1 --arg=\$image_path $2\n[ ! -d $3 ] || DEB_MAINT_PARAMS="\$*" run-parts $1 --arg=\$image_path $3\n}g' "$@"
}

repack() {  # DEB: write fixed-DEB with fix_runparts applied to its maintainer scripts
    local d=repack-dir f
    rm -rf "$d" "fixed-$1"
    dpkg-deb -R "$1" "$d" || return 1
    for f in preinst postinst prerm postrm; do [ ! -f "$d/DEBIAN/$f" ] || fix_runparts "$d/DEBIAN/$f"; done
    dpkg-deb -b "$d" "fixed-$1" >/dev/null || return 1
    rm -rf "$d"
}

prepare_kernel() {
    mkdir -p "$K7" && cd "$K7"
    pick_kernel || return 1
    log "kernel: $kver from $kdir"
    curl -fsSL "$kdir/CHECKSUMS" -o CHECKSUMS || return 1
    for d in $debs; do fetch "$kdir/$d" CHECKSUMS || return 1; done
    # perf from the same release, checked against kernel.org's list
    local tar="linux-$kbase.tar.xz" kurl="https://cdn.kernel.org/pub/linux/kernel/v7.x"
    curl -fsSL "$kurl/sha256sums.asc" -o sha256sums.asc || return 1
    fetch "$kurl/$tar" sha256sums.asc || return 1
    # The kernel first: a half-installed one from an earlier try blocks apt-get.
    log "installing $kver"
    local img mods f
    img=$(grep image-unsigned <<< "$debs"); mods=$(grep -- -modules- <<< "$debs")
    repack "$img" || { echo "repack of $img failed"; return 1; }
    # an earlier failed install left the same broken scripts in dpkg's database
    for f in /var/lib/dpkg/info/linux-image-unsigned-"$kver".{preinst,postinst,prerm,postrm}; do
        [ ! -f "$f" ] || fix_runparts "$f"
    done
    dpkg -i "fixed-$img" "$mods" >> "$LOG" 2>&1 || return 1
    dpkg -s "linux-image-unsigned-$kver" 2>/dev/null | grep '^Status: install ok installed' >/dev/null \
        || { echo "kernel package not fully installed"; return 1; }
    [ -f "/boot/vmlinuz-$kver" ] && [ -f "/boot/initrd.img-$kver" ] || { echo "no vmlinuz/initrd for $kver in /boot"; return 1; }
    log "building perf $kbase (a few minutes)"
    apt-get install -y build-essential flex bison pkg-config libelf-dev libdw-dev \
        libslang2-dev libcap-dev libnuma-dev libzstd-dev libunwind-dev libssl-dev \
        python3-dev libperl-dev libbabeltrace-dev >> "$LOG" 2>&1 || return 1
    apt-get install -y libtraceevent-dev libtracefs-dev >> "$LOG" 2>&1 || log "no libtraceevent: perf trace will be limited"
    rm -rf "linux-$kbase" perf-build && tar xf "$tar" && mkdir perf-build
    make -C "linux-$kbase/tools/perf" O="$K7/perf-build" -j"$(nproc)" >> "$LOG" 2>&1 || { echo "perf build failed"; return 1; }
    cp perf-build/perf "$K7/perf"
    "$K7/perf" --version | grep -F "$kbase" >/dev/null || { echo "built perf reports: $("$K7/perf" --version)"; return 1; }
    rm -rf "linux-$kbase" perf-build
    cd - >/dev/null
}

# ---- one step per boot, run by systemd -----------------------------------
step() {
    [ -f "$STATE" ] || { disable_unit; exit 0; }
    . "$STATE"
    sleep 120  # let start-up work finish
    case "$phase" in
    services)
        local s=services-boot$n
        [ "$(uname -r)" = "$old" ] || fail "$s should run on $old but this boot is $(uname -r)"
        clean_cmdline || fail "$s: kernel options still changed ($(cat /proc/cmdline))"
        log "$s: start"
        checks >> "$LOG" 2>&1 || fail "$s: harden/doctor (3 tries)"
        # shellcheck disable=SC2086
        python3 -m metaprof run services --session "$s" ${blocks:+--blocks $blocks} >> "$LOG" 2>&1 || fail "$s: run"
        python3 -m metaprof analyze "$s" --model main >> "$LOG" 2>&1 || log "$s: analyze failed (data kept)"
        log "$s: done"
        if [ "$n" -lt $((first + count - 1)) ]; then
            n=$((n + 1)); save
        else
            phase=verify7; save
            grub-reboot "$(entry "$kver")"
            log "next: first boot of $kver (one time only)"
        fi
        systemctl reboot
        ;;
    verify7)
        [ "$(uname -r)" = "$kver" ] || fail "expected $kver, booted $(uname -r): 7.x did not come up"
        install -m 755 "$K7/perf" /usr/local/bin/perf
        hash -r
        perf --version | grep -F "$kbase" >/dev/null || fail "perf on PATH is $(perf --version)"
        ghes_active || fail "no GHES in dmesg on $kver: nothing to compare"
        grep -q isolcpus= /proc/cmdline || fail "isolcpus missing on $kver (run scripts/isolate.sh)"
        clean_cmdline || fail "kernel options changed: $(cat /proc/cmdline)"
        checks >> "$LOG" 2>&1 || fail "harden/doctor on $kver (3 tries)"
        grub-set-default "$(entry "$kver")"  # the campaign's reboots stay on 7.x
        log "$kver checks ok; starting the kernel7 campaign ($boots boots)"
        phase=campaign; save
        scripts/reboot_campaign.sh start "$boots" kernel7 --ghes-off --run=replicate,mitigations >> "$LOG" 2>&1 \
            || fail "reboot_campaign.sh start"
        ;;
    campaign)
        # The campaign drives the reboots; wait until it has finished.
        while [ -f results/.campaign ] || systemctl is-active --quiet metaprof-campaign.service; do
            sleep 60
        done
        grep -q 'campaign stopped' results/kernel7/campaign.log 2>/dev/null \
            && log "WARNING: the campaign stopped early, see results/kernel7/campaign.log"
        python3 -m metaprof analyze kernel7 --model main >> "$LOG" 2>&1 || log "kernel7: analyze failed (data kept)"
        chown -R "$user": results
        grub-set-default "$(entry "$old")"
        if [ "$push" = 1 ]; then
            local i paths=(results/kernel7)
            for ((i = first; i < first + count; i++)); do paths+=("results/services-boot$i"); done
            sudo -u "$user" git add "${paths[@]}" >> "$LOG" 2>&1 \
              && sudo -u "$user" git commit -m "Add services-boot and kernel7 results" >> "$LOG" 2>&1 \
              && sudo -u "$user" git push >> "$LOG" 2>&1 \
              && log "results pushed" || log "push failed: commit/push by hand"
        fi
        phase=done; save
        chown "$user": "$STATE" "$LOG"
        disable_unit
        log "ALL DONE. GRUB boots $old again by default; $kver stays installed."
        ;;
    *)
        disable_unit ;;
    esac
}

# ---------------------------------------------------------------------------
case "${1:-}" in
start)
    blocks=; first=3; count=3; boots=10; want=; push=0
    shift
    while [ $# -gt 0 ]; do
        case "$1" in
            --blocks) blocks=$2; shift ;;
            --first) first=$2; shift ;;
            --count) count=$2; shift ;;
            --boots) boots=$2; shift ;;
            --kernel) want=$2; shift ;;
            --push) push=1 ;;
            *) echo "unknown option $1"; exit 1 ;;
        esac
        shift
    done
    user=${SUDO_USER:-}
    [ -n "$user" ] && [ "$user" != root ] || { echo "run with sudo from your own account"; exit 1; }
    if [ -f "$STATE" ] && ! grep -qE '^phase=(done|failed)$' "$STATE"; then
        echo "a full run is in progress: status / stop"; exit 1
    fi
    [ ! -f results/.campaign ] || { echo "a reboot campaign is in progress (scripts/reboot_campaign.sh status)"; exit 1; }
    old=$(uname -r)
    [[ "$old" == 6.* ]] || { echo "services must run on the 6.x kernel; this is $old"; exit 1; }
    clean_cmdline || { echo "kernel options changed: $(cat /proc/cmdline); run reboot_campaign.sh stop and reboot"; exit 1; }
    grep -q isolcpus= /proc/cmdline || { echo "no isolcpus: sudo scripts/isolate.sh, reboot, try again"; exit 1; }
    ghes_active || { echo "no GHES in the kernel log of $old: the kernel7 GHES comparison would have nothing to compare. Check this is the right server."; exit 1; }
    ! secure_boot_on || { echo "Secure Boot is on: the mainline kernel is unsigned and would not boot. Turn it off in the firmware."; exit 1; }
    [ -e /usr/local/bin/perf ] && { echo "/usr/local/bin/perf exists already; move it away first"; exit 1; }
    has_entry "$old" || { echo "no GRUB entry 'Ubuntu, with Linux $old' under '$SUB'"; exit 1; }
    [ "$(df -BG --output=avail /opt | tail -1 | tr -dc 0-9)" -ge 5 ] || { echo "need 5 GB free on /opt"; exit 1; }
    for ((i = first; i < first + count; i++)); do
        [ ! -e "results/services-boot$i" ] || { echo "results/services-boot$i exists; pick another --first"; exit 1; }
    done
    mkdir -p results
    log "=== full run: services-boot$first..$((first + count - 1)) on $old, then kernel7 ==="
    if ! checks 2>&1 | tee -a "$LOG"; then
        echo "doctor failed 3 times; fix that first"; exit 1
    fi
    python3 -m metaprof list | tee -a "$LOG"
    log "Docker images for services"
    docker compose -f services/docker-compose.yml pull --ignore-buildable >> "$LOG" 2>&1 || true
    docker compose -f services/docker-compose.yml build >> "$LOG" 2>&1 || { echo "docker build failed, see $LOG"; exit 1; }
    apt-get update >> "$LOG" 2>&1 || true
    if ! prepare_kernel; then echo "kernel/perf preparation failed, see $LOG"; exit 1; fi
    has_entry "$kver" || { echo "GRUB has no entry for $kver after install"; exit 1; }
    # Boot the current kernel until 7.x is proven: GRUB_DEFAULT=saved.
    echo 'GRUB_DEFAULT=saved' > "$GRUBD"
    update-grub >> "$LOG" 2>&1
    grub-set-default "$(entry "$old")"
    phase=services; n=$first; save
    cat > "$UNIT" <<UNITFILE
[Unit]
Description=Meta-Profiling full run (services boots, kernel 7, campaign)
After=multi-user.target docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/scripts/full_run.sh step
TimeoutStartSec=infinity

[Install]
WantedBy=multi-user.target
UNITFILE
    systemctl daemon-reload
    systemctl enable metaprof-fullrun.service
    log "ready: $count services boots on $old, then $kver, then $boots campaign boots"
    echo "Progress: sudo scripts/full_run.sh status   (log: $LOG)"
    echo "Rebooting in 15 s; Ctrl-C now and then 'stop' to cancel."
    sleep 15
    systemctl reboot
    ;;
step)
    step
    ;;
status)
    if [ -f "$STATE" ]; then cat "$STATE"; else echo "no full run"; fi
    [ -f results/.campaign ] && { echo "--- campaign:"; cat results/.campaign; }
    echo "--- kernel: $(uname -r)"
    [ -f "$LOG" ] && { echo "--- last log lines:"; tail -n 8 "$LOG"; }
    ;;
stop)
    systemctl stop metaprof-fullrun.service 2>/dev/null || true
    disable_unit
    [ -f results/.campaign ] && scripts/reboot_campaign.sh stop || true
    if [ -f "$STATE" ]; then
        . "$STATE"
        grub-set-default "$(entry "$old")" 2>/dev/null || true
        rm -f "$STATE"
    fi
    python3 -m metaprof restore >/dev/null 2>&1 || true
    echo "Stopped. GRUB boots the old kernel by default. Reboot if this boot is 7.x or has changed options."
    ;;
*)
    sed -n '2,21p' "$0"
    exit 1
    ;;
esac
