"""Changes that keep the decoder right. A proof that only fits one spelling of the code refuses some of these.
usage: harmless.py   Builds each in research/out/compare, as compare.py does, and writes out/bugs/harmless.json."""
import json, pathlib, re, sys
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import mutants
import workspace
head, code = mutants.rattle(HERE / "../../gtpu/src/lib.rt")
E = [("133 for 0x85", "next == 0x85", "next == 133"), ("shift for division", "flags / 16 != 3", "flags >> 4 != 3"), ("mask for remainder", "flags % 8 == 0", "flags & 7 == 0"),
     ("length for is_empty", "rest.is_empty()", "rest.len() == 0"), ("sides swapped", "rest.len() < size", "size > rest.len()"), ("number on the left", "input.len() < 12", "12 > input.len()"),
     ("variable renamed", "size", "bytes"), ("> 127 for >= 128", "next >= 128", "next > 127"), ("factor first", "rest[0] as usize * 4", "4 * rest[0] as usize"), ("extra variable", "    let flags = input[0];", "    let start = input[0];\n    let flags = start;")]
got = []
for name, old, new in E:
    text = re.sub(r"\bsize\b", new, code) if old == "size" else code.replace(old, new); assert text != code
    workspace.prepare(head + text)
    p = workspace.bazel("run", "//gtpu:gtpu.dev")
    log = (p.stdout + p.stderr).decode()
    if p.returncode and not workspace.refused(log):
        sys.exit(log[-2000:])
    why = next((l[:160] for l in log.splitlines() if l.startswith("error")), "")
    got.append({"rewrite": name, "refused": p.returncode != 0, "why": why})
    print("REFUSED " if p.returncode else "accepted", name, why)
json.dump(got, open(HERE / "../out/bugs/harmless.json", "w"), indent=1)
