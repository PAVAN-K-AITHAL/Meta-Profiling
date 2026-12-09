# Shared helpers for the suite's shell scripts. Source, do not execute.
#
# Loads config/testbed.env (or $MP_CONFIG) the same way mp/config.py does:
# a variable already set in the environment wins over the file.

SUITE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MP_CONFIG="${MP_CONFIG:-$SUITE_DIR/config/testbed.env}"

load_config() {
    local line key val
    [[ -f "$MP_CONFIG" ]] || die "config not found: $MP_CONFIG"
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%%#*}"
        line="${line#"${line%%[![:space:]]*}"}"
        line="${line%"${line##*[![:space:]]}"}"
        [[ "$line" == *=* ]] || continue
        key="${line%%=*}"
        val="${line#*=}"
        [[ "$key" =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
        if [[ -z "${!key+x}" ]]; then
            export "$key=$val"
        fi
    done < "$MP_CONFIG"
}

# Expand a cpu list such as "0-5,8,10-11" to "0 1 2 3 4 5 8 10 11".
expand_cpus() {
    local part out=() a b i
    IFS=',' read -ra parts <<< "$1"
    for part in "${parts[@]}"; do
        if [[ "$part" == *-* ]]; then
            a="${part%-*}"; b="${part#*-}"
            for ((i = a; i <= b; i++)); do out+=("$i"); done
        elif [[ -n "$part" ]]; then
            out+=("$part")
        fi
    done
    echo "${out[@]}"
}

# Compress "0 1 2 3 5" back to "0-3,5".
compress_cpus() {
    local -a xs; read -ra xs <<< "$(tr ' ' '\n' <<< "$*" | sort -n | uniq | tr '\n' ' ')"
    local out="" start="" prev=""
    for x in "${xs[@]}"; do
        if [[ -z "$start" ]]; then start=$x; prev=$x; continue; fi
        if (( x == prev + 1 )); then prev=$x; continue; fi
        out+="${out:+,}$([[ $start == "$prev" ]] && echo "$start" || echo "$start-$prev")"
        start=$x; prev=$x
    done
    [[ -n "$start" ]] && out+="${out:+,}$([[ $start == "$prev" ]] && echo "$start" || echo "$start-$prev")"
    echo "$out"
}

# CPUs online minus the isolated set: where IRQs and housekeeping may run.
non_isolated_cpus() {
    local online iso c keep=()
    online="$(expand_cpus "$(cat /sys/devices/system/cpu/online)")"
    iso=" $(expand_cpus "$ISOLATED_CPUS") "
    for c in $online; do
        [[ "$iso" == *" $c "* ]] || keep+=("$c")
    done
    compress_cpus "${keep[@]}"
}

c_ok()   { printf '  \033[32mOK\033[0m    %s\n' "$*"; }
c_warn() { printf '  \033[33mWARN\033[0m  %s\n' "$*"; }
c_fail() { printf '  \033[31mFAIL\033[0m  %s\n' "$*"; }
die()    { printf 'error: %s\n' "$*" >&2; exit 1; }
need_root() { [[ $EUID -eq 0 ]] || die "run as root (sudo $0 $*)"; }
