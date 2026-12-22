"""Rearrange whole marked blocks from the example's single-page PDF."""

import argparse
import json
import os
import re
import stat
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple, Tuple

from sheet_pdf import pdf_bytes, read_flat


class Box(NamedTuple):
    left: int
    bottom: int
    right: int
    top: int

    def contains(self, other):
        return (self.left <= other.left and self.bottom <= other.bottom
                and self.right >= other.right and self.top >= other.top)

    def overlaps(self, other):
        return (self.left < other.right and other.left < self.right
                and self.bottom < other.top and other.bottom < self.top)

    def size(self):
        return self.right - self.left, self.top - self.bottom


class Block(NamedTuple):
    name: str
    box: Box
    body: bytes


class Piece(NamedTuple):
    name: str
    crop: Box
    at: Tuple[int, int]
    block: Block


MARK = re.compile(rb"^/([A-Za-z]+) << /BBox \[([0-9 ]+)\] >> BDC\n", re.MULTILINE)


def integers(values, count, label):
    if (not isinstance(values, (tuple, list)) or len(values) != count
            or any(type(v) is not int for v in values)):
        raise ValueError(f"{label} needs {count} integers")
    return tuple(values)


def checked_box(values, page, label):
    box = Box(*integers(values, 4, label))
    if min(box.size()) <= 0 or not page.contains(box):
        raise ValueError(f"{label} must have positive area and fit on its page")
    return box


def read_blocks(source):
    width, height, stream = read_flat(source)
    page = Box(0, 0, width, height)
    blocks = []
    pos = 0
    while pos < len(stream):
        mark = MARK.match(stream, pos)
        if not mark:
            raise ValueError("unmarked content in source")
        name = mark[1].decode("ascii")
        box = checked_box([int(v) for v in mark[2].split()], page, name)
        end = stream.find(b"\nEMC\n", mark.end())
        if end < 0 or MARK.search(stream, mark.end(), end):
            raise ValueError(f"unfinished drawing block {name}")
        body = stream[mark.end():end + 1]
        if not (body.startswith(b"q\n") and body.endswith(b"Q\n")):
            raise ValueError(f"unfinished drawing block {name}")
        if any(b.name == name or b.box.overlaps(box) for b in blocks):
            raise ValueError(f"duplicate name or overlapping source box for {name}")
        blocks.append(Block(name, box, body))
        pos = end + len(b"\nEMC\n")
    if not blocks:
        raise ValueError("no marked blocks in source")
    return page, blocks


def load_plan(source_path, layout_path):
    page, blocks = read_blocks(source_path.read_bytes())
    try:
        layout = json.loads(layout_path.read_text(encoding="utf-8"))
    except RecursionError as exc:
        raise ValueError("layout JSON is nested too deeply") from exc
    if not isinstance(layout, dict) or not isinstance(layout.get("pieces"), list):
        raise ValueError("layout needs a pieces array")
    size = integers(layout.get("page_size"), 2, "page_size")
    target = Box(0, 0, *size)
    pieces = {}
    placed = []
    for item in layout["pieces"]:
        if not isinstance(item, dict):
            raise ValueError("expected an object for each piece")
        name = item.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError("invalid output name")
        if name in pieces or name == "reflowed":
            raise ValueError(f"duplicate or reserved output name {name}")
        crop = checked_box(item.get("crop"), page, f"{name} crop")
        hits = [b for b in blocks if crop.overlaps(b.box)]
        if len(hits) != 1 or not crop.contains(hits[0].box):
            raise ValueError(f"{name} crop must enclose exactly one complete block")
        x, y = integers(item.get("at"), 2, f"{name} at")
        w, h = crop.size()
        dest = checked_box((x, y, x + w, y + h), target, f"{name} destination")
        if any(dest.overlaps(previous) for previous in placed):
            raise ValueError(f"{name} overlaps another destination")
        placed.append(dest)
        pieces[name] = Piece(name, crop, (x, y), hits[0])
    if not pieces:
        raise ValueError("layout has no pieces")
    return size, blocks, pieces


def drawing(piece, x, y):
    dx, dy = x - piece.crop.left, y - piece.crop.bottom
    return f"q\n1 0 0 1 {dx} {dy} cm\n".encode("ascii") + piece.block.body + b"Q\n"


def reflow(source, layout, directory):
    size, _, pieces = load_plan(source, layout)
    files = {directory / f"{p.name}.pdf": pdf_bytes(*p.crop.size(), drawing(p, 0, 0))
             for p in pieces.values()}
    combined = b"".join(drawing(p, *p.at) for p in pieces.values())
    files[directory / "reflowed.pdf"] = pdf_bytes(*size, combined)
    directory.mkdir(parents=True, exist_ok=True)
    identities = {(s.st_dev, s.st_ino) for s in (source.stat(), layout.stat())}
    # Creating the directory also reserves these outputs for a single exporter.
    stage = directory / ".reflow-work"
    try:
        stage.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise ValueError(f"{stage} already exists; use a different output directory") from exc
    with ExitStack() as cleanup:
        cleanup.callback(stage.rmdir)
        backups = {}
        for path, data in files.items():
            staged = stage / path.name
            cleanup.callback(staged.unlink, missing_ok=True)
            staged.write_bytes(data)
            try:
                status = path.lstat()
            except FileNotFoundError:
                continue
            identity = (status.st_dev, status.st_ino)
            if not stat.S_ISREG(status.st_mode) or identity in identities:
                raise ValueError(f"{path.name} must be a separate regular file")
            if not os.access(path, os.W_OK):
                raise ValueError(f"{path.name} is not writable")
            identities.add(identity)
            staged.chmod(status.st_mode & 0o777)
            backups[path] = stage / f"old-{path.name}"

        with ExitStack() as rollback:
            for path in files:
                if path in backups:
                    backup = backups[path]
                    path.replace(backup)
                    rollback.callback(backup.replace, path)
                else:
                    rollback.callback(path.unlink, missing_ok=True)
                (stage / path.name).replace(path)
            rollback.pop_all()
        for backup in backups.values():
            backup.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("layout", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        reflow(args.source, args.layout, args.directory)
    except (ValueError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
