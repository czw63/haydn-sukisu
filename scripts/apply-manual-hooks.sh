#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 <kernel-source>" >&2
    exit 2
fi

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
patch="$script_dir/../patches/haydn-bakasu-manual.patch"

# Check the complete patch before writing; never leave a partially patched tree.
git -C "$1" apply --check --whitespace=error "$patch"
git -C "$1" apply --whitespace=error "$patch"

# Verify the exact hunks, including the post-exec hook, not just symbol names.
git -C "$1" apply --reverse --check "$patch"
