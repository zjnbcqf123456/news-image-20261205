#!/usr/bin/env python3
"""Entry point for news-image-20261205.

Uses only the Python 3 standard library and makes no network requests.
Validates the pre-rendered 1024x1024 PNG artwork (`entry.png`) and copies it
verbatim into the directory specified by `MAKEFUN_OUTPUT_DIR` (default `/output`).
"""

from __future__ import annotations

import os
import shutil
import struct
import sys
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_FILE_BYTES = 1024 * 1024  # 1 MiB strict limit
EXPECTED_DIMENSIONS = (1024, 1024)


def validate_png(path: Path) -> int:
    """Validate that `path` is a valid 1024x1024 PNG within the 1 MiB limit."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing entry image: {path}")

    size = path.stat().st_size
    if size <= 24:
        raise ValueError(f"PNG file too small ({size} bytes): {path}")
    if size > MAX_FILE_BYTES:
        raise ValueError(
            f"PNG file exceeds 1 MiB limit ({size} > {MAX_FILE_BYTES} bytes): {path}"
        )

    with path.open("rb") as fh:
        header = fh.read(24)

    if len(header) < 24 or header[:8] != PNG_SIGNATURE:
        raise ValueError(f"Invalid PNG signature in {path}")

    chunk_len, chunk_type, width, height = struct.unpack(">I4sII", header[8:24])
    if chunk_type != b"IHDR" or chunk_len != 13:
        raise ValueError(f"Invalid PNG IHDR chunk in {path}")

    if (width, height) != EXPECTED_DIMENSIONS:
        raise ValueError(
            f"Unexpected PNG dimensions {width}x{height}; expected "
            f"{EXPECTED_DIMENSIONS[0]}x{EXPECTED_DIMENSIONS[1]}"
        )

    return size


def main() -> int:
    repo_dir = Path(__file__).resolve().parent
    src_path = repo_dir / "entry.png"
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    dst_path = out_dir / "entry.png"

    src_size = validate_png(src_path)

    out_dir.mkdir(parents=True, exist_ok=True)
    if src_path.resolve() != dst_path.resolve():
        shutil.copyfile(src_path, dst_path)

    dst_size = validate_png(dst_path)
    if src_size != dst_size or src_path.read_bytes() != dst_path.read_bytes():
        raise RuntimeError(
            f"Copied file mismatch between {src_path} and {dst_path}"
        )

    print(
        f"Copied {src_path} -> {dst_path} "
        f"({dst_size} bytes, {EXPECTED_DIMENSIONS[0]}x{EXPECTED_DIMENSIONS[1]} PNG)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
