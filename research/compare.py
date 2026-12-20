#!/usr/bin/env python3
"""Puts the same decoder in C, Rust and Rattle through the same tests, side by side.
usage: compare.py [TEST...]   for example `compare.py 3`, or nothing for all of them

Everything in the table is built and run now, except the last part, which says so. Needs gcc, rustc, Bazelisk as `bazel`,
and the repository root after its `tests/ci.sh results`."""

import json, os, pathlib, re, shutil, statistics, subprocess, sys, tempfile, textwrap
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
GTPU = HERE.parent
LIB = GTPU / "gtpu/src/lib.rt"
os.chdir(HERE / "bugs")
sys.path.insert(0, ".")
import mutants

WIDTH, SECONDS = 27, 2
GREEN, RED, YELLOW, BOLD, PLAIN = ("\033[32m", "\033[31m", "\033[33m", "\033[1m", "\033[0m") if sys.stdout.isatty() else [""] * 5
VECTORS = sum(1 for _ in open("vectors.txt"))
GOOD = bytes.fromhex("34ff000d123456780000008501100900") + b"hello"
EMPTY = bytes.fromhex("34ff0008123456780000008500000000")
LONG = bytes.fromhex("34ff0008123456780000008502100900")
REFLECTIVE = bytes.fromhex("34ff000d123456780000008501004900") + b"hello"

# title, what is done, the packet, the right answer, the bug (None for the real code)
TESTS = [
    ("An ordinary 5G packet", "Tunnel 305419896, up, flow 9, 5 bytes of data.", GOOD, "tunnel=305419896 up flow=9 length=5", None),
    ("A hostile packet", "Its extension says that its length is 0.", EMPTY, "error: empty extension", None),
    ("Delete the check for length 0, and send that packet", "The same three lines are deleted from each.", EMPTY, "error: empty extension",
     "check 6 deleted: emptyextension"),
    ("Delete the check that an extension fits", "Then send one that says it is longer than the packet.", LONG, "error: truncated",
     "check 7 deleted: truncated"),
    ("Change one number: 64 to 65", "It separates the flow from the flag next to it. Send flow 9 with that flag on.", REFLECTIVE,
     "tunnel=305419896 down flow=9 length=5", "number 33: 64 to 65"),
]


def call(*command, **more):
    return subprocess.run([str(x) for x in command], capture_output=True, **more)


def code(language, bug):
    """The whole source, with the bug if there is one."""
    before, body, *after = {"c": lambda: mutants.c("decoder.c"), "rust": lambda: mutants.rust(LIB), "rattle": lambda: mutants.rattle(LIB)}[language]()
    if bug:
        body = dict(mutants.mutants(body))[bug]
    return before + body + "".join(after)


def build(language, bug, folder):
    """Builds with warnings as errors. Gives what the compiler said, or None if it was satisfied."""
    source = folder / ("d.c" if language == "c" else "d.rs")
    source.write_text(code(language, bug))
    if language == "c":
        made = call("gcc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", "-I.", "-c", source, "-o", folder / "d.a")
    else:
        made = call("rustc", "--edition=2024", "-O", "-Dwarnings", "-Cpanic=abort", source, "-o", folder / "d.a")
    if made.returncode:
        return made.stderr.decode()
    for name, main in (("one", ["../compare/one.c"]), ("tests", ["-w", "-DVECTORS", "harness.c"])):
        linked = call("gcc", "-O2", "-I.", *main, folder / "d.a", "-o", folder / name)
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
    if command[0] == GTPU / "build/bin/decode/gtpudecode":
        return said.strip() + ("" if done.returncode else f" length={len(done.stdout)}"), True
    got = done.stdout.decode().strip()
    length = re.search(r"length=(\d+)", got)
    if length and int(length[1]) > len(packet):
        return f"says that a {len(packet)}-byte packet has {int(length[1]):,} bytes of data", True
    return got, True


def ordinary(language, test, folder):
    _, _, packet, right, bug = test
    said = build(language, bug, folder)
    if said is not None:
        return [(GREEN, "The compiler refuses it")]
    lines = [(PLAIN, "Compiles, no warnings")] if bug else []
    got, finished = answer([folder / "one"], packet)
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
    _, _, packet, right, bug = test
    if not bug:
        got, _ = answer([GTPU / "build/bin/decode/gtpudecode"], packet)
        return [(GREEN if got == right else RED, got)]
    work = HERE / "out/compare"
    shutil.rmtree(work / "gtpu", ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    for name in (".bazelrc", ".bazelversion", "MODULE.bazel", "MODULE.bazel.lock", "user.bazelrc"):
        shutil.copy(GTPU / name, work / name)
    shutil.copytree(GTPU / "gtpu", work / "gtpu")
    (work / "gtpu/src/lib.rt").write_text(code("rattle", bug))
    made = call("bazel", "run", "--define", "checked=take", "--curses=no", "--color=no", "//gtpu:gtpu.dev", cwd=work)
    log = (made.stdout + made.stderr).decode()
    if made.returncode == 0:
        return [(RED, "Accepted")]
    # Anything else that stops the build, such as a missing toolchain, isn't a refusal.
    if not re.search(r"^error: [^\n]*\n *--> gtpu/(src|proofs)/", log, re.M):
        raise RuntimeError(log[-2000:])
    return [(GREEN, "DOESN'T BUILD"), (GREEN, "The proof fails, so there is nothing to run")]


def table(columns):
    """Prints three lists of (color, text) next to each other."""
    wrapped = [[(color, line) for color, text in column for line in textwrap.wrap(text, WIDTH)] for column in columns]
    for i in range(max(map(len, wrapped))):
        cells = [column[i] if i < len(column) else (PLAIN, "") for column in wrapped]
        print("  " + " │ ".join(f"{color}{text:<{WIDTH}}{PLAIN}" for color, text in cells).rstrip())


def heading():
    print("  " + " │ ".join(f"{BOLD}{name:<{WIDTH}}{PLAIN}" for name in ("C", "Rust", "Rattle")))
    print("  " + "─┼─".join("─" * WIDTH for _ in range(3)))


def recorded():
    """Counts the full experiment, which takes too long to run here."""
    every = json.load(open("../out/bugs/all.json"))
    proofs = [x for x in json.load(open("../out/bugs/rattle.json")) if x["bug"] != "no bug"]
    print(f"\n{BOLD}All {len(proofs)} bugs{PLAIN}  (recorded earlier, not run now)")
    heading()
    cells = []
    for language in ("c", "rust"):
        bugs = [x for x in every if x["language"] == language and x["bug"] != "no bug"]
        compiler = sum(x["compiler"] for x in bugs)
        caught = sum(any(x.get(k) for k in ("compiler", "tests", "fuzz", "round trip")) or not x.get("built", True) for x in bugs)
        cells.append([(PLAIN, f"Compiler alone: {compiler} of {len(bugs)}"),
                      (YELLOW, f"With tests and fuzzing: {caught} of {len(bugs)}")])
    cells.append([(GREEN, f"Proofs: {sum(x['refused'] for x in proofs)} of {len(proofs)}")])
    table(cells)
    speed = {tuple(key): times for *key, times in json.load(open("../out/speed.json"))}
    print(f"\n{BOLD}Time to decode a packet{PLAIN}  (recorded earlier, not run now)")
    heading()
    table([[(PLAIN, f"{name}: {statistics.median(speed['dec', kind, 'mixed'][language + ' same']):.1f} ns")
            for name, kind in (("4G", "4g"), ("5G", "5g"))] for language in ("c", "rust", "rattle")])


def main():
    for tool in ("gcc", "rustc", "bazel"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is missing")
    if not (GTPU / "build/bin/decode/gtpudecode").is_file() or not (GTPU / "user.bazelrc").is_file():
        sys.exit(f"run tests/ci.sh results in {GTPU} first")
    if any(not x.isdigit() or not 1 <= int(x) <= len(TESTS) for x in sys.argv[1:]):
        sys.exit(__doc__)
    chosen = [int(x) for x in sys.argv[1:]] or range(1, len(TESTS) + 1)
    for number in chosen:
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
            table([cell.result() for cell in cells])
    if not sys.argv[1:]:
        recorded()


main()
