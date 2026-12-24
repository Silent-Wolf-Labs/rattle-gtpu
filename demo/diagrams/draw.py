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
    ("header", "30 ff 00 05", "#E2E8F0", "type, and length:\n5 bytes follow"),
    ("tunnel", "12 34 56 78", "#BFDBFE", "tunnel\n305419896"),
    ("data", "68 65 6c 6c 6f", "#BBF7D0", "the data:\nhello"),
]

# The 21-byte 5G packet from the README
PACKET = [
    ("header", "34 ff 00 0d", "#E2E8F0", "type, and length:\n13 bytes follow"),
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
    """What demo/1-round-trip.sh does, in each language."""
    fig, ax = canvas("Our experiment: Encoding and decoding")
    # One lane for each: 4G above, 5G below. The packets start at the same place, so their shared fields line up.
    for name, fields, rows, base, size, note in (
        ("4G", PACKET_4G, IN_OUT_4G, 50.5, 13, "the plain header, with no direction or flow"),
        ("5G", PACKET, IN_OUT, 13.5, 21, "adds an extension that names the direction and flow"),
    ):
        h = 8 + 4.4 * len(rows)
        mid = base + h / 2
        pad = 4.5 if name == "4G" else 2.5  # The 4G lane's boxes are shorter than what is between them.
        box(ax, 4, base - pad, 152, h + 2 * pad, GREY_BG, radius=1.5)
        chips(ax, 6, base, "What goes in", rows)
        chips(ax, 132, base, "What comes out", rows, GREEN_BG, GREEN)
        arrow(ax, 28.5, mid, 37.5, mid, BLUE, "encode")
        end = 38.5 + 3.95 * sum(len(hexes.split()) for _, hexes, _, _ in fields)
        arrow(ax, end + 1, mid, 131.5, mid, BLUE, "decode")
        ax.text(38.5, mid + 9.2, name, fontsize=20, weight="bold", color=BLUE, va="center")
        ax.text(45, mid + 9.2, f"packet, {size} bytes: {note}", fontsize=14, color=MUTED, va="center")
        spans = packet(ax, 38.5, mid - 3.5, cell=3.95, h=7, fields=fields)
        # A bracket over the whole header: every field but the data.
        first, last = spans["header"][0], spans[fields[-2][0]][1]
        bytes_ = sum(len(hexes.split()) for _, hexes, _, _ in fields[:-1])
        ax.plot([first, first, last, last], [mid + 4.1, mid + 4.9, mid + 4.9, mid + 4.1], color=INK, lw=1.5)
        said = f"{bytes_}-byte header"
        ax.text((first + last) / 2, mid + 6.2, said, ha="center", va="center", fontsize=13, weight="bold", color=INK)
    save(fig, "background-1-what-it-does.png")


# How many random packets tests/wireshark.py checks from each language. Wireshark agrees on all of them.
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
    # Our encoders' packets, the same from each.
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
    for x, text in ((27, "Our encoders"), (77, "Saved in a file"), (131, "Wireshark")):
        ax.text(x, 33.6, text, ha="center", va="center", fontsize=19, weight="bold", color=INK)

    for x, lang in zip((11.35, 23.3, 38.95), LANG, strict=True):
        lang_name(ax, lang, x, 28, fontsize=17, size=3.8)
    banner(ax, 11, f"Wireshark agrees on all {WIRESHARK * len(LANG):,} packets, {WIRESHARK} from each language")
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
        lang_name(ax, lang, x + w / 2, 68.2, fontsize=20, size=4.4)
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
# Rattle has no logo of its own here, so it gets the icon of Anthropic, who make it.
LOGOS = {lang: HERE / "logos" / f"{file}.png" for lang, file in (("C", "c"), ("Rust", "rust"), ("Rattle", "anthropic"))}


# Each language's colour in every comparison: from the C and Rust logos, and green for Rattle, whose bars show proofs.
LANG = {"C": "#00599C", "Rust": "#B7643C", "Rattle": GREEN}
TINT = {"C": "#E1ECF7", "Rust": "#F7E6DC", "Rattle": GREEN_BG}


def lang_name(ax, lang, x, y, fontsize=22, size=4.8):
    """A language's name centred at (x, y), with its logo just left of it."""
    gap, text = size * 0.25, len(lang) * fontsize * 0.087
    left = x - (size + gap + text) / 2
    logo(ax, LOGOS[lang], left + size / 2, y, size)
    ax.text(left + size + gap, y, lang, ha="left", va="center", fontsize=fontsize, weight="bold", color=INK)


def dark(color):
    """Whether white text reads better than dark text on this colour."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5


def logo(ax, path, x, y, height):
    """Draw a logo, centred at (x, y), the given height in chart units (which are square), or that wide if it is wider
    than it is high."""
    image = plt.imread(path)
    height *= min(1, image.shape[0] / image.shape[1])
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
        b, found = results.bugs(language), len(results.every_size(language)["through found"])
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
    """A table: what checking the decoder for packets of every size takes with each checker, and what a failed check
    does."""
    fig, ax = canvas("All three checkers can verify every 4G and 5G packet")
    seconds = [
        results.every_size("c")["seconds"],
        results.every_size("rust")["seconds"],
        results.rattle_seconds("edit"),
    ]
    rows = [
        ("Checks every 4G and 5G packet,\nup to the largest: 65,543 bytes", ["Yes", "Yes", "Yes"]),
        (
            "What people write for it:\nspec, rules and proofs",
            [f"about {round(results.lines_written(x), -1)} lines" for x in ("c", "rust", "rattle")],
        ),
        ("Time to recheck\nafter an edit", [f"{s:.0f} s" if s >= 10 else f"{s:.1f} s" for s in seconds]),
        (
            "If the check fails,\nthe program...",
            ["still builds,\nunless you block it", "still builds,\nunless you block it", "doesn't build"],
        ),
    ]
    centers, w, top, h = (74, 106, 138), 30, 65, 13.5
    box(ax, centers[2] - w / 2, top - len(rows) * h, w, len(rows) * h + 11, GREEN_BG, GREEN)
    heads = (
        ("CBMC", "C", "for C code"),
        ("Kani", "Rust", "for Rust code"),
        ("Rattle", "Rattle", "its built-in proofs"),
    )
    for x, (name, lang, what) in zip(centers, heads, strict=True):
        ax.text(x, top + 7.6, name, ha="center", va="center", fontsize=24, weight="bold", color=LANG[lang])
        logo(ax, LOGOS[lang], x - {"C": 6.5, "Rust": 8.2, "Rattle": 10.6}[lang], top + 2.9, 3.4)
        ax.text(x + 1.5, top + 2.9, what, ha="center", va="center", fontsize=15, color=MUTED)
    for r, (label, cells) in enumerate(rows):
        y, last = top - (r + 0.5) * h, r == len(rows) - 1
        ax.plot([6, 153], [y + h / 2] * 2, color=LINE, lw=1.5)
        ax.text(6, y, label, va="center", fontsize=20 if last else 16, weight="bold", color=INK, linespacing=1.4)
        for x, cell, name in zip(centers, cells, ("C", "Rust", "Rattle"), strict=True):
            color = INK if not last else GREEN if name == "Rattle" else RED
            weight = "bold" if last or r == 0 else "normal"
            size = (17 if "\n" in cell else 21) if last else 17
            ax.text(x, y, cell, ha="center", va="center", fontsize=size, weight=weight, color=color, linespacing=1.35)
    clean = results.rattle_seconds("clean")
    note = f"Times are on one core. A clean build takes Rattle {clean:.0f} s, as it loads the saved proofs of its "
    note += "library. Making those takes a few minutes, once."
    ax.text(6, 4.5, note, va="center", fontsize=12, color=MUTED)
    save(fig, "compare-3-packet-sizes.png")


LANGS = [(lang, LANG[lang]) for lang in ("C", "Rust", "Rattle")]
# The lighter tone of each language's colour, for the part of a bar that is Linux's time.
LIGHT = {"C": "#8FB8DE", "Rust": "#E3B499", "Rattle": "#8CCBA0"}


def legend(ax):
    """Top right: each language's colour, then its logo and name."""
    x = 107.8
    for lang, color in LANGS:
        width = len(lang) * 1.39 + 3.4 * 1.25
        ax.add_patch(plt.Rectangle((x, 81.7), 2.5, 2.6, fc=color, ec="none"))
        lang_name(ax, lang, x + 3.4 + width / 2, 83, fontsize=16, size=3.4)
        x += 3.4 + width + 3.5


def transmitting():
    """Bars in two tones: the time to encode a voice-sized 5G packet, and then to transmit it over loopback."""
    fig, ax = canvas(
        "C vs Rust vs Rattle: Transmitting",
        "Nanoseconds to encode a voice-sized 5G packet and send it through Linux, back to the same machine.",
    )
    base, w, slice_, shares = 17, 24, 5, []
    ax.plot([8, 152], [base, base], color=MUTED, lw=1.5)
    for g, (lang, color) in enumerate(LANGS):
        x = 34 + g * 48
        total, encode = (results.speed(work, "5g", f"{lang.lower()} same", "voice") for work in ("send", "enc"))
        shares.append(100 * encode / total)
        bar = total / 2400 * 56
        ax.add_patch(plt.Rectangle((x - w / 2, base), w, bar, fc=LIGHT[lang], ec="none"))
        ax.add_patch(plt.Rectangle((x - w / 2, base), w, slice_, fc=color, ec="none"))
        for y, said, size, shade in (
            (base + bar + 2.4, f"{total:,.0f}", 24, INK),
            (base + (slice_ + bar) / 2, f"transmit {total - encode:,.0f}", 18, INK),
            (base + slice_ / 2, f"encode {encode:.1f}", 18, "white"),
        ):
            ax.text(x, y, said, ha="center", va="center", fontsize=size, weight="bold", color=shade)
        lang_name(ax, lang, x, 11.5)
    note = f"Encode slice not to scale: really {min(shares):.1f}% to {max(shares):.1f}% of the bar. "
    ax.text(6, 4, note + "Median of 25 runs on one core of a Ryzen 9 7900X.", va="center", fontsize=12, color=MUTED)
    save(fig, "compare-6-transmitting.png")


# (name, bytes of data in a packet, its name in research/speed/traffic.py).
TRAFFIC = [
    ("Acks", "40 bytes", "ack"),
    ("Voice", "60 to 80", "voice"),
    ("Sensors", "28 to 200", "sensor"),
    ("Mixed", "64 to 1,400", "mixed"),
    ("Any size", "28 to 1,400", "anysize"),
    ("Video", "1,400", "video"),
    ("Jumbo", "8,900", "jumbo"),
]


def every_kind(work, title, tops, file):
    """Bars for one kind of work, "dec" or "enc", for every kind of traffic: 4G in the top row, and 5G below it. TOPS
    is the top of the scale, for jumbo packets and for the rest: where they differ, jumbo packets are set apart."""
    fig, ax = canvas(
        title, "Nanoseconds per packet, on one core of a Ryzen 9 7900X. Median of 25 runs. Lower is faster."
    )
    legend(ax)
    apart = 3 if tops[0] != tops[1] else 0
    w, gap, step, height = 5.2, 0.4, 20, 21
    # A dashed line between each kind of traffic and the next, through both rows and the names.
    for g in range(1, len(TRAFFIC)):
        x = 14.5 + g * step + (apart / 2 if g == len(TRAFFIC) - 1 else 0)
        ax.plot([x, x], [5, 69], color="#94A3B8", lw=1.5, ls=(0, (5, 4)), zorder=0)
    for kind, base in (("4g", 44), ("5g", 14)):
        ax.text(8.6, base + height / 2, kind.upper(), ha="center", va="center", fontsize=26, weight="bold", color=INK)
        header = "8-byte\nheader" if kind == "4g" else "16-byte\nheader"
        ax.text(8.6, base + height / 2 - 4.8, header, ha="center", va="center", fontsize=12, color=MUTED)
        for g, (name, size, traffic) in enumerate(TRAFFIC):
            jumbo = traffic == "jumbo"
            middle = 24.5 + g * step + (apart if jumbo else 0)
            ax.plot([middle - step / 2, middle + step / 2], [base, base], color=MUTED, lw=1.5)
            for b, (lang, color) in enumerate(LANGS):
                v = results.speed(work, kind, f"{lang.lower()} same", traffic)
                x, bar = middle + (b - 1) * (w + gap), v / tops[0 if jumbo else 1] * height
                ax.add_patch(plt.Rectangle((x - w / 2, base), w, bar, fc=color, ec="none"))
                said = f"{v:.0f}" if v >= 100 or (jumbo and apart) else f"{v:.1f}"
                ax.text(x, base + bar + 1.4, said, ha="center", va="center", fontsize=13, weight="bold", color=INK)
            if kind == "5g":
                ax.text(middle, base - 3, name, ha="center", va="center", fontsize=16, weight="bold", color=INK)
                ax.text(middle, base - 6, size, ha="center", va="center", fontsize=12, color=MUTED)
                if jumbo and apart:
                    ax.text(middle, base - 8.6, "own scale", ha="center", va="center", fontsize=12, color=MUTED)
    save(fig, file)


if __name__ == "__main__":
    round_trip()
    wireshark()
    same_bug()
    bugs()
    checkers_()
    every_kind("dec", "C vs Rust vs Rattle: Decoding", (4, 4), "compare-4-decoding.png")
    every_kind("enc", "C vs Rust vs Rattle: Encoding", (120, 20), "compare-5-encoding.png")
    transmitting()
