"""For each bug that got past C's and Rust's compiler, tests and fuzzing: a packet that shows it, chosen by hand. Gives
the packet to the decoder in C and Rust, with the bug and without, and to gtpudecode, and checks that the bug shows.

usage: research/bugs/examples.py   Needs gcc, rustc and `tests/ci.sh results` once first. Writes results/examples.json.
"""

import json
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DECODERS = HERE.parent / "decoders"
sys.path[:0] = [str(HERE), str(HERE.parent)]
import mutants
import results

HELLO = " 68656c6c6f"
# The bug, a packet that shows it, and what is special about that packet.
EXAMPLES = [
    ("number 2: 16 to 15", "2eff0009 12345678 00000000" + HELLO, "Not version 1 of GTP, but GTP'"),
    ("number 16: 12 to 13", "32ff0004 12345678 00000000", "A sequence number, and no data: exactly 12 bytes"),
    ("operator 8: < to <=", "32ff0004 12345678 00000000", "The same packet of exactly 12 bytes"),
    ("number 17: 4 to 3", "36ff000d 12345678 00000085 01100900" + HELLO, "A sequence number and an extension"),
    ("number 18: 2 to 3", "3cff000d 12345678 00000085 01100900" + HELLO, "The spare flag is on"),
    ("number 29: 16 to 15", "34ff000d 12345678 00000085 010f0900" + HELLO, "Downlink, with the spare bits on"),
    ("number 33: 64 to 65", "34ff000d 12345678 00000085 01004900" + HELLO, "Flow 9, with the flag next to it on"),
    ("number 34: 128 to 129", "34ff000d 12345678 00000080 01000000" + HELLO, "An extension of type 128: must be known"),
    (
        "number 34: 128 to 127",
        "34ff000d 12345678 0000007f 01000000" + HELLO,
        "An extension of type 127: may be skipped",
    ),
    ("operator 19: >= to >", "34ff000d 12345678 00000080 01000000" + HELLO, "An extension of type 128: must be known"),
]


def said(program, packet):
    """What a decoder says of the packet, in one form for all three languages."""
    done = subprocess.run([program], input=packet, capture_output=True, timeout=5)
    if pathlib.Path(program).name == "gtpudecode":
        return done.stderr.decode().strip() + ("" if done.returncode else f" length={len(done.stdout)}")
    return done.stdout.decode().strip()


def answer(language, code, packet):
    """Builds this decoder, and gives it the packet."""
    with tempfile.TemporaryDirectory() as folder:
        source = pathlib.Path(folder, "d.c" if language == "c" else "d.rs")
        source.write_text(code)
        built, program = f"{folder}/d.a", f"{folder}/one"
        if language == "c":
            command = ["gcc", "-std=c17", "-O2", f"-I{DECODERS}", "-c", source, "-o", built]
        else:
            command = ["rustc", "--edition=2024", "-O", "-Cpanic=abort", source, "-o", built]
        subprocess.run(command, check=True)
        subprocess.run(["gcc", "-O2", f"-I{DECODERS}", HERE / "decode_one_packet.c", built, "-o", program], check=True)
        return said(program, packet)


def main():
    sources = {
        "c": mutants.c(DECODERS / "decoder.c"),
        "rust": mutants.rust(ROOT / "gtpu/src/decoder.rt"),
    }
    assert sorted(name for name, _, _ in EXAMPLES) == sorted(results.bugs("c")["through"])

    def attempt(example):
        name, text, why = example
        packet = bytes.fromhex(text)
        right, wrong = {said(ROOT / "build/bin/programs/decode/gtpudecode", packet)}, set()
        for language, (before, code, *after) in sources.items():
            end = "".join(after)
            right.add(answer(language, before + code + end, packet))
            wrong.add(answer(language, before + dict(mutants.mutants(code))[name] + end, packet))
        # All three agree without the bug; C and Rust agree on the wrong answer with it.
        assert len(right) == len(wrong) == 1 and right != wrong, (name, right, wrong)
        return {"bug": name, "packet": text, "why": why, "right": right.pop(), "wrong": wrong.pop()}

    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(attempt, EXAMPLES))
    (HERE / "results/examples.json").write_text(json.dumps(got, indent=1) + "\n")
    for x in got:
        print(f"{x['bug']}: {x['packet']}\n   right: {x['right']}\n   with the bug: {x['wrong']}")


main()
