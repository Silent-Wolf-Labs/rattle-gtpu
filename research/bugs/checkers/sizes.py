#!/usr/bin/env python3
"""How the model checkers' time grows with the size of the packets they look at. Gives the decoders without a bug to
CBMC and Kani, checked against the spec, for every input of up to 24, 48, 96 and 192 bytes, each with 15 minutes. It
stops after the first size at which either gives up. Rattle's proof has no such size.
usage: research/bugs/checkers/sizes.py   Needs Kani 0.68.0. Writes research/bugs/results/sizes.json."""

import json

import checkers

SIZES = (24, 48, 96, 192)


def main():
    done = []
    for size in SIZES:
        checkers.MAX = size
        every = checkers.sources()
        for language, check in (("c", checkers.c), ("rust", checkers.rust)):
            got = check("no bug", every[language]["no bug"], only="spec")
            done.append({"language": language, "max bytes": size, **got["spec"]})
            print(language, size, got["spec"], flush=True)
        if any(x["max bytes"] == size and x["gave up"] for x in done):
            break
    out = checkers.BUGS / "results/sizes.json"
    out.write_text(
        json.dumps({"cbmc": "6.11.0", "kani": "0.68.0", "seconds allowed": checkers.SECONDS, "results": done}, indent=1)
        + "\n"
    )
    print("wrote", out.relative_to(checkers.RESEARCH.parent))


if __name__ == "__main__":
    main()
