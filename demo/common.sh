# shellcheck shell=bash
# What the demos share. Source this; do not run it.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
work=build-tools/demo
export PATH=$PWD/build/bin/programs/encode:$PWD/build/bin/programs/decode:$PWD/$work/bin:$PATH
mkdir -p "$work/bin"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
run() { # COMMAND: shows it, then runs it. The demo stops if it fails.
  local status=0
  printf '$ %s\n' "$*"
  bash -o pipefail -c "$*" || status=$?
  [ "$status" = 0 ] || fail "that command failed, with exit status $status"
}
fail() { printf '\nFAILED: %s\n' "$*" >&2; exit 1; }
need() { # TOOL...
  local tool
  for tool in "$@"; do
    command -v "$tool" > /dev/null && continue
    case $tool in gtpu*) echo "run tests/ci.sh results first" >&2 ;; *) echo "$tool is missing" >&2 ;; esac
    exit 1
  done
}
# Builds the C and Rust programs that match gtpuencode and gtpudecode: gtpuencode-c, gtpuencode-rust, and so on.
build_c_and_rust() { # encode|decode...
  local name source
  for name in "$@"; do
    source=(research/programs/"$name".c)
    [ "$name" = encode ] || source+=(research/decoders/decoder.c) # encode.c includes encoder.c itself.
    gcc -std=c17 -O2 -Wall -Wextra -Werror "${source[@]}" -o "$work/bin/gtpu$name-c"
    rustc --edition=2024 -O -Dwarnings "research/programs/$name.rs" -o "$work/bin/gtpu$name-rust"
  done
}
