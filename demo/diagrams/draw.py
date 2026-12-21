#!/usr/bin/env python3
"""Draws the demo diagrams: two for background, four for the comparison, as PNGs. Needs matplotlib.
usage: demo/diagrams/draw.py [FOLDER]   FOLDER is where they go, this one by default

The recorded numbers come from research/results.py, so they can't drift from research/out. The five tests of
comparison 1 are what research/compare.py prints."""

import pathlib
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1]) if sys.argv[1:] else HERE
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent.parent / "research"))
import results  # noqa: E402
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15})

INK, MUTED, LINE = "#0F172A", "#475569", "#CBD5E1"
BLUE, BLUE_BG = "#2563EB", "#DBEAFE"
GREEN, GREEN_BG = "#15803D", "#DCFCE7"
RED, RED_BG = "#B91C1C", "#FEE2E2"
AMBER, AMBER_BG = "#A16207", "#FEF9C3"
GREY_BG = "#F1F5F9"


def canvas(title, subtitle):
    fig = plt.figure(figsize=(16, 9), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 160); ax.set_ylim(0, 90); ax.axis("off")
    ax.text(6, 83, title, fontsize=30, weight="bold", color=INK, va="center")
    ax.text(6, 77.5, subtitle, fontsize=17, color=MUTED, va="center")
    return fig, ax


def box(ax, x, y, w, h, fill, edge=None, radius=1.2, lw=1.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                fc=fill, ec=edge or fill, lw=lw))


def arrow(ax, x1, y1, x2, y2, color=MUTED, label=None, above=True):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=28, lw=2.5, color=color))
    if label:
        ax.text((x1 + x2) / 2, y1 + (2.4 if above else -2.4), label, ha="center", va="center", fontsize=15,
                weight="bold", color=color, family="DejaVu Sans Mono")


def banner(ax, y, text, fill=GREEN_BG, color=GREEN):
    box(ax, 6, y, 148, 8, fill)
    ax.text(80, y + 4, text, ha="center", va="center", fontsize=19, weight="bold", color=color)


def save(fig, name):
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)


# The 13-byte 4G packet from the README: field name, bytes, colour, what it means
PACKET_4G = [
    ("header", "30 ff 00 05", "#E2E8F0", "GTP-U header,\nlength 5"),
    ("tunnel", "12 34 56 78", "#BFDBFE", "tunnel\n305419896"),
    ("data", "68 65 6c 6c 6f", "#BBF7D0", "the data:\nhello"),
]

# The 21-byte 5G packet from the README
PACKET = [
    ("header", "34 ff 00 0d", "#E2E8F0", "GTP-U header,\nlength 13"),
    ("tunnel", "12 34 56 78", "#BFDBFE", "tunnel\n305419896"),
    ("next", "00 00 00 85", "#E2E8F0", "unused, and\n5G extension next"),
    ("5g", "01 10 09 00", "#FDE68A", "5G extension:\nup, flow 9"),
    ("data", "68 65 6c 6c 6f", "#BBF7D0", "the data:\nhello"),
]


def packet(ax, x, y, cell=4.6, h=9, labels=True, fields=PACKET):
    """Draws the packet byte by byte, from (x, y). Gives back where each field is."""
    spans = {}
    for name, hexes, fill, meaning in fields:
        start = x
        for b in hexes.split():
            box(ax, x, y, cell - 0.4, h, fill, edge="white", radius=0.5)
            ax.text(x + (cell - 0.4) / 2, y + h / 2, b, ha="center", va="center", fontsize=15, family="DejaVu Sans Mono",
                    color=INK)
            x += cell
        spans[name] = (start, x - 0.4)
        if labels:
            mid = (start + x - 0.4) / 2
            ax.plot([start, x - 0.4], [y - 1.2, y - 1.2], color=MUTED, lw=1.5)
            ax.text(mid, y - 2.6, meaning, ha="center", va="top", fontsize=13, color=INK, linespacing=1.3)
    return spans


def chips(ax, x, y, title, rows, fill=BLUE_BG, edge=BLUE, w=22, step=4.4):
    """A box of names and values, from (x, y) upwards. Gives back its height."""
    h = 8 + step * len(rows)
    box(ax, x, y, w, h, fill, edge)
    ax.text(x + w / 2, y + h - 3.4, title, ha="center", va="center", fontsize=14, weight="bold", color=INK)
    for i, (k, v) in enumerate(rows):
        ax.text(x + 2.5, y + h - 8.4 - i * step, k, va="center", fontsize=13, color=MUTED)
        ax.text(x + w - 1.8, y + h - 8.4 - i * step, v, va="center", ha="right", fontsize=13, weight="bold", color=INK,
                family="DejaVu Sans Mono")
    return h


IN_OUT_4G = [("tunnel", "305419896"), ("data", "hello")]
IN_OUT = [("tunnel", "305419896"), ("direction", "up"), ("flow", "9"), ("data", "hello")]


def round_trip():
    fig, ax = canvas("Background 1: What our Rattle program does",
                     "It puts data in a 4G or 5G tunnel packet, and takes it out again. Both programs are written in Rattle.")
    # One lane for each: 4G above, 5G below. The packets start at the same place, so their shared fields line up.
    for name, fields, rows, base, size, note in (
            ("4G", PACKET_4G, IN_OUT_4G, 51, 13, "the plain header, with no direction or flow"),
            ("5G", PACKET, IN_OUT, 19, 21, "adds an extension that names the direction and flow")):
        h = 8 + 4.4 * len(rows)
        mid = base + h / 2
        box(ax, 4, base - 2.5, 152, h + 5, GREY_BG, radius=1.5)
        chips(ax, 6, base, "What goes in", rows)
        chips(ax, 132, base, "What comes out", rows, GREEN_BG, GREEN)
        arrow(ax, 28.5, mid, 37.5, mid, BLUE, "encode")
        end = 38.5 + 3.95 * sum(len(hexes.split()) for _, hexes, _, _ in fields)
        arrow(ax, end + 1, mid, 131.5, mid, BLUE, "decode")
        ax.text(38.5, mid + 7.5, name, fontsize=20, weight="bold", color=BLUE, va="center")
        ax.text(45, mid + 7.5, f"packet, {size} bytes: {note}", fontsize=14, color=MUTED, va="center")
        packet(ax, 38.5, mid - 3.5, cell=3.95, h=7, fields=fields)
    banner(ax, 4.5, "Proved for every possible input, 4G and 5G: what comes out is exactly what went in")
    save(fig, "background-1-what-it-does.png")


def wireshark():
    fig, ax = canvas("Background 2: Is the packet right? Ask Wireshark",
                     "Wireshark is written by other people, in C, and shares no code with ours. It reads the same bytes.")
    spans = packet(ax, 30, 58, cell=4.8, labels=False)
    rows = [("tunnel", "tunnel", "305419896", "TEID 0x12345678 = 305419896"),
            ("5g", "direction", "up", "UL (uplink)"),
            ("5g", "flow", "9", "QFI 9")]
    fills = {name: fill for name, _, fill, _ in PACKET}
    for field, label in (("tunnel", "tunnel"), ("5g", "5G extension: direction and flow")):
        a, b = spans[field]
        ax.plot([a, b], [56.8, 56.8], color=MUTED, lw=1.5)
        ax.text((a + b) / 2, 54.6, label, ha="center", va="top", fontsize=13, color=INK)
    top, step = 45, 9
    ax.text(30, top + 1, "What we told gtpuencode to write", fontsize=15, weight="bold", color=MUTED)
    ax.text(84, top + 1, "What Wireshark reads", fontsize=15, weight="bold", color=MUTED)
    for i, (field, name, ours, theirs) in enumerate(rows):
        y = top - (i + 1) * step
        box(ax, 28, y, 50, 7, fills[field])
        ax.text(30, y + 3.5, name, va="center", color=MUTED)
        ax.text(76, y + 3.5, ours, va="center", ha="right", weight="bold", family="DejaVu Sans Mono", color=INK)
        ax.text(80.5, y + 3.5, "=", va="center", ha="center", fontsize=22, weight="bold", color=GREEN)
        box(ax, 83, y, 52, 7, GREEN_BG)
        ax.text(85, y + 3.5, theirs, va="center", weight="bold", family="DejaVu Sans Mono", color=INK)
    banner(ax, 4, "Proofs check our code against our spec. Wireshark checks the spec: 400 of 400 packets agree")
    save(fig, "background-2-wireshark.png")


# research/compare.py's five tests: (title, (C, Rust, Rattle)), each cell (colour, headline, detail)
OK = lambda h, d="": (GREEN, h, d)
BAD = lambda h, d="": (RED, h, d)
STOP = OK("Doesn't build", "the proof fails")
TESTS = [
    ("An ordinary 5G packet", "", (OK("Correct"), OK("Correct"), OK("Correct"))),
    ("A hostile packet", "its extension says it is 0 bytes long", (OK("Refused"), OK("Refused"), OK("Refused"))),
    ("Bug: delete the check for length 0", "the bug behind CVE-2023-23846",
     (BAD("Hangs", "our tests catch it"), BAD("Crashes", "our tests catch it"), STOP)),
    ("Bug: delete the check that it fits", "then send a packet that is too short",
     (BAD("Wrong answer", "our tests catch it"), BAD("Crashes", "our tests catch it"), STOP)),
    ("Bug: change one number, 64 to 65", "",
     (BAD("Wrong answer", "all 18 tests pass"), BAD("Wrong answer", "all 18 tests pass"), STOP)),
]


def same_bug():
    fig, ax = canvas("Comparison 1: The same decoder in C, Rust and Rattle",
                     "The same five tests, the same bugs, built and run live by research/compare.py")
    cols, x0, w, h, gap = ["C", "Rust", "Rattle"], 58, 31, 8.6, 1.4
    for j, name in enumerate(cols):
        x = x0 + j * (w + gap)
        box(ax, x, 63, w, 6.5, BLUE if name == "Rattle" else "#334155")
        ax.text(x + w / 2, 66.25, name, ha="center", va="center", fontsize=20, weight="bold", color="white")
    for i, (title, note, cells) in enumerate(TESTS):
        y = 52.5 - i * (h + gap)
        if i == 2:
            ax.plot([6, 154], [y + h + gap / 2 + 0.3] * 2, color=MUTED, lw=1.5, ls=(0, (4, 3)))
        ax.text(6, y + h / 2 + (1.6 if note else 0), f"{i + 1}. {title}", va="center", fontsize=16, weight="bold",
                color=INK)
        if note:
            ax.text(8.6, y + h / 2 - 2.4, note, va="center", fontsize=13, color=MUTED)
        for j, (color, head, detail) in enumerate(cells):
            x = x0 + j * (w + gap)
            box(ax, x, y, w, h, GREEN_BG if color == GREEN else RED_BG)
            ax.text(x + w / 2, y + h / 2 + (1.7 if detail else 0), head, ha="center", va="center", fontsize=17,
                    weight="bold", color=color)
            if detail:
                ax.text(x + w / 2, y + h / 2 - 2.3, detail, ha="center", va="center", fontsize=13, color=INK)
    ax.text(6, 4.5, "C and Rust compile every one of these bugs with no warnings. "
            "Rattle refuses to build all three, so there is nothing to run.", fontsize=15, color=INK)
    save(fig, "compare-1-same-bugs.png")


STAGES = [("Compiler", "#64748B"), ("Our 18 tests", "#93C5FD"), ("20 s of fuzzing", "#C4B5FD"), ("Proofs", GREEN)]


def bars():
    """(language, how many each stage stops, how many get through), from the recorded results."""
    out = []
    for name, language in (("C", "c"), ("Rust", "rust")):
        b = results.bugs(language)
        out.append((name, [b["compiler"], b["tests"], b["fuzz"], 0], len(b["through"])))
    r = results.rattle_bugs()
    return out + [("Rattle", [0, 0, 0, r["refused"]], r["total"] - r["refused"])]


def bugs():
    total = results.rattle_bugs()["total"]
    fig, ax = canvas(f"Comparison 2: {total} small bugs. How many get through?",
                     "Each is one small change: a number one up or down, an operator swapped, a check deleted. "
                     f"The same {total} in each language.")
    left, scale, h = 22, 1.08 * 95 / total, 11
    for i, (lang, stops, through) in enumerate(bars()):
        y = 52 - i * 17
        ax.text(left - 2, y + h / 2, lang, ha="right", va="center", fontsize=22, weight="bold", color=INK)
        x = left
        for (stage, color), n in zip(STAGES, stops):
            if not n:
                continue
            ax.add_patch(plt.Rectangle((x, y), n * scale, h, fc=color, ec="white", lw=2))
            if n >= 10:
                label = f"{stage}: {n}" if stage != "Proofs" else f"Proofs stop all {n} at build time"
                ax.text(x + n * scale / 2, y + h / 2, label, ha="center", va="center", fontsize=16, weight="bold",
                        color="white" if stage in ("Compiler", "Proofs") else INK)
            else:
                ax.text(x + n * scale / 2, y + h + 1.6, f"{stage}: {n}", ha="center", va="center", fontsize=13,
                        color=MUTED)
            x += n * scale
        if through:
            ax.add_patch(plt.Rectangle((x, y), through * scale, h, fc=RED, ec="white", lw=2))
            ax.text(x + through * scale + 2, y + h / 2, f"{through} get through\nand would ship", va="center",
                    fontsize=17, weight="bold", color=RED, linespacing=1.2)
        else:
            ax.text(x + 2, y + h / 2, "0 get through", va="center", fontsize=17, weight="bold", color=GREEN)
    missed = [results.bugs(language)["through"] for language in ("c", "rust")]
    same = "the same " if sorted(missed[0]) == sorted(missed[1]) else ""
    ax.text(6, 11, f"C and Rust miss {same}{len(missed[0])}, such as changing 64 to 65 (test 5 in comparison 1).",
            fontsize=16, color=INK)
    h_ = results.harmless()
    ax.text(6, 5.5, f"The cost: Rattle also refused {len(h_['refused'])} of {h_['total']} rewrites that didn't change "
            "what the code does.", fontsize=16, color=INK)
    save(fig, "compare-2-95-bugs.png")


def checker_sizes(language):
    """What a model checker managed, from out/bugs/sizes.json, in two lines."""
    tried = results.sizes()[language]
    took = lambda seconds: f"{seconds / 60:.0f} min" if seconds >= 120 else f"{seconds:.0f} s"
    said = [f"{size} bytes: {took(seconds)}" if seconds is not None else
            f"{size} bytes: gave up after {results.sizes_allowed() // 60} min" for size, seconds in tried]
    said[0] = "Up to " + said[0]
    said[1:2] = [said[1].replace(" bytes", "")] if len(said) > 2 else said[1:2]
    return ", ".join(said[:2]) + ("\n" + ", ".join(said[2:]) if said[2:] else "")


def checkers_():
    c, rust = results.checkers("c"), results.checkers("rust")
    fig, ax = canvas("Comparison 3: Add a model checker. What is different?",
                     f"CBMC for C and Kani for Rust try every input up to {c['max bytes']} bytes, against the spec written "
                     "again in C and Rust.")
    left, scale, h = 22, 1.08, 7
    rows = []
    for name, language, k in (("C", "c", c), ("Rust", "rust", rust)):
        b = results.bugs(language)
        rows.append((name, [("Compiler, tests and fuzzing", b["caught"], "#93C5FD"),
                            (f"{'CBMC' if language == 'c' else 'Kani'} + spec", b["total"] - b["caught"], AMBER_BG)],
                     b["total"] - b["caught"] - len(k["through found"])))
    r = results.rattle_bugs()
    rows.append(("Rattle", [("Proofs, as it builds", r["refused"], GREEN)], r["total"] - r["refused"]))
    for i, (name, parts, through) in enumerate(rows):
        y = 60 - i * 9.5
        ax.text(left - 2, y + h / 2, name, ha="right", va="center", fontsize=20, weight="bold", color=INK)
        x = left
        for label, n, color in parts:
            ax.add_patch(plt.Rectangle((x, y), n * scale, h, fc=color, ec="white", lw=2))
            if n >= 20:
                ax.text(x + n * scale / 2, y + h / 2, f"{label}: {n}", ha="center", va="center", fontsize=14,
                        weight="bold", color="white" if color == GREEN else INK)
            else:
                ax.text(x + n * scale, y + h + 1.4, f"then {label}: {n}", ha="right", va="center", fontsize=13,
                        weight="bold", color=AMBER)
            x += n * scale
        ax.text(x + 2, y + h / 2, f"{through} get through", va="center", fontsize=16, weight="bold",
                color=GREEN if not through else RED)
    ax.text(6, 35, "All three catch every bug. The difference is in how:", fontsize=16, weight="bold", color=INK)
    cols = [("C", 52), ("Rust", 86), ("Rattle", 120)]
    for name, x in cols:
        ax.text(x + 16, 30.5, name, ha="center", va="center", fontsize=15, weight="bold", color=BLUE if name == "Rattle" else INK)
    table = [
        ("What you add", ["CBMC, a harness, and the\nspec written again in C", "Kani, a harness, and the\nspec written again in Rust",
                          "Nothing more: the spec\nis part of the code"]),
        ("Which packets", [checker_sizes("c"), checker_sizes("rust"), "Every packet, of any size"]),
        ("Can it be skipped?", ["Yes: a separate tool,\nrun only if someone does", "Yes: a separate tool,\nrun only if someone does",
                                "No: if a proof fails,\nthere is no program"]),
        ("What is checked", ["The source; the compiler\nis trusted", "The source; the compiler\nis trusted",
                             "The program that ships,\nby the verified backend"]),
    ]
    rh = 6.2
    for i, (label, cells) in enumerate(table):
        y = 26.5 - (i + 1) * rh
        box(ax, 6, y + 0.3, 148, rh - 0.6, GREY_BG if i % 2 else "#F8FAFC", radius=0.8)
        ax.text(8, y + rh / 2, label, va="center", fontsize=14, weight="bold", color=INK)
        for (name, x), cell in zip(cols, cells):
            ax.text(x + 16, y + rh / 2, cell, ha="center", va="center", fontsize=12, linespacing=1.15,
                    weight="bold" if name == "Rattle" else "normal", color=GREEN if name == "Rattle" else INK)
    save(fig, "compare-3-model-checkers.png")


LANGS = [("C", "#334155"), ("Rust", "#94A3B8"), ("Rattle", BLUE)]


def speed():
    """From research/out/speed.json: the median of 25 runs, for the mixed traffic of research/traffic.py."""
    ns = results.speed
    fig, ax = canvas("Comparison 4: Is Rattle slower?",
                     "The same decoder in each language, on one core of a Ryzen 9 7900X. Median of 25 runs. "
                     "Lower is faster.")
    for p, (work, title, top) in enumerate([("dec", "Decode one packet", 4), ("enc", "Encode one packet", 11)]):
        x0, w, base, height = 8 + p * 77, 70, 39.5, 21
        ax.text(x0, 71, title, fontsize=19, weight="bold", color=INK, va="center")
        ax.text(x0, 67.3, "time in nanoseconds (ns)", fontsize=14, color=MUTED, va="center")
        ax.plot([x0, x0 + w], [base, base], color=MUTED, lw=1.5)
        for g, kind in enumerate(("4g", "5g")):
            gx = x0 + 4 + g * 34
            ax.text(gx + 14, base - 2.6, kind.upper(), ha="center", va="center", fontsize=17, weight="bold", color=INK)
            for b, (lang, color) in enumerate(LANGS):
                v = ns(work, kind, f"{lang.lower()} same")
                bh = v / top * height
                ax.add_patch(plt.Rectangle((gx + b * 9.6, base), 8.6, bh, fc=color, ec="none"))
                ax.text(gx + b * 9.6 + 4.3, base + bh + 1.6, f"{v:.1f} ns", ha="center", va="center", fontsize=14,
                        weight="bold", color=BLUE if lang == "Rattle" else INK)
    for b, (lang, color) in enumerate(LANGS):
        ax.add_patch(plt.Rectangle((112 + b * 14, 81.7), 2.5, 2.6, fc=color, ec="none"))
        ax.text(115.3 + b * 14, 83, lang, va="center", fontsize=16, weight="bold", color=INK)

    # The table under the bars: one row for each point, one column for each language
    cols = [("C", 72), ("Rust", 99), ("Rattle", 126)]
    head, rows_top, rh = 29.5, 26.5, 6.6
    for name, x in cols:
        ax.text(x + 12, head, name, ha="center", va="center", fontsize=15, weight="bold", color=BLUE if name == "Rattle" else INK)
    sends = [ns("send", "5g", f"{lang.lower()} same", "voice") / 1000 for lang, _ in LANGS]
    r = lambda other: ns("dec", "4g", "rattle same") / ns("dec", "4g", f"{other} same")
    rows = [
        ("Encode and send a 5G packet through Linux", "the same, within 1%  (1 µs = 1,000 ns)", BLUE_BG,
         [f"{s:.2f} µs" for s in sends]),
        ("Rattle's slowest case: decode 4G", f"{r('c'):.1f}x as long as C, {r('rust'):.1f}x as long as Rust: under 1 ns more",
         GREY_BG, [f"{ns('dec', '4g', f'{lang.lower()} same'):.1f} ns" for lang, _ in LANGS]),
        # As research/speed/build.sh and rattle.sh built them. The link flags move C's decoder in memory: without them,
        # C took up to 1 ns more on this machine.
        ("How each was built", "for x86-64 with AVX2; C's link flags move its time by up to 1 ns", GREY_BG,
         ["clang 18, -O3\nLTO, linked by lld", "rustc, opt-level 3\nfat LTO", "Rattle's own O3\nbackend, not LLVM"], 12.5),
    ]
    for i, (label, note, fill, cells, *size) in enumerate(rows):
        y = rows_top - (i + 1) * rh
        box(ax, 6, y + 0.3, 148, rh - 0.6, fill, radius=0.8)
        ax.text(8, y + rh / 2 + 1, label, va="center", fontsize=14, weight="bold", color=INK)
        ax.text(8, y + rh / 2 - 1.6, note, va="center", fontsize=12, color=MUTED)
        for (name, x), cell in zip(cols, cells):
            ax.text(x + 12, y + rh / 2, cell, ha="center", va="center", fontsize=size[0] if size else 14, weight="bold",
                    linespacing=1.15,
                    color=BLUE if name == "Rattle" and cell != "n/a" else INK if cell != "n/a" else MUTED)
    save(fig, "compare-4-speed.png")


if __name__ == "__main__":
    round_trip(); wireshark(); same_bug(); bugs(); checkers_(); speed()
