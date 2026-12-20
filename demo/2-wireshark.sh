#!/usr/bin/env bash
# Shows that Wireshark reads a packet as we meant it. Run `tests/ci.sh results` once first. Needs tshark and Python 3.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode tshark python3

say "Make a 5G packet: tunnel 305419896 (0x12345678), up, flow 9."
run "printf hello | gtpuencode 305419896 up 9 > $work/good.gtpu"
# Wireshark reads capture files, so this puts the packet in IPv4 and UDP, and that in a pcap file.
python3 - "$work/good.gtpu" "$work/good.pcap" <<'P'
import struct, sys
packet = open(sys.argv[1], "rb").read()
udp = struct.pack(">HHHH", 2152, 2152, 8 + len(packet), 0) + packet
ip = struct.pack(">BBHHHBBH4s4s", 69, 0, 20 + len(udp), 0, 0, 64, 17, 0, bytes([192, 0, 2, 1]), bytes([192, 0, 2, 2])) + udp
head = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 101)
open(sys.argv[2], "wb").write(head + struct.pack("<IIII", 0, 0, len(ip), len(ip)) + ip)
P

say "Wireshark reads the same tunnel, direction and flow."
run "tshark -o gtp.dissect_tpdu_as:none -r $work/good.pcap -O gtp 2> /dev/null | grep -E 'TEID|PDU Type|QoS Flow Identifier'"
