#!/bin/bash
# Build the held-out programs with frame pointers, for `heldout_fp`.
#
#   scripts/build_fp.sh [DIR-WITH-TARBALLS]
#
# Run it once, before measuring and without sudo. It takes 5-15 minutes. The
# sources have pinned versions and checksums; they are downloaded unless DIR
# holds them. Everything goes to workloads/fp: bin/{xz,sort,python3} and a
# MANIFEST with compiler, flags and checksums. Nothing outside it is touched.
#
# What these builds cannot do: the system's C library is used as it is, and may
# lack frame pointers, which ends a stack early. perf also sees C frames only:
# since Python 3.11 a Python call from Python adds none.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" != 0 ] || { echo "run without sudo: coreutils refuses to be configured as root"; exit 1; }
for tool in gcc make curl xz sha256sum; do
    command -v "$tool" > /dev/null || { echo "$tool is not installed"; exit 1; }
done

SOURCES="
8db6664c48ca07908b92baedcfe7f3ba23f49ef2476864518ab5db6723836e71 https://github.com/tukaani-project/xz/releases/download/v5.4.7/xz-5.4.7.tar.gz
ea613a4cf44612326e917201bbbcdfbd301de21ffc3b59b6e5c07e040b275e52 https://mirrors.kernel.org/gnu/coreutils/coreutils-9.4.tar.xz
b2809ca53124c19c60f42bf627736eae011afdcc205bb48270a5ee9a38191531 https://www.sqlite.org/2024/sqlite-autoconf-3450300.tar.gz
c909157bb25ec114e5869124cc2a9c4a4d4c1e957ca4ff553f1edc692101154e https://www.python.org/ftp/python/3.12.8/Python-3.12.8.tar.xz
"
FLAGS="-O2 -fno-omit-frame-pointer"
# Functions that call nothing need this too, where the compiler has it.
if echo 'int x;' | gcc -mno-omit-leaf-frame-pointer -x c -c -o /dev/null - 2> /dev/null; then
    FLAGS="$FLAGS -mno-omit-leaf-frame-pointer"
fi
OUT=$PWD/workloads/fp
given=${1:+$(cd "$1" && pwd)}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
rm -rf "$OUT"
mkdir -p "$OUT/bin"

while read -r sum url; do
    [ -n "$sum" ] || continue
    file=$tmp/${url##*/}
    if [ -n "$given" ] && [ -f "$given/${url##*/}" ]; then
        cp "$given/${url##*/}" "$file"
    else
        curl -fsSL --retry 3 -o "$file" "$url"
    fi
    echo "$sum  $file" | sha256sum -c --quiet
    tar -xf "$file" -C "$tmp"
done <<< "$SOURCES"

build() {  # NAME DIR CONFIGURE-ARGUMENTS...: configure and make, quietly
    local name=$1 dir=$2
    shift 2
    echo "building $name"
    (cd "$tmp/$dir" && CFLAGS="$FLAGS" ./configure "$@" && make -j"$(nproc)") > "$OUT/$name.log" 2>&1 ||
        { tail -20 "$OUT/$name.log"; echo "$name failed: see $OUT/$name.log"; exit 1; }
}

build xz xz-5.4.7 --disable-shared --disable-nls
cp "$tmp/xz-5.4.7/src/xz/xz" "$OUT/bin/xz"

build sort coreutils-9.4 --disable-nls --without-libgmp
cp "$tmp/coreutils-9.4/src/sort" "$OUT/bin/sort"

build sqlite sqlite-autoconf-3450300 --prefix="$OUT" --disable-static --disable-readline
make -C "$tmp/sqlite-autoconf-3450300" install >> "$OUT/sqlite.log" 2>&1

export LIBSQLITE3_CFLAGS="-I$OUT/include" LIBSQLITE3_LIBS="-L$OUT/lib -Wl,-rpath,$OUT/lib -lsqlite3"
build python Python-3.12.8 --prefix="$OUT" --without-ensurepip --disable-test-modules
make -C "$tmp/Python-3.12.8" install >> "$OUT/python.log" 2>&1

"$OUT/bin/xz" --version > /dev/null
"$OUT/bin/sort" --version > /dev/null
"$OUT/bin/python3" -c 'import json, sqlite3; assert sqlite3.sqlite_version == "3.45.3", sqlite3.sqlite_version'
{
    echo "flags: $FLAGS"
    gcc --version | head -1
    echo "$SOURCES"
    (cd "$OUT" && sha256sum bin/xz bin/sort bin/python3.12 lib/libsqlite3.so.0.8.6)
} > "$OUT/MANIFEST"
echo "Built into $OUT. Check with: sudo python3 -m metaprof doctor"
