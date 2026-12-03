"""Syntax cases: how a stream's bytes are delimited (ISO 32000-2 7.3.8), and files that are not PDFs."""

from __future__ import annotations

from .casegen import Spec
from .common import from_doc, Doc, N, S, Ref, D, base_doc, tags, PROV
from .pdfb import Rl, Dm

R_STREAM = "ISO 32000-2 7.3.8 (stream objects)"


def cases() -> list:
    out = []
    add = out.append

    def stream_case(name, build, rows=("cos.stream.read",), note=""):
        d = Doc("1.7")
        base_doc(d)
        build(d)
        d.xref_table()
        add(from_doc(f"own:syntax/stream/{name}", d, [R_STREAM + note], list(rows), positions=False))

    stream_case("lf-after-keyword", lambda d: d.put_stream(5, 0, {}, b"plain data\nwith a newline"))
    stream_case("crlf-after-keyword", lambda d: d.put_stream(5, 0, {}, b"plain data", stream_eol=b"\r\n"),
                note=": the keyword `stream` is followed by CRLF or LF, never CR alone")
    stream_case("empty", lambda d: d.put_stream(5, 0, {}, b""))
    stream_case("data-starts-with-line-feed", lambda d: d.put_stream(5, 0, {}, b"\n\nstarts with two line feeds"),
                note=": /Length counts every byte after the single end-of-line that follows `stream`")
    stream_case("data-starts-with-crlf", lambda d: d.put_stream(5, 0, {}, b"\r\nstarts with CRLF"))
    stream_case("data-contains-endstream", lambda d: d.put_stream(5, 0, {}, b"abc\nendstream\nendobj\n6 0 obj\nxyz"),
                note=": the length, not a search for `endstream`, delimits the data")
    stream_case("all-byte-values", lambda d: d.put_stream(5, 0, {}, bytes(range(256)) * 2))
    stream_case("no-end-of-line-before-endstream", lambda d: d.put_stream(5, 0, {}, b"data", end_eol=b""),
                note=": the end-of-line before `endstream` is recommended, not required")
    stream_case("crlf-before-endstream", lambda d: d.put_stream(5, 0, {}, b"data", end_eol=b"\r\n"))

    def indirect(d):
        d.put_stream(5, 0, {}, b"length is an indirect reference", length=Ref(6))
        d.put(6, 0, 31)
    stream_case("indirect-length", indirect, note="; ISO 32000-2 7.3.10: /Length may be an indirect reference")

    def indirect_after(d):
        d.put(6, 0, 21)
        d.put_stream(5, 0, {}, b"length defined before", length=Ref(6))
    stream_case("indirect-length-object-first", indirect_after)

    def two(d):
        d.put_stream(5, 0, {"Type": N("Custom"), "Subtype": N("Sample"), "Meta": D(A=1, B=[1, 2])}, b"first")
        d.put_stream(6, 0, {"Ref": Ref(5)}, b"second")
    stream_case("dictionary-entries", two, note="; the stream dictionary is read like any dictionary")
    stream_case("large-flate-free", lambda d: d.put_stream(5, 0, {}, bytes((i * 31 + i // 251) % 256 for i in range(70_000))))

    # Not a PDF at all: the error is a format error.
    for name, data in (("empty-file", b""), ("text-file", b"Hello, this is not a PDF file.\n"),
                       ("header-only", b"%PDF-1.7\n"), ("binary-noise", bytes((i * 131 + 7) % 256 for i in range(2000)))):
        add(Spec(id=f"own:syntax/not-a-pdf/{name}", suite="syntax", refs=["ISO 32000-2 7.5.2 (file header); 7.5.5 (file trailer): a PDF file has a header, a cross-reference section and a trailer with a catalog"],
                 expect={"status": "error", "category": "format"}, args={"probe": [1, 5]}, files={"input.pdf": data},
                 tags=tags("open.error.format"), requires=["dump"],
                 provenance={"generator": "tools/gen (bytes that cannot be a PDF with a catalog)", "witness": "qpdf 12.3.2 refuses the file"}))
    return out
