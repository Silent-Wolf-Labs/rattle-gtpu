#!/usr/bin/env python3
"""Draws the demo diagrams: two for background, four for the comparison, as PNGs. Needs matplotlib.
usage: demo/diagrams/draw.py [FOLDER]   FOLDER is where they go, this one by default

The recorded numbers come from research/results.py, so they can't drift from the recorded data. The five tests of
comparison 1 are what research/compare.py prints."""

import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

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
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 90)
    ax.axis("off")
    ax.text(6, 83, title, fontsize=30, weight="bold", color=INK, va="center")
    ax.text(6, 77.5, subtitle, fontsize=17, color=MUTED, va="center")
    return fig, ax


def box(ax, x, y, w, h, fill, edge=None, radius=1.2, lw=1.5):
    ax.add_patch(
        FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}", fc=fill, ec=edge or fill, lw=lw)
    )


def arrow(ax, x1, y1, x2, y2, color=MUTED, label=None, above=True):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=28, lw=2.5, color=color))
    if label:
        ax.text(
            (x1 + x2) / 2,
            y1 + (2.4 if above else -2.4),
            label,
            ha="center",
            va="center",
            fontsize=15,
            weight="bold",
            color=color,
            family="DejaVu Sans Mono",
        )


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
            ax.text(
                x + (cell - 0.4) / 2,
                y + h / 2,
                b,
                ha="center",
                va="center",
                fontsize=15,
                family="DejaVu Sans Mono",
                color=INK,
            )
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
        ax.text(
            x + w - 1.8,
            y + h - 8.4 - i * step,
            v,
            va="center",
            ha="right",
            fontsize=13,
            weight="bold",
            color=INK,
            family="DejaVu Sans Mono",
        )
    return h


IN_OUT_4G = [("tunnel", "305419896"), ("data", "hello")]
IN_OUT = [("tunnel", "305419896"), ("direction", "up"), ("flow", "9"), ("data", "hello")]


def round_trip():
    fig, ax = canvas(
        "Background 1: What our Rattle program does",
        "It puts data in a 4G or 5G tunnel packet, and takes it out again. Both programs are written in Rattle.",
    )
    # One lane for each: 4G above, 5G below. The packets start at the same place, so their shared fields line up.
    for name, fields, rows, base, size, note in (
        ("4G", PACKET_4G, IN_OUT_4G, 51, 13, "the plain header, with no direction or flow"),
        ("5G", PACKET, IN_OUT, 19, 21, "adds an extension that names the direction and flow"),
    ):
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
    fig, ax = canvas(
        "Background 2: Is the packet right? Ask Wireshark",
        "Wireshark is written by other people, in C, and shares no code with ours. It reads the same bytes.",
    )
    spans = packet(ax, 30, 58, cell=4.8, labels=False)
    rows = [
        ("tunnel", "tunnel", "305419896", "TEID 0x12345678 = 305419896"),
        ("5g", "direction", "up", "UL (uplink)"),
        ("5g", "flow", "9", "QFI 9"),
    ]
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
def OK(heading, detail=""):
    """A green cell in Comparison 1's table: a result that is right."""
    return (GREEN, heading, detail)


def BAD(heading, detail=""):
    """A red cell: a result that is wrong."""
    return (RED, heading, detail)


STOP = OK("Doesn't build", "the proof fails")
TESTS = [
    ("An ordinary 5G packet", "", (OK("Correct"), OK("Correct"), OK("Correct"))),
    ("A hostile packet", "its extension says it is 0 bytes long", (OK("Refused"), OK("Refused"), OK("Refused"))),
    (
        "Bug: delete the check for length 0",
        "the bug behind CVE-2023-23846",
        (BAD("Hangs", "our tests catch it"), BAD("Crashes", "our tests catch it"), STOP),
    ),
    (
        "Bug: delete the check that it fits",
        "then send a packet that is too short",
        (BAD("Wrong answer", "our tests catch it"), BAD("Crashes", "our tests catch it"), STOP),
    ),
    (
        "Bug: change one number, 64 to 65",
        "",
        (BAD("Wrong answer", "all 18 tests pass"), BAD("Wrong answer", "all 18 tests pass"), STOP),
    ),
]


def same_bug():
    fig, ax = canvas(
        "Comparison 1: The same decoder in C, Rust and Rattle",
        "The same five tests, the same bugs, built and run live by research/compare.py",
    )
    cols, x0, w, h, gap = ["C", "Rust", "Rattle"], 58, 31, 8.6, 1.4
    for j, lang in enumerate(cols):
        x = x0 + j * (w + gap)
        box(ax, x, 63, w, 6.5, TINT[lang], LANG[lang], lw=2.5)
        lang_name(ax, lang, x + w / 2, 66.25, fontsize=20, size=4.4, color=INK)
    for i, (title, note, cells) in enumerate(TESTS):
        y = 52.5 - i * (h + gap)
        if i == 2:
            ax.plot([6, 154], [y + h + gap / 2 + 0.3] * 2, color=MUTED, lw=1.5, ls=(0, (4, 3)))
        ax.text(
            6, y + h / 2 + (1.6 if note else 0), f"{i + 1}. {title}", va="center", fontsize=16, weight="bold", color=INK
        )
        if note:
            ax.text(8.6, y + h / 2 - 2.4, note, va="center", fontsize=13, color=MUTED)
        for j, (color, head, detail) in enumerate(cells):
            x = x0 + j * (w + gap)
            box(ax, x, y, w, h, GREEN_BG if color == GREEN else RED_BG)
            ax.text(
                x + w / 2,
                y + h / 2 + (1.7 if detail else 0),
                head,
                ha="center",
                va="center",
                fontsize=17,
                weight="bold",
                color=color,
            )
            if detail:
                ax.text(x + w / 2, y + h / 2 - 2.3, detail, ha="center", va="center", fontsize=13, color=INK)
    ax.text(
        6,
        4.5,
        "C and Rust compile every one of these bugs with no warnings. "
        "Rattle refuses to build all three, so there is nothing to run.",
        fontsize=15,
        color=INK,
    )
    save(fig, "compare-1-same-bugs.png")


STAGES = [("Compiler", "#64748B"), ("Our 18 tests", "#93C5FD"), ("20 s of fuzzing", "#C4B5FD"), ("Proofs", GREEN)]


SHORT = {"20 s of fuzzing": "Fuzzing", "Our 18 tests": "Tests"}
# Each language's colours, from its logo: one shade for each stage. The model checker's band is striped.
BRAND = {
    "C": {
        "Compiler": "#004482",
        "Our 18 tests": "#659AD2",
        "20 s of fuzzing": "#B9D3EE",
        "Model checker + spec": "#00599C",
    },
    "Rust": {
        "Compiler": "#4A4A48",
        "Our 18 tests": "#B7643C",
        "20 s of fuzzing": "#EBC2A6",
        "Model checker + spec": "#7A3B1E",
    },
    "Rattle": {"Proofs": GREEN, "Type check": "#14532D"},
}
LOGOS = {"C": HERE / "logos" / "c.png", "Rust": HERE / "logos" / "rust.png"}


# Each language's colour in every comparison: from the C and Rust logos, and green for Rattle, whose bars show proofs.
LANG = {"C": "#00599C", "Rust": "#B7643C", "Rattle": GREEN}
TINT = {"C": "#E1ECF7", "Rust": "#F7E6DC", "Rattle": GREEN_BG}


def lang_name(ax, lang, x, y, fontsize=22, size=4.8, color=None):
    """A language's name centred at (x, y), with its logo just left of it, if it has one."""
    color = color or (LANG["Rattle"] if lang == "Rattle" else INK)
    if lang not in LOGOS:
        ax.text(x, y, lang, ha="center", va="center", fontsize=fontsize, weight="bold", color=color)
        return
    gap, text = size * 0.25, len(lang) * fontsize * 0.087
    left = x - (size + gap + text) / 2
    logo(ax, LOGOS[lang], left + size / 2, y, size)
    ax.text(left + size + gap, y, lang, ha="left", va="center", fontsize=fontsize, weight="bold", color=color)


def dark(color):
    """Whether white text reads better than dark text on this colour."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5


def logo(ax, path, x, y, height):
    """Draw a logo, centred at (x, y), the given height in chart units (which are square)."""
    image = plt.imread(path)
    width = height * image.shape[1] / image.shape[0]
    ax.imshow(image, extent=(x - width / 2, x + width / 2, y - height / 2, y + height / 2), zorder=5)
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 90)
    ax.set_aspect("auto")
    return width


def bugs():
    """One chart: for each language, a bar of the 95 bugs for each way of looking for them, stacked by what stopped
    each bug first, the largest at the bottom, in the language's own colours."""
    total = results.rattle_bugs()["total"]
    fig, ax = canvas(
        f"Comparison 2: {total} small bugs. How many get through?",
        "Each is one small change: a number one up or down, an operator swapped, a check deleted. "
        f"The same {total} in each language.",
    )
    k = results.checkers("c")
    groups = []
    for name, language, tool in (("C", "c", "CBMC"), ("Rust", "rust", "Kani")):
        b, found = results.bugs(language), len(results.checkers(language)["through found"])
        first = [("Compiler", b["compiler"]), ("Our 18 tests", b["tests"]), ("20 s of fuzzing", b["fuzz"])]
        groups.append(
            (
                name,
                [
                    ("Tests and\nfuzzing", first, len(b["through"])),
                    (f"Then {tool}\nand the spec", [*first, (tool, found)], len(b["through"]) - found),
                ],
            )
        )
    r = results.rattle_bugs()
    parts_ = [("Proofs", r["proofs"]), ("Type check", r["types"])]
    groups.append(("Rattle", [("Types and proofs,\nas it builds", parts_, r["total"] - r["refused"])]))
    base, scale, w, GAP = 21, 46 / total, 13, 6
    ax.plot([8, 152], [base, base], color=MUTED, lw=1.5)
    ax.plot([8, 152], [base + total * scale] * 2, color=LINE, lw=1.5, ls="--", zorder=0)
    ax.text(7.5, base + total * scale, f"all {total}", ha="right", va="center", fontsize=12, color=MUTED)
    for g, (name, bars) in enumerate(groups):
        center = 31 + g * 50
        lang_name(ax, name, center, 10.5)
        for b_, (label, parts, through) in enumerate(bars):
            left = center - (len(bars) * w + (len(bars) - 1) * GAP) / 2 + b_ * (w + GAP)
            # The stages that caught bugs, the largest at the bottom.
            y, side = base, []
            for stage, n in sorted((p_ for p_ in parts if p_[1]), key=lambda p_: -p_[1]):
                checker = stage in ("CBMC", "Kani")
                color = BRAND[name]["Model checker + spec" if checker else stage]
                ax.add_patch(
                    plt.Rectangle(
                        (left, y), w, n * scale, fc=color, ec="white", lw=1.5, hatch="//" if checker else None
                    )
                )
                if n * scale >= 4:
                    if checker:
                        # A solid patch behind the words, so the stripes don't run through them.
                        ax.add_patch(plt.Rectangle((left + 1, y + n * scale / 2 - 1.5), w - 2, 3, fc=color, ec="none"))
                    tall = n * scale >= 9
                    ax.text(
                        left + w / 2,
                        y + n * scale / 2,
                        f"{SHORT.get(stage, stage)}{chr(10) if tall else ': '}{n}",
                        ha="center",
                        va="center",
                        fontsize=17 if tall else 13,
                        weight="bold",
                        linespacing=1.2,
                        color="white" if dark(color) else INK,
                    )
                else:
                    side.append((y + n * scale / 2, f"{SHORT.get(stage, stage)}: {n}"))
                y += n * scale
            # Numbers too small to fit go beside the bar, on the outer side of its group.
            # Spread apart, so that labels of neighbouring thin segments don't overlap.
            # The first stays under the dashed line at the top.
            out, last = b_ == 0, base + total * scale + 1
            for at, text in sorted(side, reverse=True):
                at = min(at, last - 2.3)
                last = at
                ax.text(
                    left - 0.8 if out else left + w + 0.8,
                    at,
                    text,
                    ha="right" if out else "left",
                    va="center",
                    fontsize=11.5,
                    weight="bold",
                    color=MUTED,
                )
            ax.text(
                left + w / 2,
                base + total * scale + 1.2,
                f"{total - through} / {total}\ncaught",
                ha="center",
                va="bottom",
                fontsize=17,
                weight="bold",
                color=RED if through else GREEN,
                linespacing=1.05,
            )
            ax.text(
                left + w / 2, base - 3.4, label, ha="center", va="center", fontsize=12.5, color=MUTED, linespacing=1.15
            )
    missed = [results.bugs(language)["through"] for language in ("c", "rust")]
    same = "the same " if sorted(missed[0]) == sorted(missed[1]) else ""
    h_ = results.harmless()
    ax.text(
        6,
        5.2,
        f"With tests and fuzzing, C and Rust miss {same}{len(missed[0])}, such as 64 to 65 (comparison 1, test 5). "
        f"A model checker with the spec catches them, up to {k['max bytes']} bytes.",
        fontsize=13,
        color=INK,
    )
    ax.text(
        6,
        2,
        f"Comparison 3 shows how Rattle still differs. Rattle also refused {len(h_['refused'])} of {h_['total']} "
        "rewrites that didn't change what the code does.",
        fontsize=13,
        color=INK,
    )
    save(fig, "compare-2-95-bugs.png")


def checkers_():
    """Bars: how long C's and Rust's model checkers took to check the correct decoder, for each size of packet up to
    which they looked, and how long Rattle took to build it and prove it for every size. Then what else differs."""
    k = results.checkers("c")
    sizes, allowed, proof = results.sizes(), results.sizes_allowed(), results.rattle_proof_seconds()
    fig, ax = canvas(
        "Comparison 3: All three catch every bug. What's different?",
        "Time to check the correct decoder against the spec, for every possible packet up to each size.",
    )
    base, top = 29, 66
    scale = (top - base) / allowed
    ax.plot([8, 152], [base, base], color=MUTED, lw=1.5)
    ax.plot([8, 152], [top, top], color=LINE, lw=1.5, ls="--", zorder=0)
    ax.text(7.5, top, f"{allowed // 60} min", ha="right", va="center", fontsize=12, color=MUTED)
    ax.text(7.5, base, "0", ha="right", va="center", fontsize=12, color=MUTED)
    w, gap = 8.5, 2.5
    groups = [
        (
            name,
            [(f"{size} bytes", seconds) for size, seconds in sizes[language]]
            + [(f"Any size over\n{sizes[language][-1][0]} bytes", "not reached")],
        )
        for name, language in (("C", "c"), ("Rust", "rust"))
    ]
    groups.append(("Rattle", [("Every size,\nat once", proof)]))
    for g, (name, bars) in enumerate(groups):
        center = 33 + g * 50
        main = BRAND[name]["Our 18 tests" if name != "Rattle" else "Proofs"]
        edge = BRAND[name]["Compiler"] if name != "Rattle" else GREEN
        lang_name(ax, name, center, 19.5)
        for b, (label, seconds) in enumerate(bars):
            left = center - (len(bars) * w + (len(bars) - 1) * gap) / 2 + b * (w + gap)
            ax.text(
                left + w / 2, base - 3, label, ha="center", va="center", fontsize=12.5, color=MUTED, linespacing=1.15
            )
            if seconds == "not reached":
                ax.text(
                    left + w / 2,
                    base + 2.5,
                    "not\nreached",
                    linespacing=1.1,
                    ha="center",
                    va="center",
                    fontsize=15,
                    weight="bold",
                    color=RED,
                )
            elif seconds is None:
                # It ran out of time: a bar to the limit, striped, with an arrow for the time it would still need.
                ax.add_patch(plt.Rectangle((left, base), w, top - base, fc=main, ec=edge, lw=1.5, hatch="//"))
                ax.annotate(
                    "",
                    (left + w / 2, top + 3.4),
                    (left + w / 2, top + 0.4),
                    arrowprops={"arrowstyle": "-|>", "color": RED, "lw": 2.5, "mutation_scale": 22},
                )
                ax.text(
                    left + w / 2,
                    top + 6.3,
                    f"gave up after {allowed // 60} min",
                    ha="center",
                    va="center",
                    fontsize=14,
                    weight="bold",
                    color=RED,
                )
            else:
                ax.add_patch(plt.Rectangle((left, base), w, seconds * scale, fc=main, ec="none"))
                ax.text(
                    left + w / 2,
                    base + seconds * scale + 1.8,
                    f"{seconds:.0f} s",
                    ha="center",
                    va="center",
                    fontsize=16,
                    weight="bold",
                    color=GREEN if name == "Rattle" else INK,
                )
    lines = [
        (
            "Set-up:",
            "In Rattle, the rules and proofs are written in the language, and its compiler checks them. "
            "C and Rust use a separate tool and a harness.",
        ),
        (
            "Skipping:",
            "The model checker runs only if someone runs it. Rattle builds no program unless every proof passes.",
        ),
        (
            "What's checked:",
            "CBMC and Kani check the source and trust the compiler. Rattle's proofs cover the program that ships.",
        ),
        (
            "Note:",
            f"All 95 bugs show in packets of {k['max bytes']} bytes or fewer, so the limit didn't matter here. "
            f"Rattle's {proof:.0f} s includes building it,",
        ),
        ("", "and uses Rattle's saved proofs of its own library: proving that too takes a few minutes."),
    ]
    for i, (lead, text) in enumerate(lines):
        y = 13.6 - i * 2.95
        ax.text(6, y, lead, fontsize=13, weight="bold", color=INK, va="center")
        ax.text(24, y, text, fontsize=13, color=INK if i < 3 else MUTED, va="center")
    save(fig, "compare-3-differences.png")


LANGS = [(lang, LANG[lang]) for lang in ("C", "Rust", "Rattle")]


def speed():
    """From research/speed/results/speed.json: the median of 25 runs. Three charts, each with its own scale: decoding
    and encoding on the mixed traffic of research/speed/traffic.py, and encoding then transmitting voice-sized packets
    over loopback."""
    ns = results.speed
    fig, ax = canvas(
        "Comparison 4: Is Rattle slower?",
        "The same decoder in each language, on one core of a Ryzen 9 7900X. Median of 25 runs. Lower is faster.",
    )

    def time(work, kind, lang, traffic="mixed"):
        return ns(work, kind, f"{lang.lower()} same", traffic)

    panels = [
        (
            "Decode one packet",
            "mixed traffic",
            [("4G", "dec", "4g", "mixed"), ("5G", "dec", "5g", "mixed")],
            4,
            "{:.1f}",
        ),
        (
            "Encode one packet",
            "mixed traffic",
            [("4G", "enc", "4g", "mixed"), ("5G", "enc", "5g", "mixed")],
            11,
            "{:.1f}",
        ),
        (
            "Encode, then transmit over loopback",
            "voice-sized 5G packets",
            [("5G", "send", "5g", "voice")],
            2400,
            "{:,.0f}",
        ),
    ]
    base, height = 32, 29
    for p, (title, traffic, groups, top, fmt) in enumerate(panels):
        # One group of bars gets wider ones, so that its longer numbers fit over them.
        w, gap = (4.6, 0.6) if len(groups) > 1 else (8.5, 1.5)
        x0, pw = 6 + p * 51, 47
        ax.text(x0, 71, title, fontsize=16, weight="bold", color=INK, va="center")
        ax.text(x0, 67.5, f"time in nanoseconds (ns), {traffic}", fontsize=12.5, color=MUTED, va="center")
        ax.plot([x0, x0 + pw], [base, base], color=MUTED, lw=1.5)
        ax.text(x0, base + height + 1.3, f"{top:,} ns", ha="left", va="center", fontsize=10.5, color=MUTED)
        ax.plot([x0, x0 + pw], [base + height] * 2, color=LINE, lw=1, ls="--", zorder=0)
        group = len(LANGS) * w + (len(LANGS) - 1) * gap
        for g, (label, work, kind, traffic_) in enumerate(groups):
            gx = x0 + pw * (g + 0.5) / len(groups) - group / 2
            ax.text(gx + group / 2, base - 2.6, label, ha="center", va="center", fontsize=16, weight="bold", color=INK)
            for b, (lang, color) in enumerate(LANGS):
                v = time(work, kind, lang, traffic_)
                bh = v / top * height
                ax.add_patch(plt.Rectangle((gx + b * (w + gap), base), w, bh, fc=color, ec="none"))
                ax.text(
                    gx + b * (w + gap) + w / 2,
                    base + bh + 1.4,
                    fmt.format(v),
                    ha="center",
                    va="center",
                    fontsize=12.5,
                    weight="bold",
                    color=LANG["Rattle"] if lang == "Rattle" else INK,
                )
    # The legend: each colour, then the language's logo and name.
    x = 112
    for lang, color in LANGS:
        width = len(lang) * 1.39 + (3.4 * 1.25 if lang in LOGOS else 0)
        ax.add_patch(plt.Rectangle((x, 81.7), 2.5, 2.6, fc=color, ec="none"))
        lang_name(ax, lang, x + 3.4 + width / 2, 83, fontsize=16, size=3.4, color=INK)
        x += 3.4 + width + 3.5

    # What the bars don't say, under them.
    def r(other):
        return time("dec", "4g", "Rattle") / time("dec", "4g", other)

    sent = [time("send", "5g", lang, "voice") for lang, _ in LANGS]
    # How far apart the three transmit times are, rounded up to a whole percent.
    apart = -(-(max(sent) / min(sent) - 1) * 100 // 1)
    lines = [
        (
            "Slowest case:",
            f"decoding 4G, where Rattle takes {r('C'):.2f}x C's time and {r('Rust'):.2f}x Rust's, "
            "before rounding: under 1 ns more.",
        ),
        ("Loopback:", "Linux's network code transmits each packet back to this machine, not out on a network."),
        (
            "",
            f"That takes almost all of the third chart's time, so all three are less than {apart:.0f}% "
            "apart. Each chart has its own scale.",
        ),
        (
            "How built:",
            "C with clang 18, -O3 and LTO, linked by lld. Rust with rustc, opt-level 3 and fat LTO. "
            "Rattle with its own O3 backend, not LLVM.",
        ),
        ("", "All for x86-64 with AVX2. C's link flags move its time by up to 1 ns."),
    ]
    for i, (lead, text) in enumerate(lines):
        y = 19.5 - i * 3.4
        ax.text(6, y, lead, fontsize=13.5, weight="bold", color=INK, va="center")
        ax.text(22, y, text, fontsize=13.5, color=INK, va="center")
    save(fig, "compare-4-speed.png")


if __name__ == "__main__":
    round_trip()
    wireshark()
    same_bug()
    bugs()
    checkers_()
    speed()
