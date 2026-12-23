#!/usr/bin/env bash
# Shows that Wireshark reads a 4G and a 5G packet as we meant them. Run `tests/ci.sh results` once first. Needs tshark and Python 3.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode tshark python3

say "Make a 4G packet: tunnel 305419896 (0x12345678). 4G has no direction or flow."
run "printf hello | gtpuencode 305419896 > $work/4g.gtpu"
say "Make a 5G packet: the same tunnel, up, flow 9."
run "printf hello | gtpuencode 305419896 up 9 > $work/5g.gtpu"
say "Save both in a capture file, inside IP and UDP, as a network would carry them. Nothing is sent."
# Wireshark reads capture files, so this puts each packet in IPv4 and UDP, and those in a pcap file.
python3 - "$work/good.pcap" "$work/4g.gtpu" "$work/5g.gtpu" <<'P'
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

say "Wireshark opens the file, and reads the same values: frame 1 is the 4G packet, frame 2 the 5G one."
run "tshark -o gtp.dissect_tpdu_as:none -r $work/good.pcap -O gtp 2> /dev/null | grep -oE '^Frame [0-9]+|TEID.*|PDU Type.*|QoS Flow Identifier.*'"
