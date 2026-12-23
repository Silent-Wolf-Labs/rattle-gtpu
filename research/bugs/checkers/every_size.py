#!/usr/bin/env python3
"""Checks packets of every size with CBMC and Kani, not only up to a limit: each is given a rule for the decoder's loop,
as Rattle's proof has. Gives them the decoder without a bug, then the 95 bugs. The decoders' and the spec's own text
stay as they are: this only adds the rule to the loop, and makes the spec read one extension at a time.
usage: research/bugs/checkers/every_size.py [JOBS [BUG]]   Needs Kani 0.68.0. A check takes up to 1.3 GB of memory, so
JOBS is 4 by default. With BUG, a part of a bug's name or "no bug", it only prints those. Otherwise it writes
research/bugs/results/every_size.json."""

import json
import os
import pathlib
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import checkers

HERE = checkers.HERE
KANI_RULE = """    #[kani::loop_invariant(at_the_same_place(input, tunnel, next, &flow, rest))]
    #[kani::loop_modifies(&next, &flow, &rest, &raw const SPEC, &raw const BEFORE, &raw const WANT)]
"""
# The rule says that the pointers are equal, and this checks it. Setting it only tells Kani what it points into.
KANI_STEP = """
        let here = &input[input.len() - rest.len()..];
        assert!(rest.as_ptr() == here.as_ptr(), "both are at this place");
        rest = here;
        spec_step(input);
"""


def once(pattern, new, text, times=1):
    """Replaces PATTERN, which must be there exactly TIMES times."""
    text, n = re.subn(pattern, new, text, flags=re.M)
    assert n == times, (pattern, n)
    return text


def c(name, source):
    """Checks one C decoder with CBMC."""
    spec = once(r"return up_to\(", "return again(", (HERE / "spec.c").read_text(), 2)
    declared = "static int again(size_t, uint32_t, unsigned, flow_t, const uint8_t *, size_t, outcome *);\n"
    spec = once(r"^// `up_to`: reads", lambda m: declared + m[0], spec)
    source = once(r"^( +while \(.*\)) \{$", r"\1 LOOP_RULE { LOOP_STEP", source)
    source = once(r'^#include "decoder.h"', '#include "loop_rule.h"', source)
    with tempfile.TemporaryDirectory() as folder:
        pathlib.Path(folder, "d.c").write_text(source)
        pathlib.Path(folder, "spec_step.c").write_text(spec)
        include = f"-I{checkers.RESEARCH / 'decoders'} -I{HERE} -I."
        script = (
            f"goto-cc {include} {HERE / 'every_size.c'} d.c -o a.goto && "
            "goto-instrument --dfcc main --apply-loop-contracts a.goto b.goto && "
            f"{' '.join(map(str, checkers.CBMC))} --unwind 2 b.goto"
        )
        return {"language": "c", "bug": name, **checkers.run(["bash", "-c", script], folder)}


def rust(name, source):
    """Checks one Rust decoder with Kani."""
    source = source[: source.index("const MAX: usize")]
    decoder, spec = source.split("mod spec {")
    decoder = once(r"^( +while [^{\n]*?)\s*\{$", lambda m: KANI_RULE + m[1] + " {" + KANI_STEP, decoder)
    spec = once(r"^( +)up_to\(", r"\1super::again(", spec, 2)
    spec = once(r"^    fn up_to\(", "    pub fn up_to(", spec)
    # Kani puts its rules in attributes on the loop, which Rust doesn't allow yet without these.
    features = "#![feature(stmt_expr_attributes)]\n#![feature(proc_macro_hygiene)]\n"
    with tempfile.TemporaryDirectory() as folder:
        whole = features + decoder + "mod spec {" + spec + (HERE / "every_size.rs").read_text()
        pathlib.Path(folder, "d.rs").write_text(whole)
        command = ["kani", "d.rs", "-Z", "loop-contracts", "-Z", "unstable-options", "--harness", "every_size"]
        # Room for 2^10 objects in memory. Kani's 2^16 takes over 16 GB with a loop rule, and if there were more than
        # 2^10, CBMC would stop with an error.
        command += ["--cbmc-args", "--object-bits", "10"]
        return {"language": "rust", "bug": name, **checkers.run(command, folder)}


def main():
    jobs = int(sys.argv[1]) if sys.argv[1:] else 4
    only = sys.argv[2] if sys.argv[2:] else ""
    every = checkers.sources()
    work = [(check, n, s) for check, language in ((c, "c"), (rust, "rust")) for n, s in every[language].items()]
    # The decoder without a bug first, one at a time, as its time is the one we give.
    first = [job for job in work if job[1] == "no bug"]
    done = []

    def show(got):
        done.append(got)
        print(f"{len(done)}/{len(work)}", got["language"], got["bug"], got["found"], got["seconds"], "s", flush=True)
        if only or got["found"] is None:
            print("   ", got["how"], flush=True)

    for check, name, source in first:
        if only in name:
            show(check(name, source))
    with ThreadPoolExecutor(jobs) as pool:
        rest = [job for job in work if job[1] != "no bug" and only in job[1]]
        for got in pool.map(lambda job: job[0](job[1], job[2]), rest):
            show(got)
    if only:
        return
    out = checkers.BUGS / "results/every_size.json"
    out.write_text(json.dumps({"cbmc": "6.11.0", "kani": "0.68.0", "results": done}, indent=1) + "\n")
    print("wrote", out.relative_to(checkers.RESEARCH.parent))


if __name__ == "__main__":
    os.environ["PATH"] = f"{checkers.KANI / 'bin'}:{os.environ.get('PATH', '')}"
    main()
