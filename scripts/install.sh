#!/bin/bash
# Install everything on Ubuntu 22.04/24.04.   sudo scripts/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }

apt-get update
apt-get install -y gcc make xz-utils python3 python3-venv bpfcc-tools bpftrace "linux-tools-$(uname -r)"
python3 -c 'import tomllib' 2>/dev/null || apt-get install -y python3-tomli
if ! docker compose version >/dev/null 2>&1; then
    if command -v docker >/dev/null; then
        apt-get install -y docker-compose-v2 || apt-get install -y docker-compose-plugin
    else
        apt-get install -y docker.io docker-compose-v2
    fi
fi
# Measuring needs only the system Python. Analysis has its own environment.
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
make -C workloads synth
[ -n "${SUDO_USER:-}" ] && chown -R "$SUDO_USER" .venv workloads
perf --version
echo "Installed. Next: sudo scripts/isolate.sh"
