#!/usr/bin/env python3
"""Draws the demo diagrams: two for background, four for the comparison, as PNGs. Needs matplotlib.
usage: demo/diagrams/draw.py [FOLDER]   FOLDER is where they go, this one by default

The recorded numbers come from research/results.py, so they can't drift from the recorded data. What
the same-bugs diagram says is in compare-1-same-bugs.json, and research/compare.py fails if it sees anything else."""

import json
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


def canvas(title, subtitle=""):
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


def save(fig, name, says=None):
    """Writes the PNG. SAYS is what the picture shows, as data: it goes in the file, for tests/research.py to check."""
    fig.savefig(OUT / name, dpi=150, metadata={"Description": json.dumps(says)} if says else None)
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
    fig, ax = canvas("Our experiment: Encoding and decoding in Rattle")
    # One lane for each: 4G above, 5G below. The packets start at the same place, so their shared fields line up.
    for name, fields, rows, base, size, note in (
        ("4G", PACKET_4G, IN_OUT_4G, 49, 13, "the plain header, with no direction or flow"),
        ("5G", PACKET, IN_OUT, 13.5, 21, "adds an extension that names the direction and flow"),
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
    save(fig, "background-1-what-it-does.png")


# How many random packets tests/wireshark.py checks. Wireshark agrees on all of them.
WIRESHARK = 400


def blocks_of(ax, x, y, kind, fields):
    """A packet as a row of coloured blocks: its kind, then each field's name and value. Gives where it ends."""
    widths = (17, 11, 7.5)
    colors = ("#BFDBFE", "#FDE68A", "#FBCFE8")
    box(ax, x, y, 7, 9, INK, radius=0.8)
    ax.text(x + 3.5, y + 4.5, kind, ha="center", va="center", fontsize=16, weight="bold", color="white")
    x += 7.5
    for (name, value), w, color in zip(fields, widths, colors, strict=False):
        box(ax, x, y, w, 9, color, radius=0.8)
        ax.text(x + w / 2, y + 6.7, name, ha="center", va="center", fontsize=11, color=MUTED)
        ax.text(x + w / 2, y + 3.2, value, ha="center", va="center", fontsize=15, weight="bold", color=INK)
        x += w + 0.5
    return x


def wireshark():
    """Our packets go in a file, and Wireshark reads the same values from it: the same colour is the same
    field."""
    fig, ax = canvas("Is the packet right? Ask Wireshark")
    high, low, middle = 59, 45, 56.5
    # Our encoder's packets.
    ours = (("tunnel", "305419896"), ("direction", "up"), ("flow", "9"))
    blocks_of(ax, 5, high, "4G", ours[:1])
    blocks_of(ax, 5, low, "5G", ours)
    arrow(ax, 52, middle, 61, middle, BLUE)
    # The capture file: a page with a folded corner, and the two packets on it.
    left, right, bottom, top, fold = 64, 90, 41, 73, 6
    page = [(left, bottom), (right, bottom), (right, top - fold), (right - fold, top), (left, top)]
    ax.add_patch(plt.Polygon(page, fc="white", ec=MUTED, lw=2.5, joinstyle="round"))
    corner = [(right - fold, top), (right - fold, top - fold), (right, top - fold)]
    ax.add_patch(plt.Polygon(corner, fc=GREY_BG, ec=MUTED, lw=2.5, joinstyle="round"))
    for y, blocks in ((60, 1), (52, 3)):
        x = left + 3
        for w, color in zip((3.5, 7, 4.5, 3), (INK, "#BFDBFE", "#FDE68A", "#FBCFE8"), strict=True):
            if blocks < 0:
                break
            box(ax, x, y, w, 4.5, color, radius=0.5)
            x += w + 0.4
            blocks -= 1
    ax.text(77, 46, ".pcap", ha="center", va="center", fontsize=17, weight="bold", color=MUTED)
    arrow(ax, 93, middle, 102, middle, BLUE)
    # Wireshark: a screen, with the values it read, in its own names for them.
    box(ax, 105, 41, 52, 32, "white", INK, radius=1.5)
    ax.plot([131, 131], [41, 37.6], color=INK, lw=9, solid_capstyle="butt")
    ax.plot([122, 140], [37.4, 37.4], color=INK, lw=5, solid_capstyle="round")
    theirs = (("TEID", "305419896"), ("PDU Type", "UL"), ("QFI", "9"))
    for y, kind, fields in ((high, "4G", theirs[:1]), (low, "5G", theirs)):
        end = blocks_of(ax, 107, y, kind, fields)
        ax.plot([end + 0.8, end + 2, end + 4.2], [y + 4.3, y + 2.6, y + 7], color=GREEN, lw=5, solid_capstyle="round")
    for x, text in ((27, "Our encoder"), (77, "Saved in a file"), (131, "Wireshark")):
        ax.text(x, 33.6, text, ha="center", va="center", fontsize=19, weight="bold", color=INK)

    total = WIRESHARK
    banner(
        ax, 11, f"Proofs check our code against our spec. Wireshark checks the spec: {total} of {total} packets agree"
    )
    save(fig, "background-2-wireshark.png")


# The same-bugs diagram's table: who stops each bug in research/compare.py's tests 3 to 5. compare.py fails if what it
# sees isn't what this says.
SAME_BUGS = json.loads((HERE / "compare-1-same-bugs.json").read_text())
STOPS = {"Won't build": (GREEN, GREEN_BG), "Tests stop it": (AMBER, AMBER_BG), "Nothing stops it": (RED, RED_BG)}


def same_bug():
    fig, ax = canvas("We put the same bug in all three. Who stops it?")
    cols, x0, w, h, gap = ["C", "Rust", "Rattle"], 58, 31, 14, 1.8
    for j, lang in enumerate(cols):
        x = x0 + j * (w + 1.4)
        box(ax, x, 62.4, w, 9, TINT[lang], LANG[lang], lw=2.5)
        lang_name(ax, lang, x + w / 2, 68.2, fontsize=20, size=4.4, color=INK)
        path = SAME_BUGS["code"][lang]
        ax.text(x + w / 2, 64.4, path, ha="center", va="center", fontsize=11.5, family="DejaVu Sans Mono", color=INK)
    ax.text(6, 66.9, "The bug we added", va="center", fontsize=17, weight="bold", color=MUTED)
    for i, test in enumerate(SAME_BUGS["tests"]):
        y = 46 - i * (h + gap)
        middle, note = y + h / 2, test["note"]
        ax.text(6, middle + (1.8 if note else 0), test["title"], va="center", fontsize=17, weight="bold", color=INK)
        if note:
            ax.text(6, middle - 2.2, note, va="center", fontsize=13, color=MUTED)
        for j, lang in enumerate(cols):
            head, detail = test[lang]
            color, fill = STOPS[head]
            x = x0 + j * (w + 1.4)
            box(ax, x, y, w, h, fill)
            ax.text(x + w / 2, middle + 1.9, head, ha="center", va="center", fontsize=19, weight="bold", color=color)
            ax.text(x + w / 2, middle - 2.6, detail, ha="center", va="center", fontsize=12.5, color=INK)
    save(fig, "compare-1-same-bugs.png", SAME_BUGS)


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
    fig, ax = canvas(f"{total} small bugs. How many get through?")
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
    base, scale, w, GAP = 19, 46 / total, 13, 6
    ax.plot([8, 152], [base, base], color=MUTED, lw=1.5)
    ax.plot([8, 152], [base + total * scale] * 2, color=LINE, lw=1.5, ls="--", zorder=0)
    ax.text(7.5, base + total * scale, f"all {total}", ha="right", va="center", fontsize=12, color=MUTED)
    for g, (name, bars) in enumerate(groups):
        center = 31 + g * 50
        lang_name(ax, name, center, 8.5)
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
    save(fig, "compare-2-95-bugs.png")


def checkers_():
    """Bars: how long C's and Rust's model checkers took to check the correct decoder, for each size of packet up to
    which they looked, and how long Rattle took to build it and prove it for every size. Then why."""
    k = results.checkers("c")
    sizes, allowed, proof = results.sizes(), results.sizes_allowed(), results.rattle_proof_seconds()
    fig, ax = canvas(
        "Which packet sizes can each one check?",
        "Time to check the bug-free decoder. C and Rust use separate tools, called model checkers. "
        "Rattle uses its own proofs.",
    )
    base, top = 41, 64
    scale = (top - base) / allowed
    ax.plot([8, 152], [base, base], color=MUTED, lw=1.5)
    ax.plot([8, 152], [top, top], color=LINE, lw=1.5, ls="--", zorder=0)
    ax.text(7.5, top, f"{allowed // 60} min", ha="right", va="center", fontsize=12, color=MUTED)
    ax.text(7.5, base, "0", ha="right", va="center", fontsize=12, color=MUTED)
    w, gap = 8.5, 2.5
    tools = {"C": "CBMC model checker", "Rust": "Kani model checker", "Rattle": "built-in proofs"}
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
        lang_name(ax, name, center, 32.3)
        ax.text(center, 28.2, tools[name], ha="center", va="center", fontsize=14, weight="bold", color=MUTED)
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
                    top + 5.6,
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
    proofs = sum(len(x.read_text().splitlines()) for x in (HERE.parent.parent / "gtpu/proofs").glob("*.antt"))
    for x, fill, edge, title, text in (
        (
            6,
            GREY_BG,
            LINE,
            "Why the model checkers run out of time",
            "They check every possible packet, up to a size we pick.\n"
            "The decoder has a loop, and a bigger packet can go around it\n"
            "more times. The tool copies out every turn and solves them\n"
            "all together, so the work grows fast with the size.",
        ),
        (
            81.5,
            GREEN_BG,
            GREEN,
            "Why packet size doesn't matter to Rattle",
            "We wrote a rule that must hold on every turn of the loop.\n"
            "Rattle proves that one turn, any turn, keeps it true. So it holds\n"
            "for any number of turns, and any size of packet.\n"
            f"The cost: people write the rule and proofs, {proofs} lines here.",
        ),
    ):
        box(ax, x, 6.6, 72.5, 18.4, fill, edge)
        ax.text(x + 2.5, 22, title, va="center", fontsize=16, weight="bold", color=INK)
        ax.text(x + 2.5, 13.4, text, va="center", fontsize=13.5, color=INK, linespacing=1.5)
    for y, text in (
        (
            4,
            f"All {k['total']} bugs show in packets of {k['max bytes']} bytes or fewer, so all three caught them. "
            "Model checkers can cover every size too, with extra hand-written rules. We didn't try that.",
        ),
        (1.6, f"Rattle's {proof:.0f} s includes the build, and reuses saved proofs of Rattle's own library."),
    ):
        ax.text(6, y, text, va="center", fontsize=12, color=MUTED)
    save(fig, "compare-3-differences.png")


LANGS = [(lang, LANG[lang]) for lang in ("C", "Rust", "Rattle")]
# The lighter tone of each language's colour, for the part of a bar that is Linux's time.
LIGHT = {"C": "#8FB8DE", "Rust": "#E3B499", "Rattle": "#8CCBA0"}


def speed():
    """From research/speed/results/speed.json: the median of 25 runs. Three charts, each with its own scale: decoding
    and encoding on the mixed traffic of research/speed/traffic.py, and encoding then transmitting voice-sized packets
    over loopback."""
    ns = results.speed
    fig, ax = canvas(
        "Is Rattle slower?",
        "The same code in each language, on one core of a Ryzen 9 7900X. Median of 25 runs. Lower is faster.",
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
    base, height, shares = 15, 46, []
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
                left = gx + b * (w + gap)
                ax.add_patch(plt.Rectangle((left, base), w, bh, fc=LIGHT[lang] if work == "send" else color, ec="none"))
                if work == "send":
                    # Two tones: encoding, timed on its own for the same packets, and the rest, which is transmitting.
                    encode, slice_ = time("enc", kind, lang, traffic_), 3.4
                    shares.append(100 * encode / v)
                    ax.add_patch(plt.Rectangle((left, base), w, slice_, fc=color, ec="none"))
                    for y, text, ink in (
                        (base + slice_ / 2, f"{encode:.1f}", "white"),
                        (base + (slice_ + bh) / 2, fmt.format(v - encode), INK),
                    ):
                        ax.text(
                            left + w / 2, y, text, ha="center", va="center", fontsize=12.5, weight="bold", color=ink
                        )
                        if b == 0:
                            name = "encode" if ink == "white" else "transmit"
                            ax.text(left - 1, y, name, ha="right", va="center", fontsize=12.5, color=INK)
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
    ax.text(
        131.5,
        base - 6,
        f"Encode slice not to scale: it is really {min(shares):.1f}% to {max(shares):.1f}% of the bar",
        ha="center",
        va="center",
        fontsize=11.5,
        color=MUTED,
    )
    # The legend: each colour, then the language's logo and name.
    x = 112
    for lang, color in LANGS:
        width = len(lang) * 1.39 + (3.4 * 1.25 if lang in LOGOS else 0)
        ax.add_patch(plt.Rectangle((x, 81.7), 2.5, 2.6, fc=color, ec="none"))
        lang_name(ax, lang, x + 3.4 + width / 2, 83, fontsize=16, size=3.4, color=INK)
        x += 3.4 + width + 3.5
    save(fig, "compare-4-speed.png")


if __name__ == "__main__":
    round_trip()
    wireshark()
    same_bug()
    bugs()
    checkers_()
    speed()
