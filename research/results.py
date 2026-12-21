"""The recorded results in research/out, counted in one place. compare.py, report.py, the diagrams and the tests use
this, so that a number in the README or a diagram can't drift from the data behind it."""

import json
import pathlib
import statistics

OUT = pathlib.Path(__file__).resolve().parent / "out"
LANGUAGES = ("c", "rust", "rattle")


def _load(name):
    return json.loads((OUT / name).read_text())


def bugs(language):
    """For C or Rust: of the bugs, how many each stage stops first, and how many get past all of them."""
    every = [x for x in _load("bugs/all.json") if x["language"] == language and x["bug"] != "no bug"]
    compiler = [x for x in every if x["compiler"] or not x.get("built", True)]
    rest = [x for x in every if x not in compiler]
    tests = [x for x in rest if x["tests"]]
    rest = [x for x in rest if not x["tests"]]
    fuzz = [x for x in rest if x["fuzz"] or x["round trip"]]
    through = [x["bug"] for x in rest if not (x["fuzz"] or x["round trip"])]
    return {
        "total": len(every),
        "compiler": len(compiler),
        "tests": len(tests),
        "fuzz": len(fuzz),
        "caught": len(every) - len(through),
        "through": through,
    }


def control(language):
    """Whether the decoder without a bug passed everything, as it must for the results to mean anything."""
    for x in _load("bugs/all.json"):
        if x["language"] == language and x["bug"] == "no bug":
            return not any(x[k] for k in ("compiler", "tests", "fuzz", "round trip"))
    raise KeyError(language)


def rattle_bugs():
    """Of the bugs, how many Rattle refused to build, and whether it built the decoder without a bug."""
    every = _load("bugs/rattle.json")
    bugs_ = [x for x in every if x["bug"] != "no bug"]
    clean = next(x for x in every if x["bug"] == "no bug")
    return {"total": len(bugs_), "refused": sum(x["refused"] for x in bugs_), "control built": not clean["refused"]}


def harmless():
    """The rewrites that don't change what the decoder does, and which of them Rattle refused."""
    every = _load("bugs/harmless.json")
    return {"total": len(every), "refused": [x["rewrite"] for x in every if x["refused"]]}


def checkers(language):
    """For C (CBMC) or Rust (Kani): of the bugs, how many the safety check finds, how many checking against the spec
    finds, which bugs that got past the compiler, tests and fuzzing each finds, and how long a check took."""
    recorded = _load("bugs/checkers.json")
    every = [x for x in recorded["results"] if x["language"] == language and x["bug"] != "no bug"]
    clean = next(x for x in recorded["results"] if x["language"] == language and x["bug"] == "no bug")
    built = [x for x in every if x["safety"]["found"] is not None]
    through = set(bugs(language)["through"])
    seconds = [x[k]["seconds"] for x in built for k in ("safety", "spec")]
    return {
        "total": len(every),
        "built": len(built),
        "max bytes": recorded["max bytes"],
        "safety": sum(bool(x["safety"]["found"]) for x in built),
        "spec": sum(bool(x["safety"]["found"] or x["spec"]["found"]) for x in built),
        "through found": sorted(
            x["bug"] for x in built if x["bug"] in through and (x["safety"]["found"] or x["spec"]["found"])
        ),
        "control passed": clean["safety"]["found"] is False and clean["spec"]["found"] is False,
        "median seconds": statistics.median(seconds) if seconds else None,
        "most seconds": max(seconds, default=None),
    }


def sizes():
    """How long CBMC ("c") and Kani ("rust") took to check the decoder without a bug against the spec, for each
    size of packet up to which they looked: {language: [(bytes, seconds, or None where it gave up)]}."""
    recorded = _load("bugs/sizes.json")
    out = {}
    for x in recorded["results"]:
        out.setdefault(x["language"], []).append((x["max bytes"], None if x["gave up"] else x["seconds"]))
    return out


def rattle_proof_seconds():
    """How long building, and so proving, the decoder without a bug took in research/bugs/prove.py."""
    return next(x["seconds"] for x in _load("bugs/rattle.json") if x["bug"] == "no bug")


def sizes_allowed():
    """How many seconds the size test gave each check."""
    return _load("bugs/sizes.json")["seconds allowed"]


def speed(work, kind, who, traffic="mixed"):
    """The median time in ns, for work dec, enc or send, kind 4g or 5g, and who such as "rattle same" or "c real"."""
    times = {tuple(k): v for *k, v in _load("speed.json")}
    return statistics.median(times[work, kind, traffic][who])
