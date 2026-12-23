"""Makes the same bugs in all three decoders, by rule: each number one up and one down, each operator swapped, and each
check deleted.

The C decoder (decoder.c, between BEGIN and END) and the Rust one (made here from gtpu/src/decoder.rt) are written line
for line like the Rattle one, so the same rules make the same bugs, with the same names, in each. tests/research.py
checks that they do. Any change to the text of those decoders changes the bugs, so the recorded results must be made
again.
"""

import os
import re

# A number on its own, in decimal or hex: not part of a name such as `be16`.
NUMBER = re.compile(r"(?<![A-Za-z_0-9])(0x[0-9a-f]+|\d+)\b")
# Each operator, and the one it is swapped for. The spaces keep, say, `->` or `*out` from being taken as one.
SWAP = {
    " < ": " <= ",
    " >= ": " > ",
    " != ": " == ",
    " == ": " != ",
    " * ": " + ",
    " - ": " + ",
    " / ": " % ",
    " % ": " / ",
}
OPERATOR = re.compile("|".join(map(re.escape, SWAP)))
# A check: an `if` whose whole body returns an error, possibly after an `} else `.
CHECK = re.compile(r"(\} else )?( *)if [^\n]*\{\n *return [Ee]rr\([^\n]*\n *\}")


def read(path):
    with open(path) as f:
        return f.read()


def rattle(path):
    """The text of decoder.rt before the decoder, and the decoder."""
    text = read(path)
    at = text.index("/// Reads one whole packet.")
    return text[:at], text[at:]


def rust(path):
    """The Rust decoder: decoder_types.rs, then decoder.rt's functions without its comments, contracts and loop
    label. Rattle's syntax is otherwise Rust's."""
    code = re.sub(r"^ *(///.*|ensures .*)\n", "", rattle(path)[1], flags=re.M).replace("'chain: ", "")
    return read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "decoder_types.rs")), code


def c(path):
    """decoder.c in three parts: before BEGIN, the decoder, and from END on."""
    text = read(path)
    start, end = text.index("// BEGIN\n") + len("// BEGIN\n"), text.index("// END")
    return text[:start], text[start:end], text[end:]


def skip(code, at):
    """Whether this place is in a comment or a contract."""
    line = code[code.rfind("\n", 0, at) + 1 : at].lstrip()
    return line.startswith(("///", "ensures"))


def mutants(code):
    """(name, the code with the bug) for each bug, in the order of the text: numbers, then operators, then checks."""
    out = []
    for i, m in enumerate(m for m in NUMBER.finditer(code) if not skip(code, m.start())):
        n = int(m[1], 0)
        for k in (n + 1, n - 1):
            if k >= 0:
                out.append((f"number {i}: {n} to {k}", code[: m.start()] + str(k) + code[m.end() :]))
    for i, m in enumerate(m for m in OPERATOR.finditer(code) if not skip(code, m.start())):
        swapped = SWAP[m[0]]
        out.append((f"operator {i}:{m[0]}to{swapped}".rstrip(), code[: m.start()] + swapped + code[m.end() :]))
    for i, m in enumerate(CHECK.finditer(code)):
        # Named by the error it returns, such as `emptyextension`.
        why = re.sub("_", "", re.search(r"[Ee]rr\((?:DecodeError::)?(\w+)", m[0])[1]).lower()
        # Deleting a check after `} else ` keeps the `}` that closes the one before it.
        out.append((f"check {i} deleted: {why}", code[: m.start()] + ("}" if m[1] else "") + code[m.end() :]))
    return out
