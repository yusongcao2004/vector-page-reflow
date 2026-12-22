# Two crops that look the same

The formula occupies the rectangle from (30, 220) to (390, 295) on the source sheet. Both crops below move that rectangle to the origin of a 360 by 75 point page. In the clean crop the only drawing commands come from the formula. In the wrong crop the entire source drawing sits behind that small page boundary.

Run this from the repository root.

```sh
mkdir -p out
"${PYTHON:-python3}" -B make_page.py out/source.pdf
"${PYTHON:-python3}" -B reflow.py out/source.pdf layout.json out
"${PYTHON:-python3}" -B tests/make_bad_crop.py out/source.pdf out/bad-formula.pdf
"${PYTHON:-python3}" -B check_piece.py out/source.pdf layout.json formula out/formula.pdf
"${PYTHON:-python3}" -B check_piece.py out/source.pdf layout.json formula out/bad-formula.pdf
```

The first check prints `PASS: formula contains only its selected drawing` and exits with 0. The last command prints `FAIL: formula retains source block Heading` and exits with 1. The source footer is also present in the wrong file. Opening both PDFs in a viewer shows the same formula.

## What the check reads

The source marks each block and declares its bounding box. The exporter finds one complete block inside each crop, copies its drawing commands and translates the coordinates. A crop that cuts a block is rejected. The exporter builds a fresh page for each piece.

The checker verifies the entire file against the example's five-object PDF structure, including the resource list, stream length, offsets and end of file. A Form XObject containing another page, an attachment, or a revision appended after the end falls outside that structure. The checker then compares every byte of the drawing stream with the selected source block and its translation. Extra instructions fail even if they draw outside the page.

This check trusts the supplied source and its declared block bounds. A different PDF writer can encode a clean crop in other ways and still be rejected. To check for cut letters or missing strokes in this example, the optional render test compares each crop with the same rectangle on the source and on the two-column output.
