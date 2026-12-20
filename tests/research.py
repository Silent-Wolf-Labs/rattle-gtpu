"""Checks that the research comparison is still fair, and that what the READMEs and diagrams say matches its data.
usage: python3 tests/research.py   Needs only Python. It builds and runs nothing, so it takes a second."""

import ast
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "research"
sys.dont_write_bytecode = True
sys.path[:0] = [str(RESEARCH), str(RESEARCH / "bugs"), str(ROOT / "tests")]
import mutants  # noqa: E402
import packets  # noqa: E402
import results  # noqa: E402

LIB = ROOT / "gtpu/src/lib.rt"
README = (ROOT / "README.md").read_text()
RESEARCH_README = (RESEARCH / "README.md").read_text()
ERRORS = ["", "truncated", "unsupported version", "not user data", "wrong length", "empty extension", "unsupported extension"]


def constant(path, name):
    """A constant from a Python file, read without running the file."""
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


class TheSameBugs(unittest.TestCase):
    """The experiment is only fair if each language gets exactly the same bugs, and the recorded results are for them."""

    def bugs(self, language):
        body = {"c": lambda: mutants.c(RESEARCH / "bugs/decoder.c"), "rust": lambda: mutants.rust(LIB),
                "rattle": lambda: mutants.rattle(LIB)}[language]()[1]
        return [name for name, _ in mutants.mutants(body)]

    def test_every_language_gets_the_same_bugs(self):
        c = self.bugs("c")
        self.assertEqual(c, self.bugs("rust"))
        self.assertEqual(c, self.bugs("rattle"))

    def test_the_recorded_results_are_for_these_bugs(self):
        # If gtpu/src/lib.rt or decoder.c changes, the bugs change, and the experiment must be run again.
        import json
        made = sorted(self.bugs("c") + ["no bug"])
        every = json.loads((RESEARCH / "out/bugs/all.json").read_text())
        for language in ("c", "rust"):
            self.assertEqual(sorted(x["bug"] for x in every if x["language"] == language), made, language)
        self.assertEqual(sorted(x["bug"] for x in json.loads((RESEARCH / "out/bugs/rattle.json").read_text())), made)

    def test_the_decoders_without_a_bug_pass_everything(self):
        self.assertTrue(results.control("c"))
        self.assertTrue(results.control("rust"))
        self.assertTrue(results.rattle_bugs()["control built"])


class TheSameTests(unittest.TestCase):
    def test_c_and_rust_are_tested_with_the_packets_that_rattle_is(self):
        # research/bugs/vectors.txt tests the C and Rust decoders; tests/packets.py tests the Rattle programs.
        vectors = []
        for line in (RESEARCH / "bugs/vectors.txt").read_text().splitlines():
            _, packet, kind, *rest = line.split()
            packet = "" if packet == "-" else packet
            if kind == "error":
                said, size = "error: " + ERRORS[int(rest[0])], None
            else:
                tunnel, has, up, flow, size = rest
                said = f"tunnel={int(tunnel, 16)}" + (f" {'up' if up == '1' else 'down'} flow={flow}" if has == "1" else "")
                size = int(size)
            vectors.append((packet, said, size))
        rattle = [(text.replace(" ", ""), said, size) for text, said, size in packets.PACKETS]
        self.assertEqual(sorted(vectors), sorted(rattle))


class WhatTheDocsSay(unittest.TestCase):
    """Each number that the READMEs and diagrams state, against research/out."""

    def assertIn(self, text, doc, msg=None):  # noqa: N802: name only the missing words, not the whole README
        name = "README.md" if doc is README else "research/README.md" if doc is RESEARCH_README else None
        if name is None:
            return super().assertIn(text, doc, msg)
        self.assertTrue(text in doc, msg or f"{name} should say: {text}")

    def test_bug_counts(self):
        c, rust, rattle, harmless = results.bugs("c"), results.bugs("rust"), results.rattle_bugs(), results.harmless()
        total = rattle["total"]
        self.assertEqual(sorted(c["through"]), sorted(rust["through"]), "the README says C and Rust missed the same bugs")
        for text in (f"| Rattle's proofs | {rattle['refused']} |",
                     f"| C: compiler, tests and fuzzing together | {c['caught']} |",
                     f"| Rust: compiler, tests and fuzzing together | {rust['caught']} |",
                     f"We put the same {total} small bugs", f"C and Rust missed the same {len(c['through'])}.",
                     f"Rattle also refused {len(harmless['refused'])} of {harmless['total']} rewrites"):
            self.assertIn(text, README)
        for text in (f"| Bugs refused by the compiler | {c['compiler']} of {total} | {rust['compiler']} of {total} | "
                     f"{rattle['refused']} of {total} (proofs) |",
                     f"| Bugs caught with tests and 20 s of fuzzing | {c['caught']} of {total} | {rust['caught']} of {total} |",
                     f"Rattle refused {len(harmless['refused'])} of them"):
            self.assertIn(text, RESEARCH_README)

    def test_speed(self):
        ns = lambda work, kind, language: f"{results.speed(work, kind, language + ' same'):.1f}"
        cells = " | ".join(f"{ns(work, '4g', l)} / {ns(work, '5g', l)} ns" for l in results.LANGUAGES for work in ["dec"])
        self.assertIn(f"| Time to decode a 4G / 5G packet | {cells} |", RESEARCH_README)
        cells = " | ".join(f"{ns('enc', '4g', l)} / {ns('enc', '5g', l)} ns" for l in results.LANGUAGES)
        self.assertIn(f"| Time to encode a 4G / 5G packet | {cells} |", RESEARCH_README)
        send = [results.speed("send", "5g", l + " same", "voice") / 1000 for l in results.LANGUAGES]
        self.assertIn(" | ".join(f"{s:.2f} µs" for s in send), RESEARCH_README)
        self.assertLess(max(send) / min(send), 1.01, "the docs say sending takes the same time within 1%")
        self.assertIn(f"Decoding a 4G packet takes {ns('dec', '4g', 'rattle')} ns in Rattle, {ns('dec', '4g', 'c')} ns in C "
                      f"and {ns('dec', '4g', 'rust')} ns in Rust", README)
        self.assertIn(f"decoding 5G takes {ns('dec', '5g', 'rattle')} ns in Rattle and C, and {ns('dec', '5g', 'rust')} ns "
                      "in Rust", README)
        self.assertEqual(ns("dec", "5g", "rattle"), ns("dec", "5g", "c"))

    def test_libraries(self):
        ns = lambda work, kind, who: f"{results.speed(work, kind, who + ' real'):.1f}"
        for work, verb in (("dec", "decode"), ("enc", "encode")):
            cells = " | ".join(f"{ns(work, '4g', who)} / {ns(work, '5g', who)} ns" for who in ("c", "rust"))
            self.assertIn(f"| Time to {verb} a 4G / 5G packet | {cells} |", RESEARCH_README)

    def test_the_packet_in_the_diagrams_is_the_one_in_the_readme(self):
        drawn = "".join(hexes for _, hexes, _, _ in constant(ROOT / "demo/diagrams/draw.py", "PACKET")).replace(" ", "")
        self.assertEqual(drawn, "34ff000d12345678000000850110090068656c6c6f")
        self.assertIn("printf hello | gtpuencode 305419896 up 9", README)
        self.assertIn(("34ff000d", "tunnel=305419896 up flow=9"), {(t.split()[0], s) for t, s, _ in packets.PACKETS if t})
        drawn = "".join(hexes for _, hexes, _, _ in constant(ROOT / "demo/diagrams/draw.py", "PACKET_4G")).replace(" ", "")
        self.assertEqual(drawn, "30ff00051234567868656c6c6f")
        self.assertIn("00000000: 30ff 0005 1234 5678 6865 6c6c 6f", README)
        self.assertIn(("30ff0005 12345678 68656c6c6f", "tunnel=305419896", 5), packets.PACKETS)

    def test_links_go_somewhere(self):
        import re
        for path in (ROOT / "README.md", RESEARCH / "README.md"):
            for link in re.findall(r"\]\(([^)#]+)\)", path.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((path.parent / link).exists(), f"{path.name} links to {link}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
