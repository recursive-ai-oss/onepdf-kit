"""Writes the JPEG test pictures of the `layoutmedia` cases into tools/gen/data/media (committed, so the generator needs no
imaging library): `--write` records them, `--check` re-records into memory and compares byte for byte.

Pictures: a 16 x 8 colour picture and an 8 x 8 grey one, quality 90, baseline, no subsampling. Tool: Pillow (pinned in
tools/fetch-tools.sh). The pixels are a function of the coordinates, so the cases never need the decoded samples (a JPEG is
lossy); they judge the stored bytes, size and colour space.
"""

import io
import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "gen" / "data" / "media"


def make() -> dict:
    out = {}
    rgb = Image.new("RGB", (16, 8))
    rgb.putdata([((x * 16) % 256, (y * 32) % 256, (x * y * 4) % 256) for y in range(8) for x in range(16)])
    g = Image.new("L", (8, 8))
    g.putdata([(x * 32 + y * 4) % 256 for y in range(8) for x in range(8)])
    for name, im in (("photo-rgb-16x8.jpg", rgb), ("photo-gray-8x8.jpg", g)):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=90, subsampling=0, optimize=False, progressive=False)
        out[name] = b.getvalue()
    return out


if __name__ == "__main__":
    data = make()
    if "--write" in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        for k, v in data.items():
            (OUT / k).write_bytes(v)
        print(f"wrote {len(data)} pictures")
    else:
        bad = [k for k, v in data.items() if not (OUT / k).exists() or (OUT / k).read_bytes() != v]
        print(f"{len(bad)} differ")
        sys.exit(1 if bad else 0)
