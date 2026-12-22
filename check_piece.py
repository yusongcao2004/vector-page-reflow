"""Verify that a single exported piece contains only its selected drawing."""

import argparse
import sys
from pathlib import Path

from reflow import drawing, load_plan
from sheet_pdf import read_flat


def check(source, layout, name, candidate):
    _, blocks, pieces = load_plan(source, layout)
    if name not in pieces:
        raise ValueError(f"unknown piece {name}")
    selected = pieces[name]
    width, height, content = read_flat(candidate.read_bytes())
    if (width, height) != selected.crop.size():
        raise ValueError(f"{name} has the wrong page size")
    expected = drawing(selected, 0, 0)
    if content == expected:
        return
    for other in blocks:
        if other != selected.block and other.body in content and other.body not in expected:
            raise ValueError(f"{name} retains source block {other.name}")
    raise ValueError(f"{name} contains missing, altered or extra drawing instructions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("layout", type=Path)
    parser.add_argument("name")
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        check(args.source, args.layout, args.name, args.candidate)
    except (ValueError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: {args.name} contains only its selected drawing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
