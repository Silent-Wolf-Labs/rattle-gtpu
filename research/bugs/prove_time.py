"""Times the full build of the decoder and encoder in Rattle, which proves them: the whole command, from a clean start
and after an edit. Both use the recorded proofs of Rattle's own library, which a clean build has to load.

usage: prove_time.py   Takes about four minutes. Run it with nothing else running. Writes results/prove_time.json: the
seconds that each build took, on every core and on one. One core is for comparing with CBMC and Kani, which solve on
one. The builds are of research/workspace.py's copy, so user.bazelrc must be set up.
"""

import json
import pathlib
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import workspace

CODE = (workspace.ROOT / "gtpu/src/decoder.rt").read_text()
CLEAN, EDITS = 3, 5


def run(prefix, *command):
    """Runs Bazel in the copy, with PREFIX before the command. Gives the seconds that it took, and what it said."""
    start = time.monotonic()
    done = subprocess.run([*prefix, "bazel", *command], cwd=workspace.WORK, capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr[-2000:])
    return round(time.monotonic() - start, 1), done.stderr


def build(prefix):
    """Builds, and so proves, //gtpu. Gives the seconds that it took."""
    seconds, said = run(prefix, "build", "--define", "checked=take", "--color=no", "--curses=no", "//gtpu")
    # Its contracts, its theorem and its typing are a step each. Fewer steps than that didn't prove it afresh.
    steps = re.search(r"(\d+) linux-sandbox", said)
    assert steps and int(steps[1]) >= 3, said
    return seconds


def main():
    out = {}
    for name, prefix in (("every core", []), ("one core", ["taskset", "-c", "8"])):
        workspace.prepare(CODE)
        # Bazel's server keeps the cores that it started with.
        run([], "shutdown")
        out[name] = {"clean": [], "edit": []}
        for _ in range(CLEAN):
            run(prefix, "clean")
            out[name]["clean"].append(build(prefix))
        for i in range(EDITS):
            # Any edit makes Rattle prove the crate again, even a comment. The time makes it one that it hasn't seen.
            workspace.prepare(f"{CODE}\n// Edit {i} at {time.time()}.\n")
            out[name]["edit"].append(build(prefix))
        print(name, out[name], flush=True)
    run([], "shutdown")
    (HERE / "results/prove_time.json").write_text(json.dumps(out, indent=1) + "\n")


main()
