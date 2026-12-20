"""Runs each encoder on one core, in a new order each time. Prints the median ns per packet, and the range of the runs' medians."""
import itertools, json, random, statistics, subprocess
WHO = [("c", "plain"), ("rust", "plain"), ("rattle", "rattle"), ("c", "open5gs"), ("rust", "oxirush")]
jobs = [(w, t, m) for w, t, m in itertools.product(WHO, ("voice", "mixed", "video"), ("4g", "5g"))] * 5
random.Random(1).shuffle(jobs)
got = {}
for (language, which), traffic, mode in jobs:
    p = subprocess.run(["taskset", "-c", "8", f"out/bench-{language}", f"out/{traffic}.bin", which, mode, "time"], capture_output=True, text=True, check=True)
    ns = [float(x) / (1000 if language == "rattle" else 1) for x in p.stdout.split()]
    assert len(ns) == 15
    got.setdefault((mode, traffic, f"{language}-{which}"), []).append(statistics.median(ns))
for mode, traffic in itertools.product(("4g", "5g"), ("voice", "mixed", "video")):
    print(mode, traffic, "  ".join(f"{l}-{w} {statistics.median(v):.1f} ({min(v):.1f}-{max(v):.1f})" for l, w in WHO for v in [got[mode, traffic, f"{l}-{w}"]]))
json.dump([[*k, v] for k, v in got.items()], open("out/results.json", "w"))
