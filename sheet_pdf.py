"""Write and recognize the one-page PDF container used by this example."""

import re
from typing import Tuple


def pdf_bytes(width: int, height: int, content: bytes) -> bytes:
    if any(type(n) is not int or n <= 0 for n in (width, height)):
        raise ValueError("page dimensions must be positive integers")
    page = (
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
    )
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        page.encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
    )
    result = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(result))
        result.extend(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref_offset = len(result)
    size = len(objects) + 1
    result.extend(b"xref\n0 %d\n0000000000 65535 f \n" % size)
    for offset in offsets:
        result.extend(b"%010d 00000 n \n" % offset)
    result.extend(
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        % (size, xref_offset)
    )
    return bytes(result)


def read_flat(data: bytes) -> Tuple[int, int, bytes]:
    """Accept this writer's complete envelope, including its exact xref table."""
    box = re.search(rb"/MediaBox \[0 0 ([1-9][0-9]*) ([1-9][0-9]*)\]", data)
    stream = re.search(rb"\n5 0 obj\n<< /Length ([0-9]+) >>\nstream\n", data)
    if box and stream:
        width, height = (int(value) for value in box.groups())
        length = int(stream.group(1))
        content = data[stream.end():stream.end() + length]
        if pdf_bytes(width, height, content) == data:
            return width, height, content
    raise ValueError("expected the example's single-page, single-stream PDF container")
