"""Limit cases: every bound the library documents, at the limit and past it (docs/suite-limits.md).

The case sets the bound (`open.limits`) so that a small file trips it; the file's contents are known by construction.
"""

from __future__ import annotations

import zlib

from . import enc
from .casegen import Spec
from .pdfb import Doc, N, S, Ref, D, Rl, ser
from .repair_cases import std_doc, finish, ID, make, ok_case, offset_of

R_LIM = "onepdf-csharp docs/repair.md ('Limits checked while reading'); the documented starting values, caller-tunable and checked before allocating"

LIM_PROV = {
    "generator": "tools/gen/limits_cases.py: a small file built to trip one bound that the case sets; the file's contents are known by construction",
    "witness": "construction; no other engine documents comparable bounds, so none is consulted",
}
DEFAULTS = {"max_objects": 1 << 23, "max_nesting_depth": 256, "max_recursion_depth": 32, "max_decoded_stream_bytes": 256 << 20,
            "max_expansion_ratio": 1100, "expansion_check_threshold": 16 << 20, "max_operators_per_page": 1 << 24, "max_type4_operations": 100_000,
            "max_image_pixels": 1 << 28, "max_metadata_bytes": 64 << 20, "max_appearance_items": 65536, "max_appearance_text": 65536}


def lcase(cid, data, rows, refs, expect, args) -> Spec:
    s = make(cid, data, rows, [R_LIM] + refs, expect, args, suite="safety", provenance=dict(LIM_PROV))
    return s


def page_doc(content: bytes, resources=None, extra=None, annots=None, acroform=None) -> tuple[Doc, dict]:
    d = Doc("1.7")
    cat = dict(Type=N("Catalog"), Pages=Ref(2))
    if acroform:
        cat["AcroForm"] = acroform
    d.put(1, 0, D(**cat))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
    page = dict(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 600, 800], Resources=resources or D(), Contents=Ref(4))
    if annots:
        page["Annots"] = annots
    d.put(3, 0, D(**page))
    d.put_stream(4, 0, {}, content)
    if extra:
        extra(d)
    return d, {"info": 99}


def finish_doc(d: Doc, ids) -> bytes:
    d.xref_table(ident=ID)
    return d.finish()


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append
    lim = lambda **kw: {"open": {"limits": kw}}

    # ---- limits.defaults / open.limits -------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    data = finish(d, ids)
    add(lcase("own:safety/limits/defaults-are-the-documented-values", data, ["limits.defaults", "open.limits"], ["the documented limits: Limits: the starting values"],
              {"status": "ok", "limits": dict(DEFAULTS)}, {"limits": True}))
    add(lcase("own:safety/limits/unrestricted-has-no-practical-bound", data, ["limits.defaults", "open.limits"], ["onepdf-csharp PdfLimits.Unrestricted: no practical bounds (every bound at least 100,000)"],
              {"status": "ok", "limits": {k: {"min": 100_000} for k in DEFAULTS}}, {"limits": True, "open": {"limits": {"unrestricted": True}}}))
    add(lcase("own:safety/limits/one-replaced-limit-keeps-the-other-defaults", data, ["open.limits", "limits.defaults"], ["onepdf-csharp PdfOpenOptions.Limits replaces the limit set the caller gives"],
              {"status": "ok", "limits": {**DEFAULTS, "max_objects": 1234, "max_type4_operations": 77}}, {"limits": True, **lim(max_objects=1234, max_type4_operations=77)}))

    # ---- limits.objects ---------------------------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    for n in range(20, 50):
        d.put(n, 0, D(N=n))
    data = finish(d, ids)
    ok = {"status": "ok", "trailer": {"Root": Ref(1)}}
    add(lcase("own:safety/limits/objects/table-under-the-limit", data, ["limits.objects", "open.limits"], ["ISO 32000-2 7.5.4"], ok, {**lim(max_objects=1000)}))
    add(lcase("own:safety/limits/objects/table-over-the-limit", data, ["limits.objects", "open.error.limit"], ["ISO 32000-2 7.5.4"],
              {"status": "error", "category": "limit"}, {**lim(max_objects=10)}))
    broken = data[:data.rindex(b"startxref")] + b"startxref\n7\n%%EOF\n"
    add(lcase("own:safety/limits/objects/rebuild-over-the-limit", broken, ["limits.objects", "open.error.limit", "repair.xref.rebuild"], [R_LIM + ": headers during the rebuild scan"],
              {"status": "error", "category": "limit"}, lim(max_objects=10)))
    add(lcase("own:safety/limits/objects/rebuild-under-the-limit", broken, ["limits.objects", "repair.xref.rebuild"], [R_LIM],
              {"status": "ok", "trailer": {"Root": Ref(1)}, "diagnostics": {"has": [{"severity": "warning"}]}}, lim(max_objects=1000)))
    huge = data.replace(b"xref\n0 ", b"xref\n0 99999999 ", 1)
    huge = __import__("re").sub(rb"xref\n0 99999999 \d+\n", b"xref\n0 99999999\n", huge)
    add(lcase("own:safety/limits/objects/declared-count-past-the-default", huge, ["limits.objects", "open.error.limit"], [R_LIM + ": declared subsection counts are checked before the entries are read"],
              {"status": "error", "category": "limit"}, {}))
    xs = Doc("1.7")
    xs.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    xs.put(2, 0, D(Type=N("Pages"), Kids=[], Count=0))
    xs.xref_stream(3, ident=ID, extra_dict={"Index": [0, 4000000000]})
    add(lcase("own:safety/limits/objects/xref-stream-index-count-past-the-default", xs.finish(), ["limits.objects", "open.error.limit"], [R_LIM + ": /Index counts are checked before the entries are read"],
              {"status": "any"}, {}))

    # ---- limits.nesting ---------------------------------------------------------------------------------------------------------
    def nest(kind: str, depth: int) -> bytes:
        if kind == "array":
            return b"[" * depth + b"1" + b"]" * depth
        if kind == "dict":
            return b"<</K " * depth + b"1" + b">>" * depth
        return b"".join(b"[" if i % 2 == 0 else b"<</K " for i in range(depth)) + b"1" + b"".join(b"]" if i % 2 == 0 else b">>" for i in reversed(range(depth)))

    def nest_value(kind: str, depth: int):
        v = 1
        for i in range(depth):
            if kind == "array" or (kind == "alternating" and (depth - 1 - i) % 2 == 0):
                v = [v]
            else:
                v = D(K=v)
        return v

    for kind in ("array", "dict", "alternating"):
        for depth, passes in ((8, True), (9, False)):
            d, ids = std_doc(1)
            d.put_raw(30, 0, b"30 0 obj\n" + nest(kind, depth) + b"\nendobj\n", nest_value(kind, depth))
            data = finish(d, ids)
            if passes:
                add(lcase(f"own:safety/limits/nesting/{kind}-{depth}-deep-at-the-limit", data, ["limits.nesting", "open.limits"], ["ISO 32000-2 7.3.6, 7.3.7"],
                          {"status": "ok", "objects": [{"number": 30, "generation": 0, "value": nest_value(kind, depth)}]}, {"probe": [30, 30], **lim(max_nesting_depth=8)}))
            else:
                add(lcase(f"own:safety/limits/nesting/{kind}-{depth}-deep-past-the-limit", data, ["limits.nesting", "open.error.limit"], ["ISO 32000-2 7.3.6, 7.3.7"],
                          {"status": "error", "category": "limit"}, {"probe": [30, 30], **lim(max_nesting_depth=8)}))
    for depth, passes in ((256, True), (257, False)):
        d, ids = std_doc(1)
        d.put_raw(30, 0, b"30 0 obj\n" + nest("array", depth) + b"\nendobj\n", nest_value("array", depth))
        data = finish(d, ids)
        if passes:
            add(lcase(f"own:safety/limits/nesting/default-limit-{depth}-deep", data, ["limits.nesting", "limits.defaults"], ["the documented limits: nesting at most 256"],
                      {"status": "ok", "objects": [{"number": 30, "generation": 0, "value": nest_value("array", depth)}]}, {"probe": [30, 30]}))
        else:
            add(lcase(f"own:safety/limits/nesting/default-limit-{depth}-deep", data, ["limits.nesting", "limits.defaults", "open.error.limit"], ["the documented limits: nesting at most 256"],
                      {"status": "error", "category": "limit"}, {"probe": [30, 30]}))
    for kind in ("array", "dict"):
        d, ids = std_doc(1)
        d.put_raw(30, 0, b"30 0 obj\n" + nest(kind, 150_000) + b"\nendobj\n", 1)
        data = finish(d, ids)
        add(lcase(f"own:safety/limits/nesting/{kind}-150000-deep-is-refused-not-recursed", data, ["limits.nesting", "open.error.limit"], ["the documented limits: no recursion follows input depth"],
                  {"status": "error", "category": "limit"}, {"probe": [30, 30]}))

    # ---- limits.decoded, limits.expansion, filters.bomb -------------------------------------------------------------------------
    def stream_case(name, rawdata, plain, filt, parms=None, *, limits, expect_error, rows, filters=None, extra_args=None, refs=None):
        d, ids = std_doc(1)
        body = {"Filter": filt}
        if parms:
            body["DecodeParms"] = parms
        d.put_stream(30, 0, body, rawdata, plain, filters or [])
        data = finish(d, ids)
        a = {"probe": [30, 30], **lim(**limits)}
        if expect_error == "decoded-limit":
            exp = {"status": "ok", "objects": [{"number": 30, "generation": 0, "value": {"stream": {"dict": {"Filter": filt, **({"DecodeParms": parms} if parms else {}), "Length": len(rawdata)},
                                                                                              "raw": {"length": len(rawdata), "sha256": __import__("hashlib").sha256(rawdata).hexdigest()},
                                                                                              "decoded": {"error": "limit"}}}}]}
        elif expect_error == "error":
            exp = {"status": "error", "category": "limit"}
        else:
            from .pdfb import stream_truth
            exp = {"status": "ok", "objects": [{"number": 30, "generation": 0, "value": stream_truth({"Filter": filt, **({"DecodeParms": parms} if parms else {}), "Length": len(rawdata)}, rawdata, plain, filters or [])}]}
        add(lcase(f"own:safety/limits/{name}", data, rows, refs or ["onepdf-csharp PdfStream.GetDecodedBytes: PdfLimitException when the decoded size or the expansion ratio exceeds the limits"], exp, a))

    zeros = lambda n: bytes(n)
    FL = N("FlateDecode")
    for n, limit, err in ((1000, 1000, False), (1001, 1000, True)):
        stream_case(f"decoded/flate-{n}-bytes-with-limit-{limit}", zlib.compress(zeros(n), 9), zeros(n), FL, limits={"max_decoded_stream_bytes": limit},
                    expect_error="decoded-limit" if err else None, rows=["limits.decoded", "filters.bomb", "open.limits"], filters=["FlateDecode"])
    for n, limit, err in ((1000, 1000, False), (1001, 1000, True)):
        raw = enc.lzw_encode(zeros(n))
        if raw is not None:
            stream_case(f"decoded/lzw-{n}-bytes-with-limit-{limit}", raw, zeros(n), N("LZWDecode"), limits={"max_decoded_stream_bytes": limit},
                        expect_error="decoded-limit" if err else None, rows=["limits.decoded", "filters.bomb"], filters=["LZWDecode"])
    for n, limit, err in ((1000, 1000, False), (1001, 1000, True)):
        raw = enc.rl_encode(zeros(n))
        if raw is not None:
            stream_case(f"decoded/runlength-{n}-bytes-with-limit-{limit}", raw, zeros(n), N("RunLengthDecode"), limits={"max_decoded_stream_bytes": limit},
                        expect_error="decoded-limit" if err else None, rows=["limits.decoded", "filters.bomb"], filters=["RunLengthDecode"])
    # Stored data larger than the bound cannot even be read.
    big = bytes((i * 31 + 7) % 251 for i in range(2000))
    d, ids = std_doc(1)
    d.put_stream(30, 0, {}, big)
    data = finish(d, ids)
    add(lcase("own:safety/limits/decoded/stored-data-larger-than-the-limit", data, ["limits.decoded", "filters.bomb", "open.error.limit"], ["onepdf-csharp PdfStream.GetRawBytes: PdfLimitException when the stream is larger than MaxDecodedStreamBytes"],
              {"status": "error", "category": "limit"}, {"probe": [30, 30], **lim(max_decoded_stream_bytes=1000)}))
    # The expansion ratio is checked once the output passes the threshold.
    stream_case("expansion/ratio-past-the-threshold-is-refused", zlib.compress(zeros(100_000), 9), zeros(100_000), FL, limits={"max_expansion_ratio": 50, "expansion_check_threshold": 1000},
                expect_error="decoded-limit", rows=["limits.expansion", "filters.bomb", "open.limits"], filters=["FlateDecode"])
    stream_case("expansion/ratio-below-the-threshold-is-not-checked", zlib.compress(zeros(900), 9), zeros(900), FL, limits={"max_expansion_ratio": 5, "expansion_check_threshold": 1000},
                expect_error=None, rows=["limits.expansion", "filters.bomb"], filters=["FlateDecode"])
    noise = bytes((i * 131 + (i >> 3) * 17) % 256 for i in range(20_000))
    stream_case("expansion/ratio-within-the-limit-past-the-threshold", zlib.compress(noise, 6), noise, FL, limits={"max_expansion_ratio": 50, "expansion_check_threshold": 1000},
                expect_error=None, rows=["limits.expansion", "filters.bomb"], filters=["FlateDecode"])
    stream_case("expansion/unrestricted-reads-the-same-bomb", zlib.compress(zeros(100_000), 9), zeros(100_000), FL, limits={"unrestricted": True},
                expect_error=None, rows=["limits.expansion", "limits.defaults"], filters=["FlateDecode"])
    # A bomb at the default limits: 300 MiB of zeros in 300 KB.
    co = zlib.compressobj(9)
    parts = []
    block = bytes(1 << 20)
    for _ in range(300):
        parts.append(co.compress(block))
    parts.append(co.flush())
    bomb = b"".join(parts)
    assert len(bomb) < 400_000
    d, ids = std_doc(1)
    d.put_stream(30, 0, {"Filter": FL}, bomb, None, ["FlateDecode"])
    data = finish(d, ids)
    exp_dict = {"Filter": FL, "Length": len(bomb)}
    add(lcase("own:safety/limits/decoded/default-bomb-300-mib", data, ["limits.decoded", "limits.defaults", "filters.bomb"], ["the documented limits: decoded stream at most 256 MiB"],
              {"status": "ok", "objects": [{"number": 30, "generation": 0, "value": {"stream": {"dict": exp_dict, "decoded": {"error": "limit"}}}}]}, {"probe": [30, 30]}))

    # ---- limits.operators ------------------------------------------------------------------------------------------------------
    rect = b"0 0 1 1 re f\n"
    for k, passes in ((50, True), (51, False)):
        d, ids = page_doc(rect * k)
        data = finish_doc(d, ids)
        a = {"interpret": {"page": 0}, **lim(max_operators_per_page=100)}
        if passes:
            add(lcase(f"own:safety/limits/operators/{k * 2}-operators-at-the-limit", data, ["limits.operators", "open.limits"], ["onepdf-csharp PdfLimits.MaxOperatorsPerPage: most content operators on one page"],
                      {"status": "ok", "interpret": {"status": "ok", "fills": k}}, a))
        else:
            add(lcase(f"own:safety/limits/operators/{k * 2}-operators-past-the-limit", data, ["limits.operators", "open.error.limit"], ["onepdf-csharp PdfLimits.MaxOperatorsPerPage: most content operators on one page"],
                      {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 50, "diagnostic_if_ok": True}}, a))
    # The operators of several content streams count together.
    d = Doc("1.7")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
    d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 600, 800], Resources=D(), Contents=[Ref(4), Ref(5), Ref(6)]))
    for n in (4, 5, 6):
        d.put_stream(n, 0, {}, rect * 20)
    data = finish_doc(d, {})
    add(lcase("own:safety/limits/operators/several-content-streams-count-together", data, ["limits.operators"], ["ISO 32000-2 7.8.2: the content streams of a page are one stream"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 50, "diagnostic_if_ok": True}}, {"interpret": {"page": 0}, **lim(max_operators_per_page=100)}))

    # ---- limits.type4 ------------------------------------------------------------------------------------------------------------
    def type4_page(program: bytes):
        def extra(d):
            d.put_stream(10, 0, {"FunctionType": 4, "Domain": [0, 1], "Range": [0, 1, 0, 1, 0, 1]}, program)
        res = D(ColorSpace=D(CS1=[N("Separation"), N("Spot"), N("DeviceRGB"), Ref(10)]))
        d, ids = page_doc(b"/CS1 cs 0.5 scn 0 0 100 100 re f\n", res, extra)
        return finish_doc(d, ids)

    short = b"{ dup dup }"
    data = type4_page(short)
    add(lcase("own:safety/limits/type4/short-program-under-the-limit", data, ["limits.type4", "open.limits"], ["ISO 32000-2 7.10.5 (PostScript calculator functions)"],
              {"status": "ok", "interpret": {"status": "ok", "fills": 1, "fill_colors": [[0.5, 0.5, 0.5]]}}, {"interpret": {"page": 0}, **lim(max_type4_operations=1000)}))
    long = b"{ " + b"1 mul " * 300 + b"dup dup }"
    data = type4_page(long)
    add(lcase("own:safety/limits/type4/long-program-under-the-default", data, ["limits.type4", "limits.defaults"], ["ISO 32000-2 7.10.5"],
              {"status": "ok", "interpret": {"status": "ok", "fills": 1, "fill_colors": [[0.5, 0.5, 0.5]]}}, {"interpret": {"page": 0}}))
    add(lcase("own:safety/limits/type4/long-program-past-the-limit", data, ["limits.type4", "open.limits"], ["ISO 32000-2 7.10.5", "the documented limits: Type 4 functions at most 100k operations per evaluation"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "diagnostic_if_ok": True}}, {"interpret": {"page": 0}, **lim(max_type4_operations=20)}))

    # ---- limits.pixels ---------------------------------------------------------------------------------------------------------------
    def image_page(w, h, data_len):
        def extra(d):
            d.put_stream(10, 0, {"Type": N("XObject"), "Subtype": N("Image"), "Width": w, "Height": h, "ColorSpace": N("DeviceGray"), "BitsPerComponent": 8}, bytes(data_len))
        d, ids = page_doc(b"q 100 0 0 50 0 0 cm /Im1 Do Q\n", D(XObject=D(Im1=Ref(10))), extra)
        return finish_doc(d, ids)

    add(lcase("own:safety/limits/pixels/image-at-the-limit", image_page(100, 50, 5000), ["limits.pixels", "open.limits"], ["onepdf-csharp PdfLimits.MaxImagePixels: most pixels in one image"],
              {"status": "ok", "interpret": {"status": "ok", "images": [{"width": 100, "height": 50, "status": "ok"}]}}, {"interpret": {"page": 0}, **lim(max_image_pixels=5000)}))
    add(lcase("own:safety/limits/pixels/image-past-the-limit", image_page(101, 50, 5050), ["limits.pixels", "open.error.limit"], ["onepdf-csharp PdfLimits.MaxImagePixels: most pixels in one image"],
              {"status": "ok", "interpret": {"status": ["ok", "limit"], "images_status_not": "ok"}}, {"interpret": {"page": 0}, **lim(max_image_pixels=5000)}))
    add(lcase("own:safety/limits/pixels/declared-size-of-a-hundred-thousand-squared", image_page(100_000, 100_000, 10), ["limits.pixels", "limits.defaults", "open.error.limit"], ["the documented limits: images at most 2^28 pixels"],
              {"status": "ok", "interpret": {"status": ["ok", "limit"], "images_status_not": "ok"}}, {"interpret": {"page": 0}}))

    # ---- limits.metadata ----------------------------------------------------------------------------------------------------------------
    def xmp_of(n: int) -> bytes:
        head = b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><!--'
        tail = b'--></x:xmpmeta><?xpacket end="w"?>'
        return head + b"x" * (n - len(head) - len(tail)) + tail

    def metadata_doc(n):
        d = Doc("1.7")
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), Metadata=Ref(5)))
        d.put(2, 0, D(Type=N("Pages"), Kids=[], Count=0))
        d.put_stream(5, 0, {"Type": N("Metadata"), "Subtype": N("XML")}, xmp_of(n))
        return finish_doc(d, {})

    add(lcase("own:safety/limits/metadata/xmp-at-the-limit", metadata_doc(1000), ["limits.metadata", "open.limits"], ["onepdf-csharp PdfLimits.MaxMetadataBytes: most bytes of metadata read"],
              {"status": "ok", "metadata": {"present": True, "bytes": 1000}}, {"metadata": True, **lim(max_metadata_bytes=1000)}))
    add(lcase("own:safety/limits/metadata/xmp-past-the-limit-is-ignored-with-a-warning", metadata_doc(1001), ["limits.metadata", "open.diagnostics"],
              ["onepdf-csharp docs/repair.md: over the limit the item is ignored with a warning"],
              {"status": "ok", "metadata": {"present": False}, "diagnostics": {"has": [{"severity": "warning"}]}}, {"metadata": True, **lim(max_metadata_bytes=1000)}))
    # ---- limits.recursion: form XObjects, patterns, Type 3 glyphs, annotation appearances --------------------------------------------
    def form_chain(k: int, *, cycle_to: int | None = None):
        """Form i paints a unit square and then draws form i+1; the last one draws `cycle_to` (a cycle) or nothing."""
        def extra(d):
            for i in range(1, k + 1):
                nxt = i + 1 if i < k else cycle_to
                content = b"0 0 1 1 re f\n" + (b"/F%d Do\n" % nxt if nxt else b"")
                res = D(XObject=D(**{f"F{nxt}": Ref(10 + nxt)})) if nxt else D()
                d.put_stream(10 + i, 0, {"Type": N("XObject"), "Subtype": N("Form"), "BBox": [0, 0, 10, 10], "Resources": res}, content)
        d, ids = page_doc(b"/F1 Do\n", D(XObject=D(F1=Ref(11))), extra)
        return finish_doc(d, ids)

    rr = ["limits.recursion", "open.limits"]
    add(lcase("own:safety/limits/recursion/forms-nested-within-the-limit", form_chain(3), rr, ["ISO 32000-2 8.10 (form XObjects)"],
              {"status": "ok", "interpret": {"status": "ok", "fills": 3}}, {"interpret": {"page": 0}, **lim(max_recursion_depth=6)}))
    add(lcase("own:safety/limits/recursion/forms-nested-past-the-limit", form_chain(12), rr, ["ISO 32000-2 8.10 (form XObjects)"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 7, "diagnostic_if_ok": True}}, {"interpret": {"page": 0}, **lim(max_recursion_depth=6)}))
    add(lcase("own:safety/limits/recursion/form-that-draws-itself", form_chain(1, cycle_to=1), rr + ["limits.defaults"], ["ISO 32000-2 8.10: a form XObject must not draw itself, directly or not"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 33, "diagnostic_if_ok": True}}, {"interpret": {"page": 0}}))
    add(lcase("own:safety/limits/recursion/two-forms-that-draw-each-other", form_chain(2, cycle_to=1), rr + ["limits.defaults"], ["ISO 32000-2 8.10"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 33, "diagnostic_if_ok": True}}, {"interpret": {"page": 0}}))

    def pattern_cycle():
        def extra(d):
            d.put_stream(10, 0, {"Type": N("Pattern"), "PatternType": 1, "PaintType": 1, "TilingType": 1, "BBox": [0, 0, 10, 10], "XStep": 10, "YStep": 10,
                                 "Resources": D(Pattern=D(P1=Ref(10)))}, b"/Pattern cs /P1 scn 0 0 5 5 re f\n")
        d, ids = page_doc(b"/Pattern cs /P1 scn 0 0 100 100 re f\n", D(Pattern=D(P1=Ref(10))), extra)
        return finish_doc(d, ids)

    add(lcase("own:safety/limits/recursion/pattern-that-paints-with-itself", pattern_cycle(), rr + ["limits.defaults"], ["ISO 32000-2 8.7.3 (tiling patterns)"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 40}}, {"interpret": {"page": 0}}))

    def type3_cycle():
        def extra(d):
            d.put_stream(11, 0, {}, b"1000 0 0 0 750 750 d1 BT /F1 1 Tf (a) Tj ET 0 0 500 500 re f\n")
            d.put(10, 0, D(Type=N("Font"), Subtype=N("Type3"), FontBBox=[0, 0, 750, 750], FontMatrix=[Rl(0.001), 0, 0, Rl(0.001), 0, 0], CharProcs=D(a=Ref(11)),
                           Encoding=D(Type=N("Encoding"), Differences=[97, N("a")]), FirstChar=97, LastChar=97, Widths=[1000], Resources=D(Font=D(F1=Ref(10)))))
        d, ids = page_doc(b"BT /F1 20 Tf 10 10 Td (a) Tj ET\n", D(Font=D(F1=Ref(10))), extra)
        return finish_doc(d, ids)

    add(lcase("own:safety/limits/recursion/type3-glyph-that-shows-its-own-font", type3_cycle(), rr + ["limits.defaults"], ["ISO 32000-2 9.6.5 (Type 3 fonts)"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 40}}, {"interpret": {"page": 0}}))

    def annot_cycle():
        def extra(d):
            d.put_stream(12, 0, {"Type": N("XObject"), "Subtype": N("Form"), "BBox": [0, 0, 50, 50], "Resources": D(XObject=D(A=Ref(12)))}, b"0 0 1 1 re f /A Do\n")
            d.put(11, 0, D(Type=N("Annot"), Subtype=N("Stamp"), Rect=[10, 10, 60, 60], F=4, AP=D(N=Ref(12))))
        d, ids = page_doc(b"", None, extra, annots=[Ref(11)])
        return finish_doc(d, ids)

    add(lcase("own:safety/limits/recursion/annotation-appearance-that-draws-itself", annot_cycle(), rr + ["limits.defaults"], ["ISO 32000-2 12.5.5 (appearance streams)"],
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 33, "diagnostic_if_ok": True}}, {"interpret": {"page": 0}}))

    # ---- limits.appearance ---------------------------------------------------------------------------------------------------------------
    def widget_doc(text: bytes):
        form = D(Fields=[Ref(11)], DA=S(b"/Helv 12 Tf 0 g"), NeedAppearances=True,
                 DR=D(Font=D(Helv=D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Helvetica")))))

        def extra(d):
            d.put(11, 0, D(Type=N("Annot"), Subtype=N("Widget"), FT=N("Tx"), T=S(b"f"), V=S(text), Rect=[10, 10, 590, 40], F=4, P=Ref(3)))
        d, ids = page_doc(b"", None, extra, annots=[Ref(11)], acroform=form)
        return finish_doc(d, ids)

    ra = ["limits.appearance", "open.limits"]
    add(lcase("own:safety/limits/appearance/text-at-the-limit", widget_doc(b"i" * 100), ra, ["onepdf-csharp PdfLimits.MaxAppearanceText: most characters a generated appearance shows"],
              {"status": "ok", "interpret": {"status": "ok", "glyphs": 100}}, {"interpret": {"page": 0}, **lim(max_appearance_text=100)}))
    add(lcase("own:safety/limits/appearance/text-past-the-limit-is-cut-with-a-diagnostic", widget_doc(b"i" * 300), ra + ["open.diagnostics"],
              ["onepdf-csharp PdfLimits.MaxAppearanceText: the rest is cut off with a diagnostic"],
              {"status": "ok", "interpret": {"status": "ok", "glyphs": 100}, "diagnostics": {"has": [{"severity": "warning"}]}}, {"interpret": {"page": 0}, **lim(max_appearance_text=100)}))

    def highlight_doc(quads: int):
        pts = []
        for i in range(quads):
            y = 700 - (i % 50) * 10
            x = 10 + (i // 50) * 60
            pts += [x, y + 8, x + 50, y + 8, x, y, x + 50, y]
        def extra(d):
            d.put(11, 0, D(Type=N("Annot"), Subtype=N("Highlight"), Rect=[0, 0, 600, 800], F=4, C=[1, 1, 0], QuadPoints=[Rl(float(v)) for v in pts]))
        d, ids = page_doc(b"", None, extra, annots=[Ref(11)])
        return finish_doc(d, ids)

    add(lcase("own:safety/limits/appearance/quads-at-the-limit", highlight_doc(40), ra, ["onepdf-csharp PdfLimits.MaxAppearanceItems: most items a generated appearance draws"],
              {"status": "ok", "interpret": {"status": "ok", "fills": 40}}, {"interpret": {"page": 0}, **lim(max_appearance_items=40)}))
    add(lcase("own:safety/limits/appearance/quads-past-the-limit-are-left-out-with-a-diagnostic", highlight_doc(120), ra + ["open.diagnostics"],
              ["onepdf-csharp PdfLimits.MaxAppearanceItems: the rest is left out with a diagnostic"],
              {"status": "ok", "interpret": {"status": "ok", "fills": 40}, "diagnostics": {"has": [{"severity": "warning"}]}}, {"interpret": {"page": 0}, **lim(max_appearance_items=40)}))
    # ---- limits.drawcalls, limits.glyphs, limits.filterchain, limits.type4.shading ------------------------------------------------
    # One `re f` is one device call. At the bound every fill arrives; past it the page stops with an error diagnostic (or the limit
    # error) after the earlier content has been delivered, so a page of nested forms cannot make a recording device huge.
    R_DRAW = ["onepdf-csharp PdfLimits.MaxDrawCallsPerPage: the most calls one page may make to its device; past it the page stops with an error diagnostic and keeps what came before"]
    d, ids = page_doc(rect * 50)
    add(lcase("own:safety/limits/draw-calls/50-draws-within-the-limit", finish_doc(d, ids), ["limits.drawcalls", "open.limits"], R_DRAW,
              {"status": "ok", "interpret": {"status": "ok", "fills": 50}}, {"interpret": {"page": 0}, **lim(max_draw_calls_per_page=100)}))
    d, ids = page_doc(rect * 100)
    add(lcase("own:safety/limits/draw-calls/100-draws-past-the-limit", finish_doc(d, ids), ["limits.drawcalls", "open.limits"], R_DRAW,
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "fills_at_most": 60, "fills_at_least": 1, "diagnostic_if_ok": True}},
              {"interpret": {"page": 0}, **lim(max_draw_calls_per_page=60)}))
    glyph_res = D(Font=D(F1=D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Helvetica"))))
    R_GLYPH = ["onepdf-csharp PdfLimits.MaxGlyphsPerPage: the most glyphs one page may show; past it the page stops with an error diagnostic and keeps what came before"]
    run10 = b"BT /F1 10 Tf 10 700 Td (abcdefghij) Tj ET\n"
    d, ids = page_doc(run10 * 4, glyph_res)
    add(lcase("own:safety/limits/glyphs/40-glyphs-within-the-limit", finish_doc(d, ids), ["limits.glyphs", "open.limits"], R_GLYPH,
              {"status": "ok", "interpret": {"status": "ok", "glyphs": 40}}, {"interpret": {"page": 0}, **lim(max_glyphs_per_page=100)}))
    d, ids = page_doc(run10 * 10, glyph_res)
    add(lcase("own:safety/limits/glyphs/100-glyphs-past-the-limit", finish_doc(d, ids), ["limits.glyphs", "open.limits"], R_GLYPH,
              {"status": "ok", "interpret": {"status": ["limit", "ok"], "glyphs_at_most": 55, "glyphs_at_least": 1, "diagnostic_if_ok": True}},
              {"interpret": {"page": 0}, **lim(max_glyphs_per_page=55)}))

    # A chain of RunLength filters: every stage adds a byte or two, so even a long chain stays small, and the plain data is known.
    def rl_chain(k: int) -> tuple[bytes, bytes]:
        plain = b"filter chain"
        raw = plain
        for _ in range(k):
            raw = enc.rl_encode(raw)
        # decode with the spec's rule (ISO 32000-2 7.4.5) to be sure the construction is what the case claims
        cur = raw
        for _ in range(k):
            out, i = bytearray(), 0
            while i < len(cur) and cur[i] != 128:
                n = cur[i]
                if n < 128:
                    out += cur[i + 1:i + 2 + n]
                    i += 2 + n
                else:
                    out += bytes([cur[i + 1]]) * (257 - n)
                    i += 2
            cur = bytes(out)
        assert cur == plain
        return raw, plain

    R_CHAIN = ["onepdf-csharp PdfLimits.MaxFilterChainLength: the most filters a stream's /Filter array may list; a longer chain fails before any stage runs", "ISO 32000-2 7.3.8.2"]
    for k, limit, refused, name in ((4, 4, False, "4-filters-with-limit-4"), (5, 4, True, "5-filters-with-limit-4"),
                                    (32, None, False, "32-filters-at-the-default"), (33, None, True, "33-filters-past-the-default")):
        raw, plain = rl_chain(k)
        stream_case(f"filter-chain/{name}", raw, plain, [N("RunLengthDecode")] * k, limits={} if limit is None else {"max_filter_chain_length": limit},
                    expect_error="decoded-limit" if refused else None, rows=["limits.filterchain", "open.limits"], filters=["RunLengthDecode"] * k, refs=R_CHAIN)
    raw, plain = rl_chain(33)
    stream_case("filter-chain/33-filters-unrestricted", raw, plain, [N("RunLengthDecode")] * 33, limits={"unrestricted": True},
                expect_error=None, rows=["limits.filterchain", "limits.defaults"], filters=["RunLengthDecode"] * 33, refs=R_CHAIN)

    # The defaults and Unrestricted of the three bounds, apart from the older ones so each library answers for what it has.
    d, ids = std_doc(1)
    data = finish(d, ids)
    for key, default in (("max_draw_calls_per_page", 1 << 21), ("max_glyphs_per_page", 1 << 19), ("max_filter_chain_length", 32)):
        short = key.replace("max_", "").replace("_", "-")
        add(lcase(f"own:safety/limits/defaults/{short}", data, ["limits.defaults", "open.limits"], ["the documented limits: the starting values"],
                  {"status": "ok", "limits": {key: default}}, {"limits": True}))
        add(lcase(f"own:safety/limits/unrestricted/{short}", data, ["limits.defaults", "open.limits"], ["onepdf-csharp PdfLimits.Unrestricted lifts the bound"],
                  {"status": "ok", "limits": {key: {"min": 100_000}}}, {"limits": True, "open": {"limits": {"unrestricted": True}}}))

    # A Type 4 function inside a shading that runs past its budget records a warning once per shading, and a device that is given the
    # shading is told its colours are not reliable (ISO 32000-2 8.7.4.5.3 axial, 8.7.4.5.4 radial shadings; 7.10.5 Type 4 functions).
    def shading_page(stype: int, program: bytes):
        def extra(d):
            d.put_stream(10, 0, {"FunctionType": 4, "Domain": [0, 1], "Range": [0, 1, 0, 1, 0, 1]}, program)
        coords = [0, 0, 100, 0] if stype == 2 else [50, 50, 0, 50, 50, 40]
        sh = D(ShadingType=stype, ColorSpace=N("DeviceRGB"), Coords=coords, Function=Ref(10), Extend=[True, True])
        d, ids = page_doc(b"/Sh1 sh\n", D(Shading=D(Sh1=sh)), extra)
        return finish_doc(d, ids)

    R_SH = ["ISO 32000-2 8.7.4.5.3", "ISO 32000-2 7.10.5", "onepdf-csharp PdfShading.FunctionLimitExceeded: true once a Type 4 function in the shading was stopped at MaxType4Operations"]
    for stype, nm in ((2, "axial"), (3, "radial")):
        add(lcase(f"own:safety/limits/type4/shading-{nm}-past-the-limit", shading_page(stype, long), ["limits.type4.shading", "limits.type4", "open.limits"], R_SH,
                  {"status": "ok", "interpret": {"status": "ok", "shadings_flagged": True}, "diagnostics": {"has": [{"severity": "warning"}]}},
                  {"interpret": {"page": 0}, **lim(max_type4_operations=20)}))
        add(lcase(f"own:safety/limits/type4/shading-{nm}-within-the-limit", shading_page(stype, long), ["limits.type4.shading", "limits.type4"], R_SH,
                  {"status": "ok", "interpret": {"status": "ok", "shadings_min": 1, "shadings_flagged": False}, "diagnostics": {"max_severity": "info"}},
                  {"interpret": {"page": 0}}))
    return [s for s in out if s is not None]
