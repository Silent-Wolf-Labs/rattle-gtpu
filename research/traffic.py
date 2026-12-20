"""Writes made-up user traffic: tunnel, direction, flow, length, data. No real subscriber is in it."""
import random, struct, sys
r = random.Random(29281)
KINDS = {"voice": lambda: r.randint(60, 80), "mixed": lambda: r.choices((64, 576, 1400), (7, 4, 1))[0], "video": lambda: 1400,
         "edges": lambda: r.choice((0, 1, 2, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 255, 256, 257, 4095, 65519, 65527, r.randrange(3000)))}
for name, size in KINDS.items():
    with open(f"{sys.argv[1]}/{name}.bin", "wb") as f:
        for _ in range(2000 if name == "edges" else 256):
            n = size()
            f.write(struct.pack("<IBBH", r.getrandbits(32), r.getrandbits(1), r.randint(1, 63), n) + r.randbytes(n))
