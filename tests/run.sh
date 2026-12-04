#!/bin/sh
# Golden tests: runs each tests/cases/*.py with loup-python and compares
# stdout, the exit status and the last stderr line with tests/expected/*.out
# (recorded from CPython 3.15).
#
# usage: tests/run.sh [--regen] [--loup PATH | --bin PATH] [case ...]
#   --regen      re-record the expected output with CPython 3.15: $PYTHON, else
#                `uv python find 3.15`, else python3.15 on PATH
#   --loup PATH  the self-hosted loup driver to use (default: $LOUP, then loup
#                on PATH)
#   --bin PATH   a native loup-python executable (loup build --delivery native)
#                to run instead of `loup run src/main.loup`
#
# A case with the line `# lanes: native` runs only natively (with --bin):
# `loup run` cannot call the C library, so it has no processes or sockets.

here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$here")
regen=0
loup=""
bin=""
while [ $# -gt 0 ]; do
    case "$1" in
        --regen) regen=1; shift ;;
        --loup) loup="$2"; shift 2 ;;
        --bin) bin="$2"; shift 2 ;;
        *) break ;;
    esac
done
if [ -z "$loup" ]; then
    loup="${LOUP:-$(command -v loup || true)}"
fi
if [ -z "$loup" ] && [ -z "$bin" ] && [ $regen -eq 0 ]; then
    echo "run.sh: no loup: pass --loup PATH or --bin PATH, or set \$LOUP" >&2
    exit 2
fi
python="${PYTHON:-}"
if [ $regen -eq 1 ] && [ -z "$python" ]; then
    python=$(uv python find 3.15 2>/dev/null || command -v python3.15 || true)
fi
if [ $regen -eq 1 ] && [ -z "$python" ]; then
    echo "run.sh: no CPython 3.15 to record with: set \$PYTHON or run \`uv python install 3.15\`" >&2
    exit 2
fi
# `loup run` has no executable path to find CPython's library from, so point
# PYTHONHOME at the build tree's copy (tools/install_stdlib.py) when there is
# one, as bin/loup-python does (not for CPython recording with --regen).
if [ $regen -eq 0 ] && [ -z "$bin" ] && [ -z "${PYTHONHOME:-}" ] \
    && [ -f "$root/build/lib/loup-python3.15/os.py" ]; then
    PYTHONHOME="$root/build"
    export PYTHONHOME
fi
# The cases run from tests/cases, so make a relative --bin path absolute.
case "$bin" in
    ""|/*) ;;
    *) bin="$(pwd)/$bin" ;;
esac
if [ $# -eq 0 ]; then
    set -- "$here"/cases/*.py
fi
mkdir -p "$here/expected"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
pass=0
fail=0
skip=0
failed=""
for case in "$@"; do
    case "$case" in
        */*) ;;
        *) case="$here/cases/${case%.py}.py" ;;
    esac
    name=$(basename "$case" .py)
    exp="$here/expected/$name.out"
    cd "$here/cases" || exit 2
    if [ $regen -eq 1 ]; then
        "$python" "$name.py" arg1 arg2 > "$tmp/out" 2> "$tmp/err" < /dev/null
        code=$?
        { cat "$tmp/out"; echo "--- exit $code"; tail -n 1 "$tmp/err"; } > "$exp"
        echo "recorded $name"
        continue
    fi
    if [ -z "$bin" ] && grep -q '^# lanes: native$' "$name.py"; then
        skip=$((skip + 1))
        echo "skip  $name (native only)"
        continue
    fi
    if [ -n "$bin" ]; then
        perl -e 'alarm(shift); exec @ARGV' 120 \
            "$bin" "$name.py" arg1 arg2 > "$tmp/out" 2> "$tmp/err" < /dev/null
    else
        perl -e 'alarm(shift); exec @ARGV' 120 \
            "$loup" run "$root/src/main.loup" "$name.py" arg1 arg2 > "$tmp/out" 2> "$tmp/err" < /dev/null
    fi
    code=$?
    { cat "$tmp/out"; echo "--- exit $code"; tail -n 1 "$tmp/err"; } > "$tmp/got"
    if cmp -s "$tmp/got" "$exp"; then
        pass=$((pass + 1))
        echo "ok    $name"
    else
        fail=$((fail + 1))
        failed="$failed $name"
        echo "FAIL  $name"
        diff "$exp" "$tmp/got" | head -n "${DIFFLINES:-20}"
    fi
done
if [ $regen -eq 0 ]; then
    if [ $skip -gt 0 ]; then
        echo "passed $pass, failed $fail, skipped $skip"
    else
        echo "passed $pass, failed $fail"
    fi
    if [ $fail -gt 0 ]; then
        echo "failed:$failed"
        exit 1
    fi
fi
exit 0
