"""`model` cases: the catalog, Info, XMP and page labels."""

from __future__ import annotations

import datetime as dt

from .model_common import (Skel, case, Tp, Tu, Tu8, pdfdate, utc, tz, digest, MEDIA,
                           N, S, Ref, D, Rl, Dm)

ROW = {"lang": "model.language", "info": "model.info", "xmp": "model.xmp", "labels": "model.labels"}


def cases() -> list:
    out = []
    add = out.append
    cases_catalog(add)
    cases_info(add)
    cases_xmp(add)
    cases_labels(add)
    cases_dates(add)
    cases_library(add)
    return out


# -- catalog ----------------------------------------------------------------------------------------------

def cases_catalog(add):
    cat = "ISO 32000-2 7.7.2 (Table 29): /Lang, /MarkInfo and /StructTreeRoot in the document catalog"

    def c(name, catalog, want, extra=None, objs=None):
        s = Skel(pages=[{"MediaBox": MEDIA}], catalog=catalog)
        for n, v in (objs or {}).items():
            s.put(n, v)
        add(case(f"own:model/catalog/{name}", s.build(), "catalog", dict(want, page_count=1), [ROW["lang"]], [cat] + (extra or [])))

    base = {"tagged": False, "redacted": False, "structure_tree_root": False}
    c("plain", {}, dict(base, language=None))
    c("lang-ascii", {"Lang": Tp("en-US")}, dict(base, language="en-US"))
    c("lang-utf16", {"Lang": Tu("de-DE")}, dict(base, language="de-DE"))
    c("lang-indirect", {"Lang": Ref(10)}, dict(base, language="fr"), objs={10: Tp("fr")})
    c("lang-empty-string", {"Lang": Tp("")}, dict(base))
    c("marked-true", {"MarkInfo": D(Marked=True)}, dict(base, tagged=True),
      ["ISO 32000-2 14.7.1 (Table 355): /Marked true says the file conforms to the Tagged PDF conventions"])
    c("marked-false", {"MarkInfo": D(Marked=False)}, dict(base, tagged=False))
    c("markinfo-without-marked", {"MarkInfo": D(UserProperties=True)}, dict(base, tagged=False))
    c("markinfo-indirect", {"MarkInfo": Ref(10)}, dict(base, tagged=True), objs={10: D(Marked=True)})
    root = D(Type=N("StructTreeRoot"), K=[])
    c("struct-tree-root-only", {"StructTreeRoot": Ref(10)}, dict(base, structure_tree_root=True),
      objs={10: root}, extra=["ISO 32000-2 14.7.2: the structure tree root is the catalog's /StructTreeRoot"])
    c("tagged-with-struct-tree-root", {"MarkInfo": D(Marked=True), "StructTreeRoot": Ref(10)},
      dict(base, tagged=True, structure_tree_root=True), objs={10: root})
    c("struct-tree-root-not-a-dictionary", {"StructTreeRoot": 5}, dict(base, structure_tree_root=False))


# -- Info -------------------------------------------------------------------------------------------------

def info_case(add, name, entries, want, extra=None, objs=None, rows=None):
    s = Skel(pages=[{"MediaBox": MEDIA}], info=9)
    s.put(9, Dm(entries))
    for n, v in (objs or {}).items():
        s.put(n, v)
    add(case(f"own:model/info/{name}", s.build(), "info", want, rows or [ROW["info"]],
             ["ISO 32000-2 14.3.3 (Table 349): the document information dictionary"] + (extra or [])))


def cases_info(add):
    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/info/absent", s.build(), "info", {"title": None, "author": None, "creation_date": None, "entries": {}}, [ROW["info"]],
             ["ISO 32000-2 14.3.3: the trailer's /Info is optional"]))
    info_case(add, "all-text-entries", {"Title": Tp("A title"), "Author": Tp("An author"), "Subject": Tp("A subject"),
                                        "Keywords": Tp("a, b, c"), "Creator": Tp("A writer"), "Producer": Tp("A converter")},
              {"title": "A title", "author": "An author", "subject": "A subject", "keywords": "a, b, c", "creator": "A writer",
               "producer": "A converter"})
    info_case(add, "empty-dictionary", {}, {"title": None, "author": None, "entries": {}})
    info_case(add, "title-only", {"Title": Tp("Only")}, {"title": "Only", "author": None, "subject": None, "keywords": None,
                                                         "creator": None, "producer": None, "creation_date": None})
    # text string encodings, ISO 32000-2 7.9.2.2
    word = "Zażółć gęślą jaźń \u2014 \u00e9\u00e8 \U0001f600"
    info_case(add, "title-utf16be", {"Title": Tu(word)}, {"title": word}, ["ISO 32000-2 7.9.2.2.2: UTF-16BE text strings start with the BOM FE FF"])
    info_case(add, "title-utf8-bom", {"Title": Tu8(word)}, {"title": word}, ["ISO 32000-2 7.9.2.2.2: PDF 2.0 text strings may be UTF-8 with the BOM EF BB BF"])
    info_case(add, "title-pdfdoc-latin", {"Title": S("Caf\u00e9 na\u00efve \u00fc\u00df".encode("latin-1"))}, {"title": "Caf\u00e9 na\u00efve \u00fc\u00df"},
              ["ISO 32000-2 Annex D.2: PDFDocEncoding agrees with Latin-1 for 0xA1-0xFF (except 0xAD)"])
    info_case(add, "title-pdfdoc-specials", {"Title": S(bytes([0x80, 0x20, 0x84, 0x20, 0x8D, 0x41, 0x8E, 0x20, 0xA0, 0x20, 0x92, 0x20, 0x96]))},
              {"title": "\u2022 \u2014 \u201cA\u201d \u20ac \u2122 \u0152"},
              ["ISO 32000-2 Annex D.2 (PDFDocEncoding): 0x80 bullet, 0x84 em dash, 0x8D/0x8E curly quotes, 0xA0 euro, 0x92 trademark, 0x96 OE"])
    info_case(add, "title-pdfdoc-accents", {"Title": S(bytes([0x18, 0x41, 0x19, 0x42, 0x1A, 0x43, 0x1B, 0x44, 0x1C, 0x45, 0x1D, 0x46, 0x1E, 0x47, 0x1F, 0x48]))},
              {"title": "\u02d8A\u02c7B\u02c6C\u02d9D\u02ddE\u02dbF\u02daG\u02dcH"},
              ["ISO 32000-2 Annex D.2: 0x18-0x1F are breve, caron, circumflex, dot above, double acute, ogonek, ring, small tilde"])
    info_case(add, "title-utf16be-empty", {"Title": S(b"\xfe\xff")}, {"title": ""})
    info_case(add, "title-with-language-escape", {"Title": S(b"\xfe\xff\x00\x1b\x00e\x00n\x00\x1b\x00T\x00i")},
              {"title": "Ti"}, ["ISO 32000-2 7.9.2.2.2: the escape U+001B ... U+001B introduces a language code that is not part of the text"])
    info_case(add, "indirect-values", {"Title": Ref(20), "Author": Ref(21)}, {"title": "Indirect", "author": "Also"},
              objs={20: Tp("Indirect"), 21: Tp("Also")})
    info_case(add, "keywords-and-subject-utf16", {"Subject": Tu("\u4e3b\u9898"), "Keywords": Tu("\u0430, \u0431")},
              {"subject": "\u4e3b\u9898", "keywords": "\u0430, \u0431"})
    info_case(add, "entries-map-lists-text-strings", {"Title": Tp("T"), "Company": Tp("Acme"), "Version": Tu("\u00e9"), "Count": 5},
              {"entries": {"Title": "T", "Company": "Acme", "Version": "\u00e9"}},
              ["every string-valued entry, including custom ones, is in the entry map (ISO 32000-2 14.3.3: other keys are allowed)"])
    # trapped
    for v, want in ((N("True"), "True"), (N("False"), "False"), (N("Unknown"), "Unknown")):
        info_case(add, f"trapped-{want.lower()}", {"Trapped": v}, {"trapped": want}, ["ISO 32000-2 14.3.3 (Table 349): /Trapped is a name: True, False or Unknown"])
    info_case(add, "trapped-absent", {"Title": Tp("x")}, {"trapped": None})
    # dates, ISO 32000-2 7.9.4
    d1 = dt.datetime(2020, 1, 2, 3, 4, 5, tzinfo=tz(5, 30))
    d2 = dt.datetime(2019, 12, 31, 23, 59, 58, tzinfo=tz(-8))
    d3 = dt.datetime(2021, 7, 15, 12, 0, 0, tzinfo=dt.timezone.utc)
    dref = ["ISO 32000-2 7.9.4: D:YYYYMMDDHHmmSSOHH'mm, every part after the year optional"]
    info_case(add, "date-positive-offset", {"CreationDate": S(pdfdate(d1)), "ModDate": S(pdfdate(d2))},
              {"creation_date": utc(d1), "modification_date": utc(d2)}, dref)
    info_case(add, "date-z-offset", {"CreationDate": S(pdfdate(d3, "z"))}, {"creation_date": utc(d3)}, dref)
    info_case(add, "date-offset-with-trailing-apostrophe", {"CreationDate": S(b"D:20200102030405+05'30'")},
              {"creation_date": utc(d1)}, dref + ["ISO 32000-2 7.9.4: PDF 1.x writers add a final apostrophe after the minutes, readers accept both"])
    info_case(add, "date-offset-hours-only", {"CreationDate": S(b"D:20200102030405+05'")}, {"creation_date": utc(dt.datetime(2020, 1, 1, 22, 4, 5, tzinfo=dt.timezone.utc))}, dref)
    info_case(add, "date-minus-offset-hours-only", {"CreationDate": S(b"D:20200102030405-08'")}, {"creation_date": "2020-01-02T11:04:05Z"}, dref)
    info_case(add, "date-explicit-zero-offset", {"CreationDate": S(b"D:20200102030405+00'00'")}, {"creation_date": "2020-01-02T03:04:05Z"}, dref)
    info_case(add, "date-year-only-z", {"CreationDate": S(b"D:2020Z")}, {"creation_date": "2020-01-01T00:00:00Z"},
              dref + ["ISO 32000-2 7.9.4: an omitted month and day are 01, an omitted time is 00"])
    info_case(add, "date-year-month-z", {"CreationDate": S(b"D:202003Z")}, {"creation_date": "2020-03-01T00:00:00Z"}, dref)
    info_case(add, "date-to-day-z", {"CreationDate": S(b"D:20200317Z")}, {"creation_date": "2020-03-17T00:00:00Z"}, dref)
    info_case(add, "date-to-hour-z", {"CreationDate": S(b"D:2020031709Z")}, {"creation_date": "2020-03-17T09:00:00Z"}, dref)
    info_case(add, "date-to-minute-z", {"CreationDate": S(b"D:202003170930Z")}, {"creation_date": "2020-03-17T09:30:00Z"}, dref)
    info_case(add, "date-to-second-z", {"CreationDate": S(b"D:20200317093045Z")}, {"creation_date": "2020-03-17T09:30:45Z"}, dref)
    info_case(add, "date-leap-day", {"CreationDate": S(b"D:20200229235959Z")}, {"creation_date": "2020-02-29T23:59:59Z"}, dref)
    info_case(add, "date-offset-crosses-year", {"CreationDate": S(b"D:20200101003000+02'00'")}, {"creation_date": "2019-12-31T22:30:00Z"}, dref)
    info_case(add, "date-without-prefix", {"CreationDate": S(b"20200317093045Z")}, {"creation_date": "2020-03-17T09:30:45Z"},
              dref + ["ISO 32000-2 7.9.4 requires the D: prefix; PDF 1.3 and older writers omitted it and readers accept the digits"])
    info_case(add, "date-malformed-is-absent", {"CreationDate": S(b"yesterday"), "Title": Tp("x")}, {"creation_date": None, "title": "x"},
              ["a date that does not parse is absent; the rest of the dictionary still reads"])
    info_case(add, "date-month-out-of-range-is-absent", {"CreationDate": S(b"D:20201301000000Z")}, {"creation_date": None}, dref)
    info_case(add, "date-name-instead-of-string", {"CreationDate": N("D:2020Z")}, {"creation_date": None}, dref)
    info_case(add, "date-utf16-string", {"CreationDate": S(b"\xfe\xff" + "D:20200317093045Z".encode("utf-16-be"))},
              {"creation_date": "2020-03-17T09:30:45Z"}, dref + ["a date is a text string, so it may be UTF-16BE with a BOM (7.9.4)"])


# -- XMP --------------------------------------------------------------------------------------------------

XMP_HEAD = ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n')
XMP_TAIL = '</rdf:RDF>\n</x:xmpmeta>\n<?xpacket end="w"?>'
NS = ('xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
      'xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" '
      'xmlns:pdfuaid="http://www.aiim.org/pdfua/ns/id/"')


def xmp_doc(body: str, well_formed_wrapper=True) -> bytes:
    return (XMP_HEAD + f'<rdf:Description rdf:about="" {NS}>\n{body}</rdf:Description>\n' + XMP_TAIL).encode("utf-8") if well_formed_wrapper else body.encode("utf-8")


def xmp_case(add, name, xml: bytes, want, extra=None, rows=None):
    s = Skel(pages=[{"MediaBox": MEDIA}], catalog={"Metadata": Ref(10)})
    s.stream(10, {"Type": N("Metadata"), "Subtype": N("XML")}, xml)
    want = dict(want)
    want.setdefault("present", True)
    if want["present"]:
        want["raw"] = digest(xml)
    add(case(f"own:model/xmp/{name}", s.build(), "xmp", want, rows or [ROW["xmp"]],
             ["ISO 32000-2 14.3.2 (metadata streams); ISO 16684-1 (XMP data model, serialisation as RDF/XML)"] + (extra or [])))


def alt(items) -> str:
    return "<rdf:Alt>" + "".join(f'<rdf:li xml:lang="{l}">{t}</rdf:li>' for l, t in items) + "</rdf:Alt>"


def seq(kind, items) -> str:
    return f"<rdf:{kind}>" + "".join(f"<rdf:li>{t}</rdf:li>" for t in items) + f"</rdf:{kind}>"


def cases_xmp(add):
    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/xmp/absent", s.build(), "xmp", {"present": False}, [ROW["xmp"]], ["ISO 32000-2 14.3.2: /Metadata is optional"]))
    xmp_case(add, "title-default-language", xmp_doc(f"<dc:title>{alt([('x-default', 'Hello')])}</dc:title>\n"),
             {"well_formed": True, "title": "Hello"})
    xmp_case(add, "title-prefers-x-default", xmp_doc(f"<dc:title>{alt([('de', 'Hallo'), ('x-default', 'Hello'), ('fr', 'Bonjour')])}</dc:title>\n"),
             {"title": "Hello"}, ["ISO 16684-1: the x-default item is the default of a language alternative"])
    xmp_case(add, "title-non-ascii", xmp_doc(f"<dc:title>{alt([('x-default', 'Zażółć \u4e16\u754c')])}</dc:title>\n"), {"title": "Zażółć \u4e16\u754c"})
    xmp_case(add, "title-with-entities", xmp_doc(f"<dc:title>{alt([('x-default', 'A &amp; B &lt;c&gt; &#233;')])}</dc:title>\n"), {"title": "A & B <c> \u00e9"})
    xmp_case(add, "creators-ordered-sequence", xmp_doc(f"<dc:creator>{seq('Seq', ['Ann', 'Bob', 'Cy'])}</dc:creator>\n"), {"creators": ["Ann", "Bob", "Cy"]})
    xmp_case(add, "subjects-bag", xmp_doc(f"<dc:subject>{seq('Bag', ['alpha', 'beta'])}</dc:subject>\n"), {"subjects": ["alpha", "beta"]})
    xmp_case(add, "description", xmp_doc(f"<dc:description>{alt([('x-default', 'About it')])}</dc:description>\n"), {"description": "About it"})
    xmp_case(add, "pdf-keywords-and-producer", xmp_doc("<pdf:Keywords>k1; k2</pdf:Keywords>\n<pdf:Producer>Maker 2.0</pdf:Producer>\n"),
             {"keywords": "k1; k2", "producer": "Maker 2.0"})
    xmp_case(add, "creator-tool", xmp_doc("<xmp:CreatorTool>Writer 9</xmp:CreatorTool>\n"), {"creator_tool": "Writer 9"})
    xmp_case(add, "attribute-form-properties",
             (XMP_HEAD + f'<rdf:Description rdf:about="" {NS} xmp:CreatorTool="AttrTool" pdf:Producer="AttrProducer" pdf:Keywords="a b"/>\n' + XMP_TAIL).encode(),
             {"creator_tool": "AttrTool", "producer": "AttrProducer", "keywords": "a b"},
             ["ISO 16684-1: a simple property may be written as an attribute of rdf:Description"])
    xmp_case(add, "dates-with-offsets", xmp_doc("<xmp:CreateDate>2020-01-02T03:04:05+05:30</xmp:CreateDate>\n<xmp:ModifyDate>2019-12-31T23:59:58-08:00</xmp:ModifyDate>\n"
                                                "<xmp:MetadataDate>2021-07-15T12:00:00Z</xmp:MetadataDate>\n"),
             {"create_date": "2020-01-01T21:34:05Z", "modify_date": "2020-01-01T07:59:58Z", "metadata_date": "2021-07-15T12:00:00Z"},
             ["ISO 16684-1 (Date): ISO 8601 with an optional time zone designator"])
    xmp_case(add, "dates-partial-forms", xmp_doc("<xmp:CreateDate>2020-03-17</xmp:CreateDate>\n<xmp:ModifyDate>2020-03-17T09:30Z</xmp:ModifyDate>\n"
                                                 "<xmp:MetadataDate>2020-03-17T09:30:45Z</xmp:MetadataDate>\n"),
             {"create_date": "2020-03-17T00:00:00Z", "modify_date": "2020-03-17T09:30:00Z", "metadata_date": "2020-03-17T09:30:45Z"},
             ["ISO 16684-1 (Date): the date may stop at the day or the minute"])
    xmp_case(add, "date-fractional-seconds", xmp_doc("<xmp:CreateDate>2020-03-17T09:30:45.678Z</xmp:CreateDate>\n"),
             {"create_date": "2020-03-17T09:30:45Z"}, ["ISO 16684-1 (Date): fractional seconds are allowed; the instant read to the whole second"])
    xmp_case(add, "pdfa-identification", xmp_doc("<pdfaid:part>2</pdfaid:part>\n<pdfaid:conformance>B</pdfaid:conformance>\n"),
             {"pdfa_part": 2, "pdfa_conformance": "B"}, ["ISO 19005-2 6.6.4 (Table 1, PDF/A identification schema)"])
    xmp_case(add, "pdfa-identification-attributes",
             (XMP_HEAD + f'<rdf:Description rdf:about="" {NS} pdfaid:part="3" pdfaid:conformance="U"/>\n' + XMP_TAIL).encode(),
             {"pdfa_part": 3, "pdfa_conformance": "U"})
    xmp_case(add, "pdfua-identification", xmp_doc("<pdfuaid:part>1</pdfuaid:part>\n"), {"pdfua_part": 1, "pdfua_revision": None},
             ["ISO 14289-1 7.1: pdfuaid:part identifies a PDF/UA file"])
    xmp_case(add, "pdfua-revision", xmp_doc("<pdfuaid:part>2</pdfuaid:part>\n<pdfuaid:rev>2024</pdfuaid:rev>\n"),
             {"pdfua_part": 2, "pdfua_revision": 2024}, ["ISO 14289-2 (pdfuaid:rev names the revision year)"])
    xmp_case(add, "no-properties", xmp_doc(""), {"well_formed": True, "title": None, "creators": [], "subjects": [], "pdfa_part": None, "pdfua_part": None})
    xmp_case(add, "all-properties-together", xmp_doc(
        f"<dc:title>{alt([('x-default', 'T')])}</dc:title>\n<dc:creator>{seq('Seq', ['A'])}</dc:creator>\n<dc:subject>{seq('Bag', ['s'])}</dc:subject>\n"
        f"<dc:description>{alt([('x-default', 'D')])}</dc:description>\n<pdf:Keywords>K</pdf:Keywords>\n<pdf:Producer>P</pdf:Producer>\n"
        "<xmp:CreatorTool>C</xmp:CreatorTool>\n<xmp:CreateDate>2020-01-01T00:00:00Z</xmp:CreateDate>\n<pdfaid:part>1</pdfaid:part>\n<pdfaid:conformance>A</pdfaid:conformance>\n"),
        {"title": "T", "creators": ["A"], "subjects": ["s"], "description": "D", "keywords": "K", "producer": "P", "creator_tool": "C",
         "create_date": "2020-01-01T00:00:00Z", "pdfa_part": 1, "pdfa_conformance": "A"})
    # not well formed: the stream is still there, with its bytes
    bad = (XMP_HEAD + "<rdf:Description><dc:title>unclosed\n").encode()
    xmp_case(add, "not-well-formed-truncated", bad, {"well_formed": False}, ["ISO 16684-1: the packet is an XML document; a truncated one is not well formed"])
    xmp_case(add, "not-well-formed-mismatched-tags", b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><a></b></x:xmpmeta>", {"well_formed": False})
    xmp_case(add, "not-xml", b"this is not xml at all", {"well_formed": False})
    xmp_case(add, "empty-stream", b"", {"well_formed": False})
    xmp_case(add, "raw-bytes-kept-with-padding", xmp_doc(f"<dc:title>{alt([('x-default', 'Padded')])}</dc:title>\n") + b" " * 2000 + b"\n",
             {"title": "Padded"}, ["ISO 32000-2 14.3.2: writers pad the packet with whitespace for in-place edits; the raw bytes are the stored bytes"])
    # a Metadata stream that is compressed
    s = Skel(pages=[{"MediaBox": MEDIA}], catalog={"Metadata": Ref(10)})
    from .model_common import flate
    xml = xmp_doc(f"<dc:title>{alt([('x-default', 'Flated')])}</dc:title>\n")
    s.stream(10, {"Type": N("Metadata"), "Subtype": N("XML"), "Filter": N("FlateDecode")}, flate(xml), xml, ["FlateDecode"])
    add(case("own:model/xmp/flate-compressed-stream", s.build(), "xmp", {"title": "Flated", "raw": digest(xml)}, [ROW["xmp"]],
             ["ISO 32000-2 14.3.2: the metadata stream may use a filter (the raw bytes are the decoded packet)"]))
    # UTF-16 packet
    u16 = ("\ufeff" + xmp_doc(f"<dc:title>{alt([('x-default', 'Wide')])}</dc:title>\n").decode("utf-8").replace('encoding="utf-8"', '')).encode("utf-16-be")
    xmp_case(add, "utf-16-packet", u16, {"title": "Wide"}, ["ISO 16684-1 (serialisation): a packet may be UTF-16; the byte-order mark in the packet header says which"])
    # a Metadata entry that is not a stream
    s = Skel(pages=[{"MediaBox": MEDIA}], catalog={"Metadata": Ref(10)}); s.put(10, D(Type=N("Metadata")))
    add(case("own:model/xmp/metadata-not-a-stream", s.build(), "xmp", {"present": False}, [ROW["xmp"]], ["ISO 32000-2 14.3.2: /Metadata is a stream"]))


# -- page labels ------------------------------------------------------------------------------------------

def roman(n: int, upper: bool) -> str:
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out if upper else out.lower()


def letters(n: int, upper: bool) -> str:
    """ISO 32000-2 12.4.2: A to Z, then AA to ZZ, then AAA..."""
    k, r = divmod(n - 1, 26)
    s = chr(65 + r) * (k + 1)
    return s if upper else s.lower()


def label_for(style, prefix, n) -> str:
    if style is None:
        return prefix
    body = {"D": str(n), "R": roman(n, True), "r": roman(n, False), "A": letters(n, True), "a": letters(n, False)}[style]
    return prefix + body


def label_doc(pages: int, ranges: list[dict], nums_in_tree="flat"):
    """ranges: dicts {first, S, P, St}; returns (pdf bytes, ranges expectation, labels)."""
    s = Skel(pages=[{"MediaBox": MEDIA} for _ in range(pages)])
    entries = []
    exp_ranges, labels = [], [None] * pages
    for k, r in enumerate(ranges):
        d = {}
        if r.get("S"):
            d["S"] = N(r["S"])
        if "P" in r:
            d["P"] = r["P"][0]
        if "St" in r:
            d["St"] = r["St"]
        entries += [r["first"], Dm(d)]
        end = ranges[k + 1]["first"] if k + 1 < len(ranges) else pages
        prefix_text = r["P"][1] if "P" in r else ""
        for i in range(r["first"], end):
            labels[i] = label_for(r.get("S"), prefix_text, r.get("St", 1) + i - r["first"])
        exp_ranges.append({"first_page": r["first"], "style": r.get("S") or "none", "prefix": prefix_text, "start": r.get("St", 1)})
    if nums_in_tree == "flat":
        s.catalog["PageLabels"] = D(Nums=entries)
    elif nums_in_tree == "kids":
        pairs = [entries[i:i + 2] for i in range(0, len(entries), 2)]
        kids = []
        for j, p in enumerate(pairs):
            s.put(40 + j, D(Nums=p, Limits=[p[0], p[0]]))
            kids.append(Ref(40 + j))
        s.catalog["PageLabels"] = D(Kids=kids)
    return s.build(), exp_ranges, labels


def cases_labels(add):
    ref = ["ISO 32000-2 12.4.2 (page labels): a number tree of label dictionaries keyed by the first page index of each range"]

    def lc(name, pages, ranges, tree="flat", extra=None):
        pdf, er, labels = label_doc(pages, ranges, tree)
        add(case(f"own:model/labels/{name}", pdf, "labels",
                 {"present": True, "ranges": er, "labels": labels, "page_labels": labels}, [ROW["labels"]], ref + (extra or [])))

    lc("arabic", 4, [{"first": 0, "S": "D"}])
    lc("arabic-start-seven", 4, [{"first": 0, "S": "D", "St": 7}])
    lc("upper-roman", 12, [{"first": 0, "S": "R"}], extra=["12.4.2: R is upper-case roman numerals"])
    lc("lower-roman", 12, [{"first": 0, "S": "r"}])
    lc("roman-large-values", 6, [{"first": 0, "S": "R", "St": 1994}])
    lc("upper-letters", 5, [{"first": 0, "S": "A"}])
    lc("lower-letters", 5, [{"first": 0, "S": "a"}])
    lc("letters-wrap-past-z", 30, [{"first": 0, "S": "A"}], extra=["12.4.2: after Z comes AA, BB, ... (the letter repeated)"])
    lc("lower-letters-wrap-past-z", 56, [{"first": 0, "S": "a"}])
    lc("prefix-only", 3, [{"first": 0, "P": (Tp("Cover-"), "Cover-")}], extra=["12.4.2: with no /S the label is the prefix alone"])
    lc("prefix-and-arabic", 3, [{"first": 0, "S": "D", "P": (Tp("A-"), "A-")}])
    lc("prefix-utf16", 3, [{"first": 0, "S": "D", "P": (Tu("\u7b2c"), "\u7b2c")}])
    lc("prefix-empty-string", 3, [{"first": 0, "S": "D", "P": (Tp(""), "")}])
    lc("two-ranges", 10, [{"first": 0, "S": "r"}, {"first": 4, "S": "D"}])
    lc("three-ranges-restart", 12, [{"first": 0, "S": "r", "St": 1}, {"first": 3, "S": "D", "St": 1}, {"first": 9, "S": "A", "P": (Tp("App-"), "App-")}])
    lc("range-continues-numbering-with-start", 8, [{"first": 0, "S": "D"}, {"first": 4, "S": "D", "St": 5}])
    lc("range-starts-on-last-page", 5, [{"first": 0, "S": "D"}, {"first": 4, "S": "R"}])
    lc("kids-with-limits", 9, [{"first": 0, "S": "r"}, {"first": 3, "S": "D"}, {"first": 6, "S": "A"}], "kids",
       ["ISO 32000-2 7.9.7: a number tree may be split over /Kids, each with /Limits"])
    # absent
    s = Skel(pages=[{"MediaBox": MEDIA} for _ in range(3)])
    add(case("own:model/labels/absent", s.build(), "labels", {"present": False, "ranges": []}, [ROW["labels"]],
             ["12.4.2: /PageLabels is optional; without it the document has no labels"]))
    # empty tree
    s = Skel(pages=[{"MediaBox": MEDIA}], catalog={"PageLabels": D(Nums=[])})
    add(case("own:model/labels/empty-number-tree", s.build(), "labels", {"ranges": []}, [ROW["labels"]], ref))
    # label dictionary with an unknown style name: read as no style, prefix kept
    s = Skel(pages=[{"MediaBox": MEDIA}], catalog={"PageLabels": D(Nums=[0, D(S=N("Q"), P=Tp("x"))])})
    add(case("own:model/labels/unknown-style-is-prefix-only", s.build(), "labels", {"ranges": [{"first_page": 0, "style": "none", "prefix": "x", "start": 1}], "labels": ["x"]},
             [ROW["labels"]], ref + ["12.4.2 (Table 159): the defined styles are D, R, r, A and a; an unknown one is not a numbering style"]))
    # pages before the first range
    pdf, er, _ = label_doc(4, [{"first": 2, "S": "R"}])
    add(case("own:model/labels/pages-before-first-range", pdf, "labels",
             {"ranges": er, "labels": ["1", "2", "I", "II"], "page_labels": ["1", "2", "I", "II"]}, [ROW["labels"]],
             ["ISO 32000-2 12.4.2: the first range shall start at page index 0", "onepdf-csharp XML docs, PdfPageLabels.GetLabel: pages before the first range get their one-based decimal number"]))


# -- PDF dates and the library name -------------------------------------------------------------------------

DATE_ROW = "cos.date"


def date_case(add, name, pairs, extra=None):
    """pairs: (text, expected UTC instant or None)."""
    from .model_common import rect_case
    add(rect_case(f"own:model/date/{name}", {"results": [e for _, e in pairs]}, [DATE_ROW],
                  ["ISO 32000-2 7.9.4 (dates): D:YYYYMMDDHHmmSSOHH'mm, every part after the year optional"] + (extra or []),
                  {"values": [t for t, _ in pairs]}, view="date"))


def cases_dates(add):
    date_case(add, "truncations", [("D:2020Z", "2020-01-01T00:00:00Z"), ("D:202003Z", "2020-03-01T00:00:00Z"), ("D:20200317Z", "2020-03-17T00:00:00Z"),
                                   ("D:2020031709Z", "2020-03-17T09:00:00Z"), ("D:202003170930Z", "2020-03-17T09:30:00Z"), ("D:20200317093045Z", "2020-03-17T09:30:45Z")],
              ["ISO 32000-2 7.9.4: an omitted month or day is 01, an omitted time part is 00"])
    date_case(add, "zone-forms", [("D:20200317093045Z", "2020-03-17T09:30:45Z"), ("D:20200317093045+05'30'", "2020-03-17T04:00:45Z"), ("D:20200317093045+05'30", "2020-03-17T04:00:45Z"),
                                  ("D:20200317093045-08'00'", "2020-03-17T17:30:45Z"), ("D:20200317093045+0530", "2020-03-17T04:00:45Z"), ("D:20200317093045+05", "2020-03-17T04:30:45Z"),
                                  ("D:20200317093045+00'00'", "2020-03-17T09:30:45Z"), ("D:20200317093045-00'00'", "2020-03-17T09:30:45Z"), ("D:20200317093045+05'", "2020-03-17T04:30:45Z")],
              ["onepdf-csharp XML docs, PdfDate.TryParse: the zone may be Z, +HH'mm', +HHmm or +HH"])
    date_case(add, "zone-with-truncated-date", [("D:2020+02'00'", "2019-12-31T22:00:00Z"), ("D:20200317+02'00'", "2020-03-16T22:00:00Z"), ("D:202003170930-05'00'", "2020-03-17T14:30:00Z")])
    date_case(add, "offset-moves-the-day", [("D:20200101003000+02'00'", "2019-12-31T22:30:00Z"), ("D:20201231233000-02'00'", "2021-01-01T01:30:00Z"), ("D:20200301000000+01'00'", "2020-02-29T23:00:00Z")])
    date_case(add, "missing-zone-is-utc", [("D:20200317093045", "2020-03-17T09:30:45Z"), ("D:2020", "2020-01-01T00:00:00Z")],
              ["ISO 32000-2 7.9.4: a missing zone leaves the offset to UT unknown; onepdf-csharp XML docs, PdfDate.TryParse: a missing zone means UTC"])
    date_case(add, "prefix-optional", [("20200317093045Z", "2020-03-17T09:30:45Z"), ("2020", "2020-01-01T00:00:00Z")],
              ["onepdf-csharp XML docs, PdfDate.TryParse: the D: prefix may be missing"])
    date_case(add, "leading-space-and-trailing-text", [("  D:20200317093045Z", "2020-03-17T09:30:45Z"), ("D:20200317093045Z trailing words", "2020-03-17T09:30:45Z"), ("\tD:2020", "2020-01-01T00:00:00Z")],
              ["onepdf-csharp XML docs, PdfDate.TryParse: leading white space and trailing text are ignored"])
    date_case(add, "calendar", [("D:20200229235959Z", "2020-02-29T23:59:59Z"), ("D:20000229000000Z", "2000-02-29T00:00:00Z"), ("D:19991231235959Z", "1999-12-31T23:59:59Z"),
                                ("D:19700101000000Z", "1970-01-01T00:00:00Z"), ("D:20380119031408Z", "2038-01-19T03:14:08Z"), ("D:99991231235959Z", "9999-12-31T23:59:59Z"), ("D:00010101000000Z", "0001-01-01T00:00:00Z")])
    date_case(add, "second-sixty-is-fifty-nine", [("D:20161231235960Z", "2016-12-31T23:59:59Z")], ["onepdf-csharp XML docs, PdfDate.TryParse: a second of 60 becomes 59"])
    date_case(add, "out-of-range-fields-fail", [("D:20201301000000Z", None), ("D:20200001000000Z", None), ("D:20200230000000Z", None), ("D:20210229000000Z", None),
                                                ("D:20200431000000Z", None), ("D:20200100000000Z", None), ("D:20200101240000Z", None), ("D:20200101006000Z", None),
                                                ("D:20200101000061Z", None), ("D:20200101000000+25'00'", None)],
              ["onepdf-csharp XML docs, PdfDate.TryParse: false when the year or any given field is out of range"])
    date_case(add, "not-dates", [("", None), ("D:", None), ("yesterday", None), ("D:abcd", None), ("D:20", None), ("D:202", None), ("D:-020", None), ("Z", None)])


def cases_library(add):
    from .model_common import rect_case
    add(rect_case("own:model/library/name", {"name": "OnePDF"}, ["open.library"],
                  ["onepdf-csharp XML docs, Library.Name: the library's name is OnePDF"], {}, view="library"))
