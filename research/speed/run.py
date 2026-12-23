"""Times every program with the same random alignments, in a random order, on one core. Each ratio is within one
alignment.

usage: run.py REPEATS   Run from research/speed, after build.sh, with the traffic in bin. Writes
research/speed/results/speed.json: for each kind of work, the median ns per packet of each program in each repeat.
"""

import json
import random
import statistics
import subprocess
import sys

CORE, REPEATS = "8", int(sys.argv[1])
LANGUAGES = ("c", "rust", "rattle")
# Who is timed: each language's own code ("same"), the libraries in real use ("real"), and an empty function ("none").
SAME = [("c", "same"), ("rust", "same"), ("rattle", "same")]
ALL = [*SAME, ("c", "real"), ("rust", "real")]
NONE = [(language, "none") for language in LANGUAGES]
TRAFFIC = ("ack", "voice", "sensor", "mixed", "anysize", "video", "jumbo")


def cells():
    """Every (work, 4g or 5g, traffic, (language, who)) to time, in a fixed order for the shuffle to start from."""
    timed = [("enc", kind, traffic) for kind in ("4g", "5g") for traffic in TRAFFIC]
    timed += [("dec", kind, traffic) for kind in ("4g", "5g") for traffic in TRAFFIC]
    out = [(work, kind, traffic, program) for work, kind, traffic in timed for program in ALL]
    out += [("send", "5g", traffic, program) for traffic in TRAFFIC for program in SAME]
    out += [(work, "5g", "mixed", program) for work in ("enc", "dec") for program in NONE]
    return out


def time_all(r):
    """Times each cell once per repeat, with a new alignment each repeat. Gives {(work, kind, traffic): {who: [ns]}}."""
    every = cells()
    places = [(r.randrange(64), r.randrange(64)) for _ in range(REPEATS)]
    got = {}
    for shift, pad in places:
        r.shuffle(every)
        for work, kind, traffic, (language, which) in every:
            command = [f"bin/{language}", f"bin/{traffic}.bin", which, kind, work, "time", str(shift), str(pad)]
            done = subprocess.run(["taskset", "-c", CORE, *command], capture_output=True, text=True, check=True)
            # Rattle's program prints picoseconds, the others nanoseconds.
            ns = [float(x) / (1000 if language == "rattle" else 1) for x in done.stdout.split()]
            assert len(ns) == 5
            times = got.setdefault((work, kind, traffic), {}).setdefault(f"{language} {which}", [])
            times.append(statistics.median(ns))
    return got


def interval(r, ratios):
    """The median of the ratios, and where 95% of its bootstrap falls."""
    boot = sorted(statistics.median(r.choices(ratios, k=len(ratios))) for _ in range(4000))
    return statistics.median(ratios), boot[100], boot[3899]


def report(r, got):
    """Prints each cell's medians, and how many times as long Rattle took as each other program."""
    for cell in sorted(got):
        times = got[cell]
        print(" ".join(cell), "|", "  ".join(f"{who} {statistics.median(x):.1f}" for who, x in sorted(times.items())))
        for other in ("c same", "rust same", "c real", "rust real"):
            if other not in times:
                continue
            mid, low, high = interval(r, [a / b for a, b in zip(times["rattle same"], times[other], strict=True)])
            verdict = ""
            if "same" in other:
                verdict = "within 10%" if high <= 1.1 else "over 10% slower" if low > 1.1 else "unclear"
            print(f"     rattle / {other}: {mid:.2f} ({low:.2f} to {high:.2f})", verdict)


def main():
    # One random stream, in this order, for the alignments, the shuffles and the bootstrap: the study can be repeated.
    r = random.Random(7)
    got = time_all(r)
    with open("results/speed.json", "w") as f:
        json.dump([[*cell, times] for cell, times in got.items()], f)
    report(r, got)


main()
