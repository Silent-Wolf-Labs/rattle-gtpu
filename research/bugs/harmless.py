"""Changes that keep the decoder right. A proof that only fits one spelling of the code refuses some of these.

usage: harmless.py   Builds each in research/out/compare, as compare.py does, and writes results/harmless.json.
"""

import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import mutants
import workspace

HEAD, CODE = mutants.rattle(HERE / "../../gtpu/src/decoder.rt")
# (name, the text in decoder.rt, what takes its place). Each means the same as what it replaces.
REWRITES = [
    ("133 for 0x85", "next == 0x85", "next == 133"),
    ("shift for division", "flags / 16 != 3", "flags >> 4 != 3"),
    ("mask for remainder", "flags % 8 == 0", "flags & 7 == 0"),
    ("length for is_empty", "rest.is_empty()", "rest.len() == 0"),
    ("sides swapped", "rest.len() < size", "size > rest.len()"),
    ("number on the left", "input.len() < 12", "12 > input.len()"),
    ("variable renamed", "size", "bytes"),
    ("> 127 for >= 128", "next >= 128", "next > 127"),
    ("factor first", "rest[0] as usize * 4", "4 * rest[0] as usize"),
    ("extra variable", "    let flags = input[0];", "    let start = input[0];\n    let flags = start;"),
]


def rewrite(old, new):
    """decoder.rt's decoder with one rewrite. A renamed variable is renamed everywhere; anything else, once or more."""
    text = re.sub(r"\bsize\b", new, CODE) if old == "size" else CODE.replace(old, new)
    assert text != CODE, f"{old!r} isn't in decoder.rt"
    return text


def main():
    got = []
    for name, old, new in REWRITES:
        workspace.prepare(HEAD + rewrite(old, new))
        built = workspace.bazel("run", "//gtpu:gtpu.dev")
        log = (built.stdout + built.stderr).decode()
        # Anything else that stops the build, such as a missing toolchain, isn't a refusal.
        if built.returncode and not workspace.refused(log):
            sys.exit(log[-2000:])
        why = next((line[:160] for line in log.splitlines() if line.startswith("error")), "")
        got.append({"rewrite": name, "refused": built.returncode != 0, "why": why})
        print("REFUSED " if built.returncode else "accepted", name, why)
    with open(HERE / "results/harmless.json", "w") as f:
        json.dump(got, f, indent=1)


main()
