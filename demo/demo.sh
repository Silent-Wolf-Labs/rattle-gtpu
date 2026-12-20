#!/usr/bin/env bash
# Shows what the proofs give, in four steps. Run `tests/ci.sh results` first, and this once before an audience, since the
# last step is slow the first time. Needs tshark, and Bazelisk as `bazel`. PAUSE=1 waits for Enter between steps.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PATH=$PWD/build/bin/encode:$PWD/build/bin/decode:$PATH
work=build-tools/demo
for file in build/bin/encode/gtpuencode build/bin/decode/gtpudecode user.bazelrc; do
  [ -f "$file" ] || { echo "run tests/ci.sh results first" >&2; exit 1; }
done
for tool in tshark bazel; do command -v "$tool" > /dev/null || { echo "$tool is missing" >&2; exit 1; }; done
mkdir -p "$work"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
run() { printf '$ %s\n' "$*"; bash -c "$*" || echo "(exit status $?)"; }
next() { if [ -n "${PAUSE:-}" ]; then read -rp "[Enter] "; fi; }

say "1. Wrap some data for a 5G network, and unwrap it again."
run "printf hello | gtpuencode 305419896 up 9 > $work/good.gtpu"
run "od -An -tx1 $work/good.gtpu"
run "gtpudecode < $work/good.gtpu; echo"
next

say "2. Wireshark reads the same tunnel (0x12345678), direction and flow."
python3 - "$work/good.gtpu" "$work/good.pcap" <<'P'
import struct, sys
packet = open(sys.argv[1], "rb").read()
udp = struct.pack(">HHHH", 2152, 2152, 8 + len(packet), 0) + packet
ip = struct.pack(">BBHHHBBH4s4s", 69, 0, 20 + len(udp), 0, 0, 64, 17, 0, bytes([192, 0, 2, 1]), bytes([192, 0, 2, 2])) + udp
head = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 101)
open(sys.argv[2], "wb").write(head + struct.pack("<IIII", 0, 0, len(ip), len(ip)) + ip)
P
run "tshark -o gtp.dissect_tpdu_as:none -r $work/good.pcap -O gtp 2> /dev/null | grep -E 'TEID|PDU Type|QoS Flow Identifier'"
next

say "3. A hostile packet: its extension says that its length is 0. Open5GS once looped forever on one (CVE-2023-23846)."
printf '\x34\xff\x00\x08\x12\x34\x56\x78\x00\x00\x00\x85\x00\x00\x00\x00' > "$work/hostile.gtpu"
run "od -An -tx1 $work/hostile.gtpu"
run "gtpudecode < $work/hostile.gtpu"
next

say "4. Now delete the check that caught it. Would anything notice?"
rm -rf "$work/broken"
mkdir "$work/broken"
cp -r .bazelrc .bazelversion MODULE.bazel user.bazelrc gtpu "$work/broken"
sed -i '/if size == 0 {/,/^        }/d' "$work/broken/gtpu/src/lib.rt"
diff gtpu/src/lib.rt "$work/broken/gtpu/src/lib.rt" && { echo "the check wasn't found" >&2; exit 1; }
if (cd "$work/broken" && bazel run --define checked=take --curses=no --color=no //gtpu:gtpu.dev) > "$work/log" 2>&1; then
  echo "the broken decoder was accepted" >&2
  exit 1
fi
# Anything else that stops the build, such as a missing toolchain, isn't what this shows.
# shellcheck disable=SC2016
grep -q '^error: `extensions` has goals' "$work/log" || { tail -20 "$work/log" >&2; exit 1; }
grep -E '^error|^ *-->' "$work/log" | cut -c1-160
# shellcheck disable=SC2016
grep -om1 '`Err EmptyExtension`' "$work/log" | sed 's/^/the case that it fails on: /'
say "It doesn't build. No test had to think of that packet."
