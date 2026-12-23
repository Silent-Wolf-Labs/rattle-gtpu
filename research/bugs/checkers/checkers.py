#!/usr/bin/env python3
"""Gives each of the 95 bugs to a model checker: CBMC for the C decoder, Kani for the Rust one. Each is asked twice:
whether the decoder is safe (no out-of-bounds read, overflow, panic or endless loop), and whether it also gives what
the spec says (spec.c, spec.rs). Both look at every input of up to MAX bytes, but none longer.
usage: research/bugs/checkers/checkers.py [JOBS]   Needs Kani 0.68.0, which brings CBMC 6.11.0.
Writes research/bugs/results/checkers.json."""

import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
BUGS = HERE.parent
RESEARCH = BUGS.parent
sys.path.insert(0, str(BUGS))
import mutants

MAX = 24
SECONDS = 900
KANI = pathlib.Path.home() / ".kani/kani-0.68.0"
# CBMC's checks for safety. --unwinding-assertions makes it an error, not a silent pass, if a loop could run longer
# than it looked.
CBMC = [
    KANI / "bin/cbmc",
    "--bounds-check",
    "--pointer-check",
    "--pointer-overflow-check",
    "--signed-overflow-check",
    "--conversion-check",
    "--unwinding-assertions",
]
# Each check: the flag that cbmc.c takes, and the name of the proof harness in spec.rs.
CHECKS = {"safety": ("-DSAFETY", "safety"), "spec": ("-DSPEC", "against_spec")}


def run(command, folder):
    """found: True, False, or None if it didn't build. A check that runs out of time finds nothing, and says so."""
    began = time.monotonic()
    # Its own process group, so that running out of time stops Kani's CBMC too, and not only Kani.
    checker = subprocess.Popen(
        [str(x) for x in command],
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    try:
        said, _ = checker.communicate(timeout=SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(checker.pid, signal.SIGKILL)
        checker.communicate()
        return {"found": False, "gave up": True, "how": f"gave up after {SECONDS} s", "seconds": SECONDS}
    seconds = round(time.monotonic() - began, 1)
    # What it said is recorded, so leave out whose computer this is.
    said = said.replace(str(pathlib.Path.home()), "~")
    if re.search(r"^VERIFICATION(:-)? SUCCESSFUL", said, re.M):
        return {"found": False, "gave up": False, "how": "", "seconds": seconds}
    failed = re.findall(r"^\[[^\]]+\] (?:line \d+ )?(.*): FAILURE$", said, re.M) + re.findall(
        r"^Failed Checks: (.*)$", said, re.M
    )
    if failed:
        return {"found": True, "gave up": False, "how": "; ".join(dict.fromkeys(failed))[:300], "seconds": seconds}
    return {"found": None, "gave up": False, "how": "didn't build: " + said[-300:], "seconds": seconds}


def c(name, source, only=None):
    """Checks one C decoder with CBMC, both checks or only the one named. Gives what each found."""
    with tempfile.TemporaryDirectory() as folder:
        pathlib.Path(folder, "d.c").write_text(source)
        got = {"language": "c", "bug": name}
        for check, (flag, _) in CHECKS.items():
            if only in (None, check):
                got[check] = run(
                    [
                        *CBMC,
                        "--unwind",
                        str(MAX + 2),
                        f"-DMAX={MAX}",
                        f"-I{RESEARCH / 'decoders'}",
                        flag,
                        HERE / "cbmc.c",
                        "d.c",
                        HERE / "spec.c",
                    ],
                    folder,
                )
        return got


def rust(name, source, only=None):
    """Checks one Rust decoder with Kani, both checks or only the one named. Gives what each found."""
    with tempfile.TemporaryDirectory() as folder:
        pathlib.Path(folder, "d.rs").write_text(source)
        got = {"language": "rust", "bug": name}
        for check, (_, harness) in CHECKS.items():
            if only in (None, check):
                got[check] = run(["kani", "d.rs", "--harness", harness], folder)
        return got


def sources():
    """For each language: {bug: the whole source to check}, with "no bug" for the decoder as it is."""
    spec = (HERE / "spec.rs").read_text().replace("const MAX: usize = 24;", f"const MAX: usize = {MAX};")
    spec = spec.replace("kani::unwind(27)", f"kani::unwind({MAX + 3})")
    a, code, z = mutants.c(RESEARCH / "decoders/decoder.c")
    c_ = {n: a + k + z for n, k in [("no bug", code), *mutants.mutants(code)]}
    head, code = mutants.rust(RESEARCH.parent / "gtpu/src/decoder.rt")
    head = head.replace('#![crate_type = "staticlib"]\n', "")
    rust_ = {n: head + k + "\n" + spec for n, k in [("no bug", code), *mutants.mutants(code)]}
    return {"c": c_, "rust": rust_}


def installed():
    """Whether Kani 0.68.0, and the CBMC that comes with it, are installed."""
    return (KANI / "bin/cbmc").is_file() and bool(shutil.which("kani"))


def main():
    jobs = int(sys.argv[1]) if sys.argv[1:] else 8
    every = sources()
    work = [(c, n, s) for n, s in every["c"].items()] + [(rust, n, s) for n, s in every["rust"].items()]
    done = []
    with ThreadPoolExecutor(jobs) as pool:
        for got in pool.map(lambda job: job[0](job[1], job[2]), work):
            done.append(got)
            print(
                f"{len(done)}/{len(work)} {got['language']} {got['bug']}: safety {got['safety']['found']}, "
                f"spec {got['spec']['found']}",
                flush=True,
            )
    out = BUGS / "results/checkers.json"
    out.write_text(json.dumps({"max bytes": MAX, "cbmc": "6.11.0", "kani": "0.68.0", "results": done}, indent=1) + "\n")
    print("wrote", out.relative_to(RESEARCH.parent))


if __name__ == "__main__":
    os.environ.setdefault("PATH", "")
    os.environ["PATH"] = f"{KANI / 'bin'}:{os.environ['PATH']}"
    main()
