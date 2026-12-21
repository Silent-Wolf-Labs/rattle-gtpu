"""Decodes packets that were written out by hand, and packets that the encoder made.
usage: packets.py ENCODER DECODER"""

import random
import subprocess
import sys

# The packet, what the decoder says about it, and for a good one how many bytes at the end are its data.
PACKETS = [
    ("30ff0005 12345678 68656c6c6f", "tunnel=305419896", 5),
    ("34ff000d 12345678 00000085 01100900 68656c6c6f", "tunnel=305419896 up flow=9", 5),
    ("34ff000d 12345678 00000085 01000500 68656c6c6f", "tunnel=305419896 down flow=5", 5),
    ("30ff0000 00000001", "tunnel=1", 0),
    # A sequence number, an extension that may be skipped, and that before a container.
    ("32ff0006 00000001 00070000 abcd", "tunnel=1", 2),
    ("34ff000c 00000001 00000040 01086800 61626364", "tunnel=1", 4),
    ("34ff000e 00000001 00000040 01086885 01100900 6162", "tunnel=1 up flow=9", 2),
    ("", "error: truncated", None),
    ("30ff0000 000000", "error: truncated", None),
    ("34ff0002 00000001 0000", "error: truncated", None),
    ("34ff0004 00000001 00000085", "error: truncated", None),
    ("34ff0008 00000001 00000085 02100900", "error: truncated", None),
    ("50ff0000 00000001", "error: unsupported version", None),
    ("30010000 00000000", "error: not user data", None),
    ("30ff0005 00000001 616263", "error: wrong length", None),
    # An extension with length 0 made Open5GS loop forever (CVE-2023-23846).
    ("34ff0008 00000001 00000085 00100900", "error: empty extension", None),
    ("34ff0008 00000001 000000c0 01000000", "error: unsupported extension", None),
    ("34ff0008 00000001 00000085 01200900", "error: unsupported extension", None),
]


def run(*command, data):
    """Runs a program with data on its standard input."""
    return subprocess.run(command, input=data, capture_output=True, timeout=10)


def main():
    encoder, decoder = sys.argv[1:]
    cases = []
    for text, says, size in PACKETS:
        packet = bytes.fromhex(text)
        cases.append((packet, says, b"" if size is None else packet[len(packet) - size :], 1 if size is None else 0))
    r = random.Random(6)
    for _ in range(200):
        tunnel, data = r.getrandbits(32), r.randbytes(r.choice((0, 1, 255, 256, 65527, r.randrange(2000))))
        flow = r.choice(([], ["up", str(r.randrange(64))], ["down", str(r.randrange(64))]))
        made = run(encoder, str(tunnel), *flow, data=data)
        assert made.returncode == 0, made.stderr
        cases.append((made.stdout, f"tunnel={tunnel}" + (f" {flow[0]} flow={flow[1]}" if flow else ""), data, 0))
    agreed = 0
    for packet, says, data, status in cases:
        got = run(decoder, data=packet)
        if (got.stderr.decode(), got.stdout, got.returncode) == (says + "\n", data, status):
            agreed += 1
        else:
            print("WRONG", packet[:24].hex(), "wanted:", says, "got:", got.stderr.decode().strip(), got.returncode)
    print(f"{agreed} of {len(cases)} packets are decoded as they should be")
    sys.exit(agreed != len(cases))


if __name__ == "__main__":
    main()
