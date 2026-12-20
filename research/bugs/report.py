import json, collections, pathlib
OUT = pathlib.Path(__file__).resolve().parent.parent / "out/bugs"
A = json.load(open(OUT / "all.json")); R = {x["bug"]: x for x in json.load(open(OUT / "rattle.json"))}
for l in ("c", "rust"):
    X = {x["bug"]: x for x in A if x["language"] == l}
    print("==", l, "control:", {k: v for k, v in X["no bug"].items() if v is True}); del X["no bug"]
    built = {n: x for n, x in X.items() if x.get("built", True)}
    real = {n for n, x in X.items() if not x.get("built", True) or x["real"] or x["tests"] or x["fuzz"] or x["round trip"]}
    print("total", len(X), "not buildable", len(X) - len(built), "show a difference", len(real), "no difference seen", sorted(set(X) - real))
    g = lambda x, *k: any(x.get(i) for i in k) or not x.get("built", True)
    for label, k in (("compiler", ["compiler"]), ("tests", ["tests"]), ("fuzz crash/hang", ["fuzz"]), ("fuzz+round trip", ["round trip"]), ("compiler+tests", ["compiler", "tests"]), ("compiler+fuzz", ["compiler", "fuzz"]), ("compiler+fuzz+rt", ["compiler", "fuzz", "round trip"]), ("all", ["compiler", "tests", "fuzz", "round trip"])):
        hit = {n for n in real if (g(X[n], *k) if "compiler" in k else any(X[n].get(i) for i in k))}
        print(f"  {label}: {len(hit)}/{len(real)}", "missed: " + "; ".join(sorted(real - hit)) if label in ("all", "compiler+tests") else "")
    hows = collections.Counter(("timeout" if "timeout" in h else "panic" if "panicked" in h else "asan" if "Sanitizer" in h else "ubsan" if "runtime error" in h else h[:60]) for x in X.values() if (h := x.get("fuzz how")))
    print("  fuzz how", dict(hows)); print("  real how other", [ (n,x["real how"]) for n,x in X.items() if "real how" in x and not any(w in x["real how"] for w in ("FOUND","Sanitizer","panicked","runtime error","timeout"))][:5])
ref = [x for x in R.values() if x["refused"]]; print("== rattle refused", len(ref), "accepted", [n for n, x in R.items() if not x["refused"]])
print(collections.Counter(("proof" if "goals" in x["message"][0] or "grind" in x["message"][0] or "tactic" in x["message"][0] else x["message"][0][:110]) for x in ref))
print("seconds", sorted(x["seconds"] for x in R.values())[::19])
