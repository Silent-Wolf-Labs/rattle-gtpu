"""Writes BUGS.md: each bug, what it changes in C, Rust and Rattle, and what caught it, from the recorded results.
tests/research.py fails if BUGS.md isn't what this would write.

usage: research/bugs/write_bugs_page.py   Needs only Python. It builds and runs nothing.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path[:0] = [str(HERE), str(RESEARCH)]
import mutants
import results

INTRO = """# The {total} bugs

Each bug is one small change to the decoder, made by rule in `mutants.py`: a number one up or one down, an operator \
swapped for another, or a check deleted. The same rule makes the same bug in C, Rust and Rattle. This page lists every \
one, with the code that it changes and what caught it. `write_bugs_page.py` writes it from the code and the \
recorded results, and `tests/research.py` checks that it is up to date.

## How to read it

The bugs are grouped by the line of the decoder that they change. The Rust decoder in this experiment is made from the \
Rattle one, by taking out its contracts, so the two have the same code.

- **C** and **Rust** say what caught the bug first: the *compiler*, with warnings as errors; our 18 *test* packets; or \
20 seconds of *fuzzing*. Where it says **missed**, the bug got past all three.
- **CBMC** and **Kani** are the model checkers for C and Rust. Given the spec and a rule for the decoder's loop, they \
checked packets of every size. *Spec* means that they found the bug that way. *Safety* means that they found it even \
with no spec, as a crash, a bad read or an endless loop, in a check of every packet of up to {most} bytes.
- **Rattle** says which function's proof failed, so that the program didn't build. *Type check* means that the \
compiler refused it before any proof.

## Totals

| | C | Rust | Rattle |
|---|---|---|---|
| Caught by the compiler | {c[compiler]} | {rust[compiler]} | {rattle} |
| Then by the tests | {c[tests]} | {rust[tests]} | |
| Then by fuzzing | {c[fuzz]} | {rust[fuzz]} | |
| **Missed by all three** | **{c_missed}** | **{rust_missed}** | **{rattle_missed}** |
| Caught by a model checker and the spec, for packets of every size | {cbmc} | {kani} | |

Of Rattle's {rattle}, {proofs} failed a proof, and {types} failed the type check. The decoder without a bug passed \
every check in all three languages.
"""


def recorded(name):
    """{(language, bug): what was recorded} for all.json, checkers.json or every_size.json."""
    every = results.load("bugs", name)
    return {(x["language"], x["bug"]): x for x in (every["results"] if isinstance(every, dict) else every)}


def caught(x):
    """What caught this bug first in C or Rust, short of a model checker."""
    if x["compiler"] or not x.get("built", True):
        return "compiler"
    if x["tests"]:
        return "tests"
    return "fuzzing" if x["fuzz"] or x["round trip"] else "**missed**"


def checked(small, every):
    """How a model checker found this bug: SMALL is what it said of small packets, EVERY of packets of every size."""
    if every["found"] is None:
        return "doesn't build"
    if not every["found"]:
        return "**missed**"
    return "safety" if small["safety"]["found"] else "spec"


def refused(x):
    """What in Rattle refused this bug. A proof written by hand in gtpu/proofs is always about `extensions`."""
    if not x["refused"]:
        return "**missed**"
    if results.type_check(x):
        return "type check"
    return "proof of `decode`" if "`decode`" in " ".join(x["message"]) else "proof of `extensions`"


def line_of(code, changed):
    """The number, from 0, of the first line that differs."""
    pairs = zip(code.splitlines(), changed.splitlines(), strict=False)
    return next(i for i, (a, b) in enumerate(pairs) if a != b)


def described(name):
    """A bug's name in words: "8 to 9", "`<` to `<=`", or "check deleted"."""
    kind, _, what = name.partition(": ")
    if kind.startswith("number"):
        return what
    if kind.startswith("check"):
        return "check deleted"
    _, _, swap = name.partition(":")
    old, new = swap.split(" to ")
    return f"`{old.strip()}` to `{new.strip()}`"


def write():
    """The text of BUGS.md."""
    sources = {
        "c": mutants.c(RESEARCH / "decoders/decoder.c")[:2],
        "rattle": mutants.rattle(RESEARCH.parent / "gtpu/src/decoder.rt"),
    }
    lines = {language: code.splitlines() for language, (_, code) in sources.items()}
    first = {language: before.count("\n") + 1 for language, (before, _) in sources.items()}
    made = {language: dict(mutants.mutants(code)) for language, (_, code) in sources.items()}
    tried, small, every = (recorded(f"{name}.json") for name in ("all", "checkers", "every_size"))
    rattle = {x["bug"]: x for x in results.load("bugs", "rattle.json")}

    numbers = {name: i for i, name in enumerate(made["rattle"], 1)}
    groups = {}
    for name in made["rattle"]:
        where = {language: line_of(sources[language][1], made[language][name]) for language in sources}
        groups.setdefault(where["rattle"], []).append((name, where))

    def after(language, name, at):
        if name.startswith("check"):
            return "*(the whole `if` is gone)*"
        return f"`{made[language][name].splitlines()[at].strip()}`"

    c, rust = results.bugs("c"), results.bugs("rust")
    r = results.rattle_bugs()
    out = [
        INTRO.format(
            total=len(numbers),
            most=results.checkers("c")["max bytes"],
            c=c,
            rust=rust,
            c_missed=len(c["through"]),
            rust_missed=len(rust["through"]),
            rattle=r["refused"],
            rattle_missed=r["total"] - r["refused"],
            proofs=r["proofs"],
            types=r["types"],
            cbmc=results.every_size("c")["found"],
            kani=f"{results.every_size('rust')['found']}, and the compiler caught the other",
        )
    ]

    out.append(f"## The {len(c['through'])} that C and Rust missed\n")
    out.append(
        "Each of these passes the compiler, all 18 test packets and 20 seconds of fuzzing, and still gives wrong "
        "answers. Here is a packet that shows each one. `examples.py` built the C and Rust decoders with and without "
        "the bug, and gave them the packet: C and Rust gave the same wrong answer with the bug, and without it all "
        "three languages gave the right one. Rattle has no wrong answer to show, as its version with the bug doesn't "
        "build.\n"
    )
    out.append(
        "| # | Bug | The line | A packet that shows it | Right answer | With the bug |\n|---|---|---|---|---|---|"
    )
    shown = {x["bug"]: x for x in results.load("bugs", "examples.json")}
    for at in sorted(groups):
        for name, _ in groups[at]:
            if name in c["through"]:
                x = shown[name]
                out.append(
                    f"| {numbers[name]} | {described(name)} | `{lines['rattle'][at].strip()}` | {x['why']}: "
                    f"`{x['packet']}` | {x['right']} | {x['wrong']} |"
                )

    function = None
    for at in sorted(groups):
        here = next(x for x in reversed(lines["rattle"][: at + 1]) if x.lstrip("pub ").startswith("fn "))
        if here != function:
            function = here
            out.append(f"\n## In `{here.split('fn ')[1].split('(')[0]}`")
        place = groups[at][0][1]["c"]
        out.append(f"\n### `{lines['rattle'][at].strip()}`\n")
        out.append("| | Line | Without a bug |\n|---|---|---|")
        out.append(f"| C | `decoder.c:{first['c'] + place}` | `{lines['c'][place].strip()}` |")
        out.append(f"| Rust, Rattle | `decoder.rt:{first['rattle'] + at}` | `{lines['rattle'][at].strip()}` |\n")
        out.append("| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |")
        out.append("|---|---|---|---|---|---|---|---|---|")
        for name, where in groups[at]:
            cells = [
                str(numbers[name]),
                described(name),
                after("c", name, where["c"]),
                after("rattle", name, at),
                caught(tried["c", name]),
                checked(small["c", name], every["c", name]),
                caught(tried["rust", name]),
                checked(small["rust", name], every["rust", name]),
                refused(rattle[name]),
            ]
            out.append(f"| {' | '.join(cells)} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    (HERE / "BUGS.md").write_text(write())
    print("wrote research/bugs/BUGS.md")
