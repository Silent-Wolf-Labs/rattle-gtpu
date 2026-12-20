"""Tries each bug in C and Rust: do the compiler, the tests, or a fuzzer catch it? Runs in the container."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import mutants
LIB, SECONDS = "/gtpu/gtpu/src/lib.rt", int(sys.argv[2])
SAN = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
COVERAGE = ["-Cpasses=sancov-module", *(f"-Cllvm-args=-sanitizer-coverage-{x}" for x in ("level=4", "inline-8bit-counters", "pc-table", "trace-compares"))]
RUSTC = ["rustc", "--edition=2024", "-Dwarnings", "-Cpanic=abort", "-Cdebug-assertions", "-Ccodegen-units=1"]

def run(*command, **more):
    return subprocess.run(command, capture_output=True, text=True, errors="replace", **more)

def need(p):
    assert p.returncode == 0, p.stderr[-1500:]

def attempt(language, name, code):
    d = f"/tmp/{language}/{abs(hash(name))}"; os.makedirs(d + "/seeds"); got = {"language": language, "bug": name}
    if language == "c":
        src = f"{d}/d.c"; open(src, "w").write(code)
        first = run("clang", "-std=c17", "-O1", "-Wall", "-Wextra", "-Werror", "-I.", "-c", src, "-o", f"{d}/plain.o")
        got["compiler"] = first.returncode != 0
        # A warning is a catch, but the bug is still built without warnings, to see what the rest would say.
        test = run("clang", "-std=c17", "-g", "-O1", "-w", *SAN, "-I.", "-c", src, "-o", f"{d}/t.o")
        if test.returncode: return got | {"message": first.stderr[:300], "built": False}
        need(run("clang", "-std=c17", "-g", "-O1", "-w", *SAN, "-fsanitize=fuzzer-no-link", "-I.", "-c", src, "-o", f"{d}/f.o"))
        link = SAN
    else:
        src = f"{d}/d.rs"; open(src, "w").write(code)
        first = run(*RUSTC, "--emit=obj", src, "-o", f"{d}/t.o"); got["compiler"] = first.returncode != 0
        if first.returncode: first2 = run(*[x for x in RUSTC if x != "-Dwarnings"], "--cap-lints=allow", "--crate-type=staticlib", src, "-o", f"{d}/libt.a")
        else: first2 = run(*RUSTC, src, "-o", f"{d}/libt.a")
        if first2.returncode: return got | {"message": first.stderr[:300], "built": False}
        shutil.move(f"{d}/libt.a", f"{d}/t.o")
        need(run(*RUSTC, "--cap-lints=allow", "-Copt-level=2", *COVERAGE, src, "-o", f"{d}/f.o"))
        link = []
    os.rename(f"{d}/t.o", f"{d}/t.a"); os.rename(f"{d}/f.o", f"{d}/f.a")
    if first.returncode: got["message"] = first.stderr[:300]
    need(run("clang", "-w", "-O1", *link, "-DVECTORS", "-I.", "harness.c", f"{d}/t.a", "-o", f"{d}/test"))
    try: t = run(f"{d}/test", "vectors.txt", timeout=5); got["tests"] = t.returncode != 0
    except subprocess.TimeoutExpired: got["tests"] = True
    for i, line in enumerate(open("vectors.txt")):
        x = line.split()[1]; open(f"{d}/seeds/{i}", "wb").write(b"" if x == "-" else bytes.fromhex(x))
    for mode, key in ((1, "fuzz"), (2, "round trip"), (3, "real")):
        need(run("clang", "-w", "-O1", *link, "-fsanitize=fuzzer", f"-DMODE={mode}", "-I.", "harness.c", "/tmp/ref.o", f"{d}/f.a", "-o", f"{d}/fuzz{mode}"))
        shutil.copytree(f"{d}/seeds", f"{d}/c{mode}")
        f = run(f"{d}/fuzz{mode}", "-seed=1", f"-max_total_time={SECONDS}", "-timeout=2", "-max_len=300", f"-artifact_prefix={d}/", f"{d}/c{mode}", timeout=SECONDS + 60)
        got[key] = f.returncode != 0
        if f.returncode: got[key + " how"] = next((l[:140] for l in f.stderr.splitlines() if any(w in l for w in ("FOUND", "ERROR:", "runtime error", "panicked", "timeout"))), f.stderr[-200:])
    shutil.rmtree(d); return got

need(run("clang", "-std=c17", "-O2", "-DNAME=run_reference", "-I.", "-c", "decoder.c", "-o", "/tmp/ref.o"))
jobs = []
a, code, z = mutants.c("decoder.c"); jobs += [("c", n, a + k + z) for n, k in [("no bug", code), *mutants.mutants(code)]]
a, code = mutants.rust(LIB); jobs += [("rust", n, a + k) for n, k in [("no bug", code), *mutants.mutants(code)]]
if sys.argv[1] == "baseline": jobs = [j for j in jobs if j[1] == "no bug" or "deleted: emptyext" in j[1]]
with ThreadPoolExecutor(16) as pool: results = list(pool.map(lambda j: attempt(*j), jobs))
json.dump(results, open(f"/out/{sys.argv[1]}.json", "w"), indent=1)
