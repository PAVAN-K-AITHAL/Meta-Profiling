#!/bin/bash
# The kernel7 reboot campaign, then its analysis, commit and push, unattended.
#
#   sudo scripts/kernel7_campaign.sh start OLD_KERNEL [BOOTS]
#   sudo scripts/kernel7_campaign.sh status
#   sudo scripts/kernel7_campaign.sh stop
#
# Run `start` from the 7.x kernel, e.g. start 6.8.0-149-generic 10. It first
# checks that `git push` works with no one logged in, then starts
# reboot_campaign.sh; THE MACHINE REBOOTS. When the campaign has ended (also
# if it stopped early), it analyzes results/kernel7, commits and pushes it as
# the user who ran `sudo`, moves the 7.x perf away and reboots to OLD_KERNEL.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
CONF=/etc/metaprof-kernel7.conf
UNIT=/etc/systemd/system/metaprof-kernel7.service
LOG=$PWD/results/kernel7-finish.log
SUB="Advanced options for Ubuntu"
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
as_user() { sudo -H -u "$user" env GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="ssh -oBatchMode=yes" "$@"; }
clean_cmdline() { ! grep -qwE 'ghes.disable=1|mitigations=off|nohz_full=[^ ]*' /proc/cmdline; }

entry() {  # the GRUB menu path of a kernel, with or without the submenu
    if grep -qF "submenu '$SUB'" /boot/grub/grub.cfg; then echo "$SUB>Ubuntu, with Linux $1"
    else echo "Ubuntu, with Linux $1"; fi
}

disarm() {
    systemctl disable metaprof-kernel7.service >/dev/null 2>&1 || true
    rm -f "$UNIT" "$CONF"
    systemctl daemon-reload
}

push() {  # retry: the network may be slow, or someone else may have pushed
    local try
    for try in 1 2 3 4 5; do
        as_user git push && return 0
        as_user git pull --rebase --autostash || as_user git rebase --abort || true
        sleep 60
    done
    return 1
}

case "${1:-}" in
start)
    old=${2:?which kernel to go back to, e.g. 6.8.0-149-generic?}; boots=${3:-10}
    user=${SUDO_USER:-}
    [ -n "$user" ] && [ "$user" != root ] || { echo "run with sudo from your own account"; exit 1; }
    [[ "$(uname -r)" == 7.* ]] || { echo "this boot is $(uname -r), not 7.x"; exit 1; }
    clean_cmdline || { echo "kernel options changed: $(cat /proc/cmdline)"; exit 1; }
    [[ "$(perf --version)" == *" 7."* ]] || { echo "perf on PATH is $(perf --version), not 7.x"; exit 1; }
    grep -qF "menuentry 'Ubuntu, with Linux $old'" /boot/grub/grub.cfg || { echo "no GRUB entry for $old"; exit 1; }
    [ "$(grub-editenv list | sed -n 's/^saved_entry=//p')" = "$(entry "$(uname -r)")" ] || {
        echo "GRUB would not reboot into this kernel. First: sudo grub-set-default \"$(entry "$(uname -r)")\""; exit 1; }
    [ ! -f results/.campaign ] || { echo "a campaign is in progress"; exit 1; }
    [ ! -e results/kernel7 ] || { echo "results/kernel7 exists; move it away first"; exit 1; }
    as_user git var GIT_COMMITTER_IDENT >/dev/null || { echo "git has no name/email for $user"; exit 1; }
    # The same surroundings as the real push: a systemd service, no login session.
    systemd-run --quiet --wait --pipe --uid="$user" --working-directory="$PWD" \
        --setenv=HOME="$(getent passwd "$user" | cut -d: -f6)" --setenv=GIT_TERMINAL_PROMPT=0 \
        --setenv=GIT_SSH_COMMAND="ssh -oBatchMode=yes" git push --dry-run || {
        echo "git push does not work unattended (see the message above): nothing was started"; exit 1; }
    printf 'old=%q\nuser=%q\n' "$old" "$user" > "$CONF"
    cat > "$UNIT" <<UNITFILE
[Unit]
Description=Meta-Profiling: push kernel7 when its campaign ends
After=multi-user.target network-online.target
Wants=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/bin/bash $PWD/scripts/kernel7_campaign.sh finish
TimeoutStartSec=infinity

[Install]
WantedBy=multi-user.target
UNITFILE
    systemctl daemon-reload
    systemctl enable metaprof-kernel7.service
    if ! scripts/reboot_campaign.sh start "$boots" kernel7 --ghes-off --run=replicate,mitigations; then
        disarm; echo "the campaign did not start"; exit 1
    fi
    ;;
finish)  # run by systemd at every boot
    [ -f "$CONF" ] || { disarm; exit 0; }
    . "$CONF"
    # A changed boot means the campaign is about to reboot once more: wait for that.
    while [ -f results/.campaign ] || ! clean_cmdline; do sleep 60; done
    sleep 60  # let the campaign's own clean-up end
    [ -d results/kernel7 ] || { log "no results/kernel7: nothing to do"; disarm; exit 0; }
    if grep -q 'campaign stopped' results/kernel7/campaign.log 2>/dev/null; then
        log "WARNING: the campaign stopped early, see results/kernel7/campaign.log"
    fi
    python3 -m metaprof analyze kernel7 --model main >> "$LOG" 2>&1 || log "analyze failed (data kept)"
    chown -R "$user": results
    as_user git add results/kernel7 >> "$LOG" 2>&1 || log "git add failed"
    as_user git commit -m "Add kernel7 results" -- results/kernel7 >> "$LOG" 2>&1 || log "git commit failed"
    if push >> "$LOG" 2>&1; then log "pushed"; else log "PUSH FAILED: results are kept here, push by hand"; fi
    if [ -e /usr/local/bin/perf ]; then
        mkdir -p /opt/metaprof-k7
        mv /usr/local/bin/perf /opt/metaprof-k7/perf-installed
    fi
    grub-set-default "$(entry "$old")"
    log "done; rebooting to $old"
    disarm
    systemctl reboot
    ;;
status)
    if [ -f "$CONF" ]; then echo "will push when the campaign ends"; else echo "not armed (finished, stopped or never started)"; fi
    scripts/reboot_campaign.sh status
    if [ -f "$LOG" ]; then tail -n 8 "$LOG"; fi
    ;;
stop)  # disarm first, so that stopping the campaign does not push
    systemctl stop metaprof-kernel7.service 2>/dev/null || true
    disarm
    scripts/reboot_campaign.sh stop
    echo "GRUB's default kernel was not changed."
    ;;
*)
    sed -n '2,14p' "$0"
    exit 1
    ;;
esac
