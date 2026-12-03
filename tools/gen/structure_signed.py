#!/usr/bin/env python3
"""Makes the signed document of the `structure` suite's removal cases: one page whose text sits in a marked-content sequence with an
/MCID (and no structure tree), signed once with the suite's test key. A recipe, not part of `build.py --check`: it needs openssl and the
clock shim (`cc -shared -fPIC -o fake_time.so tools/gen/fake_time.c`, named by KIT_FAKE_TIME).

    python3 tools/gen/structure_signed.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True

from gen import sign_fixtures as F  # noqa: E402

OUT = Path(__file__).resolve().parent / "data" / "structure" / "signed-marked-content.pdf"


def make() -> bytes:
    objs = F.base_objects()
    c = b"/P <</MCID 0>> BDC\nBT /F1 12 Tf 20 150 Td (Signed document) Tj ET\nEMC"
    objs[4] = b"<</Length %d>>\nstream\n" % len(c) + c + b"\nendstream"
    f = F.File()
    f.revision(objs)
    return F.make_signed(base=bytes(f.buf))


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(make())
    print(OUT, OUT.stat().st_size)
