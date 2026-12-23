"""Tries each bug in Rattle: does its compiler, with the proofs, refuse to build it?

usage: prove.py OUT CONTAINER=WORKSPACE...   Writes OUT. Each CONTAINER is a running container with Bazel, and
WORKSPACE the folder, on this machine, of the copy of this repository that it builds. The bugs are tried in parallel,
one per container at a time. A bug that the quick build accepts gets the full build too.
"""

import json
import os
import queue
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import mutants

DECODER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../gtpu/src/decoder.rt")
HEAD, CODE = mutants.rattle(DECODER)
# The containers that aren't building anything now, each with its workspace.
FREE = queue.Queue()
for pair in sys.argv[2:]:
    FREE.put(pair.split("="))


def bazel(box, verb, target):
    """Runs Bazel in a container, with the recorded proofs of Rattle's own library. Gives its status and output."""
    command = ["podman", "exec", box, "bazel", verb, "--curses=no", "--color=no", "--jobs=3"]
    done = subprocess.run([*command, "--define", "checked=take", target], capture_output=True, text=True, timeout=200)
    return done.returncode, done.stdout + done.stderr


def attempt(job):
    """Builds the decoder with one bug, or none, in a free container. Gives whether it was refused, and why."""
    name, text = job
    box, work = FREE.get()
    try:
        with open(f"{work}/gtpu/src/decoder.rt", "w") as f:
            f.write(HEAD + text)
        start = time.time()
        status, log = bazel(box, "run", "//gtpu:gtpu.dev")
        took = time.time() - start
        # It must have built and passed its tests, or stopped with an error of its own: not, say, a broken container.
        assert (status == 0 and "passes its trial" in log) or re.search(r"^error: ", log, re.M), log[-2000:]
        if status == 0:
            status, log = bazel(box, "build", "//gtpu")
        errors = [line[:200] for line in log.splitlines() if line.startswith("error")]
        return {"bug": name, "refused": status != 0, "seconds": round(took, 1), "message": errors[:4]}
    finally:
        FREE.put((box, work))


def main():
    with ThreadPoolExecutor(len(sys.argv) - 2) as pool:
        out = list(pool.map(attempt, [("no bug", CODE), *mutants.mutants(CODE)]))
    with open(sys.argv[1], "w") as f:
        json.dump(out, f, indent=1)
    print(len(out), sum(x["refused"] for x in out))


main()
