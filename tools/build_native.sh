#!/bin/sh
# Builds the native loup-python executable, build/loup-python, with the
# self-hosted Loup toolchain (loup + loup-build + loup-llvm, 1.35.0 or later).
#
#   tools/build_native.sh            # loup from $LOUP, else from PATH
#
# bin/loup-python runs build/loup-python when it is newer than every file in
# src/, and falls back to `loup run` otherwise. Regenerate src/pylib.loup
# (python3 tools/embed_pylib.py) before building when lib/ has changed.
#
# macOS: if linking fails with the newest SDK, point SDKROOT at an older one
# and LOUP_CLANG at an LLVM clang, for example
#   SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk
#   LOUP_CLANG=/opt/homebrew/opt/llvm/bin/clang
root=$(cd "$(dirname "$0")/.." && pwd)
loup="${LOUP:-}"
if [ -z "$loup" ]; then
    loup=$(command -v loup || true)
fi
if [ -z "$loup" ]; then
    echo "build_native.sh: no loup: set \$LOUP to the self-hosted loup driver or put it on PATH" >&2
    exit 2
fi
cd "$root" || exit 2
mkdir -p build
exec "$loup" build --delivery native -o "$root/build/loup-python"
