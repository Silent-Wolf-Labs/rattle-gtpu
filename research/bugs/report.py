"""Sums up the recorded bug results in out/bugs, stage by stage, and names the bugs that got through."""
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import results

for language in ("c", "rust"):
    b = results.bugs(language)
    print(f"== {language}: the decoder without a bug passes everything: {results.control(language)}")
    print(f"  of {b['total']}: compiler {b['compiler']}, then tests {b['tests']}, then fuzzing {b['fuzz']}; "
          f"caught {b['caught']}, through {len(b['through'])}")
    print("  through: " + "; ".join(b["through"]))
r = results.rattle_bugs()
print(f"== rattle: refused {r['refused']} of {r['total']}, and built the decoder without a bug: {r['control built']}")
