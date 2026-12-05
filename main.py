#!/usr/bin/env python3
"""news-image-20261205 entry: copy the pre-rendered front page to /output.

The image (entry.png, 1024x1024 PNG, rendered by render.py from 16 verified
world news stories for Saturday, 5 December 2026) is committed in this repo.
This entrypoint uses only the Python 3 standard library with no network calls
and copies the PNG byte-for-byte so repeated grader runs are identical.

Usage outside the container:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1024 * 1024  # 1 MiB competition limit


def main() -> int:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.join(HERE, "entry.png")
    dst = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, dst)
    src_size = os.path.getsize(src)
    dst_size = os.path.getsize(dst)
    if src_size != dst_size or dst_size > MAX_BYTES:
        raise RuntimeError(f"Invalid entry.png size: src={src_size}, dst={dst_size}")
    with open(dst, "rb") as fh:
        if fh.read(8) != PNG_MAGIC:
            raise RuntimeError("Output file is not a valid PNG")
    return 0


if __name__ == "__main__":
    sys.exit(main())
