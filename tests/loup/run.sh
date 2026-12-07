#!/bin/sh
# The Loup tests of data.xmlparser: runs each tests/loup/<name>_test.loup
# under `loup run` and compares what it prints with tests/loup/<name>_test.out.
#
# Loup reserves the `data` namespace for its standard library and resolves
# src/data/ only for a package's own sources, so each test runs as the entry
# of a scratch package that holds a copy of src/data/.
#
# usage: tests/loup/run.sh [--regen] [--loup PATH] [test ...]
#   --regen      record each test's output as its expected output; read the
#                diff before keeping it, as nothing else checks it
#   --loup PATH  the self-hosted loup driver (default: $LOUP, then loup on PATH)

here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$(dirname "$here")")
regen=0
loup=""
while [ $# -gt 0 ]; do
    case "$1" in
        --regen) regen=1; shift ;;
        --loup) loup="$2"; shift 2 ;;
        *) break ;;
    esac
done
if [ -z "$loup" ]; then
    loup="${LOUP:-$(command -v loup)}"
fi
if [ -z "$loup" ]; then
    echo "tests/loup/run.sh: no loup: pass --loup, set \$LOUP or put loup on PATH" >&2
    exit 2
fi

if [ $# -eq 0 ]; then
    set -- $(cd "$here" && ls *_test.loup | sed 's/\.loup$//')
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/loup-xml-tests.XXXXXX")
trap 'rm -rf "$work"' EXIT

passed=0
failed=0
for name in "$@"; do
    pkg="$work/$name"
    mkdir -p "$pkg/src"
    cp -R "$root/src/data" "$pkg/src/data"
    cp "$here/$name.loup" "$pkg/src/main.loup"
    printf 'name = "loup-xml-test"\nversion = "0.1.0"\n\n[build]\nentry = "src/main.loup"\nmode = "host.native"\n' \
        > "$pkg/loup-xml-test.lppkg"
    (cd "$pkg" && "$loup" run src/main.loup > "$work/$name.actual" 2>&1)
    if [ $regen -eq 1 ]; then
        cp "$work/$name.actual" "$here/$name.out"
        echo "recorded $name"
        continue
    fi
    if diff "$here/$name.out" "$work/$name.actual" > "$work/$name.diff"; then
        echo "ok    $name"
        passed=$((passed + 1))
    else
        echo "FAIL  $name"
        head -n "${DIFFLINES:-30}" "$work/$name.diff"
        failed=$((failed + 1))
    fi
done
if [ $regen -eq 0 ]; then
    echo "passed $passed, failed $failed"
fi
if [ $failed -gt 0 ]; then
    exit 1
fi
exit 0
