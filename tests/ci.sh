#!/usr/bin/env bash
# ci.sh results|cold: downloads swl-rattle, builds and proves everything here, then runs the programs.
#   results   takes the recorded proofs of Rattle's logic and library, and proves only this repository. Needs about 2 GB.
#   cold      proves those too
# It overwrites user.bazelrc. TOOLS is where the downloads go. Needs curl, gcc, rustc, Python 3, tshark and Bazelisk as `bazel`.
# demo/3-compare.sh and tests/research.py are separate steps in CI; see .github/workflows/ci.yml.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode=${1:?results or cold} tools=${TOOLS:-$PWD/build-tools}
version=v0.1.2
package=swl-rattle-$version-linux-x86_64-avx2
results=swl-rattle-proof-results-$version
grep -qm1 -w avx2 /proc/cpuinfo || { echo "this processor has no AVX2" >&2; exit 1; }

get() { # NAME SHA256
  [ -f "$tools/$1" ] || curl -fsSL --retry 4 -o "$tools/$1" \
    "https://github.com/Silent-Wolf-Labs/swl-rattle/releases/download/$version/$1"
  echo "$2  $tools/$1" | sha256sum --check -
}
mkdir -p "$tools"
get "$package.tar.gz" 21b1a5f7b4c3d035fa2f26cb426a475ef35cf324a598bf58a75144ee5214c357
rm -rf "${tools:?}/$package"
tar -xzf "$tools/$package.tar.gz" -C "$tools"
options=(--curses=no --color=no)
case $mode in
  results)
    get "$results.tar.gz" 5e7eba556b6e8ea40790132df99c77328b25a58ea0beb02f2bbf1f9613d0f785
    tar -xzf "$tools/$results.tar.gz" -C "$tools/$package/rattle/build"
    options+=(--define checked=take) ;;
  cold) ;;
  *) echo "unknown mode $mode" >&2; exit 2 ;;
esac
echo "common --override_module=rattle=$tools/$package/rattle" > user.bazelrc

bazel --host_jvm_args=-Xmx1g build "${options[@]}" //...
python3 tests/wireshark.py build/bin/programs/encode/gtpuencode
python3 tests/packets.py build/bin/programs/encode/gtpuencode build/bin/programs/decode/gtpudecode
python3 tests/differential.py build/bin/programs/decode/gtpudecode 3000
# The demos check C, Rust and Rattle themselves, and fail if anything is wrong.
demo/1-round-trip.sh
demo/2-wireshark.sh
# The demos built the C and Rust encoders. The Wireshark diagram counts these packets too.
for language in c rust; do python3 tests/wireshark.py "build-tools/demo/bin/gtpuencode-$language"; done
echo "PASS $mode"
