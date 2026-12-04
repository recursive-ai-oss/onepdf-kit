"""A signed document for the write suite: a detached CMS signature over a byte range (ISO 32000-2 12.8.1).

The signature is made by `openssl cms -sign -noattr` with a fixed test key (tools/gen/data), so the bytes do not change
from run to run: without signed attributes the signature is the RSA signature of the content's digest alone.
"""

from __future__ import annotations

import base64
import re
import subprocess
import tempfile
from pathlib import Path

from .pdfb import D, N, S, Ref
from .write_docs import Built, pages_doc, text_content

DATA = Path(__file__).resolve().parent / "data"
RESERVE = 4096          # bytes of /Contents, written as twice as many hex digits


def test_key_pem() -> str:
    """The throwaway test key as PEM, rebuilt from its hex test fixture (the repository keeps no PEM or base64 private key)."""
    hexed = "".join(ln.strip() for ln in (DATA / "test-only-signer-key.not-a-secret.der.hex").read_text().splitlines()
                    if ln.strip() and not ln.startswith("#"))
    b64 = base64.b64encode(bytes.fromhex(hexed)).decode("ascii")
    body = [b64[i:i + 64] for i in range(0, len(b64), 64)]
    return "-----BEGIN PRIVATE KEY-----\n" + "\n".join(body) + "\n-----END PRIVATE KEY-----\n"


def sign_range(data: bytes) -> bytes:
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "content.bin"
        p.write_bytes(data)
        (Path(t) / "key.pem").write_text(test_key_pem())
        r = subprocess.run(["openssl", "cms", "-sign", "-binary", "-in", str(p), "-signer", str(DATA / "signer-cert.pem"),
                            "-inkey", str(Path(t) / "key.pem"), "-outform", "DER", "-noattr", "-md", "sha256"],
                           capture_output=True, check=True)
        return r.stdout


def verify(data: bytes, cms: bytes) -> bool:
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "c.bin").write_bytes(data)
        (Path(t) / "s.der").write_bytes(cms)
        r = subprocess.run(["openssl", "cms", "-verify", "-binary", "-inform", "DER", "-in", str(Path(t) / "s.der"),
                            "-content", str(Path(t) / "c.bin"), "-noverify", "-out", "/dev/null"], capture_output=True)
        return r.returncode == 0


def signed_doc() -> Built:
    """Two pages, one invisible signature field whose value signs everything but its own /Contents."""
    b = pages_doc(2, version="1.7", info={"Title": "Signed"})
    doc = b.doc
    sig, field = 80, 81
    # Replace the catalog and first page in a first update so the document has an AcroForm; the signature is a second one.
    doc.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), AcroForm=D(Fields=[Ref(field)], SigFlags=3)))
    doc.put(field, 0, D(Type=N("Annot"), Subtype=N("Widget"), FT=N("Sig"), T=S(b"Signature1"), Rect=[0, 0, 0, 0], F=132,
                        P=Ref(b.pages[0]), V=Ref(sig)))
    pg0 = dict(doc.cur[b.pages[0]]["value"]["dict"])
    pg0["Annots"] = [Ref(field)]
    doc.put(b.pages[0], 0, {"dict": pg0})
    placeholder = b"/ByteRange [0 ********** ********** **********]"
    text = (f"{sig} 0 obj\n<</Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached ".encode()
            + placeholder + b" /Contents <" + b"0" * (2 * RESERVE) + b"> /M (D:20240101000000Z) /Name (Kit signer)>>\nendobj\n")
    doc.put_raw(sig, 0, text, D(Type=N("Sig")))
    doc.xref_table(root=1, info=b.nums["info"], page_count=2)
    pdf = bytearray(doc.finish())
    i = pdf.index(b"/Contents <") + len(b"/Contents ")
    start, end = i, i + 1 + 2 * RESERVE + 1                  # `<` ... `>`
    ranges = (0, start, end, len(pdf) - end)
    br = f"/ByteRange [{ranges[0]} {ranges[1]:<10} {ranges[2]:<10} {ranges[3]:<10}]".encode()
    j = pdf.index(placeholder)
    assert len(br) == len(placeholder)
    pdf[j:j + len(br)] = br
    covered = bytes(pdf[:start]) + bytes(pdf[end:])
    cms = sign_range(covered)
    assert len(cms) <= RESERVE and verify(covered, cms)
    pdf[start + 1:start + 1 + 2 * len(cms)] = cms.hex().encode()
    return Built(pdf=bytes(pdf), pages=b.pages, labels=b.labels, nums=b.nums, doc=doc)
