"""Tries each bug in C and Rust: do the compiler, the tests, or a fuzzer catch it? Runs in the container.

usage: test_and_fuzz.py NAME SECONDS   Writes /out/NAME.json. Each fuzzer runs for SECONDS. With NAME `baseline`, it
tries only the decoders without a bug and the one bug that deletes the empty-extension check, as a quick check of the
set-up.

For each bug it records, in this order, whether:
  compiler     the compiler refuses it, or warns, with warnings as errors
  tests        the program that checks the test packets in vectors.txt fails (harness.c -DVECTORS)
  fuzz         libFuzzer with the sanitizers finds a crash or hang (harness.c MODE 1)
  round trip   it also finds a packet that doesn't decode back to what was encoded (MODE 2)
  real         it also finds an input where it differs from the decoder without a bug (MODE 3)
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import mutants

DECODER, DECODERS, SECONDS = "/gtpu/gtpu/src/decoder.rt", "/gtpu/research/decoders", int(sys.argv[2])
SAN = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
# What -fsanitize=fuzzer adds to C, for Rust: libFuzzer needs it to see which branches an input reached.
COVERAGE = [
    "-Cpasses=sancov-module",
    *(
        f"-Cllvm-args=-sanitizer-coverage-{x}"
        for x in ("level=4", "inline-8bit-counters", "pc-table", "trace-compares")
    ),
]
RUSTC = ["rustc", "--edition=2024", "-Dwarnings", "-Cpanic=abort", "-Cdebug-assertions", "-Ccodegen-units=1"]
FUZZ_MODES = ((1, "fuzz"), (2, "round trip"), (3, "real"))
# The lines of a fuzzer's report that say what it found.
FOUND = ("FOUND", "ERROR:", "runtime error", "panicked", "timeout")


def run(*command, **more):
    """Runs a command, and gives its result with its output as text."""
    return subprocess.run(command, capture_output=True, text=True, errors="replace", **more)


def need(made):
    """Stops if a step that must work, such as a build of the bug-free parts, didn't."""
    assert made.returncode == 0, made.stderr[-1500:]


def build_c(d, code, got):
    """Builds the C decoder twice: for the tests (t.o) and for the fuzzer (f.o). Gives the first compile, which has
    warnings as errors, the extra link flags, and whether the bug could be built at all."""
    src = f"{d}/d.c"
    with open(src, "w") as f:
        f.write(code)
    first = run(
        "clang", "-std=c17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{DECODERS}", "-c", src, "-o", f"{d}/plain.o"
    )
    got["compiler"] = first.returncode != 0
    # A warning is a catch, but the bug is still built without warnings, to see what the rest would say.
    test = run("clang", "-std=c17", "-g", "-O1", "-w", *SAN, f"-I{DECODERS}", "-c", src, "-o", f"{d}/t.o")
    if test.returncode:
        return first, SAN, False
    flags = ["-std=c17", "-g", "-O1", "-w", *SAN, "-fsanitize=fuzzer-no-link"]
    need(run("clang", *flags, f"-I{DECODERS}", "-c", src, "-o", f"{d}/f.o"))
    return first, SAN, True


def build_rust(d, code, got):
    """The same for the Rust decoder. Rust's checks for overflow (debug assertions) take the place of C's sanitizers."""
    src = f"{d}/d.rs"
    with open(src, "w") as f:
        f.write(code)
    first = run(*RUSTC, "--emit=obj", src, "-o", f"{d}/t.o")
    got["compiler"] = first.returncode != 0
    if first.returncode:
        # Refused with warnings as errors: tries again without, as for C.
        without_warnings = [x for x in RUSTC if x != "-Dwarnings"]
        library = run(*without_warnings, "--cap-lints=allow", "--crate-type=staticlib", src, "-o", f"{d}/libt.a")
    else:
        library = run(*RUSTC, src, "-o", f"{d}/libt.a")
    if library.returncode:
        return first, [], False
    shutil.move(f"{d}/libt.a", f"{d}/t.o")
    need(run(*RUSTC, "--cap-lints=allow", "-Copt-level=2", *COVERAGE, src, "-o", f"{d}/f.o"))
    return first, [], True


def fuzz(d, link, mode, key, got):
    """Builds harness.c in this mode with the decoder, and fuzzes it for SECONDS, from the test packets."""
    program = f"{d}/fuzz{mode}"
    flags = ["-w", "-O1", *link, "-fsanitize=fuzzer", f"-DMODE={mode}", f"-I{DECODERS}"]
    need(run("clang", *flags, "harness.c", "/tmp/ref.o", f"{d}/f.a", "-o", program))
    corpus = f"{d}/c{mode}"
    shutil.copytree(f"{d}/seeds", corpus)
    options = ["-seed=1", f"-max_total_time={SECONDS}", "-timeout=2", "-max_len=300", f"-artifact_prefix={d}/"]
    done = run(program, *options, corpus, timeout=SECONDS + 60)
    got[key] = done.returncode != 0
    if done.returncode:
        said = (line[:140] for line in done.stderr.splitlines() if any(w in line for w in FOUND))
        got[key + " how"] = next(said, done.stderr[-200:])


def attempt(language, name, code):
    """Tries one bug, or none, in one language. Gives what caught it, stage by stage."""
    d = f"/tmp/{language}/{abs(hash(name))}"
    os.makedirs(d + "/seeds")
    got = {"language": language, "bug": name}
    first, link, built = (build_c if language == "c" else build_rust)(d, code, got)
    if not built:
        return got | {"message": first.stderr[:300], "built": False}
    os.rename(f"{d}/t.o", f"{d}/t.a")
    os.rename(f"{d}/f.o", f"{d}/f.a")
    if first.returncode:
        got["message"] = first.stderr[:300]

    # The test packets.
    need(run("clang", "-w", "-O1", *link, "-DVECTORS", f"-I{DECODERS}", "harness.c", f"{d}/t.a", "-o", f"{d}/test"))
    try:
        got["tests"] = run(f"{d}/test", "vectors.txt", timeout=5).returncode != 0
    except subprocess.TimeoutExpired:
        got["tests"] = True

    # The fuzzers start from the test packets.
    with open("vectors.txt") as vectors:
        for i, line in enumerate(vectors):
            packet = line.split()[1]
            with open(f"{d}/seeds/{i}", "wb") as f:
                f.write(b"" if packet == "-" else bytes.fromhex(packet))
    for mode, key in FUZZ_MODES:
        fuzz(d, link, mode, key, got)
    shutil.rmtree(d)
    return got


def main():
    # The decoder without a bug, which MODE 3 compares with.
    need(
        run(
            "clang",
            "-std=c17",
            "-O2",
            "-DNAME=run_reference",
            f"-I{DECODERS}",
            "-c",
            f"{DECODERS}/decoder.c",
            "-o",
            "/tmp/ref.o",
        )
    )
    jobs = []
    before, code, after = mutants.c(f"{DECODERS}/decoder.c")
    jobs += [("c", n, before + k + after) for n, k in [("no bug", code), *mutants.mutants(code)]]
    before, code = mutants.rust(DECODER)
    jobs += [("rust", n, before + k) for n, k in [("no bug", code), *mutants.mutants(code)]]
    if sys.argv[1] == "baseline":
        jobs = [j for j in jobs if j[1] == "no bug" or "deleted: emptyext" in j[1]]
    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(lambda job: attempt(*job), jobs))
    with open(f"/out/{sys.argv[1]}.json", "w") as f:
        json.dump(results, f, indent=1)


main()
