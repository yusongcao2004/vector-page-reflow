# Vector page reflow

English · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

I use a kitchen scale to show how a PDF crop can look right while the file still contains the whole source page. My sample reading starts eight grams low, and the gap halves every second. I move the paragraph, formula and four-second curve onto a shorter page with two columns. The text stays selectable and the curve stays a vector path. [Open the finished page](expected.pdf).

## Run the example

I tested the example on macOS with Python 3.9 and 3.14. It uses only the Python standard library. From the repository root, I run these commands in a POSIX shell.

```sh
mkdir -p out
"${PYTHON:-python3}" -B make_page.py out/source.pdf
"${PYTHON:-python3}" -B reflow.py out/source.pdf layout.json out
"${PYTHON:-python3}" -B check_piece.py out/source.pdf layout.json formula out/formula.pdf
```

In `out/reflowed.pdf` the curve is on the left and the explanation is on the right. I also save a PDF for each of the three selected blocks in `out`. In `layout.json`, `crop` gives the left, bottom, right and top edges on the source. The two numbers in `at` place the lower left corner of the crop on the new page. I measure both in PDF points from the lower left of the respective page.

The exporter uses `.reflow-work` inside the output directory while writing the PDFs. If a forced stop leaves that folder behind, I keep it for recovery and run the export in a fresh output directory.

## Run the tests

```sh
tests/run.sh
```

I check all three crops against their source drawing commands and compare the combined output with `expected.pdf` byte for byte. The test prints an expected rejection for a formula crop that still carries the whole sheet. When Poppler's `pdftoppm` is on the path, I also compare the rendered regions at 144 dpi. I can set `PYTHON` to choose the interpreter. [Reproduce the failed check](crop-check.md).

## Scope

I built the reader for the single-page format produced by `make_page.py`. I trust the block boundaries declared in the source and move only whole blocks.
