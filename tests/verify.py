import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sheet_pdf import pdf_bytes, read_flat


def require(condition, message):
    if not condition:
        raise ValueError(message)


def cli(work, script, *args, status=0):
    cmd = [sys.executable, "-B", str(ROOT / script), *map(str, args)]
    result = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    require(result.returncode == status,
            f"{script} returned {result.returncode} (expected {status}): {result.stdout}")
    return result.stdout.strip()


def verify_output_paths(work, source, layout_path):
    directory = work / "existing outputs"
    directory.mkdir()
    layout = work / "copy of layout.json"
    shutil.copyfile(layout_path, layout)
    first = directory / "curve.pdf"
    last = directory / "reflowed.pdf"
    previous = b"previous output"
    first.write_bytes(previous)
    stage = directory / ".reflow-work"
    stage.mkdir()
    error = cli(work, "reflow.py", source, layout, directory, status=1)
    require("already exists" in error and set(directory.iterdir()) == {first, stage},
            "a second export did not leave the active export alone")
    stage.rmdir()

    def reject():
        cli(work, "reflow.py", source, layout, directory, status=1)
        require(first.read_bytes() == previous, "failed run replaced an earlier crop")
        require(set(directory.iterdir()) == {first, last}, "failed run left partial outputs")

    for target in (source, layout, first):
        before = target.read_bytes()
        os.link(target, last)
        reject()
        require(target.read_bytes() == before, "export changed a hard-linked file")
        last.unlink()
    last.symlink_to(first)
    reject()
    last.unlink()
    last.mkdir()
    reject()
    last.rmdir()
    last.write_bytes(previous)
    last.chmod(0o400)
    if not os.access(last, os.W_OK):
        reject()
    last.chmod(0o600)

    # Fail the last rename after earlier outputs have already been installed.
    from unittest.mock import patch
    from reflow import reflow
    replace = Path.replace

    def fail_last(path, destination):
        if destination == last and path.name == last.name:
            raise OSError("test rename failure")
        return replace(path, destination)

    with patch.object(Path, "replace", fail_last):
        try:
            reflow(source, layout, directory)
        except OSError as exc:
            require(str(exc) == "test rename failure", "unexpected rename failure")
        else:
            raise ValueError("rename failure was ignored")
    require(set(directory.iterdir()) == {first, last}, "rollback left partial outputs")
    require(all(p.read_bytes() == previous for p in (first, last)),
            "rollback lost previous outputs")
    cli(work, "reflow.py", source, layout, directory)
    require(last.read_bytes() == (ROOT / "expected.pdf").read_bytes(),
            "rerun did not replace an existing output")
    require(last.stat().st_mode & 0o777 == 0o600, "rerun changed file permissions")


def translated(body, dx, dy):
    return f"q\n1 0 0 1 {dx} {dy} cm\n".encode() + body + b"Q\n"


def check_block_boundaries(work, width, height, original, layout):
    source = work / "shared.pdf"
    output = work / "shared"
    # A blank block and a visible block may contain the same save/restore pair.
    spacer = b"/Spacer << /BBox [0 0 1 1] >> BDC\nq\nQ\nEMC\n"
    shared = original.replace(b"BDC\nq\n", b"BDC\nq\nq\nQ\n") + spacer
    source.write_bytes(pdf_bytes(width, height, shared))
    cli(work, "reflow.py", source, layout, output)
    cli(work, "check_piece.py", source, layout, "formula", output / "formula.pdf")

    unfinished = original.replace(b"EMC\n/Footer ", b"/Footer ")
    source.write_bytes(pdf_bytes(width, height, unfinished))
    error = cli(work, "reflow.py", source, layout, output, status=1)
    require("unfinished drawing block Curve" in error, error)


def pixels(work, pdf, page_height, box):
    # PDF origins are at bottom left. Poppler crop offsets are from top left.
    x0, y0, x1, y1 = box
    prefix = work / "render"
    cmd = ["pdftoppm", "-r", "144", "-singlefile", "-x", str(2 * x0),
           "-y", str(2 * (page_height - y1)), "-W", str(2 * (x1 - x0)),
           "-H", str(2 * (y1 - y0)), str(pdf), str(prefix)]
    subprocess.run(cmd, check=True)
    return prefix.with_suffix(".ppm").read_bytes()


def check_generator_errors(work, source):
    bad_crop = "tests/make_bad_crop.py"
    malformed = work / "not a page.pdf"
    malformed.write_bytes(b"\xff")
    target = work / "unused.pdf"
    for script, args in (
        ("make_page.py", [work]),
        (bad_crop, [work / "missing.pdf", target]),
        (bad_crop, [malformed, target]),
        (bad_crop, [source, work]),
    ):
        error = cli(work, script, *args, status=1)
        require(error.startswith("FAIL:"), f"{script} gave no file error: {error}")
    require(not target.exists(), "invalid input created a bad crop")

    original = source.read_bytes()
    hard_link = work / "hard link.pdf"
    symbolic_link = work / "symbolic link.pdf"
    os.link(source, hard_link)
    symbolic_link.symlink_to(source)
    for destination in (source, hard_link, symbolic_link):
        error = cli(work, bad_crop, source, destination, status=1)
        require("overwrite" in error and source.read_bytes() == original,
                "the bad crop did not protect its source")


def check_launcher(work):
    # Exercise the actual shell entry point without recursively running the suite.
    runner = Path("-copy with spaces") / "tests" / "run.sh"
    (work / runner.parent).mkdir(parents=True)
    shutil.copy2(ROOT / "tests" / "run.sh", work / runner)
    (work / runner.with_name("verify.py")).write_text("print('launched')\n", encoding="utf-8")
    result = subprocess.run([str(runner)], cwd=work, capture_output=True, text=True,
                            env=dict(os.environ, PYTHON=sys.executable))
    require(result.returncode == 0 and result.stdout.strip() == "launched",
            f"could not run tests from a relative checkout path: {result.stderr}")


def verify(work):
    source = work / "source.pdf"
    layout_path = ROOT / "layout.json"
    output = work / "output"
    check_launcher(work)
    cli(work, "make_page.py", source)
    check_generator_errors(work, source)
    cli(work, "reflow.py", source, layout_path, output)
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    src_w, src_h, original = read_flat(source.read_bytes())
    verify_output_paths(work, source, layout_path)
    require((src_w, src_h) == (420, 500), "unexpected source dimensions")
    pattern = rb"^/(\w+) << /BBox \[[\d ]+\] >> BDC\n(q\n.*?^Q\n)EMC\n"
    bodies = {key.decode().lower(): body for key, body in
              re.findall(pattern, original, re.MULTILINE | re.DOTALL)}
    require(set(bodies) == {"heading", "paragraph", "formula", "curve", "footer"},
            "did not find the five source blocks")
    require(b" c\n" in bodies["curve"] or b" c " in bodies["curve"],
            "curve has no native cubic path")
    for name in ("paragraph", "formula"):
        require(b" Tj" in bodies[name], f"{name} has no native text")

    placed = []
    check_block_boundaries(work, src_w, src_h, original, layout_path)
    have_renderer = shutil.which("pdftoppm") is not None
    final = output / "reflowed.pdf"
    page_width, page_height, drawing = read_flat(final.read_bytes())
    require((page_width, page_height) == (774, 204), "unexpected reflow dimensions")
    for spec in layout["pieces"]:
        name = spec["name"]
        piece = output / (name + ".pdf")
        x0, y0, x1, y1 = spec["crop"]
        x, y = spec["at"]
        w, h, content = read_flat(piece.read_bytes())
        require((w, h) == (x1 - x0, y1 - y0), f"{name} dimensions differ")
        require(content == translated(bodies[name], -x0, -y0),
                f"{name} contains missing, changed or extra drawing commands")
        result = cli(work, "check_piece.py", source, layout_path, name, piece)
        require(result.startswith("PASS:"), f"{name} audit did not confirm success")
        placed.append(translated(bodies[name], x - x0, y - y0))
        if have_renderer:
            standalone = pixels(work, piece, h, (0, 0, w, h))
            require(standalone == pixels(work, source, src_h, spec["crop"]),
                    f"{name} pixels differ from the source region")
            require(standalone == pixels(work, final, page_height, (x, y, x + w, y + h)),
                    f"{name} pixels differ at the destination")
    require(drawing == b"".join(placed), "unexpected commands on the finished page")
    require(final.read_bytes() == (ROOT / "expected.pdf").read_bytes(),
            "reflowed page differs from expected.pdf")

    bad = work / "bad.pdf"
    cli(work, "tests/make_bad_crop.py", source, bad)
    w, h, retained = read_flat(bad.read_bytes())
    require((w, h) == (360, 75) and original in retained,
            "wrong fixture does not retain the source stream")
    result = cli(work, "check_piece.py", source, layout_path, "formula", bad, status=1)
    require("retains source block" in result and "Heading" in result,
            f"wrong rejection reason: {result}")
    print(result, "(expected rejection)")
    if have_renderer:
        box = (0, 0, w, h)
        require(pixels(work, bad, h, box) == pixels(work, output / "formula.pdf", h, box),
                "wrong crop should look identical to the clean formula")
    else:
        print("SKIP: pdftoppm unavailable for pixel comparisons")

    good = (output / "formula.pdf").read_bytes()
    _, _, clean = read_flat(good)
    for modified in (good + b"9 0 obj\n(null)\nendobj\n",
                     pdf_bytes(w, h, clean + b"q\n0 0 m 1 1 l S\nQ\n")):
        bad.write_bytes(modified)
        cli(work, "check_piece.py", source, layout_path, "formula", bad, status=1)

    invalid = work / "invalid.json"
    for data in (b"", b"\xff", b"[" * 2000 + b"]" * 2000):
        invalid.write_bytes(data)
        error = cli(work, "reflow.py", source, invalid, work / "invalid", status=1)
        require(error.startswith("FAIL:"), "invalid layout did not give a CLI error")

    next(piece for piece in layout["pieces"] if piece["name"] == "formula")["crop"][0] += 1
    partial = work / "partial.json"
    partial.write_text(json.dumps(layout), encoding="utf-8")
    cli(work, "reflow.py", source, partial, work / "partial", status=1)
    render_status = "passed" if have_renderer else "skipped"
    print(f"PASS: 3 crops, reflow, leak and tamper checks, partial crop; pixel checks {render_status}")


if __name__ == "__main__":
    try:
        with TemporaryDirectory() as scratch:
            work = Path(scratch).resolve()
            os.environ["XDG_CACHE_HOME"] = str(work / "cache")
            verify(work)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL: {error}")
