"""The recorded results in research/out, counted in one place. compare.py, report.py, the diagrams and the tests use this,
so that a number in the README or a diagram can't drift from the data behind it."""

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
    return {"total": len(every), "compiler": len(compiler), "tests": len(tests), "fuzz": len(fuzz),
            "caught": len(every) - len(through), "through": through}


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


def speed(work, kind, who, traffic="mixed"):
    """The median time in ns, for work dec, enc or send, kind 4g or 5g, and who such as "rattle same" or "c real"."""
    times = {tuple(k): v for *k, v in _load("speed.json")}
    return statistics.median(times[work, kind, traffic][who])
