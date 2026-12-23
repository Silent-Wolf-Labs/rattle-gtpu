"""A copy of this repository's Bazel workspace in research/out/compare, for building Rattle code that isn't the real
one: the decoder with a bug or a rewrite in it, or research/speed's timing program. Its cache stays between runs."""

import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / "research/out/compare"


def prepare(decoder):
    """Copies the workspace, with DECODER as the text of gtpu/src/decoder.rt."""
    shutil.rmtree(WORK / "gtpu", ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    for name in (".bazelrc", ".bazelversion", "MODULE.bazel", "MODULE.bazel.lock", "user.bazelrc"):
        shutil.copy(ROOT / name, WORK / name)
    shutil.copytree(ROOT / "gtpu", WORK / "gtpu")
    (WORK / "gtpu/src/decoder.rt").write_text(decoder)
    return WORK


def bazel(*command):
    """Runs Bazel in the copy, with the recorded proofs of Rattle's own library."""
    return subprocess.run(
        ["bazel", *command, "--define", "checked=take", "--curses=no", "--color=no"], cwd=WORK, capture_output=True
    )


def refused(log):
    """Whether a failed build failed because a proof, or the compiler, refused the decoder: not for any other reason.
    Rattle reports either as an error that points into gtpu's own source or proofs."""
    return bool(re.search(r"^error: [^\n]*\n *--> gtpu/(src|proofs)/", log, re.M))
