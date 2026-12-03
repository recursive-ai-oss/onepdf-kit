#!/usr/bin/env python3
"""Records the one signed document the annotate suite starts from: a page with a signature field whose value is a detached
CMS signature (made by `openssl cms -sign` with a throwaway key that is not kept) over the bytes outside `/Contents`.

    python3 tools/record/annotate_signed.py [--write]

Without --write the file is rebuilt and only its signature is verified; the written file is `tools/gen/data/signed-base.pdf`.
Rebuilding gives different signature bytes (a new key each time), so the recorded file is the source and the case
generator only reads it."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
from gen.annot_common import AnnotDoc, line  # noqa: E402

OUT = ROOT / "tools" / "gen" / "data" / "signed-base.pdf"
CONTENTS_BYTES = 3072


def build() -> bytes:
    d = AnnotDoc(content=[line(20, 360, "Signed page text") + "\n" + line(20, 330, "Second signed line")])
    sig = d.p.reserve()
    w = d.annot(f"<< /Type /Annot /Subtype /Widget /FT /Sig /T (Signature1) /Rect [0 0 0 0] /F 132 /P {d.pg()} /V {sig} 0 R >>")
    d.p.set(sig, "<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /Name (Kit Signer) /M (D:20261101120000Z) "
                 "/ByteRange [0 0000000000 0000000000 0000000000] /Contents <" + "0" * (2 * CONTENTS_BYTES) + "> >>")
    d.catalog_extra = f"/AcroForm << /Fields [{w} 0 R] /SigFlags 3 >>"
    return d.finish()


def sign(pdf: bytes) -> bytes:
    start = pdf.index(b"/Contents <") + len(b"/Contents <")
    end = pdf.index(b">", start)
    br = re.search(rb"/ByteRange \[0 0000000000 0000000000 0000000000\]", pdf)
    a, b = start - 1, end + 1   # the hole includes the angle brackets
    rng = f"/ByteRange [0 {a:010d} {b:010d} {len(pdf) - b:010d}]".encode()
    assert len(rng) == len(br.group(0))
    pdf = pdf[:br.start()] + rng + pdf[br.end():]
    signed = pdf[:a] + pdf[b:]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "data").write_bytes(signed)
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(t / "k.pem"), "-out", str(t / "c.pem"),
                        "-days", "36500", "-subj", "/CN=Kit Signer/O=Kit test signer"], check=True, capture_output=True)
        subprocess.run(["openssl", "cms", "-sign", "-binary", "-noattr", "-in", str(t / "data"), "-signer", str(t / "c.pem"), "-inkey", str(t / "k.pem"),
                        "-md", "sha256", "-outform", "DER", "-out", str(t / "sig.der")], check=True, capture_output=True)
        der = (t / "sig.der").read_bytes()
    assert len(der) <= CONTENTS_BYTES, len(der)
    hexed = der.hex().encode().ljust(2 * CONTENTS_BYTES, b"0")
    return pdf[:a + 1] + hexed + pdf[b - 1:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    pdf = sign(build())
    if a.write:
        OUT.write_bytes(pdf)
        print(f"wrote {OUT.relative_to(ROOT)} ({len(pdf)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
