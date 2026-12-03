"""The Unicode chain: ToUnicode, glyph names, simple-font encodings, embedded font cmaps and predefined CMaps, and the
fallback when nothing maps a code."""

from __future__ import annotations

from . import extract_enc as enc
from .extract_cases import add, one_page, para, emit_line, page_expect, glyph_list, opt_args, char_font, Doc, R_9_10
from .extract_expect import Bk, Ln
from .extract_pdf import Name, Ref
from .extract_sim import CidFont, Content, SimpleFont, Type3Font, helvetica
from .extract_ttf import build_ttf

H = helvetica()
R_TU = "ISO 32000-2 9.10.3 (ToUnicode CMaps); Adobe Technote 5411 (ToUnicode mapping file tutorial)"
R_AGL = "Adobe Glyph List specification (glyph names to Unicode); ISO 32000-2 9.10.2 (mapping character codes to Unicode values)"
R_ENC = "ISO 32000-1 Annex D (Table D.2 Latin character set and encodings, D.4, D.5, D.6); Adobe Glyph List"
R_CMAP = "ISO 32000-2 9.7.5 (CMaps) and Table 118 (predefined CMaps); Adobe Technote 5014, 5094; the legacy code page of each CMap"


def text_page(font, lines, size=12, box=(0, 0, 300, 200), leading=None):
    """A page of lines; the case judges the text of every glyph and of the page."""
    def f(c):
        c.blk = [para(c, 20, box[3] - 30, lines, font, size, leading=leading or size * 1.4)]
    pdf, c = one_page(f, box=box)
    return pdf, c


def judged(c, opts=None, **kw):
    e = page_expect(c, c.blk, opts, **kw)
    return e


def glyph_text_only(c, opts=None):
    """Glyph texts, page text and the number of words: the case is about the text of each code."""
    e = page_expect(c, c.blk, opts, glyphs=False)
    e["glyph_texts"] = [g["text"] for g in glyph_list(c, opts)]
    e.pop("blocks")
    return e


def build():
    # ---- ToUnicode ---------------------------------------------------------------------------------------------
    greek = "\u03b1\u03b2\u03b3\u03b4\u03b5\u03b6\u03b7\u03b8\u03b9\u03ba\u03bb\u03bc"
    for style in ("char", "range", "array"):
        font = char_font("TU", greek + "\u0410\u0411\u0412", style=style)
        pdf, c = text_page(font, ["\u03b1\u03b2\u03b3 \u03b4\u03b5\u03b6\u03b7", "\u03b8\u03b9\u03ba\u03bb\u03bc \u0410\u0411\u0412"])
        add(f"tounicode/bf{style}", ["unicode.tounicode", "glyph", "word"], [R_TU + f": {style} entries"], pdf,
            {"page_count": 1, "pages": [judged(c)]}, witness={"words": "all"})

    # a bfrange entry that does not start at the first code of the codespace, and ranges that do not fold into arrays
    tbl = {32: " "}
    for k in range(26):
        tbl[0x41 + k] = chr(0x0410 + k)             # A..Z -> Cyrillic А..Я (consecutive)
    font = SimpleFont("TR", encoding="WinAnsiEncoding", table=tbl, tounicode=tbl, tu_style="range")
    pdf, c = text_page(font, [b"ABCDEFGHIJKLM NOPQRSTUVWXYZ"])
    add("tounicode/bfrange-consecutive", ["unicode.tounicode", "glyph"], [R_TU + ": a bfrange with one destination increments the last code unit"], pdf,
        {"page_count": 1, "pages": [judged(c)]})

    # one code, several characters; and supplementary characters as surrogate pairs
    tbl = {32: " ", 33: "ffi", 34: "abc", 35: "\U0001F600", 36: "\U00020000", 37: "x", 38: "\u00e9\u0301"}
    font = SimpleFont("TM", encoding="WinAnsiEncoding", table=tbl, tounicode=tbl)
    pdf, c = text_page(font, [bytes([33, 37, 34, 32, 35, 37, 36, 32, 37, 38])])
    add("tounicode/multi-and-surrogates", ["unicode.tounicode", "glyph", "word"], [R_TU + ": a destination of several code points and of surrogate pairs (UTF-16BE)"], pdf,
        {"page_count": 1, "pages": [judged(c)]})

    # an unpaired surrogate in a destination cannot be text: U+FFFD (docs/extraction-json.md: Encoding)
    tbl = {32: " ", 33: "a", 34: "\ud800", 35: "b"}
    font = SimpleFont("TS", encoding="WinAnsiEncoding", table=tbl, tounicode=tbl)
    pdf, c = text_page(font, [bytes([33, 34, 35])])
    add("tounicode/unpaired-surrogate", ["unicode.tounicode", "glyph"], ["docs/extraction-json.md (Encoding: unpaired surrogates in glyph text are replaced by U+FFFD)"], pdf,
        {"page_count": 1, "pages": [glyph_text_only(c)]}, args={"raw": True})

    # two-byte codes in a Type 0 font over Identity-H, with a ToUnicode CMap of 2-byte codes
    tbl = {bytes([0, k]): ch for k, ch in zip(range(1, 8), "ΩΨΧФЦЧШ")}
    cf = CidFont("T0", tounicode={int.from_bytes(k, "big"): v for k, v in tbl.items()}, table=tbl, tu_width=2)
    pdf, c = text_page(cf, ["ΩΨΧФЦЧШ"])
    add("tounicode/type0-two-byte", ["unicode.tounicode", "glyph"], [R_TU + ": two-byte codes of a composite font"], pdf,
        {"page_count": 1, "pages": [judged(c)]}, witness={"words": "all"})

    # ToUnicode takes precedence over the encoding: WinAnsi would say Latin letters
    tbl = {32: " ", 0x41: "\u0391", 0x42: "\u0392", 0x43: "\u0393"}
    font = SimpleFont("TP", encoding="WinAnsiEncoding", table=tbl, tounicode=tbl)
    pdf, c = text_page(font, [b"ABC AB"])
    add("tounicode/precedes-encoding", ["unicode.tounicode"], [R_TU + "; ISO 32000-2 9.10.2 (ToUnicode is tried first)"], pdf,
        {"page_count": 1, "pages": [judged(c)]})

    # ---- glyph names ---------------------------------------------------------------------------------------------
    names = ["A", "eacute", "Euro", "afii10017", "uni0042", "uni00430044", "u1F600", "germandbls", "bullet", "Zcaron", "f_i", "A.alt", "ffi", "uni20AC.sc",
             "dotlessi", "fi"]
    tbl, code = {32: " "}, 33
    for n in names:
        t = enc.name_to_text(n)
        assert t is not None, n
        tbl[code] = t
        code += 1
    # one Differences array: code then names (consecutive codes share one run)
    diffs = [33] + [Name(n) for n in names]
    font = SimpleFont("DN", encoding=None, diffs=diffs + [32, Name("space")], table=tbl, flags=32)
    codes_line = bytes(range(33, 33 + len(names)))
    def f(c):
        c.bt(); c.tf(font, 12); c.Td(20, 150)
        i0 = len(c.glyphs)
        c.Tj(codes_line[:8]); c.Tj(b" "); c.Tj(codes_line[8:])
        c.et()
        c.blk = [Bk([Ln([[i for i in range(i0, i0 + 8)], [i for i in range(i0 + 9, len(c.glyphs))]])])]
    pdf, c = one_page(f, box=(0, 0, 400, 200))
    add("names/agl-forms", ["unicode.names", "glyph"], [R_AGL + ": names in the list, uniXXXX (one and two characters), uXXXXXX, a suffix after a period, ligature components after an underscore"], pdf,
        {"page_count": 1, "pages": [judged(c)]}, witness={"words": "all", "tools": ("pdftotext",)})   # pdfium reads neither multi-component names nor u1F600

    # /Differences over a base encoding: the named codes change, the others keep the base
    base = enc.latin_table("win")
    tbl = dict(base)
    tbl[65] = enc.name_to_text("Euro")
    tbl[66] = enc.name_to_text("ntilde")
    tbl[0x80] = enc.name_to_text("Omega")
    font = SimpleFont("DB", encoding="WinAnsiEncoding", diffs=[65, Name("Euro"), Name("ntilde"), 128, Name("Omega")], table=tbl)
    pdf, c = text_page(font, [b"ABC DEF \x80"])
    add("names/differences-over-winansi", ["unicode.names", "unicode.encodings", "glyph"], [R_AGL, "ISO 32000-2 9.6.6.1 (Differences arrays override the base encoding)"], pdf,
        {"page_count": 1, "pages": [judged(c)]}, witness={"words": "all"})

    # names with no Unicode value: no mapping at all -> U+FFFD (see unicode.fallback)
    # ---- simple-font encodings ----------------------------------------------------------------------------------------
    for key, ename, label in (("win", "WinAnsiEncoding", "winansi"), ("mac", "MacRomanEncoding", "macroman"), ("std", "StandardEncoding", "standard")):
        t = {c: v for c, v in enc.latin_table(key).items() if c != 0xA0 and c != 32}
        t[32] = " "
        rows = []
        codes = sorted(c for c in t if c != 32)
        for r in range(0, len(codes), 16):
            rows.append(codes[r:r + 16])
        font = SimpleFont("E" + key, encoding=None if key == "std" else ename, table=t)

        def f(c, rows=rows, font=font):
            lns = []
            for k, row in enumerate(rows):
                c.bt(); c.tf(font, 8); c.Td(10, 380 - 22 * k)
                i0 = len(c.glyphs)
                c.Tj(bytes(row))
                c.et()
                lns.append(Ln([list(range(i0, len(c.glyphs)))]))
            c.blk = [Bk([l]) for l in lns]
        pdf, c = one_page(f, box=(0, 0, 400, 400))
        e = page_expect(c, c.blk, glyphs=False)
        e["glyph_texts"] = [g["text"] for g in glyph_list(c)]
        e.pop("blocks")
        add(f"encodings/{label}", ["unicode.encodings", "glyph"], [R_ENC + f": every code of {ename}"], pdf,
            {"page_count": 1, "pages": [e]}, witness=None)

    # symbolic fonts: the built-in encodings of Symbol and ZapfDingbats (Annex D.5, D.6)
    sym = enc.symbol_table()
    sym = {c: t for c, t in sym.items() if not enc.is_pua(t) and c != 32}
    sym[32] = " "
    codes = sorted(c for c in sym if c != 32)
    font = SimpleFont("SY", base="Symbol", encoding=None, table=sym, flags=4)
    rows = [codes[i:i + 16] for i in range(0, len(codes), 16)]

    def f(c):
        lns = []
        for k, row in enumerate(rows):
            c.bt(); c.tf(font, 8); c.Td(10, 380 - 22 * k)
            i0 = len(c.glyphs)
            c.Tj(bytes(row)); c.et()
            lns.append(Ln([list(range(i0, len(c.glyphs)))]))
        c.blk = [Bk([l]) for l in lns]
    pdf, c = one_page(f, box=(0, 0, 400, 400))
    e = page_expect(c, c.blk, glyphs=False)
    e["glyph_texts"] = [g["text"] for g in glyph_list(c)]
    e.pop("blocks")
    add("encodings/symbol", ["unicode.encodings", "glyph"], [R_ENC + ": the built-in encoding of Symbol (D.5), names with a Unicode value outside the private use area"], pdf, {"page_count": 1, "pages": [e]})

    zt = {c: v for c, v in enc.zapf_table().items() if c != 32}
    zt[32] = " "
    codes = sorted(c for c in zt if c != 32)
    font = SimpleFont("ZD", base="ZapfDingbats", encoding=None, table=zt, flags=4)
    rows = [codes[i:i + 16] for i in range(0, len(codes), 16)]

    def f(c):
        lns = []
        for k, row in enumerate(rows):
            c.bt(); c.tf(font, 8); c.Td(10, 380 - 22 * k)
            i0 = len(c.glyphs)
            c.Tj(bytes(row)); c.et()
            lns.append(Ln([list(range(i0, len(c.glyphs)))]))
        c.blk = [Bk([l]) for l in lns]
    pdf, c = one_page(f, box=(0, 0, 400, 400))
    e = page_expect(c, c.blk, glyphs=False)
    e["glyph_texts"] = [g["text"] for g in glyph_list(c)]
    e.pop("blocks")
    add("encodings/zapfdingbats", ["unicode.encodings", "glyph"], [R_ENC + ": the built-in encoding of ZapfDingbats (D.6); characters as printed in the table"], pdf, {"page_count": 1, "pages": [e]})

    # MacExpertEncoding: names that have a Unicode value outside the private use area
    mx = {c: t for c, t in enc.macexpert_table().items() if not enc.is_pua(t) and c != 32}
    mx[32] = " "
    codes = sorted(c for c in mx if c != 32)
    font = SimpleFont("MX", base="Times-Roman", encoding="MacExpertEncoding", table=mx)
    rows = [codes[i:i + 16] for i in range(0, len(codes), 16)]

    def f(c):
        lns = []
        for k, row in enumerate(rows):
            c.bt(); c.tf(font, 8); c.Td(10, 380 - 22 * k)
            i0 = len(c.glyphs)
            c.Tj(bytes(row)); c.et()
            lns.append(Ln([list(range(i0, len(c.glyphs)))]))
        c.blk = [Bk([l]) for l in lns]
    pdf, c = one_page(f, box=(0, 0, 400, 400))
    e = page_expect(c, c.blk, glyphs=False)
    e["glyph_texts"] = [g["text"] for g in glyph_list(c)]
    e.pop("blocks")
    add("encodings/macexpert", ["unicode.encodings", "glyph"], [R_ENC + ": MacExpertEncoding (D.4), names whose Adobe Glyph List value is not in the private use area"], pdf, {"page_count": 1, "pages": [e]})

    # ---- predefined CMaps ----------------------------------------------------------------------------------------------
    cjk = [
        ("UniJIS-UCS2-H", "Japan1", "utf-16-be", "\u65e5\u672c\u8a9e\u306e\u30c6\u30ad\u30b9\u30c8\u62bd\u51fa"),
        ("UniGB-UCS2-H", "GB1", "utf-16-be", "\u4e2d\u6587\u6587\u672c\u63d0\u53d6\u6d4b\u8bd5"),
        ("UniCNS-UCS2-H", "CNS1", "utf-16-be", "\u6f22\u5b57\u6e2c\u8a66\u6587\u672c"),
        ("UniKS-UCS2-H", "Korea1", "utf-16-be", "\ud55c\uad6d\uc5b4\ud14d\uc2a4\ud2b8"),
        ("90ms-RKSJ-H", "Japan1", "shift_jis", "\u65e5\u672c\u8a9e\u3068\u6f22\u5b57\u306e\u30c6\u30ad\u30b9\u30c8"),
        ("GBK-EUC-H", "GB1", "gbk", "\u4e2d\u6587\u6c49\u5b57\u6587\u672c\u63d0\u53d6"),
        ("B5pc-H", "CNS1", "big5", "\u6f22\u5b57\u6587\u672c\u63d0\u53d6"),
        ("KSC-EUC-H", "Korea1", "euc_kr", "\ud55c\uad6d\uc5b4\ud14d\uc2a4\ud2b8"),
    ]
    for cmap, ordering, codec, text in cjk:
        chars = list(dict.fromkeys(text))
        table = {ch.encode(codec): ch for ch in chars}
        cf = CidFont("C" + cmap, cmap=cmap, ordering=ordering, table=table, subtype="CIDFontType0", base="KitSans-" + ordering)
        pdf, c = text_page(cf, [text], size=14, box=(0, 0, 300, 120))
        e = glyph_text_only(c)
        e["text"] = text
        add(f"cmap/predefined-{cmap}", ["unicode.cmap", "glyph"], [R_CMAP + f" ({cmap}, Adobe-{ordering}, code page {codec})"], pdf,
            {"page_count": 1, "pages": [e]}, witness={"text": text})

    # an Identity-H font whose CIDs are Adobe-Japan1 CIDs: text from the character collection's CID to Unicode table
    # CID 1 is the space, 34 'A' (CID = code - 31 for ASCII), 843 hiragana 'あ' (842 is the small 'ぁ')
    table = {bytes([0, 34]): "A", bytes([0, 35]): "B", bytes([0x03, 0x4b]): "\u3042", bytes([0x03, 0x4d]): "\u3044", bytes([0x03, 0x4f]): "\u3046"}
    cf = CidFont("CJ", cmap="Identity-H", ordering="Japan1", table=table, subtype="CIDFontType0", base="KitSans-Japan1")
    pdf, c = text_page(cf, ["AB\u3042\u3044\u3046"], size=14, box=(0, 0, 300, 120))
    e = glyph_text_only(c)
    e["text"] = "AB\u3042\u3044\u3046"
    add("cmap/identity-over-collection", ["unicode.cmap", "glyph"], [R_CMAP + "; Adobe-Japan1 CID assignments (CID 34 is A; CID 843, 845, 847 are the hiragana a, i, u)"], pdf,
        {"page_count": 1, "pages": [e]}, witness={"text": "AB\u3042\u3044\u3046"})

    # an embedded TrueType program: Identity-H, CIDToGIDMap Identity, no ToUnicode; the text comes from the font's cmap
    chars = list("Quietly") + ["\u00e9", "\u0416", "\u4e2d"]
    ttf = build_ttf(chars)
    table = {bytes([0, k + 1]): ch for k, ch in enumerate(chars)}
    cf = CidFont("TT", cmap="Identity-H", table=table, subtype="CIDFontType2", base="ABCDEF+KitTT", embed=ttf)
    text = "".join(chars)
    pdf, c = text_page(cf, [text], size=14, box=(0, 0, 300, 120))
    e = glyph_text_only(c)
    e["text"] = text
    add("cmap/embedded-truetype", ["unicode.cmap", "glyph"], ["OpenType specification (cmap table, format 4); ISO 32000-2 9.10.2 (the embedded font's own cmap is the last resort before U+FFFD)"], pdf,
        {"page_count": 1, "pages": [e]})      # neither witness maps glyph ids back through the embedded cmap: truth is the font's own cmap

    # ---- fallback ---------------------------------------------------------------------------------------------------------
    tbl = {bytes([0, k]): "\ufffd" for k in range(1, 5)}
    cf = CidFont("FB", cmap="Identity-H", ordering="Identity", table=tbl, subtype="CIDFontType2", base="KitUnknown")
    def f(c):
        c.bt(); c.tf(cf, 12); c.Td(20, 150)
        c.Tj(bytes([0, 1, 0, 2])); c.et()
        c.bt(); c.tf(H, 12); c.Td(20, 120); c.Tj("after"); c.et()
        c.blk = [Bk([Ln([[0, 1]])]), Bk([Ln([[2, 3, 4, 5, 6]])])]
    pdf, c = one_page(f)
    e = page_expect(c, c.blk)
    add("fallback/identity-no-mapping", ["unicode.fallback", "glyph"], ["docs/text-layout.md (the producer: text is U+FFFD when no source knew it); ISO 32000-2 9.10.2"], pdf,
        {"page_count": 1, "pages": [e]})

    names_bad = ["glyph123", "xyzzy"]
    tbl = {32: " ", 33: "\ufffd", 34: "\ufffd", 35: "q"}
    font = SimpleFont("NB", encoding=None, diffs=[33, Name("glyph123"), Name("xyzzy"), Name("q")], table=tbl)
    pdf, c = text_page(font, [bytes([33, 34, 35, 32, 33])])
    add("fallback/unknown-glyph-names", ["unicode.fallback", "glyph"], [R_AGL + ": a name that is in no list and follows no naming rule has no Unicode value"], pdf,
        {"page_count": 1, "pages": [glyph_text_only(c)]})
