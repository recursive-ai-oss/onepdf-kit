"""Inputs for the `pdfa` and `convert` suites: small documents whose every byte is chosen here, each with at most the
defects the case names. Nothing is random; the files are the same on every run.

`B` builds a one-page document; options say which font it uses, what its metadata is, and which single feature to add
or break. The ICC profile is a small RGB matrix/TRC display profile written from ICC.1:2001-12 (the header, a tag
table and nine tags), so no profile of any vendor is involved.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gen.editpdf import Pdf  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
ID = "<4B49544B49544B49544B49544B49544B>"
TEXT = "Hello archive"
KIT = Path(__file__).resolve().parents[2]


def s15(x: float) -> bytes:
    return struct.pack(">i", round(x * 65536))


def icc_rgb() -> bytes:
    """A version 2.1 RGB display profile (class mntr): D50 primaries of Rec. 709 and a gamma 2.2 curve (ICC.1:2001-12 7, 10)."""
    def xyz(x, y, z):
        return b"XYZ \0\0\0\0" + s15(x) + s15(y) + s15(z)

    def text(t: bytes):
        return b"text\0\0\0\0" + t + b"\0"

    def desc(t: bytes):
        # textDescriptionType: ASCII count including the NUL, then empty Unicode and ScriptCode parts
        return b"desc\0\0\0\0" + struct.pack(">I", len(t) + 1) + t + b"\0" + bytes(4) + bytes(4) + struct.pack(">H", 0) + bytes([0]) + bytes(67)

    curve = b"curv\0\0\0\0" + struct.pack(">I", 1) + struct.pack(">H", round(2.2 * 256))
    tags = [(b"desc", desc(b"Kit RGB")), (b"cprt", text(b"CC0")), (b"wtpt", xyz(0.9642, 1.0, 0.8249)),
            (b"rXYZ", xyz(0.4360747, 0.2225045, 0.0139322)), (b"gXYZ", xyz(0.3850649, 0.7168786, 0.0971045)),
            (b"bXYZ", xyz(0.1430804, 0.0606169, 0.7141733)), (b"rTRC", curve), (b"gTRC", curve), (b"bTRC", curve)]
    table = struct.pack(">I", len(tags))
    body = b""
    off = 128 + 4 + 12 * len(tags)
    for sig, data in tags:
        pad = data + bytes((-len(data)) % 4)
        table += sig + struct.pack(">II", off + len(body), len(data))
        body += pad
    size = 128 + len(table) + len(body)
    head = struct.pack(">I", size) + bytes(4) + bytes([2, 0x10, 0, 0]) + b"mntrRGB XYZ " + struct.pack(">6H", 2024, 1, 1, 0, 0, 0)
    head += b"acsp" + bytes(4) + bytes(4) + bytes(4) + bytes(4) + bytes(8) + bytes(4) + s15(0.9642) + s15(1.0) + s15(0.8249) + bytes(4) + bytes(44)
    assert len(head) == 128, len(head)
    return head + table + body


def xmp_packet(part: int | None = 2, conf: str | None = "B", title: str | None = None, extra: str = "") -> bytes:
    ident = ""
    if part is not None:
        ident = f"<pdfaid:part>{part}</pdfaid:part>"
        if conf:
            ident += f"<pdfaid:conformance>{conf}</pdfaid:conformance>"
    dc = f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>' if title else ""
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
            'xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f'{ident}{dc}{extra}</rdf:Description></rdf:RDF></x:xmpmeta>\n<?xpacket end="w"?>').encode("utf-8")


_TT = None


def tt_font(delta: int = 0):
    """(font program bytes, widths per code 32..126 in 1/1000 em, bbox, ascent, descent) of data/fonts/kit-text.ttf, read by fontTools."""
    global _TT
    if _TT is None:
        from fontTools.ttLib import TTFont
        data = (DATA / "fonts" / "kit-text.ttf").read_bytes()
        f = TTFont(str(DATA / "fonts" / "kit-text.ttf"))
        cmap = f.getBestCmap()
        hm = f["hmtx"]
        upm = f["head"].unitsPerEm
        widths = []
        for c in range(32, 127):
            g = cmap.get(c)
            widths.append(round(hm[g][0] * 1000 / upm) if g else 0)
        h = f["head"]
        _TT = (data, widths, [h.xMin, h.yMin, h.xMax, h.yMax], f["hhea"].ascent, f["hhea"].descent)
    data, widths, bbox, asc, desc = _TT
    return data, [w + delta if w else w for w in widths] if delta else widths, bbox, asc, desc


def alt_cff() -> bytes:
    """A bare CFF font program with one glyph named `kitaltone`, a name no Unicode value can be derived from (Adobe Glyph List)."""
    import io
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    fb = FontBuilder(1000, isTTF=False)
    names = [".notdef", "kitaltone"]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({})
    cs = {}
    for n in names:
        pen = T2CharStringPen(600, None)
        if n != ".notdef":
            for i, (x, y) in enumerate([(30, 0), (330, 0), (330, 600), (30, 600)]):
                (pen.moveTo if i == 0 else pen.lineTo)((x, y))
            pen.closePath()
        cs[n] = pen.getCharString()
    fb.setupCFF("KitAlt", {"FullName": "KitAlt"}, cs, {})
    fb.setupHorizontalMetrics({n: (600, 30) for n in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "KitAlt", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    from fontTools.ttLib import TTFont
    buf.seek(0)
    return TTFont(buf).getTableData("CFF ")


class B:
    """A one-page document. Attributes hold the pieces; `finish()` writes them with a classic cross-reference table."""

    def __init__(self, font: str = "tt", text: str = TEXT, info: dict | None = None, version: str = "1.7", content: str | None = None,
                 title_info: bool = True, width_delta: int = 0, unicode_value: int | None = None, flags: int | None = None):
        self.width_delta = width_delta
        self.unicode_value = unicode_value
        self.p = Pdf(version)
        self.cat_n, self.pages_n, self.page_n = self.p.reserve(), self.p.reserve(), self.p.reserve()
        self.cat: dict[str, str] = {}
        self.page: dict[str, str] = {}
        self.res: dict[str, str] = {}
        self.font_res: dict[str, str] = {}
        self.annots: list[int] = []
        self.version = version
        self.id_hex: str | None = ID
        self.trailer_extra = ""
        self.info = info if info is not None else ({"Title": "Quarterly report", "Author": "Ada Lovelace", "Creator": "Kit writer",
                                                     "Producer": "Kit generator", "CreationDate": "D:20240102030405Z",
                                                     "ModDate": "D:20240102030405Z"} if title_info else {})
        self.header_comment = True
        self.crypt = None
        if font == "tt":
            self.font_res["F1"] = f"{self.tt_font()} 0 R"
        elif font == "helv":
            self.font_res["F1"] = f"{self.p.add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')} 0 R"
        elif font == "symbol":
            self.font_res["F1"] = f"{self.p.add('<< /Type /Font /Subtype /Type1 /BaseFont /Symbol >>')} 0 R"
        elif font == "unknown":
            fd = self.p.add(f"<< /Type /FontDescriptor /FontName /KitSerifMissing /Flags {flags or 34} /FontBBox [0 -200 1000 900] /ItalicAngle 0 "
                            "/Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 >>")
            widths = " ".join(["500"] * 95)
            self.font_res["F1"] = (f"{self.p.add(f'<< /Type /Font /Subtype /Type1 /BaseFont /KitSerifMissing /FirstChar 32 /LastChar 126 /Widths [{widths}] /FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>')} 0 R")
        elif font == "arial":
            fd = self.p.add("<< /Type /FontDescriptor /FontName /Arial /Flags 32 /FontBBox [-665 -325 2000 1006] /ItalicAngle 0 "
                            "/Ascent 905 /Descent -212 /CapHeight 716 /StemV 80 >>")
            widths = " ".join(["556"] * 95)
            self.font_res["F1"] = (f"{self.p.add(f'<< /Type /Font /Subtype /TrueType /BaseFont /Arial /FirstChar 32 /LastChar 126 /Widths [{widths}] /FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>')} 0 R")
        elif font == "altname":
            ff = self.p.stream("/Subtype /Type1C", alt_cff(), flate=True)
            fd = self.p.add(f"<< /Type /FontDescriptor /FontName /KitAlt /Flags 4 /FontBBox [30 0 330 600] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 600 /StemV 80 /FontFile3 {ff} 0 R >>")
            self.font_res["F1"] = (f"{self.p.add(f'<< /Type /Font /Subtype /Type1 /BaseFont /KitAlt /FirstChar 1 /LastChar 1 /Widths [600] /FontDescriptor {fd} 0 R /Encoding << /Type /Encoding /Differences [1 /kitaltone] >> >>')} 0 R")
            text = "\x01"
        elif font in ("cid", "cid-unicode"):
            self._cid_chars = text
            self.font_res["F1"] = f"{self.cid_font(font == 'cid-unicode')} 0 R"
        elif font != "none":
            raise ValueError(font)
        if content is None:
            content = f"BT /F1 12 Tf 72 700 Td ({text}) Tj ET" if font != "none" else "0.5 g 72 700 100 20 re f"
            if font.startswith("cid"):
                content = f"BT /F1 12 Tf 72 700 Td <{self.cid_hex(text)}> Tj ET"
        self.content = content
        self.text = text

    # -- pieces ----------------------------------------------------------------------------------------------
    def tt_font(self) -> int:
        data, widths, bbox, asc, desc = tt_font(self.width_delta)
        ff = self.p.stream(f"/Length1 {len(data)}", data, flate=True)
        fd = self.p.add(f"<< /Type /FontDescriptor /FontName /KitText /Flags 32 /FontBBox [{' '.join(map(str, bbox))}] /ItalicAngle 0 "
                        f"/Ascent {asc} /Descent {desc} /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
        return self.p.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /KitText /FirstChar 32 /LastChar 126 /Widths [{' '.join(map(str, widths))}] "
                          f"/FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>")

    def cid_hex(self, text: str) -> str:
        from fontTools.ttLib import TTFont
        f = TTFont(str(DATA / "fonts" / "kit-text.ttf"))
        cmap = f.getBestCmap()
        return "".join(f"{f.getGlyphID(cmap[ord(c)]):04X}" for c in text)

    def cid_font(self, unicode_map: bool) -> int:
        """A Type 0 font, Identity-H over a TrueType program, with `/W` from hmtx; `unicode_map` adds a `/ToUnicode` CMap (ISO 32000-1 9.7, 9.10)."""
        from fontTools.ttLib import TTFont
        data, _w, bbox, asc, desc = tt_font()
        f = TTFont(str(DATA / "fonts" / "kit-text.ttf"))
        cmap = f.getBestCmap()
        used = sorted({(f.getGlyphID(cmap[ord(c)]), c) for c in self.text_for_cid()})
        w = " ".join(f"{g} [{round(f['hmtx'][cmap[ord(c)]][0] * 1000 / f['head'].unitsPerEm)}]" for g, c in used)
        ff = self.p.stream(f"/Length1 {len(data)}", data, flate=True)
        fd = self.p.add(f"<< /Type /FontDescriptor /FontName /KitText /Flags 4 /FontBBox [{' '.join(map(str, bbox))}] /ItalicAngle 0 "
                        f"/Ascent {asc} /Descent {desc} /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
        cid = self.p.add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /KitText /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
                         f"/FontDescriptor {fd} 0 R /CIDToGIDMap /Identity /DW 500 /W [{w}] >>")
        tu = ""
        if unicode_map:
            lines = "\n".join(f"<{g:04X}> <{(self.unicode_value if (self.unicode_value is not None and i == 0) else ord(c)):04X}>" for i, (g, c) in enumerate(used))
            cm = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def "
                  "/CMapName /Adobe-Identity-UCS def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
                  f"{len(used)} beginbfchar\n{lines}\nendbfchar\nendcmap CMapName currentdict /CMap defineresource pop end end")
            tn = self.p.stream("", cm.encode("latin-1"))
            tu = f" /ToUnicode {tn} 0 R"
        return self.p.add(f"<< /Type /Font /Subtype /Type0 /BaseFont /KitText /Encoding /Identity-H /DescendantFonts [{cid} 0 R]{tu} >>")

    def text_for_cid(self) -> str:
        return getattr(self, "_cid_chars", TEXT)

    def add(self, body) -> int:
        return self.p.add(body)

    def stream(self, dict_body: str, data, flate: bool = False) -> int:
        return self.p.stream(dict_body, data, flate=flate)

    def metadata(self, packet: bytes) -> int:
        n = self.p.stream("/Type /Metadata /Subtype /XML", packet)
        self.cat["Metadata"] = f"{n} 0 R"
        return n

    def intent(self, subtype: str = "GTS_PDFA1", profile: bytes | None = None, comps: int = 3) -> int:
        prof = self.p.stream(f"/N {comps}", profile if profile is not None else icc_rgb(), flate=True)
        oi = self.p.add(f"<< /Type /OutputIntent /S /{subtype} /OutputConditionIdentifier (sRGB) /DestOutputProfile {prof} 0 R >>")
        self.cat["OutputIntents"] = f"[{oi} 0 R]"
        return oi

    def annot(self, body: str) -> int:
        n = self.p.add(body)
        self.annots.append(n)
        return n

    def pdfa_claim(self, part: int = 2, conf: str = "B", with_intent: bool = True) -> None:
        """Everything a part 2 or 3 level B file needs besides the font: the XMP identification and the output intent."""
        self.metadata(xmp_packet(part, conf, title=self.info.get("Title")))
        if with_intent:
            self.intent()

    def tag(self, lang: str = "en-US") -> None:
        """A minimal structure tree: Document > P, one marked-content sequence (ISO 32000-1 14.7, 14.8)."""
        self.content = f"/P << /MCID 0 >> BDC {self.content} EMC"
        doc, par, root = self.p.reserve(), self.p.reserve(), self.p.reserve()
        pt = self.p.add(f"<< /Nums [0 [{par} 0 R]] >>")
        self.p.set(par, f"<< /Type /StructElem /S /P /P {doc} 0 R /Pg {self.page_n} 0 R /K 0 >>")
        self.p.set(doc, f"<< /Type /StructElem /S /Document /P {root} 0 R /K [{par} 0 R] >>")
        self.p.set(root, f"<< /Type /StructTreeRoot /K {doc} 0 R /ParentTree {pt} 0 R /ParentTreeNextKey 1 >>")
        self.cat["StructTreeRoot"] = f"{root} 0 R"
        self.cat["MarkInfo"] = "<< /Marked true >>"
        self.cat["Lang"] = f"({lang})"
        self.page["StructParents"] = "0"

    # -- output ----------------------------------------------------------------------------------------------
    def finish(self) -> bytes:
        p = self.p
        data = self.content.encode("latin-1")
        cs = p.stream("", data) if self.crypt is None else self._encrypted_stream(data)
        res = dict(self.res)
        if self.font_res:
            res["Font"] = "<< " + " ".join(f"/{k} {v}" for k, v in self.font_res.items()) + " >>"
        resources = "<< " + " ".join(f"/{k} {v}" for k, v in res.items()) + " >>"
        page = {"Type": "/Page", "Parent": f"{self.pages_n} 0 R", "MediaBox": "[0 0 612 792]", "Contents": f"{cs} 0 R", "Resources": resources}
        if self.annots:
            page["Annots"] = "[" + " ".join(f"{a} 0 R" for a in self.annots) + "]"
        page.update(self.page)
        p.set(self.page_n, "<< " + " ".join(f"/{k} {v}" for k, v in page.items()) + " >>")
        p.set(self.pages_n, f"<< /Type /Pages /Kids [{self.page_n} 0 R] /Count 1 >>")
        cat = {"Type": "/Catalog", "Pages": f"{self.pages_n} 0 R"}
        cat.update(self.cat)
        p.set(self.cat_n, "<< " + " ".join(f"/{k} {v}" for k, v in cat.items()) + " >>")
        info_n = None
        if self.info:
            info_n = p.reserve()

            def val(v: str) -> str:
                if self.crypt is not None:
                    return "<" + self.crypt.encrypt(info_n, 0, v.encode("latin-1")).hex() + ">"
                return "(" + v.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"
            p.set(info_n, "<< " + " ".join(f"/{k} {val(v)}" for k, v in self.info.items()) + " >>")
        return self._write(info_n)

    def _encrypted_stream(self, data: bytes) -> int:
        n = self.p.reserve()
        enc = self.crypt.encrypt(n, 0, data)
        return self.p.set(n, f"<< /Length {len(enc)} >>\nstream\n".encode("latin-1") + enc + b"\nendstream")

    def _write(self, info_n) -> bytes:
        p = self.p
        out = bytearray(f"%PDF-{self.version}\n".encode())
        if self.header_comment:
            out += b"%\xe2\xe3\xcf\xd3\n"
        offsets = {}
        for n in sorted(p.objs):
            offsets[n] = len(out)
            out += f"{n} 0 obj\n".encode() + p.objs[n] + b"\nendobj\n"
        size = max(p.objs) + 1
        xref = len(out)
        out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
        for n in range(1, size):
            out += (f"{offsets[n]:010d} 00000 n \n" if n in offsets else "0000000000 00000 f \n").encode()
        t = f"trailer\n<< /Size {size} /Root {self.cat_n} 0 R" + (f" /Info {info_n} 0 R" if info_n else "")
        if self.id_hex:
            t += f" /ID [{self.id_hex} {self.id_hex}]"
        t += f" {self.trailer_extra} >>\nstartxref\n{xref}\n%%EOF\n"
        return bytes(out) + t.encode()

    def encrypt(self, crypt) -> None:
        """Encrypt the content and the Info strings (standard security handler, ISO 32000-2 7.6); streams made earlier stay plain."""
        self.crypt = crypt
        n = self.p.reserve()
        self.p.set(n, "<< " + " ".join(f"/{k} {_ser(v)}" for k, v in crypt.dict.items()) + " >>")
        self.trailer_extra = f"/Encrypt {n} 0 R"
        self.id_hex = "<" + crypt.id.hex() + ">"


def _ser(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    (kind, body), = v.items()
    if kind == "name":
        return "/" + body
    if kind == "string":
        return "<" + body + ">"
    if kind == "dict":
        return "<< " + " ".join(f"/{k} {_ser(x)}" for k, x in body.items()) + " >>"
    raise ValueError(kind)


def jp2(colrs: list, width: int = 4, height: int = 4, comps: int = 1, bpc: int = 8) -> bytes:
    """A JPEG 2000 file (ISO/IEC 15444-1 Annex I) with the given colour specification boxes; the codestream is only a header and an end marker,
    which is all a reader of the colour boxes looks at. Each entry of `colrs` is (METH, PREC, APPROX, EnumCS)."""
    def box(t: bytes, body: bytes) -> bytes:
        return struct.pack(">I", 8 + len(body)) + t + body
    sig = box(b"jP  ", b"\r\n\x87\n")
    ftyp = box(b"ftyp", b"jp2 " + struct.pack(">I", 0) + b"jp2 ")
    ihdr = box(b"ihdr", struct.pack(">IIHBBBB", height, width, comps, bpc - 1, 7, 0, 0))
    colr = b"".join(box(b"colr", bytes([m, p, a]) + struct.pack(">I", cs)) for m, p, a, cs in colrs)
    jp2h = box(b"jp2h", ihdr + colr)
    siz = struct.pack(">HHIIIIIIIIH", 0, 0, width, height, 0, 0, width, height, 0, 0, comps) + bytes([bpc - 1, 1, 1]) * comps
    cod = b"\xff\x52" + struct.pack(">HBBHBBBBBBB", 12, 0, 0, 1, 0, 1, 4, 4, 0, 0, 0)
    code = b"\xff\x4f\xff\x51" + struct.pack(">H", 2 + len(siz)) + siz + cod + b"\xff\xd9"
    return sig + ftyp + jp2h + box(b"jp2c", code)


def jpx_image(b: "B", colrs: list, cs: str | None = "/DeviceGray") -> int:
    n = b.p.stream("/Type /XObject /Subtype /Image /Width 4 /Height 4 /BitsPerComponent 8 " + (f"/ColorSpace {cs} " if cs else "") + "/Filter /JPXDecode", jp2(colrs))
    b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
    b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
    return n
