#!/usr/bin/env bash
# Run the whole campaign: harden -> build -> calibrate -> E0..E4 [E5] -> analysis.
#
#   sudo -E ./run_suite.sh --pilot              # ~1.5 h smoke run on the real machine
#   sudo -E ./run_suite.sh                      # full campaign (see README for hours)
#   sudo -E ./run_suite.sh --only "E1 E3"       # a subset
#   sudo -E ./run_suite.sh --resume results/20261210_0900   # continue an interrupted session
#   ./run_suite.sh --dry-run --pilot            # no root, no hardware: simulated numbers
#
# Options
#   --pilot            small block counts (checks the pipeline on real hardware)
#   --only "E0 E2"     run only these experiments (default: E0 E1 E2 E3 E4)
#   --with-e5          also run the optional E5 (lat_mem_rd replication)
#   --resume DIR       write into DIR and skip trials already in it
#   --dry-run          simulate every trial; nothing is measured
#   --skip-calibrate   keep the existing config/calibration.json
#   --no-api           skip E3 and the Go API (no Docker needed)
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh
load_config

PILOT=0 DRY=0 SKIPCAL=0 NOAPI=0 WITH5=0 ONLY="" SESSION=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --pilot) PILOT=1 ;;
        --dry-run) DRY=1 ;;
        --skip-calibrate) SKIPCAL=1 ;;
        --no-api) NOAPI=1 ;;
        --with-e5) WITH5=1 ;;
        --only) ONLY="$2"; shift ;;
        --resume) SESSION="$2"; shift ;;
        -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
        *) die "unknown option $1 (see --help)" ;;
    esac
    shift
done

PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null || PY=python
EXPS="${ONLY:-E0 E1 E2 E3 E4}"
(( WITH5 )) && [[ -z "$ONLY" ]] && EXPS+=" E5"
(( NOAPI )) && EXPS="$(tr ' ' '\n' <<< "$EXPS" | grep -v '^E3$' | tr '\n' ' ')"
RESUME=""
if [[ -n "$SESSION" ]]; then RESUME="--resume"; else
    SESSION="results/$(date +%Y%m%d_%H%M)$( ((PILOT)) && echo _pilot)$( ((DRY)) && echo _dryrun)"
fi
mkdir -p "$SESSION"
LOG="$SESSION/run.log"
exec > >(tee -a "$LOG") 2>&1

COMMON=(--yes --seed 20261210)
(( PILOT )) && COMMON+=(--pilot)
(( DRY )) && COMMON+=(--dry-run)

echo "=== meta-profiling suite  $(date -Is)"
echo "    session: $SESSION   experiments: $EXPS   pilot=$PILOT dry_run=$DRY"
$PY run_experiment.py --list

if (( ! DRY )); then
    need_root
    echo "=== 1/5 harden"
    scripts/harden.sh apply --record "$SESSION/machine_state.txt" \
        || die "hard requirements not met (see above). Did you run scripts/setup_isolation.sh and reboot?"
    git -C .. rev-parse HEAD > "$SESSION/git_commit.txt" 2>/dev/null || true
    git -C .. status --porcelain > "$SESSION/git_status.txt" 2>/dev/null || true

    echo "=== 2/5 build"
    make -C workloads

    if [[ " $EXPS " == *" E3 "* ]]; then
        echo "=== Go API: starting go-api (+postgres) only; no Prometheus scraping during runs"
        docker compose -f ../../docker-compose.yml up -d --build go-api
        for _ in $(seq 60); do
            [[ "$(curl -s -o /dev/null -w '%{http_code}' -X "$GOAPI_METHOD" "$GOAPI_URL")" == 200 ]] && break
            sleep 2
        done
    fi

    echo "=== 3/5 preflight"
    scripts/preflight.sh $([[ " $EXPS " == *" E3 "* ]] || echo --no-api)

    if (( ! SKIPCAL )) && [[ -z "$RESUME" ]]; then
        echo "=== 4/5 calibrate"
        $PY calibrate.py $([[ " $EXPS " == *" E3 "* ]] || echo --no-api)
    fi
    cp config/calibration.json "$SESSION/" 2>/dev/null || true
    cp "$MP_CONFIG" "$SESSION/testbed.env"
fi

echo "=== 5/5 experiments"
for e in $EXPS; do
    echo "--- $e  $(date -Is)"
    $PY run_experiment.py "$e" --out "$SESSION/$e.jsonl" $RESUME "${COMMON[@]}" \
        || echo "!!! $e exited with an error; continuing (rerun with --resume $SESSION)"
done

echo "=== analysis"
$PY analysis/analyze.py "$SESSION"
(( DRY )) || scripts/harden.sh check --record "$SESSION/machine_state_end.txt" || true
echo
echo "Finished $(date -Is). Report: $SESSION/report.md"
echo "Undo per-boot settings with: sudo scripts/harden.sh restore  (or reboot)"
