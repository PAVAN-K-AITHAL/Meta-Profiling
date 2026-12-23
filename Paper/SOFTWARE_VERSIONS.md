# Software versions not recorded by the testbed

The testbed records the kernel and perf versions in every `state_<boot>.json` (`6.8.0-149-generic`, `perf version 6.8.12`). It does not record the versions below. They were read by the authors on the measurement server (host `worker-3`) on 2026-12-19, after the runs of 13-17 December 2026, and are assumed unchanged since the runs. `scripts/claims.txt` traces the numbers in the text to these lines.

| Item | Version | Command |
|---|---|---|
| Distribution | Ubuntu 22.04.5 LTS | `grep PRETTY_NAME /etc/os-release` |
| BCC (`bpfcc-tools`, `python3-bpfcc`, `libbpfcc`) | 0.18.0 (package 0.18.0+ds-2) | `dpkg -l \| grep -i bpfcc`; `python3 -c "import bcc; print(bcc.__version__)"` |
| bpftrace | 0.14.0 (package 0.14.0-1) | `bpftrace --version` |
| xz (distribution binary) | 5.2.5 (package xz-utils 5.2.5-2ubuntu1.2) | `xz --version` |
| sort, GNU coreutils (distribution binary) | 8.32 (package 8.32-4.1ubuntu1.4) | `sort --version` |
| Python (distribution binary) | 3.10.12 | `python3 -VV` |
| SQLite used by that Python | 3.37.2 (package libsqlite3-0 3.37.2-2ubuntu0.10) | `python3 -c "import sqlite3; print(sqlite3.sqlite_version)"` |
