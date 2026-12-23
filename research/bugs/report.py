"""Sums up the recorded bug results in results/, stage by stage, and names the bugs that got through."""

import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import results

for language in ("c", "rust"):
    b = results.bugs(language)
    print(f"== {language}: the decoder without a bug passes everything: {results.control(language)}")
    print(
        f"  of {b['total']}: compiler {b['compiler']}, then tests {b['tests']}, then fuzzing {b['fuzz']}; "
        f"caught {b['caught']}, through {len(b['through'])}"
    )
    print("  through: " + "; ".join(b["through"]))
r = results.rattle_bugs()
print(f"== rattle: refused {r['refused']} of {r['total']}, {r['proofs']} by a proof and {r['types']} by the type check")
print(f"  built the decoder without a bug: {r['control built']}")
for language, tool in (("c", "CBMC"), ("rust", "Kani")):
    k = results.checkers(language)
    print(
        f"== {language} with {tool}, every input up to {k['max bytes']} bytes: the decoder without a bug passes: "
        f"{k['control passed']}"
    )
    print(
        f"  of {k['built']} that build: safety alone {k['safety']}, with the spec {k['spec']}; "
        f"of those that got through, it finds {len(k['through found'])}; "
        f"a check takes {k['median seconds']} s at the median, {k['most seconds']} s at most"
    )
    k = results.every_size(language)
    print(
        f"  with a rule for the loop, every size: the decoder without a bug passes: {k['control passed']}; "
        f"with the spec {k['found']} of {k['built']}; of those that got through, it finds {len(k['through found'])}"
    )
