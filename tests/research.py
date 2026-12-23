"""Checks that the research comparison is still fair, and that what the READMEs and diagrams say matches its data.
usage: python3 tests/research.py   Needs only Python. It builds and runs nothing, so it takes a second."""

import ast
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "research"
sys.dont_write_bytecode = True
sys.path[:0] = [str(RESEARCH), str(RESEARCH / "bugs"), str(ROOT / "tests")]
import mutants
import packets
import results
import write_bugs_page

DECODER = ROOT / "gtpu/src/decoder.rt"
README = (ROOT / "README.md").read_text()
RESEARCH_README = (RESEARCH / "README.md").read_text()
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text()
BUGS_README = (RESEARCH / "bugs/README.md").read_text()
SPEED_README = (RESEARCH / "speed/README.md").read_text()
DOCS = {
    "README.md": README,
    "CONTRIBUTING.md": CONTRIBUTING,
    "research/README.md": RESEARCH_README,
    "research/bugs/README.md": BUGS_README,
    "research/speed/README.md": SPEED_README,
}
ERRORS = [
    "",
    "truncated",
    "unsupported version",
    "not user data",
    "wrong length",
    "empty extension",
    "unsupported extension",
]


def constant(path, name):
    """A constant from a Python file, read without running the file."""
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def made(language):
    """The names of the bugs that research/bugs/mutants.py makes in this language now."""
    body = {
        "c": lambda: mutants.c(RESEARCH / "decoders/decoder.c"),
        "rust": lambda: mutants.rust(DECODER),
        "rattle": lambda: mutants.rattle(DECODER),
    }[language]()[1]
    return [name for name, _ in mutants.mutants(body)]


class TheSameBugs(unittest.TestCase):
    """The experiment is only fair if each language gets exactly the same bugs, and the recorded results are for
    them."""

    def bugs(self, language):
        return made(language)

    def test_every_language_gets_the_same_bugs(self):
        c = self.bugs("c")
        self.assertEqual(c, self.bugs("rust"))
        self.assertEqual(c, self.bugs("rattle"))

    def test_the_recorded_results_are_for_these_bugs(self):
        # If gtpu/src/decoder.rt or decoder.c changes, the bugs change, and the experiment must be run again.
        made = sorted([*self.bugs("c"), "no bug"])
        every = json.loads((RESEARCH / "bugs/results/all.json").read_text())
        for language in ("c", "rust"):
            self.assertEqual(sorted(x["bug"] for x in every if x["language"] == language), made, language)
        self.assertEqual(
            sorted(x["bug"] for x in json.loads((RESEARCH / "bugs/results/rattle.json").read_text())), made
        )

    def test_decoder_rs_is_the_rust_that_gets_the_bugs(self):
        # The experiment makes its Rust from decoder.rt. decoder.rs, which people read, must be the same but for layout.
        def plain(code):
            code = re.sub(r"//.*", "", code[code.index("pub fn decode") :])
            return re.sub(r",(?=[})])", "", re.sub(r"\s", "", code))

        self.assertEqual(plain((RESEARCH / "decoders/decoder.rs").read_text()), plain(mutants.rust(DECODER)[1]))

    def test_the_list_of_bugs_is_up_to_date(self):
        text = (RESEARCH / "bugs/BUGS.md").read_text()
        self.assertTrue(text == write_bugs_page.write(), "run research/bugs/write_bugs_page.py")

    def test_there_is_a_packet_for_each_bug_that_got_through(self):
        shown = sorted(x["bug"] for x in results.load("bugs", "examples.json"))
        for language in ("c", "rust"):
            self.assertEqual(shown, sorted(results.bugs(language)["through"]), language)

    def test_the_decoders_without_a_bug_pass_everything(self):
        self.assertTrue(results.control("c"))
        self.assertTrue(results.control("rust"))
        self.assertTrue(results.rattle_bugs()["control built"])


class TheModelCheckers(unittest.TestCase):
    """research/bugs/checkers gave CBMC and Kani the same bugs, and they agree with the decoders without a bug."""

    def test_the_same_bugs(self):
        recorded = json.loads((RESEARCH / "bugs/results/checkers.json").read_text())["results"]
        for language in ("c", "rust"):
            names = sorted(x["bug"] for x in recorded if x["language"] == language)
            self.assertEqual(names, sorted(["no bug", *made(language)]), language)

    def test_controls_pass(self):
        for language in ("c", "rust"):
            self.assertTrue(results.checkers(language)["control passed"], language)

    def test_every_size(self):
        recorded = json.loads((RESEARCH / "bugs/results/every_size.json").read_text())["results"]
        for language in ("c", "rust"):
            names = sorted(x["bug"] for x in recorded if x["language"] == language)
            self.assertEqual(names, sorted(["no bug", *made(language)]), language)
            got = results.every_size(language)
            self.assertTrue(got["control passed"], language)
            self.assertEqual(got["found"], got["built"], language)

    def test_the_sizes_tried_grow_until_one_gives_up(self):
        for language, tried in results.sizes().items():
            sizes = [size for size, _ in tried]
            self.assertEqual(sizes, sorted(sizes), language)
            self.assertNotIn(
                None, [seconds for _, seconds in tried[:-1]], f"{language}: it stops at the first that gives up"
            )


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
                said = f"tunnel={int(tunnel, 16)}" + (
                    f" {'up' if up == '1' else 'down'} flow={flow}" if has == "1" else ""
                )
                size = int(size)
            vectors.append((packet, said, size))
        rattle = [(text.replace(" ", ""), said, size) for text, said, size in packets.PACKETS]
        self.assertEqual(sorted(vectors), sorted(rattle))


class WhatTheDocsSay(unittest.TestCase):
    """Each number that the READMEs and diagrams state, against the recorded results."""

    # Names only the missing words, not the whole README. (unittest's own name, hence the camel case.)
    def assertIn(self, text, doc, msg=None):
        name = next((name for name, text_ in DOCS.items() if doc is text_), None)
        if name is None:
            return super().assertIn(text, doc, msg)
        self.assertTrue(text in doc, msg or f"{name} should say: {text}")

    def test_bug_counts(self):
        c, rust, rattle, harmless = results.bugs("c"), results.bugs("rust"), results.rattle_bugs(), results.harmless()
        total, how = rattle["total"], f"{rattle['proofs']} by a proof, {rattle['types']} by the type check"
        self.assertEqual(
            sorted(c["through"]), sorted(rust["through"]), "the README says C and Rust missed the same bugs"
        )
        self.assertEqual(c["caught"], rust["caught"])
        for text in (
            f"| Rattle, as it builds: {how} | {rattle['refused']} |",
            f"| C: compiler, tests and fuzzing together | {c['caught']} |",
            f"| Rust: compiler, tests and fuzzing together | {rust['caught']} |",
            f"We put the same {total} small bugs",
            f"Tests and fuzzing caught {c['caught']} of them in C and in Rust. Rattle refused all {rattle['refused']}.",
            f"C and Rust missed the same {len(c['through'])}.",
            f"Rattle also refused {len(harmless['refused'])} of {harmless['total']} rewrites",
        ):
            self.assertIn(text, README)
        for text in (
            f"| Bugs refused by the compiler | {c['compiler']} of {total} | {rust['compiler']} of {total} | "
            f"{rattle['refused']} of {total} ({how}) |",
            f"| Bugs caught with tests and 20 s of fuzzing | {c['caught']} of {total} | {rust['caught']} of {total} |",
        ):
            self.assertIn(text, RESEARCH_README)
        self.assertIn(f"Rattle refused {len(harmless['refused'])} of them", BUGS_README)
        said = f"refused all {total}: {rattle['proofs']} by a proof, and {rattle['types']} by the type check"
        self.assertIn(said, BUGS_README)

    def test_speed(self):
        def ns(work, kind, language):
            return f"{results.speed(work, kind, language + ' same'):.1f}"

        for work, verb in (("dec", "decode"), ("enc", "encode")):
            cells = " | ".join(f"{ns(work, '4g', lang)} / {ns(work, '5g', lang)} ns" for lang in results.LANGUAGES)
            self.assertIn(f"| Time to {verb} a 4G / 5G packet | {cells} |", RESEARCH_README)
        send = [results.speed("send", "5g", lang + " same", "voice") for lang in results.LANGUAGES]
        self.assertIn(" | ".join(f"{s:,.0f} ns" for s in send), RESEARCH_README)
        self.assertIn(f"all three take about {round(min(send), -1):,.0f} ns", README)
        self.assertLess(max(send) / min(send), 1.01, "the docs say transmitting takes the same time within 1%")
        self.assertIn(
            f"decoding a 4G packet takes {ns('dec', '4g', 'rattle')} ns in Rattle, {ns('dec', '4g', 'c')} ns in C "
            f"and {ns('dec', '4g', 'rust')} ns in Rust",
            README,
        )
        self.assertIn(
            f"decoding 5G takes {ns('dec', '5g', 'rattle')} ns in Rattle and C, and {ns('dec', '5g', 'rust')} ns "
            "in Rust",
            README,
        )
        self.assertEqual(ns("dec", "5g", "rattle"), ns("dec", "5g", "c"))
        self.assertIn(
            f"a 4G packet takes {ns('enc', '4g', 'rattle')} ns in Rattle, {ns('enc', '4g', 'c')} ns in C and "
            f"{ns('enc', '4g', 'rust')} ns in Rust, and a 5G packet {ns('enc', '5g', 'rattle')}, "
            f"{ns('enc', '5g', 'c')} and {ns('enc', '5g', 'rust')} ns",
            README,
        )
        (c, _), c_more = results.worst("c")
        (rust, _), rust_more = results.worst("rust")
        self.assertIn(
            f"at most {c:.2f} times as long as in C and {rust:.2f} times as long as in Rust, which is always under "
            f"{-(-max(c_more, rust_more) // 1):.0f} ns more",
            README,
        )
        for kind in ("4g", "5g"):
            self.assertEqual(
                max(results.LANGUAGES, key=lambda lang: results.speed("enc", kind, lang + " same")),
                "rattle",
                "the README says Rattle is the slowest to encode",
            )

    def test_every_kind_of_traffic(self):
        kinds = {tuple(cell[:3]) for cell in results.load("speed", "speed.json")}
        works = (("dec", "4g"), ("dec", "5g"), ("enc", "4g"), ("enc", "5g"), ("send", "5g"))
        for traffic in {traffic for _, _, traffic in kinds}:
            cells = []
            for work, kind in works:
                times = [results.speed(work, kind, f"{lang} same", traffic) for lang in results.LANGUAGES]
                cells.append(" / ".join(f"{t:,.0f}" if work == "send" else f"{t:.1f}" for t in times))
            self.assertIn(f"| {' | '.join(cells)} |", SPEED_README, traffic)

    def test_model_checkers(self):
        c, rust = results.checkers("c"), results.checkers("rust")
        compiled = results.bugs("rust")["total"] - rust["built"]
        self.assertIn(
            f"| Bugs found by the safety check alone | {c['safety']} of {c['total']} | {rust['safety']} of "
            f"{rust['built']} that build |",
            BUGS_README,
        )
        self.assertIn(
            f"| Bugs found with the spec | {c['spec']} of {c['built']} | {rust['spec']} of {rust['built']} that "
            "build |",
            BUGS_README,
        )
        self.assertEqual(len(c["through found"]), 10)
        self.assertEqual(len(rust["through found"]), 10)
        self.assertIn("| Of the 10 that got past tests and fuzzing | all 10 | all 10 |", BUGS_README)

        def took(k):
            return f"{k['median seconds']:.2g} s at the median, {k['most seconds']:.2g} s at most"

        self.assertIn(f"| Time for one check, up to {c['max bytes']} bytes | {took(c)} | {took(rust)} |", BUGS_README)
        c_all, rust_all = results.every_size("c"), results.every_size("rust")
        self.assertIn(
            f"| Bugs found with the spec and a loop rule, for packets of every size | {c_all['found']} of "
            f"{c_all['built']} | {rust_all['found']} of {rust_all['built']} that build |",
            BUGS_README,
        )
        self.assertEqual((c_all["built"], rust_all["built"]), (c["built"], rust["built"]))
        self.assertEqual((len(c_all["through found"]), len(rust_all["through found"])), (10, 10))
        both = "for packets of every size |"
        self.assertIn(f"| C with the CBMC model checker and the spec, {both} {c_all['found']} |", README)
        self.assertIn(
            f"| Rust with the Kani model checker and the spec, {both} {rust_all['found'] + compiled} |", README
        )
        self.assertIn(
            f"| Bugs caught by a model checker and the spec, {both} {c_all['found']} of {c['total']} (CBMC) | "
            f"{rust_all['found'] + compiled} of {rust['total']} (Kani, and the compiler for {compiled}) | |",
            RESEARCH_README,
        )

    def test_sizes(self):
        sizes, allowed = results.sizes(), results.sizes_allowed() // 60

        def cell(seconds):
            return f"gave up after {allowed} min" if seconds is None else f"{seconds:.0f} s"

        for (size, c), (same, rust) in zip(sizes["c"], sizes["rust"], strict=True):
            self.assertEqual(size, same)
            self.assertIn(f"  | {size} bytes, no loop rule | {cell(c)} | {cell(rust)} | |", BUGS_README)
        c, rust = (results.every_size(language) for language in ("c", "rust"))
        proof, clean = results.rattle_seconds("edit"), results.rattle_seconds("clean")
        self.assertIn(
            f"{results.lines_written('c')} lines for C, {results.lines_written('rust')} for Rust and "
            f"{results.lines_written('rattle')} for Rattle",
            BUGS_README,
        )
        self.assertIn(
            f"all of our code again in {proof:.1f} s. A clean build takes {clean:.0f} s, since it first loads Rattle's "
            "saved proofs of its own library. On every core of the same machine, those are "
            f"{results.rattle_seconds('edit', 'every core'):.1f} s and "
            f"{results.rattle_seconds('clean', 'every core'):.1f} s",
            BUGS_README,
        )
        self.assertIn(
            f"  | Every size, with a loop rule | {cell(c['seconds'])} | {cell(rust['seconds'])} | "
            f"{proof:.1f} s after an edit, {clean:.0f} s clean |",
            BUGS_README,
        )
        self.assertIn(
            f"they also caught {c['found']} of {c['built']} bugs in C and {rust['found']} of the {rust['built']} that "
            "build in Rust",
            BUGS_README,
        )

    def test_libraries(self):
        def ns(work, kind, who):
            return f"{results.speed(work, kind, who + ' real'):.1f}"

        for work, verb in (("dec", "decode"), ("enc", "encode")):
            cells = " | ".join(f"{ns(work, '4g', who)} / {ns(work, '5g', who)} ns" for who in ("c", "rust"))
            self.assertIn(f"| Time to {verb} a 4G / 5G packet | {cells} |", SPEED_README)

    def test_the_packet_in_the_diagrams_is_the_one_in_the_readme(self):
        drawn = "".join(hexes for _, hexes, _, _ in constant(ROOT / "demo/diagrams/draw.py", "PACKET")).replace(" ", "")
        self.assertEqual(drawn, "34ff000d12345678000000850110090068656c6c6f")
        self.assertIn("printf hello | gtpuencode 305419896 up 9", README)
        self.assertIn(
            ("34ff000d", "tunnel=305419896 up flow=9"), {(t.split()[0], s) for t, s, _ in packets.PACKETS if t}
        )
        drawn = "".join(hexes for _, hexes, _, _ in constant(ROOT / "demo/diagrams/draw.py", "PACKET_4G")).replace(
            " ", ""
        )
        self.assertEqual(drawn, "30ff00051234567868656c6c6f")
        self.assertIn("00000000: 30ff 0005 1234 5678 6865 6c6c 6f", README)
        self.assertIn(("30ff0005 12345678 68656c6c6f", "tunnel=305419896", 5), packets.PACKETS)

    def test_same_bugs_diagram_was_drawn_from_its_table(self):
        # research/compare.py checks the table against what the decoders do. This checks the picture against the table.
        folder = ROOT / "demo/diagrams"
        table = json.loads((folder / "compare-1-same-bugs.json").read_text())
        png, at, said = (folder / "compare-1-same-bugs.png").read_bytes(), 8, None
        while at < len(png):
            size, kind = int.from_bytes(png[at : at + 4]), png[at + 4 : at + 8]
            if kind == b"tEXt" and png[at + 8 :].startswith(b"Description\0"):
                said = json.loads(png[at + 8 : at + 8 + size].partition(b"\0")[2])
            at += size + 12
        self.assertEqual(said, table, "run demo/diagrams/draw.py")
        for path in table["code"].values():
            self.assertTrue((ROOT / path).is_file(), path)

    def test_links_go_somewhere(self):
        for path in (*(ROOT / name for name in DOCS), RESEARCH / "bugs/BUGS.md"):
            for link in re.findall(r"\]\(([^)#]+)\)", path.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((path.parent / link).exists(), f"{path.relative_to(ROOT)} links to {link}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
