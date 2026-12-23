"""Makes packets with the program, and checks that Wireshark reads back what went in. usage: wireshark.py PROGRAM"""

import random
import struct
import subprocess
import sys
import tempfile

FIELDS = [
    "gtp.flags",
    "gtp.message",
    "gtp.length",
    "gtp.teid",
    "gtp.ext_hdr.pdu_ses_con.pdu_type",
    "gtp.ext_hdr.pdu_ses_con.qos_flow_id",
    "gtp.tpdu_data",
    "_ws.malformed",
]


def in_ip(packet):
    """Puts a packet in IPv4 and UDP, from and to the port for GTP-U."""
    udp = struct.pack(">HHHH", 2152, 2152, 8 + len(packet), 0) + packet
    head = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, b"\x7f\0\0\1", b"\x7f\0\0\1")
    return head + udp


def main():
    r = random.Random(5)
    wanted, packets = [], []
    for _ in range(400):
        tunnel = r.choice((0, 1, 2**32 - 1, r.getrandbits(32)))
        # Wireshark is told below not to guess what the data is.
        data = r.randbytes(r.choice((1, 2, 63, 254, 255, 256, r.randrange(2000))))
        arguments, flow, up = [str(tunnel)], None, None
        if r.random() < 0.6:
            flow, up = r.randrange(64), r.random() < 0.5
            arguments += ["up" if up else "down", str(flow)]
        made = subprocess.run([sys.argv[1], *arguments], input=data, capture_output=True, check=True).stdout
        packets.append(in_ip(made))
        after = len(data) + (0 if flow is None else 8)
        wanted.append(
            [0x30 if flow is None else 0x34, 255, after, tunnel, None if up is None else int(up), flow, data.hex()]
        )
    with tempfile.NamedTemporaryFile(suffix=".pcap") as file:
        file.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, 101))
        for packet in packets:
            file.write(struct.pack("<IIII", 0, 0, len(packet), len(packet)) + packet)
        file.flush()
        command = [
            "tshark",
            "-o",
            "gtp.dissect_tpdu_as:none",
            "-r",
            file.name,
            "-T",
            "fields",
            *(x for field in FIELDS for x in ("-e", field)),
        ]
        lines = subprocess.run(command, capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
    agreed = 0
    for want, line in zip(wanted, lines, strict=True):
        *numbers, data, malformed = line.split("\t")
        got = [int(x, 0) if x else None for x in numbers] + [data.replace(":", "")]
        if got == want and not malformed:
            agreed += 1
        else:
            print("WRONG", want[:6], got[:6], malformed)
    five = sum(want[5] is not None for want in wanted)
    print(
        f"{agreed} of {len(wanted)} packets agree with Wireshark: {five} 5G and {len(wanted) - five} 4G, with up to "
        f"{max(len(want[6]) // 2 for want in wanted)} bytes of data"
    )
    sys.exit(agreed != len(wanted))


main()
