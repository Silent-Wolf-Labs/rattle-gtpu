"""Tries each bug in Rattle. usage: prove.py OUT CONTAINER=WORKSPACE... Anything that is accepted gets the full build too."""
import json, os, queue, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import mutants
lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../gtpu/src/lib.rt")
head, code = mutants.rattle(lib); free = queue.Queue()
for pair in sys.argv[2:]: free.put(pair.split("="))
def bazel(box, verb, target):
    p = subprocess.run(["podman", "exec", box, "bazel", verb, "--curses=no", "--color=no", "--jobs=3", "--define", "checked=take", target], capture_output=True, text=True, timeout=200)
    return p.returncode, p.stdout + p.stderr
def attempt(job):
    name, text = job; box, work = free.get()
    try:
        open(f"{work}/gtpu/src/lib.rt", "w").write(head + text); start = time.time()
        status, log = bazel(box, "run", "//gtpu:gtpu.dev"); took = time.time() - start
        assert status == 0 and "passes its trial" in log or re.search(r"^error: ", log, re.M), log[-2000:]
        if status == 0: status, log = bazel(box, "build", "//gtpu")
        return {"bug": name, "refused": status != 0, "seconds": round(took, 1), "message": [l[:200] for l in log.splitlines() if l.startswith("error")][:4]}
    finally: free.put((box, work))
with ThreadPoolExecutor(len(sys.argv) - 2) as pool: out = list(pool.map(attempt, [("no bug", code), *mutants.mutants(code)]))
json.dump(out, open(sys.argv[1], "w"), indent=1); print(len(out), sum(x["refused"] for x in out))
