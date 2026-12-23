#!/usr/bin/env python3
"""Puts the same decoder in C, Rust and Rattle through the same tests, side by side.
usage: compare.py [TEST...]   for example `compare.py 3`, or nothing for all of them

Tests 1 to 5 build each decoder with a bug, or none, and run it. Test 6 gives test 5's bug to a model checker: CBMC for
C, Kani for Rust. Test 7 times the three decoders now. Everything is built and run now, except the last part, which says
so. Needs gcc (or clang), rustc, Bazelisk as `bazel`, and the repository root after its `tests/ci.sh results`; test 6
also needs Kani 0.68.0, and is skipped without it. SPEED_ROUNDS sets how many rounds test 7 times, 15 by default."""

import json
import os
import pathlib
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
GTPU = HERE.parent
DECODER = GTPU / "gtpu/src/decoder.rt"
DECODERS = HERE / "decoders"
# What the same-bugs diagram says about each test that has a bug, by its number.
DIAGRAM = {
    test["test"]: test for test in json.loads((GTPU / "demo/diagrams/compare-1-same-bugs.json").read_text())["tests"]
}
os.chdir(HERE / "bugs")
sys.path.insert(0, ".")
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "bugs/checkers"))
import checkers
import mutants
import results
import workspace as copy

WIDTH, SECONDS = 27, 2
CHECKERS = "Add a model checker to C and Rust: test 5's bug again"
SPEED = "Speed: the same decoder, timed now"
SPEED_ROUNDS = int(os.environ.get("SPEED_ROUNDS", 15))
# What must hold: each correct decoder is right, Rattle refuses each bug, and the diagram shows what happens here.
FAILURES = []
GREEN, RED, YELLOW, BOLD, PLAIN = (
    ("\033[32m", "\033[31m", "\033[33m", "\033[1m", "\033[0m") if sys.stdout.isatty() else [""] * 5
)
with open("vectors.txt") as f:
    VECTORS = sum(1 for _ in f)
GOOD = bytes.fromhex("34ff000d123456780000008501100900") + b"hello"
EMPTY = bytes.fromhex("34ff0008123456780000008500000000")
LONG = bytes.fromhex("34ff0008123456780000008502100900")
REFLECTIVE = bytes.fromhex("34ff000d123456780000008501004900") + b"hello"

# title, what is done, the packet, the right answer, the bug (None for the real code)
TESTS = [
    (
        "An ordinary 5G packet",
        "Tunnel 305419896, up, flow 9, 5 bytes of data.",
        GOOD,
        "tunnel=305419896 up flow=9 length=5",
        None,
    ),
    ("A hostile packet", "Its extension says that its length is 0.", EMPTY, "error: empty extension", None),
    (
        "Delete the check for length 0, and send that packet",
        "The same three lines are deleted from each.",
        EMPTY,
        "error: empty extension",
        "check 6 deleted: emptyextension",
    ),
    (
        "Delete the check that an extension fits",
        "Then send one that says it is longer than the packet.",
        LONG,
        "error: truncated",
        "check 7 deleted: truncated",
    ),
    (
        "Change one number: 64 to 65",
        "It separates the flow from the flag next to it. Send flow 9 with that flag on.",
        REFLECTIVE,
        "tunnel=305419896 down flow=9 length=5",
        "number 33: 64 to 65",
    ),
]


def call(*command, **more):
    """Runs a command, and gives its result with its output as bytes."""
    return subprocess.run([str(x) for x in command], capture_output=True, **more)


def code(language, bug):
    """The whole source, with the bug if there is one."""
    before, body, *after = {
        "c": lambda: mutants.c(DECODERS / "decoder.c"),
        "rust": lambda: mutants.rust(DECODER),
        "rattle": lambda: mutants.rattle(DECODER),
    }[language]()
    if bug:
        body = dict(mutants.mutants(body))[bug]
    return before + body + "".join(after)


def build(language, bug, folder):
    """Builds with warnings as errors. Gives what the compiler said, or None if it was satisfied."""
    source = folder / ("d.c" if language == "c" else "d.rs")
    source.write_text(code(language, bug))
    if language == "c":
        made = call(
            "gcc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{DECODERS}", "-c", source, "-o", folder / "d.a"
        )
    else:
        made = call("rustc", "--edition=2024", "-O", "-Dwarnings", "-Cpanic=abort", source, "-o", folder / "d.a")
    if made.returncode:
        return made.stderr.decode()
    for name, main in (("one", ["decode_one_packet.c"]), ("tests", ["-w", "-DVECTORS", "harness.c"])):
        linked = call("gcc", "-O2", f"-I{DECODERS}", *main, folder / "d.a", "-o", folder / name)
        if linked.returncode:
            sys.exit(linked.stderr.decode())
    return None


def answer(command, packet):
    """What a program makes of the packet: its words, and whether it got that far."""
    try:
        done = call(*command, input=packet, timeout=SECONDS)
    except subprocess.TimeoutExpired:
        return f"HANGS: still running after {SECONDS} s, so it was stopped", False
    said = done.stderr.decode(errors="replace")
    if "panicked" in said:
        return "CRASHES: " + re.search(r"panicked at [^\n]*\n([^:\n]*)", said)[1], False
    if done.returncode < 0:
        return f"CRASHES: signal {-done.returncode}", False
    if command[0] == GTPU / "build/bin/programs/decode/gtpudecode":
        return said.strip() + ("" if done.returncode else f" length={len(done.stdout)}"), True
    got = done.stdout.decode().strip()
    length = re.search(r"length=(\d+)", got)
    if length and int(length[1]) > len(packet):
        return f"says that a {len(packet)}-byte packet has {int(length[1]):,} bytes of data", True
    return got, True


def ordinary(language, test, folder):
    """Runs one test in C or Rust: builds the decoder, gives it the packet, and with a bug, runs the test packets too.
    Gives the lines of its column."""
    _, _, packet, right, bug = test
    said = build(language, bug, folder)
    if said is not None:
        return [(GREEN, "The compiler refuses it")]
    lines = [(PLAIN, "Compiles, no warnings")] if bug else []
    got, finished = answer([folder / "one"], packet)
    if not bug and got != right:
        FAILURES.append(f"{language} without a bug said {got!r}, not {right!r}")
    if got == right:
        lines.append((GREEN, got))
    elif finished:
        lines.append((RED, "WRONG: " + got))
    else:
        lines.append((RED, got))
    if bug:
        try:
            passed = call(folder / "tests", "vectors.txt", timeout=SECONDS).returncode == 0
        except subprocess.TimeoutExpired:
            passed = False
        lines.append((RED, f"All {VECTORS} tests pass") if passed else (YELLOW, f"Our {VECTORS} tests catch it"))
    return lines


def rattle(test):
    """Runs one test in Rattle. Without a bug, it decodes the packet. With one, it says whether the build refused it."""
    _, _, packet, right, bug = test
    if not bug:
        got, _ = answer([GTPU / "build/bin/programs/decode/gtpudecode"], packet)
        if got != right:
            FAILURES.append(f"rattle said {got!r}, not {right!r}")
        return [(GREEN if got == right else RED, got)]
    copy.prepare(code("rattle", bug))
    made = copy.bazel("run", "//gtpu:gtpu.dev")
    log = (made.stdout + made.stderr).decode()
    if made.returncode == 0:
        FAILURES.append(f"rattle accepted the bug {bug!r}")
        return [(RED, "Accepted")]
    # Anything else that stops the build, such as a missing toolchain, isn't a refusal.
    if not copy.refused(log):
        raise RuntimeError(log[-2000:])
    return [(GREEN, "DOESN'T BUILD"), (GREEN, "The proof fails, so there is nothing to run")]


def as_drawn(lines):
    """What a column of a test with a bug says, in the words of the same-bugs diagram: a headline and a detail."""
    said = [text for _, text in lines]
    if "The proof fails, so there is nothing to run" in said:
        return ["Won't build", "The proof fails"]
    wrong = any(text.startswith(("WRONG", "HANGS", "CRASHES")) for text in said)
    if wrong and f"Our {VECTORS} tests catch it" in said:
        return ["Tests stop it", "It builds, then a test fails"]
    if wrong and f"All {VECTORS} tests pass" in said:
        return ["Nothing stops it", f"It builds, and all {VECTORS} tests pass"]
    return said


def table(columns):
    """Prints three lists of (color, text) next to each other."""
    wrapped = [
        [(color, line) for color, text in column for line in textwrap.wrap(text, WIDTH) or [""]] for column in columns
    ]
    for i in range(max(map(len, wrapped))):
        cells = [column[i] if i < len(column) else (PLAIN, "") for column in wrapped]
        print("  " + " │ ".join(f"{color}{text:<{WIDTH}}{PLAIN}" for color, text in cells).rstrip())


def heading():
    """Prints the three languages' names over their columns."""
    print("  " + " │ ".join(f"{BOLD}{name:<{WIDTH}}{PLAIN}" for name in ("C", "Rust", "Rattle")))
    print("  " + "─┼─".join("─" * WIDTH for _ in range(3)))


def recorded():
    """Counts the full experiment, which takes too long to run here."""
    rattle_ = results.rattle_bugs()
    print(f"\n{BOLD}All {rattle_['total']} bugs{PLAIN}  (recorded earlier, not run now)")
    heading()
    cells = []
    for language in ("c", "rust"):
        b = results.bugs(language)
        k = results.every_size(language)
        cells.append(
            [
                (PLAIN, f"Compiler alone: {b['compiler']} of {b['total']}"),
                (YELLOW, f"With tests and fuzzing: {b['caught']} of {b['total']}"),
                (
                    GREEN,
                    f"With {'CBMC' if language == 'c' else 'Kani'} and the spec: "
                    f"{k['found'] + b['total'] - k['built']} of {b['total']}, any size",
                ),
            ]
        )
    cells.append(
        [
            (GREEN, f"Won't build: {rattle_['refused']} of {rattle_['total']}"),
            (PLAIN, f"{rattle_['proofs']} by a proof, {rattle_['types']} by the type check"),
        ]
    )
    table(cells)


def checker_test():
    """Test 6: gives test 5's bug to research/bugs/checkers' model checkers, and to Rattle's proofs, side by side."""
    bug = TESTS[4][4]
    print(
        f"\n{BOLD}6. {CHECKERS}{PLAIN}\n"
        "   C and Rust missed it with tests and fuzzing. A model checker tries every input up to "
        f"{checkers.MAX} bytes: first for crashes alone, then against the spec, written again in C and Rust."
    )
    if not checkers.installed():
        print(
            f"   {YELLOW}Skipped: Kani 0.68.0 isn't installed. cargo install --locked kani-verifier --version 0.68.0, "
            f"then cargo kani setup{PLAIN}"
        )
        return
    heading()
    every = checkers.sources()
    with ThreadPoolExecutor(3) as pool:
        c_, rust_ = pool.submit(checkers.c, bug, every["c"][bug]), pool.submit(checkers.rust, bug, every["rust"][bug])
        rattle_ = pool.submit(rattle, TESTS[4])
    cells = []
    for got, tool, language in ((c_.result(), "CBMC", "C"), (rust_.result(), "Kani", "Rust")):
        safety, spec = got["safety"], got["spec"]
        cells.append(
            [
                (YELLOW, f"Added: {tool}, a harness"),
                (YELLOW, f"and the spec again, in {language}"),
                (PLAIN, ""),
                (GREEN if safety["found"] else RED, f"Crashes only: {said(safety)} ({safety['seconds']:.0f} s)"),
                (GREEN if spec["found"] else RED, f"With the spec: {said(spec)} ({spec['seconds']:.0f} s)"),
                (PLAIN, ""),
                (YELLOW, f"Packets up to {checkers.MAX} bytes, or"),
                (YELLOW, "any size with a loop rule"),
                (YELLOW, "Run separately, if chosen"),
            ]
        )
        if not got["spec"]["found"]:
            FAILURES.append(f"{tool} with the spec missed {bug!r}")
    refused = rattle_.result()[0]
    cells.append(
        [
            (GREEN, "Added: nothing. The spec"),
            (GREEN, "is part of the code"),
            (PLAIN, ""),
            refused,
            (GREEN, "(the proof fails)"),
            (PLAIN, ""),
            (GREEN, "Packets of any size, with"),
            (GREEN, "a loop rule"),
            (GREEN, "Part of every build"),
        ]
    )
    table(cells)


# Test 7. The timing programs are research/speed's, without the libraries that only the full study times.
CELLS = [
    ("dec", "4g", "mixed", "Decode 4G"),
    ("dec", "5g", "mixed", "Decode 5G"),
    ("send", "5g", "voice", "Transmit 5G"),
]


def said(check):
    """What a model checker's check found, in a word."""
    return "FOUND" if check["found"] else "missed"


def speed_programs(folder):
    """Builds the three timing programs. Gives their paths, and the C compiler that was used."""
    # With clang and lld, C is built as research/speed/build.sh built it for the recorded study. These flags move the
    # decoder in memory, and so change C's time by up to 1 ns: without them, the live and recorded times differ.
    compiler = "clang" if shutil.which("clang") else "gcc"
    flags = ["-O3", "-march=x86-64-v3"]
    if compiler == "clang" and shutil.which("ld.lld"):
        flags += ["-flto", "-fuse-ld=lld", "-ffunction-sections", "-Wl,--gc-sections"]
        compiler = "clang and lld, as recorded"
    programs = {"c": folder / "c", "rust": folder / "rust"}
    for made in (
        call(compiler.split()[0], *flags, "-w", "../speed/bench.c", "-o", programs["c"]),
        call(
            "rustc",
            "--edition=2024",
            "-Copt-level=3",
            "-Clto=fat",
            "-Ccodegen-units=1",
            "-Cpanic=abort",
            "-Ctarget-cpu=x86-64-v3",
            "../speed/rust/src/main.rs",
            "-o",
            programs["rust"],
        ),
    ):
        if made.returncode:
            sys.exit(made.stderr.decode())
    work = copy.prepare(code("rattle", None))
    (work / "speed/src").mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "speed/rattle/src/main.rt", work / "speed/src/main.rt")
    (work / "speed/BUILD.bazel").write_text(
        'load("@rattle//bazel:rules.bzl", "rattle_binary")\n'
        'rattle_binary(name = "speed", o3 = True, proved = False, '
        'deps = ["//gtpu", "@rattle//library/std"])\n'
    )
    made = copy.bazel("build", "//speed")
    if made.returncode:
        sys.exit(made.stderr.decode()[-2000:])
    programs["rattle"] = work / "build/bin/speed/speed"
    return programs, compiler


def in_ns(work, ns):
    """A time in ns: whole ns for a transmit, which takes thousands, and to 0.1 ns for the rest."""
    return f"{ns:,.0f} ns" if work == "send" else f"{ns:.1f} ns"


def interval(ratios):
    """The median of the ratios, and where 95% of its bootstrap falls."""
    r = random.Random(1)
    boot = sorted(statistics.median(r.choices(ratios, k=len(ratios))) for _ in range(2000))
    return statistics.median(ratios), boot[50], boot[1949]


def speed():
    """Times the three decoders in turn, on one core, with a new random alignment each round. Gives the table."""
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        programs, compiler = speed_programs(folder)
        call(sys.executable, "-I", HERE / "speed/traffic.py", folder, check=True)
        # Before timing them: the three must decode, and encode, the same traffic the same way.
        for work, kind in (("dec", "4g"), ("dec", "5g"), ("enc", "4g"), ("enc", "5g")):
            said = {
                language: call(program, folder / "mixed.bin", "same", kind, work, "dump", 0, 0, check=True).stdout
                for language, program in programs.items()
            }
            if len(set(said.values())) != 1:
                FAILURES.append(f"the three timing programs disagree on {work} {kind}")
        core = [] if not shutil.which("taskset") else ["taskset", "-c", str(max(os.sched_getaffinity(0)))]
        r, got = random.Random(7), {}
        runs = [(cell, language) for cell in CELLS for language in programs]
        for _ in range(SPEED_ROUNDS):
            shift, pad = r.randrange(64), r.randrange(64)
            r.shuffle(runs)
            for (work, kind, traffic, _), language in runs:
                done = call(
                    *core,
                    programs[language],
                    folder / f"{traffic}.bin",
                    "same",
                    kind,
                    work,
                    "time",
                    shift,
                    pad,
                    check=True,
                )
                times = [float(x) / (1000 if language == "rattle" else 1) for x in done.stdout.split()]
                got.setdefault((work, kind), {}).setdefault(language, []).append(statistics.median(times))
    columns = []
    for language in programs:
        column = []
        for work, kind, _, name in CELLS:
            mine = got[work, kind][language]
            column.append((PLAIN, f"{name}: {in_ns(work, statistics.median(mine))}"))
            if language != "rattle":
                column.append((PLAIN, ""))
            else:
                # How many times as long Rattle took as C and as Rust, round by round.
                ratios = {
                    other: interval([a / b for a, b in zip(mine, got[work, kind][other], strict=True)])
                    for other in ("c", "rust")
                }
                slowest = max(mid for mid, _, _ in ratios.values())
                versus = ", ".join(
                    f"{mid:.2f}x {'C' if other == 'c' else 'Rust'}" for other, (mid, _, _) in ratios.items()
                )
                column.append((GREEN if slowest < 1.1 else YELLOW, "  " + versus))
        columns.append(column)
    columns[0].append((PLAIN, f"(built with {compiler})"))
    return columns


def speed_test():
    """Test 7: times the three decoders now, and prints what the recorded study found next to it."""
    print(
        f"\n{BOLD}7. {SPEED}{PLAIN}\n   Median of {SPEED_ROUNDS} rounds on one core of this machine. Lower is faster; "
        "Rattle's column says how many times as long it took.\n"
        "   Transmit: encode a 5G packet, then transmit it over loopback, "
        "through Linux's network code back to this machine."
    )
    heading()
    table(speed())
    said = ", ".join(
        f"{name} "
        + " / ".join(f"{results.speed('dec', kind, language + ' same'):.1f}" for kind in ("4g", "5g"))
        + " ns"
        for name, language in (("C", "c"), ("Rust", "rust"), ("Rattle", "rattle"))
    )
    print(f"   Recorded earlier with clang, 25 rounds, decode 4G / 5G: {said}")


def main():
    """Runs the tests chosen on the command line, or all of them and the recorded totals."""
    for tool in ("gcc", "rustc", "bazel"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is missing")
    if not (GTPU / "build/bin/programs/decode/gtpudecode").is_file() or not (GTPU / "user.bazelrc").is_file():
        sys.exit(f"run tests/ci.sh results in {GTPU} first")
    if any(not x.isdigit() or not 1 <= int(x) <= len(TESTS) + 2 for x in sys.argv[1:]):
        sys.exit(__doc__)
    chosen = [int(x) for x in sys.argv[1:]] or range(1, len(TESTS) + 3)
    for number in chosen:
        if number == len(TESTS) + 1:
            checker_test()
            continue
        if number == len(TESTS) + 2:
            speed_test()
            continue
        test = TESTS[number - 1]
        print(f"\n{BOLD}{number}. {test[0]}{PLAIN}\n   {test[1]}")
        heading()
        with tempfile.TemporaryDirectory() as folder:
            places = {language: pathlib.Path(folder) / language for language in ("c", "rust")}
            for place in places.values():
                place.mkdir()
            with ThreadPoolExecutor(3) as pool:
                cells = [pool.submit(ordinary, language, test, place) for language, place in places.items()]
                cells.append(pool.submit(rattle, test))
            columns = [cell.result() for cell in cells]
            table(columns)
            for name, column in zip(("C", "Rust", "Rattle"), columns, strict=True):
                drawn = DIAGRAM[number][name] if test[4] else None
                if drawn and as_drawn(column) != drawn:
                    FAILURES.append(f"test {number}, {name}: got {as_drawn(column)}, but the diagram shows {drawn}")
    if not sys.argv[1:]:
        recorded()
    if FAILURES:
        sys.exit("\nFAILED:\n  " + "\n  ".join(FAILURES))


main()
