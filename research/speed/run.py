"""Times every program with the same random alignments, in a random order, on one core. Each ratio is within one alignment."""
import itertools, json, random, statistics, subprocess, sys
CORE, REPEATS = "8", int(sys.argv[1])
SAME = [("c", "same"), ("rust", "same"), ("rattle", "same")]; ALL = SAME + [("c", "real"), ("rust", "real")]; NONE = [(l, "none") for l in ("c", "rust", "rattle")]
cells = [(w, m, t, p) for w, m, t in [("enc", m, t) for m in ("4g", "5g") for t in ("voice", "mixed", "video")] + [("dec", m, t) for m in ("4g", "5g") for t in ("voice", "mixed", "video")] for p in ALL]
cells += [("send", "5g", t, p) for t in ("voice", "video") for p in SAME] + [(w, "5g", "mixed", p) for w in ("enc", "dec") for p in NONE]
r = random.Random(7); places = [(r.randrange(64), r.randrange(64)) for _ in range(REPEATS)]; got = {}
for k, (shift, pad) in enumerate(places):
    r.shuffle(cells)
    for w, m, t, (l, which) in cells:
        p = subprocess.run(["taskset", "-c", CORE, f"bin/{l}", f"../out/{t}.bin", which, m, w, "time", str(shift), str(pad)], capture_output=True, text=True, check=True)
        ns = [float(x) / (1000 if l == "rattle" else 1) for x in p.stdout.split()]; assert len(ns) == 5
        got.setdefault((w, m, t), {}).setdefault(f"{l} {which}", []).append(statistics.median(ns))
json.dump([[*k, v] for k, v in got.items()], open("../out/speed.json", "w"))
def interval(x):
    boot = sorted(statistics.median(r.choices(x, k=len(x))) for _ in range(4000)); return statistics.median(x), boot[100], boot[3899]
for k in sorted(got):
    v = got[k]; print(" ".join(k), "|", "  ".join(f"{n} {statistics.median(x):.1f}" for n, x in sorted(v.items())))
    for other in ("c same", "rust same", "c real", "rust real"):
        if other in v:
            mid, low, high = interval([a / b for a, b in zip(v["rattle same"], v[other])])
            print(f"     rattle / {other}: {mid:.2f} ({low:.2f} to {high:.2f})", ("within 10%" if high <= 1.1 else "over 10% slower" if low > 1.1 else "unclear") if "same" in other else "")
