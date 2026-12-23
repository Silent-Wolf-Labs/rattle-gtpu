"""Gives the same random packets to gtpudecode and to the C decoder in research/decoders, and checks that they agree on
each: the same tunnel, direction and flow and the same data, or the same error.
usage: differential.py DECODER [COUNT] [SEED]   Needs gcc. COUNT is 2000 by default."""

import pathlib
import random
import subprocess
import sys
import tempfile

RESEARCH = pathlib.Path(__file__).resolve().parent.parent / "research"
ONE, DECODERS = RESEARCH / "bugs/decode_one_packet.c", RESEARCH / "decoders"


def packets(r, count):
    """Packets that are right, nearly right, and wrong, in about equal parts."""
    for _ in range(count):
        data = r.randbytes(r.choice((0, 1, 5, 64, 300)))
        five = r.random() < 0.7
        flags = 0x30 | (0x04 if five else 0) | (r.random() < 0.15) * 0x02 | (r.random() < 0.05) * 0x01
        body = b""
        if flags & 0x07:
            # The sequence number and N-PDU number, then a chain of extensions, each with its length in 4 bytes.
            chain = []
            if r.random() < 0.3:
                chain.append(r.choice((0x40, 0x20, 0xC0, 0x01)))
            if five:
                chain.append(0x85)
            body = r.randbytes(3)
            body += bytes([chain[0] if chain else 0])
            for i, kind in enumerate(chain):
                after = chain[i + 1] if i + 1 < len(chain) else 0
                if kind == 0x85:
                    content = bytes([r.choice((0x00, 0x10, 0x20)), r.choice((r.randrange(64), r.randrange(256)))])
                else:
                    content = r.randbytes(2)
                words = r.choice((1, 1, 1, 2, 0))
                body += bytes([words]) + content + r.randbytes(max(0, words * 4 - 4)) + bytes([after])
        length = len(body) + len(data)
        packet = bytearray([flags, 0xFF, length >> 8, length & 0xFF]) + r.randbytes(4) + body + data
        damage = r.random()
        if damage < 0.15:
            packet[r.randrange(len(packet))] = r.randrange(256)
        elif damage < 0.25:
            packet = packet[: r.randrange(len(packet) + 1)]
        elif damage < 0.30:
            packet[r.randrange(min(4, len(packet)))] ^= 1 << r.randrange(8)
        yield bytes(packet)


def rattle(decoder, packet):
    done = subprocess.run([decoder], input=packet, capture_output=True, timeout=10)
    said = done.stderr.decode().strip()
    if done.returncode:
        return said, b""
    return said, done.stdout


def reference(program, packet):
    done = subprocess.run([program], input=packet, capture_output=True, timeout=10)
    said = done.stdout.decode().strip()
    if done.returncode:
        return said, b""
    said, length = said.rsplit(" length=", 1)
    return said, packet[len(packet) - int(length) :]


def main():
    if not 2 <= len(sys.argv) <= 4:
        sys.exit(__doc__)
    decoder = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else random.randrange(1 << 32)
    with tempfile.TemporaryDirectory() as folder:
        program = pathlib.Path(folder) / "one"
        subprocess.run(["gcc", "-O2", "-I", DECODERS, ONE, DECODERS / "decoder.c", "-o", program], check=True)
        kinds, wrong = {}, []
        for packet in packets(random.Random(seed), count):
            ours, theirs = rattle(decoder, packet), reference(program, packet)
            kind = ours[0] if ours[0].startswith("error") else "decoded"
            kinds[kind] = kinds.get(kind, 0) + 1
            if ours != theirs:
                wrong.append(
                    f"{packet.hex()}: gtpudecode {ours[0]!r} {ours[1].hex()}, C {theirs[0]!r} {theirs[1].hex()}"
                )
    print(
        f"seed {seed}: {count - len(wrong)} of {count} agree. "
        + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda x: -x[1]))
    )
    for line in wrong[:10]:
        print("DISAGREE", line)
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
