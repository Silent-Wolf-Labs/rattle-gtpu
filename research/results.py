"""The recorded results of both experiments, in bugs/results and speed/results, counted in one place. compare.py,
report.py, write_bugs_page.py, the diagrams and the tests use this, so that a number in the README or a diagram can't
drift from the data behind it."""

import json
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
LANGUAGES = ("c", "rust", "rattle")


def load(experiment, name):
    """One file of recorded results, such as load("bugs", "rattle.json")."""
    return json.loads((HERE / experiment / "results" / name).read_text())


def bugs(language):
    """For C or Rust: of the bugs, how many each stage stops first, and how many get past all of them."""
    every = [x for x in load("bugs", "all.json") if x["language"] == language and x["bug"] != "no bug"]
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
    for x in load("bugs", "all.json"):
        if x["language"] == language and x["bug"] == "no bug":
            return not any(x[k] for k in ("compiler", "tests", "fuzz", "round trip"))
    raise KeyError(language)


def type_check(x):
    """Whether Rattle refused this bug in its type check, before any proof: a number that its type can't hold."""
    return x["refused"] and any("doesn't fit in" in line for line in x["message"])


def rattle_bugs():
    """Of the bugs, how many Rattle refused to build, how many of those in its type check and how many by a proof, and
    whether it built the decoder without a bug."""
    every = load("bugs", "rattle.json")
    bugs_ = [x for x in every if x["bug"] != "no bug"]
    clean = next(x for x in every if x["bug"] == "no bug")
    refused, types = sum(x["refused"] for x in bugs_), sum(type_check(x) for x in bugs_)
    return {
        "total": len(bugs_),
        "refused": refused,
        "types": types,
        "proofs": refused - types,
        "control built": not clean["refused"],
    }


def harmless():
    """The rewrites that don't change what the decoder does, and which of them Rattle refused."""
    every = load("bugs", "harmless.json")
    return {"total": len(every), "refused": [x["rewrite"] for x in every if x["refused"]]}


def checkers(language):
    """For C (CBMC) or Rust (Kani): of the bugs, how many the safety check finds, how many checking against the spec
    finds, which bugs that got past the compiler, tests and fuzzing each finds, and how long a check took."""
    recorded = load("bugs", "checkers.json")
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
    recorded = load("bugs", "sizes.json")
    out = {}
    for x in recorded["results"]:
        out.setdefault(x["language"], []).append((x["max bytes"], None if x["gave up"] else x["seconds"]))
    return out


def every_size(language):
    """For CBMC ("c") or Kani ("rust") with a rule for the loop, so for packets of every size: how many bugs it was
    given and how many of them it found, which it found of those that got past the compiler, tests and fuzzing, whether
    it passed the decoder without a bug, and how long that took."""
    recorded = [x for x in load("bugs", "every_size.json")["results"] if x["language"] == language]
    clean = next(x for x in recorded if x["bug"] == "no bug")
    built = [x for x in recorded if x["bug"] != "no bug" and x["found"] is not None]
    return {
        "built": len(built),
        "found": sum(x["found"] for x in built),
        "through found": sorted(x["bug"] for x in built if x["found"] and x["bug"] in bugs(language)["through"]),
        "control passed": clean["found"] is False,
        "seconds": clean["seconds"],
    }


def rattle_seconds(start, cores="one core"):
    """The median seconds that Rattle took to build and prove the decoder and encoder without a bug, from START, "clean"
    or after an "edit", on "one core" or "every core": research/bugs/prove_time.py."""
    return statistics.median(load("bugs", "prove_time.json")[cores][start])


def lines_written(language):
    """How many lines people wrote, comments too, to check the decoder for packets of every size: the spec, and the
    rules, harness or proofs. LANGUAGE is "c", "rust" or "rattle", whose lines cover the encoder too."""
    root = pathlib.Path(__file__).resolve().parent
    checkers = root / "bugs/checkers"
    files = {
        "c": [checkers / name for name in ("spec.c", "loop_rule.h", "every_size.c")],
        "rust": [checkers / name for name in ("spec.rs", "every_size.rs")],
        "rattle": [root.parent / "gtpu/specs/Lib.antt", *(root.parent / "gtpu/proofs").glob("*.antt")],
    }
    texts = [file.read_text() for file in files[language]]
    if language == "rust":
        # What follows in spec.rs is for packets of up to 24 bytes.
        texts[0], rest = texts[0].split("const MAX: usize", 1)
        assert rest
    return sum(len(text.splitlines()) for text in texts)


def sizes_allowed():
    """How many seconds the size test gave each check."""
    return load("bugs", "sizes.json")["seconds allowed"]


def speed(work, kind, who, traffic="mixed"):
    """The median time in ns, for work dec, enc or send, kind 4g or 5g, and who such as "rattle same" or "c real"."""
    times = {tuple(k): v for *k, v in load("speed", "speed.json")}
    return statistics.median(times[work, kind, traffic][who])


def worst(other):
    """Where encoding or decoding in Rattle takes the most times as long as in OTHER, "c" or "rust", over every kind of
    packet and traffic: (how many times, (work, kind, traffic)), and the most ns longer that it takes in any."""
    pairs = {
        tuple(cell): [statistics.median(times[f"{language} same"]) for language in ("rattle", other)]
        for *cell, times in load("speed", "speed.json")
        if cell[0] != "send" and "rattle same" in times
    }
    return max((a / b, cell) for cell, (a, b) in pairs.items()), max(a - b for a, b in pairs.values())
