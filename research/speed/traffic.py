"""Writes made-up user traffic for the timing programs: tunnel, direction, flow, length, data. No real subscriber is
in it. The random stream has a fixed seed, so the traffic is the same each time.

usage: traffic.py FOLDER   Writes a file for each kind in KINDS, such as FOLDER/voice.bin. Each is a run of records:
tunnel (4 bytes), direction (1: 0 down, 1 up), flow (1), length (2), all little-endian, then that many bytes of data.
"""

import random
import struct
import sys

r = random.Random(29281)
# Sizes on either side of each power of two, and the largest that fit in a 4G and a 5G packet.
EDGE_SIZES = (0, 1, 2, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 255, 256, 257, 4095, 65519, 65527)

# How long each packet's data is, for each kind of traffic.
KINDS = {
    # Voice: small packets.
    "voice": lambda: r.randint(60, 80),
    # Mixed: mostly small, some medium, a few full-size.
    "mixed": lambda: r.choices((64, 576, 1400), (7, 4, 1))[0],
    # Video: full-size packets.
    "video": lambda: 1400,
    # Edges: EDGE_SIZES, or now and then any size up to 3000, for tests rather than timing.
    "edges": lambda: r.choice((*EDGE_SIZES, r.randrange(3000))),
    # The kinds below come last so that the ones above keep the same data. Acks: TCP acknowledgements, only headers.
    "ack": lambda: 40,
    # Sensor: small messages of many sizes.
    "sensor": lambda: r.randint(28, 200),
    # Any size: no size up to a full packet is more common than another.
    "anysize": lambda: r.randint(28, 1400),
    # Jumbo: for networks set up to carry packets of 9,000 bytes.
    "jumbo": lambda: 8900,
}


def main():
    for name, size in KINDS.items():
        with open(f"{sys.argv[1]}/{name}.bin", "wb") as f:
            for _ in range(2000 if name == "edges" else 256):
                n = size()
                record = struct.pack("<IBBH", r.getrandbits(32), r.getrandbits(1), r.randint(1, 63), n)
                f.write(record + r.randbytes(n))


main()
