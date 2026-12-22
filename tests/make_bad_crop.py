"""Reproduce the mistake of changing only the visible page boundary."""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sheet_pdf import pdf_bytes, read_flat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        _, _, full_page = read_flat(args.source.read_bytes())
        if args.output.exists() and args.output.samefile(args.source):
            raise ValueError("the bad crop would overwrite its source")
        # Move the formula to (0, 0), but write every source drawing command.
        shifted = b"q\n1 0 0 1 -30 -220 cm\n" + full_page + b"Q\n"
        args.output.write_bytes(pdf_bytes(360, 75, shifted))
    except (OSError, ValueError) as exc:
        sys.exit(f"FAIL: {exc}")


if __name__ == "__main__":
    main()
