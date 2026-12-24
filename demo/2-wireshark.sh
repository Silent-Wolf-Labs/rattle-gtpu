#!/usr/bin/env bash
# Shows that Wireshark reads a 4G and a 5G packet from C, Rust and Rattle as we meant them, and fails if it doesn't.
# Run `tests/ci.sh results` once first. Needs tshark, Python 3, gcc and rustc.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode tshark python3 gcc rustc
build_c_and_rust encode

say "Make a 4G packet in C, Rust and Rattle: tunnel 305419896 (0x12345678). 4G has no direction or flow."
for language in -c -rust ""; do
  run "printf hello | gtpuencode$language 305419896 > $work/4g$language.gtpu"
done
say "Make a 5G packet in each: the same tunnel, up, flow 9."
for language in -c -rust ""; do
  run "printf hello | gtpuencode$language 305419896 up 9 > $work/5g$language.gtpu"
done
say "Save all six in a capture file, inside IP and UDP, as a network would carry them. Nothing is sent."
# Wireshark reads capture files, so this puts each packet in IPv4 and UDP, and those in a pcap file.
python3 - "$work/good.pcap" "$work"/{4g,5g}{-c,-rust,}.gtpu <<'P'
import struct, sys
file = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 101)
for name in sys.argv[2:]:
    packet = open(name, "rb").read()
    udp = struct.pack(">HHHH", 2152, 2152, 8 + len(packet), 0) + packet
    ends = bytes([192, 0, 2, 1]), bytes([192, 0, 2, 2])
    ip = struct.pack(">BBHHHBBH4s4s", 69, 0, 20 + len(udp), 0, 0, 64, 17, 0, *ends) + udp
    file += struct.pack("<IIII", 0, 0, len(ip), len(ip)) + ip
open(sys.argv[1], "wb").write(file)
P

say "Wireshark reads the same values: frames 1 to 3 are the 4G packets from C, Rust and Rattle, frames 4 to 6 the 5G ones."
run "tshark -o gtp.dissect_tpdu_as:none -r $work/good.pcap -O gtp 2> /dev/null | grep -oE '^Frame [0-9]+|TEID.*|PDU Type.*|QoS Flow Identifier.*'"

# Check each frame, and the data too: tunnel, direction (1 is up), flow, data ("hello"), and nothing malformed.
got=$(tshark -o gtp.dissect_tpdu_as:none -r "$work/good.pcap" -T fields -E separator=, -e frame.number -e gtp.teid \
  -e gtp.ext_hdr.pdu_ses_con.pdu_type -e gtp.ext_hdr.pdu_ses_con.qos_flow_id -e gtp.tpdu_data -e _ws.malformed 2> /dev/null)
wanted=$(printf '%s\n' {1..3},0x12345678,,,68656c6c6f, {4..6},0x12345678,1,9,68656c6c6f,)
[ "$got" = "$wanted" ] || fail "Wireshark read:"$'\n'"$got"$'\n'"and should read:"$'\n'"$wanted"
echo "Checked: Wireshark reads the right tunnel, direction, flow and data from all six."
