"""Pillow-based raster inspection helper for CAD plan conversions.

PDF pages are rendered through ``pdfcraft-cli``; everything else uses Pillow.
It provides subcommands for preparing a source image, cropping/zooming, finding
long dark wall lines, and measuring dark-pixel bounding boxes.

Coordinates are pixels with the origin at the top-left. Boxes, ROI crops, line
segments, and bboxes use half-open bounds ``[x0, y0, x1, y1)``, matching
Pillow's crop boxes. ``lines`` and ``bbox`` print JSON to stdout; ``prep`` and
``crop`` print the output path.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageOps

type Box = tuple[int, int, int, int]

BOX_COORDS = 4
MIN_BAND_ROWS = 2
OVERLAP_RATIO = 0.3
ROTATE_CW: frozendict[int, Image.Transpose] = frozendict(
    {
        90: Image.Transpose.ROTATE_270,
        180: Image.Transpose.ROTATE_180,
        270: Image.Transpose.ROTATE_90,
    }
)


class Band(TypedDict, closed=True):
    """Merged row band of dark pixels."""

    y0: int
    y1: int
    x0: int
    x1: int


class LineSegment(TypedDict, closed=True):
    """Detected horizontal or vertical line segment."""

    orientation: str
    x0: int
    x1: int
    y0: int
    y1: int
    length: int


@dataclass(frozen=True, slots=True)
class LineOptions:
    """Options controlling line detection."""

    threshold: int = 190
    min_len: int = 60
    gap: int = 6
    orientation: str = "both"
    roi: Box | None = None
    limit: int = 200


def parse_box(text: str) -> Box:
    """Parse ``x0,y0,x1,y1`` into a pixel box and validate ordering."""
    msg = "box must be x0,y0,x1,y1"
    try:
        floats = [float(value) for value in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(msg) from exc
    if len(floats) != BOX_COORDS or not all(math.isfinite(value) for value in floats):
        raise argparse.ArgumentTypeError(msg)
    x0, y0, x1, y1 = (round(value) for value in floats)
    if x1 <= x0 or y1 <= y0:
        msg = "box must satisfy x1>x0 and y1>y0"
        raise argparse.ArgumentTypeError(msg)
    return x0, y0, x1, y1


def positive_int(text: str) -> int:
    """Parse an integer greater than zero for argparse."""
    msg = "must be a positive integer"
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(msg) from exc
    if value <= 0:
        raise argparse.ArgumentTypeError(msg)
    return value


def nonnegative_int(text: str) -> int:
    """Parse an integer greater than or equal to zero for argparse."""
    msg = "must be a non-negative integer"
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(msg) from exc
    if value < 0:
        raise argparse.ArgumentTypeError(msg)
    return value


def positive_float(text: str) -> float:
    """Parse a finite positive number for argparse."""
    msg = "must be a finite positive number"
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(msg) from exc
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(msg)
    return value


def normalize_image(image: Image.Image) -> Image.Image:
    """Composite transparency onto white and convert an image to RGB."""
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def load_image(path: str | Path, page: int = 1, dpi: int = 180, rotate: int = 0) -> Image.Image:
    """Load an image or render a PDF page to RGB, optionally rotated clockwise."""
    source = Path(path)
    if source.suffix.lower() == ".pdf":
        if not shutil.which("pdfcraft-cli"):
            msg = "pdfcraft-cli is required to render a PDF input"
            raise SystemExit(msg)
        with tempfile.TemporaryDirectory(prefix="inspect-pdf-") as tmpdir:
            rendered = Path(tmpdir) / "page.png"
            result = subprocess.run(
                [
                    "pdfcraft-cli",
                    "render",
                    str(source),
                    "--page",
                    str(page),
                    "--dpi",
                    str(dpi),
                    "--out",
                    str(rendered),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if result.returncode != 0:
                sys.stderr.write(result.stderr or result.stdout)
                raise SystemExit(result.returncode)
            with Image.open(rendered) as handle:
                image = normalize_image(handle)
    else:
        with Image.open(source) as handle:
            image = normalize_image(ImageOps.exif_transpose(handle))
    if rotate:
        if rotate not in ROTATE_CW:
            msg = "rotate must be one of 0, 90, 180, 270"
            raise ValueError(msg)
        image = image.transpose(ROTATE_CW[rotate])
    return image


def crop_roi(image: Image.Image, roi: Box | None) -> tuple[Image.Image, tuple[int, int]]:
    """Crop an image to a box clamped to its bounds, returning offset."""
    if roi is None:
        return image, (0, 0)
    x0, y0, x1, y1 = roi
    x0 = max(0, min(image.width, x0))
    x1 = max(0, min(image.width, x1))
    y0 = max(0, min(image.height, y0))
    y1 = max(0, min(image.height, y1))
    if x1 <= x0 or y1 <= y0:
        msg = "ROI does not intersect the image"
        raise ValueError(msg)
    return image.crop((x0, y0, x1, y1)), (x0, y0)


def mask_of(image: Image.Image, threshold: int) -> Image.Image:
    """Return a 0/1 binary mask with 1 for pixels darker than threshold."""
    gray = normalize_image(image).convert("L")
    return gray.point(lambda value: 1 if value < threshold else 0)


def _runs_in_row(row: bytes, min_len: int, gap: int) -> list[tuple[int, int]]:
    """Return dark runs in one mask row, bridging gaps up to ``gap`` pixels."""
    needle = b"\x01"
    runs: list[tuple[int, int]] = []
    pos = row.find(needle)
    if pos < 0:
        return runs
    start = last = pos
    while True:
        nxt = row.find(needle, last + 1)
        if nxt < 0:
            break
        if nxt - last - 1 <= gap:
            last = nxt
        else:
            if last - start + 1 >= min_len:
                runs.append((start, last))
            start = last = nxt
    if last - start + 1 >= min_len:
        runs.append((start, last))
    return runs


def _merge_bands(runs: list[tuple[int, int, int]]) -> list[Band]:
    """Merge per-row runs into bands spanning adjacent rows."""
    bands: list[Band] = []
    for y, x0, x1 in runs:
        matched: Band | None = None
        for band in reversed(bands):
            if y - band["y1"] > MIN_BAND_ROWS:
                continue
            overlap = min(x1, band["x1"]) - max(x0, band["x0"]) + 1
            shorter = min(x1 - x0 + 1, band["x1"] - band["x0"] + 1)
            if overlap >= OVERLAP_RATIO * shorter:
                matched = band
                break
        if matched is None:
            bands.append({"y0": y, "y1": y, "x0": x0, "x1": x1})
        else:
            matched["y1"] = y
            matched["x0"] = min(matched["x0"], x0)
            matched["x1"] = max(matched["x1"], x1)
    return bands


def horizontal_segments(
    data: bytes,
    width: int,
    height: int,
    min_len: int,
    gap: int,
) -> list[Band]:
    """Find and merge horizontal dark runs into line bands."""
    runs: list[tuple[int, int, int]] = []
    for y in range(height):
        row = data[y * width : (y + 1) * width]
        runs.extend((y, start, end) for start, end in _runs_in_row(row, min_len, gap))
    return _merge_bands(runs)


def _as_horizontal(band: Band, offset_x: int, offset_y: int) -> LineSegment:
    """Convert a horizontal band into an output segment (half-open bounds)."""
    return {
        "orientation": "h",
        "x0": band["x0"] + offset_x,
        "x1": band["x1"] + 1 + offset_x,
        "y0": band["y0"] + offset_y,
        "y1": band["y1"] + 1 + offset_y,
        "length": band["x1"] - band["x0"] + 1,
    }


def _as_vertical(band: Band, offset_x: int, offset_y: int) -> LineSegment:
    """Convert a transposed band into a vertical output segment (half-open bounds)."""
    return {
        "orientation": "v",
        "x0": band["y0"] + offset_x,
        "x1": band["y1"] + 1 + offset_x,
        "y0": band["x0"] + offset_y,
        "y1": band["x1"] + 1 + offset_y,
        "length": band["x1"] - band["x0"] + 1,
    }


def detect_lines(image: Image.Image, options: LineOptions) -> list[LineSegment]:
    """Detect long horizontal and/or vertical line bands in an image."""
    if options.orientation not in {"h", "v", "both"}:
        msg = "orientation must be one of 'h', 'v', or 'both'"
        raise ValueError(msg)
    if options.limit < 0:
        msg = "limit must be non-negative"
        raise ValueError(msg)
    crop, (offset_x, offset_y) = crop_roi(image, options.roi)
    mask = mask_of(crop, options.threshold)
    found: list[LineSegment] = []
    if options.orientation in {"h", "both"}:
        bands = horizontal_segments(
            mask.tobytes(),
            mask.width,
            mask.height,
            options.min_len,
            options.gap,
        )
        found.extend(_as_horizontal(band, offset_x, offset_y) for band in bands)
    if options.orientation in {"v", "both"}:
        transposed = mask.transpose(Image.Transpose.TRANSPOSE)
        bands = horizontal_segments(
            transposed.tobytes(),
            transposed.width,
            transposed.height,
            options.min_len,
            options.gap,
        )
        found.extend(_as_vertical(band, offset_x, offset_y) for band in bands)
    found.sort(key=lambda segment: -segment["length"])
    return found[: options.limit]


def _save_image(image: Image.Image, path: str) -> None:
    """Save an image to ``path``, creating parent directories."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)
    sys.stdout.write(f"{target}\n")


def _run_prep(args: argparse.Namespace) -> None:
    """Execute the prep subcommand."""
    image = load_image(args.source, args.page, args.dpi, args.rotate)
    _save_image(image, args.out)


def _run_crop(args: argparse.Namespace) -> None:
    """Execute the crop subcommand."""
    image = load_image(args.inp, args.page, args.dpi, args.rotate)
    cropped, _ = crop_roi(image, args.box)
    if args.scale != 1.0:
        size = (
            max(1, round(cropped.width * args.scale)),
            max(1, round(cropped.height * args.scale)),
        )
        cropped = cropped.resize(size)
    _save_image(cropped, args.out)


def _run_lines(args: argparse.Namespace) -> None:
    """Execute the lines subcommand."""
    image = load_image(args.inp, args.page, args.dpi, args.rotate)
    options = LineOptions(
        threshold=args.threshold,
        min_len=args.min_len,
        gap=args.gap,
        orientation=args.orientation,
        roi=args.roi,
        limit=args.limit,
    )
    segments = detect_lines(image, options)
    payload = {
        "width": image.width,
        "height": image.height,
        "roi": args.roi,
        "lines": segments,
    }
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")


def _run_bbox(args: argparse.Namespace) -> None:
    """Execute the bbox subcommand."""
    image = load_image(args.inp, args.page, args.dpi, args.rotate)
    crop, (offset_x, offset_y) = crop_roi(image, args.roi)
    bbox = mask_of(crop, args.threshold).getbbox()
    if bbox is None:
        sys.stdout.write(json.dumps({"bbox": None}) + "\n")
        return
    left, top, right, bottom = bbox
    payload = {
        "bbox": [
            left + offset_x,
            top + offset_y,
            right + offset_x,
            bottom + offset_y,
        ],
        "width": right - left,
        "height": bottom - top,
        "center": [
            (left + right) / 2 + offset_x,
            (top + bottom) / 2 + offset_y,
        ],
    }
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")


def _add_image_options(parser: argparse.ArgumentParser) -> None:
    """Add source rendering/rotation options shared by image subcommands."""
    parser.add_argument("--page", type=positive_int, default=1)
    parser.add_argument("--dpi", type=positive_int, default=180)
    parser.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="mode", required=True)

    prep = sub.add_parser("prep", help="render/load source to PNG, optionally rotated")
    prep.add_argument("source")
    prep.add_argument("out")
    _add_image_options(prep)

    crop = sub.add_parser("crop", help="crop and resize an image")
    crop.add_argument("inp")
    crop.add_argument("out")
    crop.add_argument("--box", required=True, type=parse_box)
    crop.add_argument("--scale", type=positive_float, default=1.0)
    _add_image_options(crop)

    lines = sub.add_parser("lines", help="detect long dark horizontal/vertical lines")
    lines.add_argument("inp")
    lines.add_argument("--threshold", type=nonnegative_int, default=190)
    lines.add_argument("--min-len", type=positive_int, default=60)
    lines.add_argument("--gap", type=nonnegative_int, default=6)
    lines.add_argument("--roi", type=parse_box)
    lines.add_argument("--orientation", choices=["h", "v", "both"], default="both")
    lines.add_argument("--limit", type=nonnegative_int, default=200)
    _add_image_options(lines)

    bbox = sub.add_parser("bbox", help="dark-pixel bounding box inside a region")
    bbox.add_argument("inp")
    bbox.add_argument("--threshold", type=nonnegative_int, default=190)
    bbox.add_argument("--roi", type=parse_box)
    _add_image_options(bbox)
    return parser


def main(argv: list[str] | None = None) -> None:
    """Run the requested subcommand."""
    args = build_parser().parse_args(argv)
    handlers = {
        "prep": _run_prep,
        "crop": _run_crop,
        "lines": _run_lines,
        "bbox": _run_bbox,
    }
    handlers[args.mode](args)


if __name__ == "__main__":
    main()
