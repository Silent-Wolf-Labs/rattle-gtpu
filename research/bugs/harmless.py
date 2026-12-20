"""Changes that keep the decoder right. A proof that only fits one spelling of the code refuses some of these."""
import json, os, re, subprocess, sys
import mutants
head, code = mutants.rattle(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../gtpu/src/lib.rt"))
E = [("133 for 0x85", "next == 0x85", "next == 133"), ("shift for division", "flags / 16 != 3", "flags >> 4 != 3"), ("mask for remainder", "flags % 8 == 0", "flags & 7 == 0"),
     ("length for is_empty", "rest.is_empty()", "rest.len() == 0"), ("sides swapped", "rest.len() < size", "size > rest.len()"), ("number on the left", "input.len() < 12", "12 > input.len()"),
     ("variable renamed", "size", "bytes"), ("> 127 for >= 128", "next >= 128", "next > 127"), ("factor first", "rest[0] as usize * 4", "4 * rest[0] as usize"), ("extra variable", "    let flags = input[0];", "    let start = input[0];\n    let flags = start;")]
box, work = sys.argv[1:]
for name, old, new in E:
    text = re.sub(r"\bsize\b", new, code) if old == "size" else code.replace(old, new); assert text != code
    open(f"{work}/gtpu/src/lib.rt", "w").write(head + text)
    p = subprocess.run(["podman", "exec", box, "bazel", "run", "--curses=no", "--color=no", "--jobs=4", "--define", "checked=take", "//gtpu:gtpu.dev"], capture_output=True, text=True)
    print("accepted" if p.returncode == 0 else "REFUSED ", name, next((l[:120] for l in p.stdout.splitlines() + p.stderr.splitlines() if l.startswith("error")), ""))
