"""Makes the same bugs in all three decoders, by rule: each number one up and one down, each operator swapped, each check deleted."""
import os
import re
NUMBER = re.compile(r"(?<![A-Za-z_0-9])(0x[0-9a-f]+|\d+)\b")
SWAP = {" < ": " <= ", " >= ": " > ", " != ": " == ", " == ": " != ", " * ": " + ", " - ": " + ", " / ": " % ", " % ": " / "}
OPERATOR = re.compile("|".join(map(re.escape, SWAP)))
CHECK = re.compile(r"(\} else )?( *)if [^\n]*\{\n *return [Ee]rr\([^\n]*\n *\}")

def rattle(path):
    """The text before the decoder, and the decoder."""
    text = open(path).read(); at = text.index("/// Reads one whole packet.")
    return text[:at], text[at:]

def rust(path):
    code = re.sub(r"^ *(///.*|ensures .*)\n", "", rattle(path)[1], flags=re.M).replace("'chain: ", "")
    return open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "head.rs")).read(), code

def c(path):
    text = open(path).read(); a, b = text.index("// BEGIN\n") + 9, text.index("// END")
    return text[:a], text[a:b], text[b:]

def skip(code, at):
    """Whether this place is in a comment or a contract."""
    line = code[code.rfind("\n", 0, at) + 1:at].lstrip()
    return line.startswith(("///", "ensures"))

def mutants(code):
    """(name, what was there, the new code) for each bug, in the order of the text."""
    out = []
    for i, m in enumerate(m for m in NUMBER.finditer(code) if not skip(code, m.start())):
        n = int(m[1], 0)
        for k in (n + 1, n - 1):
            if k >= 0: out.append((f"number {i}: {n} to {k}", code[:m.start()] + str(k) + code[m.end():]))
    for i, m in enumerate(m for m in OPERATOR.finditer(code) if not skip(code, m.start())):
        out.append((f"operator {i}:{m[0]}to{SWAP[m[0]]}".rstrip(), code[:m.start()] + SWAP[m[0]] + code[m.end():]))
    for i, m in enumerate(CHECK.finditer(code)):
        why = re.sub("_", "", re.search(r"[Ee]rr\((?:DecodeError::)?(\w+)", m[0])[1]).lower()
        out.append((f"check {i} deleted: {why}", code[:m.start()] + ("}" if m[1] else "") + code[m.end():]))
    return out
