"""Draw a synthetic bench sheet with individually marked vector blocks."""

import argparse
import math
import sys
from pathlib import Path

from sheet_pdf import pdf_bytes


INK = "0.10 0.17 0.20"
TEAL = "0.04 0.38 0.36"
MUTED = "0.25 0.34 0.35"


def label(x, y, size, words, color=INK):
    literal = words.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"{color} rg BT /F1 {size} Tf {x} {y} Td ({literal}) Tj ET"


def block(name, box, commands):
    bounds = " ".join(str(value) for value in box)
    drawing = "\n".join(commands)
    return f"/{name} << /BBox [{bounds}] >> BDC\nq\n{drawing}\nQ\nEMC\n"


def curve_commands():
    commands = [label(38, 182, 13, "Gap to the settled reading (g)")]
    for grams in (0, 4, 8):
        y = 93 + 8 * grams
        commands.extend([
            f"0.83 0.87 0.86 RG 0.6 w 66 {y} m 346 {y} l S",
            label(51, y - 3, 9, str(grams), MUTED),
        ])
    commands.extend([
        f"{MUTED} RG 0.8 w 66 159 m 66 93 l 347 93 l S",
        label(162, 63, 9, "Elapsed time (s)", MUTED),
    ])
    for second in range(5):
        x = 66 + 70 * second
        commands.append(f"{x} 93 m {x} 89 l S")
        commands.append(label(x - 2, 77, 9, str(second), MUTED))

    commands.append(f"{TEAL} RG 2 w 66 157 m")
    # One cubic per second, matching the exponential's value and slope at each end.
    for second in range(4):
        x = 66 + 70 * second
        start = 64 / 2 ** second
        end = start / 2
        first_y = 93 + start * (1 - math.log(2) / 3)
        second_y = 93 + end * (1 + math.log(2) / 3)
        commands.append(
            f"{x + 70 / 3:.3f} {first_y:.3f} "
            f"{x + 140 / 3:.3f} {second_y:.3f} {x + 70} {93 + end:g} c"
        )
    commands.append("S")
    return commands


def source_bytes() -> bytes:
    heading = block("Heading", (30, 425, 390, 480), [
        label(38, 468, 9, "KITCHEN BENCH", TEAL),
        label(37, 437, 22, "When a scale settles"),
        f"{TEAL} RG 1 w 38 427 m 382 427 l S",
    ])
    paragraph = block("Paragraph", (30, 316, 390, 400), [
        label(38, 378, 15, "After the bowl lands"),
        label(38, 358, 11, "Set a bowl on a tared scale and leave it still. Suppose the"),
        label(38, 343, 11, "display starts eight grams below its settled reading. In this"),
        label(38, 328, 11, "example, the remaining gap halves every second."),
    ])
    formula = block("Formula", (30, 220, 390, 295), [
        "0.92 0.96 0.94 rg 34 222 352 70 re f",
        label(46, 277, 10, "Settling model", TEAL),
        label(46, 253, 18, "gap(t) = 8 exp(-t ln 2)"),
        label(46, 234, 10, "Read t in seconds and the gap in grams.", MUTED),
    ])
    curve = block("Curve", (30, 58, 390, 200), curve_commands())
    footer = block("Footer", (30, 15, 390, 42), [
        "0.77 0.82 0.80 RG 0.6 w 38 39 m 382 39 l S",
        label(38, 22, 9, "End of bench sheet", MUTED),
    ])
    stream = (heading + paragraph + formula + curve + footer).encode("ascii")
    return pdf_bytes(420, 500, stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="path for the one-page PDF")
    args = parser.parse_args()
    try:
        args.output.write_bytes(source_bytes())
    except OSError as exc:
        sys.exit(f"FAIL: {exc}")


if __name__ == "__main__":
    main()
