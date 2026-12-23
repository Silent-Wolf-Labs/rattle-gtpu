# shellcheck shell=bash
# What the demos share. Source this; do not run it.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PATH=$PWD/build/bin/programs/encode:$PWD/build/bin/programs/decode:$PATH
work=build-tools/demo
mkdir -p "$work"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
run() { printf '$ %s\n' "$*"; bash -c "$*" || echo "(exit status $?)"; }
need() { # TOOL...
  local tool
  for tool in "$@"; do
    command -v "$tool" > /dev/null && continue
    case $tool in gtpu*) echo "run tests/ci.sh results first" >&2 ;; *) echo "$tool is missing" >&2 ;; esac
    exit 1
  done
}
