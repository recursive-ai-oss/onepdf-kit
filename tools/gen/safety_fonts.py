"""Malformed font programs and CMaps: TrueType, OpenType, CFF, Type 1 and character-code maps (docs/suite-safety.md, `fonts/`).

Two kinds of file: the committed test fonts under `suites/interpret/fonts` with their bytes cut or flipped, and font
programs built here byte by byte so that one structure at a time can lie (a count, an offset, a length, a call that
never returns)."""

from __future__ import annotations

import random
import struct
from pathlib import Path

from .safety_pdf import P, b, flate, skeleton, spec

KIT = Path(__file__).resolve().parents[2]
FONTS = KIT / "suites" / "interpret" / "fonts"
ISO_TT = "OpenType 1.9 specification, 'otff': table directory, 'loca', 'glyf', 'cmap', 'maxp'; each table's offsets, lengths and counts come from the file"
ISO_CFF = "Adobe Technote 5176 (CFF), sections 5 (INDEX), 9 (DICT), 13 (CharStrings); Technote 5177 (Type 2 charstrings) for the operators"
ISO_T1 = "Adobe Type 1 Font Format, chapters 2 (eexec), 6 (Private dictionary, Subrs, CharStrings) and 8 (charstring operators)"
ISO_CM = "Adobe Technote 5014 (CMap and CIDFont files), section 7 (CMap syntax); ISO 32000-2 9.7.5 and 9.10.3"


def font_pdf(kind: str, data: bytes, composite: bool = False, show: bytes | None = None, extra_desc: bytes = b"") -> bytes:
    p = skeleton(font=False)
    text = show if show is not None else (b"<0000000100020003>" if composite else b"(ABC)")
    p.stream(4, b"", b"BT /F0 24 Tf 20 700 Td " + text + b" Tj ET", z=True)
    p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F0 10 0 R>>>>>>")
    ff = {"ttf": b"/FontFile2 14 0 R", "otf": b"/FontFile3 14 0 R", "cff": b"/FontFile3 14 0 R", "t1": b"/FontFile 14 0 R"}[kind]
    sub = {"ttf": b"/Length1 %d" % len(data), "otf": b"/Subtype/OpenType", "cff": b"/Subtype/" + (b"CIDFontType0C" if composite else b"Type1C"),
           "t1": b"/Length1 %d/Length2 %d/Length3 0" % (min(len(data), 330), max(0, len(data) - 330))}[kind]
    p.stream(14, sub, data, z=True)
    p.add(13, b"<</Type/FontDescriptor/FontName/KitFont/Flags 4/FontBBox[0 0 1000 1000]/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80" + ff + extra_desc + b">>")
    if composite:
        cidsub = b"CIDFontType2" if kind == "ttf" else b"CIDFontType0"
        p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/KitFont/Encoding/Identity-H/DescendantFonts[11 0 R]>>")
        p.add(11, b"<</Type/Font/Subtype/" + cidsub + b"/BaseFont/KitFont/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor 13 0 R/DW 500"
              + (b"/CIDToGIDMap/Identity" if kind == "ttf" else b"") + b">>")
    else:
        st = b"TrueType" if kind == "ttf" else b"Type1"
        p.add(10, b"<</Type/Font/Subtype/" + st + b"/BaseFont/KitFont/FirstChar 65/LastChar 67/Widths[500 500 500]/FontDescriptor 13 0 R/Encoding/WinAnsiEncoding>>")
    return p.build()


# --- TrueType editing --------------------------------------------------------------------------------------------------

def tables(d: bytes) -> dict:
    n = struct.unpack(">H", d[4:6])[0]
    return {d[12 + 16 * i:16 + 16 * i]: (struct.unpack(">I", d[20 + 16 * i:24 + 16 * i])[0], struct.unpack(">I", d[24 + 16 * i:28 + 16 * i])[0], 12 + 16 * i)
            for i in range(n)}


def with_table(d: bytes, tag: bytes, body: bytes, length: int | None = None, offset: int | None = None) -> bytes:
    """Appends `body` as the table `tag` (the checksum is left alone: no reader may trust it) and points the directory at it."""
    t = tables(d)
    off = len(d) if offset is None else offset
    out = bytearray(d) + body
    ent = t[tag][2]
    out[ent + 8:ent + 12] = struct.pack(">I", off)
    out[ent + 12:ent + 16] = struct.pack(">I", len(body) if length is None else length)
    return bytes(out)


def table(d: bytes, tag: bytes) -> bytes:
    off, ln, _ = tables(d)[tag]
    return d[off:off + ln]


def cases() -> list:
    out = []

    def add(name, data, attack, refs, **kw):
        out.append(spec("fonts", name, data, attack, refs, **kw))

    tt = (FONTS / "kit-tt.ttf").read_bytes()
    otf = (FONTS / "kit-cff.otf").read_bytes()
    t1 = (FONTS / "kit-type1.pfa").read_bytes()
    cff = table(otf, b"CFF ")
    bases = {"ttf": (tt, ISO_TT, "TrueType"), "otf": (otf, ISO_CFF, "OpenType-CFF"), "cff": (cff, ISO_CFF, "bare CFF"), "t1": (t1, ISO_T1, "Type 1")}

    # ---- every committed font cut and flipped ----------------------------------------------------------------------------
    for kind, (data, ref, label) in bases.items():
        add(f"{kind}-control", font_pdf(kind, data), f"the unchanged {label} font, the control for the damaged ones", [ref])
        for frac, tag in [(1, "1-8"), (2, "1-4"), (4, "1-2"), (6, "3-4")]:
            cut = len(data) * (1 if tag == "1-8" else 2 if tag == "1-4" else 4 if tag == "1-2" else 6) // 8
            add(f"{kind}-cut-at-{tag}", font_pdf(kind, data[:cut]), f"the {label} font cut after {cut} of {len(data)} bytes", [ref])
        add(f"{kind}-cut-one-byte-short", font_pdf(kind, data[:-1]), f"the {label} font without its last byte", [ref])
        for seed in range(1, 11):
            r = random.Random(seed * 1009 + len(kind))
            m = bytearray(data)
            hits = []
            for _ in range(8):
                i = r.randrange(len(m))
                m[i] ^= 1 << r.randrange(8)
                hits.append(i)
            add(f"{kind}-flip-seed-{seed}", font_pdf(kind, bytes(m)), f"the {label} font with eight bits flipped (seed {seed}, bytes {sorted(hits)})", [ref])
        for seed in range(1, 4):
            r = random.Random(seed * 77 + len(kind))
            m = bytearray(data)
            i = r.randrange(len(m) - 16)
            m[i:i + 16] = b"\xff" * 16
            add(f"{kind}-ff-block-seed-{seed}", font_pdf(kind, bytes(m)), f"the {label} font with 16 bytes set to 0xFF at {i}", [ref])
    add("ttf-as-composite-control", font_pdf("ttf", tt, composite=True), "the TrueType font used as a CIDFontType2 with an identity map", [ISO_TT])
    add("cff-as-composite-control", font_pdf("cff", cff, composite=True), "the bare CFF font used as a CIDFontType0 (not CID-keyed)", [ISO_CFF])

    # ---- TrueType, one lying field at a time -------------------------------------------------------------------------------
    def tt_case(name, d, attack, composite=False, **kw):
        add(name, font_pdf("ttf", d, composite=composite, **kw), attack, [ISO_TT])

    def put(d, off, fmt, *vals):
        m = bytearray(d)
        struct.pack_into(fmt, m, off, *vals)
        return bytes(m)

    tt_case("ttf-table-count-65535", put(tt, 4, ">H", 65535), "numTables 65535 in a file with ten tables")
    tt_case("ttf-table-count-zero", put(tt, 4, ">H", 0), "numTables 0")
    tt_case("ttf-sfnt-version-wrong", b"wOFF" + tt[4:], "a WOFF signature on SFNT data")
    tt_case("ttf-collection-header", b"ttcf\x00\x01\x00\x00\x7f\xff\xff\xff" + b"\x00\x00\x00\x0c" * 4 + tt[12:], "a collection header that announces 2^31-1 fonts")
    for tag in (b"glyf", b"loca", b"cmap", b"head", b"hhea", b"hmtx", b"maxp", b"post", b"name", b"OS/2"):
        ent = tables(tt)[tag][2]
        tt_case(f"ttf-{tag.decode().strip('/2').lower()}-length-4-billion", put(tt, ent + 12, ">I", 0xFFFFFFFF), f"the `{tag.decode()}` table's length is 2^32-1")
        tt_case(f"ttf-{tag.decode().strip('/2').lower()}-offset-past-the-end", put(tt, ent + 8, ">I", 0xFFFFFFF0), f"the `{tag.decode()}` table's offset is 2^32-16")
    tt_case("ttf-two-directory-entries-for-one-table", tt[:12 + 16 * 10] + tt[28:44] + tt[12 + 16 * 10:] if False else with_table(tt, b"glyf", table(tt, b"glyf")) , "the glyf table moved to the end of the file")
    maxp = bytearray(table(tt, b"maxp"))
    mp = lambda kv: with_table(tt, b"maxp", bytes(_set(maxp, kv)))

    def _set(m, kv):
        m = bytearray(m)
        for off, (fmt, v) in kv.items():
            struct.pack_into(fmt, m, off, v)
        return m
    tt_case("ttf-glyph-count-65535-with-four-loca-entries", mp({4: (">H", 65535)}), "maxp numGlyphs 65535 over a loca table of 16 bytes")
    tt_case("ttf-glyph-count-zero", mp({4: (">H", 0)}), "maxp numGlyphs 0")
    tt_case("ttf-max-points-and-contours-65535", mp({6: (">H", 65535), 8: (">H", 65535), 10: (">H", 65535), 12: (">H", 65535), 28: (">H", 65535)}), "every maxp maximum set to 65535")
    head = bytearray(table(tt, b"head"))
    def hd(off, fmt, v):
        m = bytearray(head)
        struct.pack_into(fmt, m, off, v)
        return with_table(tt, b"head", bytes(m))
    tt_case("ttf-units-per-em-zero", hd(18, ">H", 0), "unitsPerEm 0 (a division by zero when scaling)")
    tt_case("ttf-units-per-em-65535", hd(18, ">H", 65535), "unitsPerEm 65535")
    tt_case("ttf-loca-format-7", hd(50, ">h", 7), "indexToLocFormat 7")
    tt_case("ttf-glyph-data-format-and-bounds-extreme", hd(36, ">hhhh", -32768) if False else hd(36, ">h", -32768), "xMin -32768 in the head table")
    hh = bytearray(table(tt, b"hhea"))
    m = bytearray(hh); struct.pack_into(">H", m, 34, 65535)
    tt_case("ttf-hmetrics-count-65535", with_table(tt, b"hhea", bytes(m)), "numberOfHMetrics 65535 over a 28-byte hmtx")
    m = bytearray(hh); struct.pack_into(">H", m, 34, 0)
    tt_case("ttf-hmetrics-count-zero", with_table(tt, b"hhea", bytes(m)), "numberOfHMetrics 0")
    loca_big = struct.pack(">HHHH", 0xFFFF, 0, 0x7FFF, 1) * 2
    tt_case("ttf-loca-offsets-not-increasing-and-past-glyf", with_table(tt, b"loca", loca_big), "loca offsets that decrease and point past the glyf table")
    loca_long = with_table(hd(50, ">h", 1), b"loca", struct.pack(">IIII", 0, 0xFFFFFFFF, 0x80000000, 4))
    tt_case("ttf-long-loca-offsets-2-31", loca_long, "a long loca with offsets of 2^32-1 and 2^31")

    def glyf_with(body, nglyph=3):
        # A long loca, so that glyph data past 128 KB can be addressed; glyph 0 is empty, the others share `body`.
        loca = struct.pack(">IIII", 0, 0, len(body), len(body) * 2)
        data = body + body
        return with_table(with_table(hd(50, ">h", 1), b"glyf", data), b"loca", loca)
    comp_self = struct.pack(">hhhhh", -1, 0, 0, 100, 100) + struct.pack(">HHbb", 0x0020 | 0x0001 | 0x0002, 1, 0, 0)
    comp_loop = struct.pack(">hhhhh", -1, 0, 0, 100, 100) + (struct.pack(">HHbb", 0x0020 | 0x0002, 1, 0, 0)) * 3 + struct.pack(">HHbb", 0x0002, 1, 0, 0)
    comp_many = struct.pack(">hhhhh", -1, 0, 0, 100, 100) + struct.pack(">HHbb", 0x0020 | 0x0002, 1, 0, 0) * 60000 + struct.pack(">HHbb", 0x0002, 1, 0, 0)
    tt_case("ttf-composite-glyph-that-uses-itself", glyf_with(comp_self + b"\0" * 4), "a composite glyph (1) whose only component is glyph 1")
    tt_case("ttf-composite-glyph-with-many-self-components", glyf_with(comp_loop + b"\0" * 4), "a composite glyph made of glyph 1 four times")
    tt_case("ttf-composite-glyph-with-60000-components", glyf_with(comp_many + b"\0" * 4), "a composite glyph with 60,000 components, each the glyph itself")
    scal = struct.pack(">hhhhh", -1, 0, 0, 100, 100) + struct.pack(">HHbbhhhh", 0x0020 | 0x0002 | 0x0008 | 0x0040 | 0x0080, 1, 0, 0, 0x7fff, 0x7fff, 0x7fff, 0x7fff) + struct.pack(">HHbb", 0x0002, 1, 0, 0)
    tt_case("ttf-composite-with-huge-scale-and-transform", glyf_with(scal + b"\0" * 4), "a composite component with a 2x2 matrix of 2.0 and offsets")
    simple_big = struct.pack(">hhhhh", 65535 // 2, 0, 0, 100, 100) + struct.pack(">" + "H" * 100, *range(1, 101)) + struct.pack(">H", 65535) + b"\x37" * 400
    tt_case("ttf-simple-glyph-with-32767-contours", glyf_with(simple_big), "a simple glyph with 32,767 contours and a 400-byte point list")
    simple_flags = struct.pack(">hhhhh", 1, 0, 0, 100, 100) + struct.pack(">H", 65534) + struct.pack(">H", 0) + b"\x08\xff" * 600
    tt_case("ttf-simple-glyph-with-repeat-flags-65535-points", glyf_with(simple_flags), "a glyph of 65,535 points built from repeated flags with 600 bytes of data")
    simple_inst = struct.pack(">hhhhh", 1, 0, 0, 100, 100) + struct.pack(">H", 3) + struct.pack(">H", 65535) + b"\x00" * 100
    tt_case("ttf-glyph-instruction-length-65535", glyf_with(simple_inst), "an instruction length of 65,535 in a 100-byte glyph")

    cm = bytearray(table(tt, b"cmap"))
    cm4 = cm[:12] + bytearray()
    def cmap_with(sub: bytes, ntab=1):
        hdr = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 12)
        return with_table(tt, b"cmap", hdr + sub)
    f4 = lambda segx2, extra=b"": struct.pack(">HHHHHHH", 4, 100, 0, segx2, 0, 0, 0) + extra + b"\xff" * 100
    tt_case("ttf-cmap-format-4-segcount-65534", cmap_with(f4(65534)), "a format 4 subtable with segCountX2 = 65534 over 100 bytes")
    tt_case("ttf-cmap-format-4-odd-segcount", cmap_with(f4(5)), "a format 4 subtable with an odd segCountX2")
    tt_case("ttf-cmap-format-4-id-range-offsets-past-the-table", cmap_with(struct.pack(">HHHHHHH", 4, 40, 0, 4, 2, 0, 0) + struct.pack(">HHHHHHHH", 0xFFFF, 0, 0, 0, 0xFFFF, 0, 1, 0xFFFE) + b"\x00" * 6), "idRangeOffset values that lead outside the table")
    f12 = lambda n: struct.pack(">HHIII", 12, 0, 28, 0, n) + struct.pack(">III", 0, 0xFFFFFFFF, 0) * 3
    tt_case("ttf-cmap-format-12-4-billion-groups", cmap_with(f12(0xFFFFFFFF)), "a format 12 subtable with 2^32-1 groups and three real ones")
    tt_case("ttf-cmap-format-12-group-spans-the-code-space", cmap_with(f12(3)), "format 12 groups from 0 to 0xFFFFFFFF mapped to glyph 0")
    tt_case("ttf-cmap-format-12-groups-out-of-order-and-overlapping", cmap_with(struct.pack(">HHIII", 12, 0, 52, 0, 3) + struct.pack(">III", 100, 50, 5) + struct.pack(">III", 0, 70, 9) + struct.pack(">III", 60, 65, 1)), "format 12 groups that are out of order and end before they start")
    tt_case("ttf-cmap-format-6-entry-count-65535", cmap_with(struct.pack(">HHHHH", 6, 20, 0, 65000, 65535) + b"\x00\x01" * 4), "a format 6 subtable with 65,535 entries in 8 bytes")
    tt_case("ttf-cmap-format-2-sub-header-keys-all-ones", cmap_with(struct.pack(">HHH", 2, 520, 0) + b"\xff\xff" * 256 + b"\x00" * 8), "a format 2 subtable whose sub-header keys are all 0xFFFF")
    tt_case("ttf-cmap-format-13-and-14-and-99", cmap_with(struct.pack(">HHIII", 13, 0, 28, 0, 0xFFFFFF) + b"\x00" * 12), "a format 13 subtable with 16 million groups")
    tt_case("ttf-cmap-table-count-65535", with_table(tt, b"cmap", struct.pack(">HH", 0, 65535) + struct.pack(">HHI", 3, 1, 8) * 3 + b"\x00" * 40), "65,535 encoding records over 36 bytes")
    tt_case("ttf-cmap-subtable-offset-4-billion", with_table(tt, b"cmap", struct.pack(">HHHHI", 0, 1, 3, 1, 0xFFFFFFFF) + b"\x00" * 40), "an encoding record whose offset is 2^32-1")
    tt_case("ttf-name-table-count-65535-string-offset-past-end", with_table(tt, b"name", struct.pack(">HHH", 0, 65535, 0xFFFF) + b"\x00" * 60), "a name table with 65,535 records and a string offset of 65,535")
    tt_case("ttf-post-glyph-name-index-past-the-names", with_table(tt, b"post", struct.pack(">IIhhIIIII", 0x00020000, 0, 0, 0, 0, 0, 0, 0, 0) + struct.pack(">H", 65535) + b"\xff\xff" * 30 + b"\xff" * 30), "post format 2 with 65,535 glyphs, name indices that go past the name table, and Pascal strings of length 255")
    tt_case("ttf-os2-version-65535-and-truncated", with_table(tt, b"OS/2", struct.pack(">HH", 65535, 500) + b"\xff" * 20), "an OS/2 table of version 65535 cut after 24 bytes")
    tt_case("ttf-hmtx-and-glyf-missing", font_pdf("ttf", tt[:12] + tt[12:12 + 16 * 3]) if False else tt[:12], "a TrueType font that is only a header", composite=True)
    tt_case("ttf-composite-font-with-glyph-ids-65535", tt, "the control font with 2-byte codes 0xFFFF and 0x8000", composite=True, show=b"<FFFF8000FFFE7FFF0000>")
    p = skeleton(font=False)
    p.stream(4, b"", b"BT /F0 24 Tf 20 700 Td <0000000100020003> Tj ET", z=True)
    p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F0 10 0 R>>>>>>")
    p.stream(14, b"/Length1 %d" % len(tt), tt, z=True)
    p.add(13, b"<</Type/FontDescriptor/FontName/K/Flags 4/FontBBox[0 0 1 1]/ItalicAngle 0/Ascent 1/Descent 0/CapHeight 1/StemV 1/FontFile2 14 0 R>>")
    p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/K/Encoding/Identity-H/DescendantFonts[11 0 R]>>")
    p.stream(15, b"", b"\xff\xff" * 40000, z=True)
    p.add(11, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/K/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor 13 0 R/CIDToGIDMap 15 0 R/DW 500/W[0 [" + b"500 " * 60000 + b"] 100 65535 1e30 5 5 5]>>")
    add("ttf-cid-to-gid-map-of-all-0xffff-and-a-width-array-of-60000", p.build(), "a CIDToGIDMap of 40,000 entries all 0xFFFF and a /W array of 60,000 widths plus a range from 100 to 65535", [ISO_TT])

    # ---- CFF built byte by byte ------------------------------------------------------------------------------------------------
    def n5(v):
        return b"\x1d" + struct.pack(">i", v)

    def index(items, off_size=2):
        if not items:
            return b"\x00\x00"
        offs, o = [], 1
        for it in items:
            offs.append(o)
            o += len(it)
        offs.append(o)
        pack = {1: ">B", 2: ">H", 4: ">I"}[off_size]
        return struct.pack(">HB", len(items), off_size) + b"".join(struct.pack(pack, x) for x in offs) + b"".join(items)

    def cs_num(v):
        if -107 <= v <= 107:
            return bytes([v + 139])
        return b"\x1c" + struct.pack(">h", max(-32768, min(32767, v)))

    def cs(*parts):
        return b"".join(cs_num(x) if isinstance(x, int) else x for x in parts)

    ENDCHAR, RET, CALLSUBR, CALLGSUBR, RMOVETO, RLINETO = b"\x0e", b"\x0b", b"\x0a", b"\x1d", b"\x15", b"\x05"

    def build_cff(glyphs, gsubrs=(), lsubrs=(), header=b"\x01\x00\x04\x02", name=b"X", ros=False, top_extra=b"", private_extra=b"", off_size=2):
        names = index([name])
        strings = index([])
        gs = index(list(gsubrs), off_size)
        # Top DICT: [CharStrings 5-byte offset, 17], [Private size offset, 18]; offsets are fixed width so the sizes are known.
        private = (n5(0) + b"\x14") if False else b""
        local = index(list(lsubrs), off_size) if lsubrs else b""
        private = private_extra + (n5(len(private_extra) + 6) + b"\x13" if lsubrs else b"")
        topfix = 5 + 1 + 5 + 5 + 1 + len(top_extra)
        top_index_len = 2 + 1 + 2 + topfix
        base = len(header) + len(names) + top_index_len + len(strings) + len(gs)
        charstrings = index(list(glyphs), off_size)
        priv_off = base + len(charstrings)
        top = n5(base) + b"\x11" + n5(len(private)) + n5(priv_off) + b"\x12" + top_extra
        top_idx = struct.pack(">HBHH", 1, 2, 1, 1 + len(top)) + top
        return header + names + top_idx + strings + gs + charstrings + private + local

    gl = lambda *g: [cs(ENDCHAR)] + list(g)
    simple = cs(100, 0, RMOVETO, 50, 50, RLINETO, ENDCHAR)

    def cff_case(name, data, attack, composite=True):
        add(name, font_pdf("cff", data, composite=composite), attack, [ISO_CFF])

    cff_case("cff-built-control", build_cff(gl(simple, simple, simple)), "a minimal CFF with four glyphs, built here: the control")
    cff_case("cff-header-size-255", build_cff(gl(simple), header=b"\x01\x00\xff\x02"), "a header whose hdrSize is 255, past the data it describes")
    cff_case("cff-header-size-0", build_cff(gl(simple), header=b"\x01\x00\x00\x02"), "a header whose hdrSize is 0")
    cff_case("cff-major-version-9", build_cff(gl(simple), header=b"\x09\x09\x04\x09"), "major version 9 and an offSize of 9 in the header")
    for sz in (0, 3, 5, 255):
        h = struct.pack(">HB", 3, sz) + b"\x01\x02\x03\x04\x05\x06" * 5
        d = b"\x01\x00\x04\x02" + h + b"\x00" * 40
        cff_case(f"cff-name-index-with-offsize-{sz}", d, f"the Name INDEX with offSize {sz}")
    cff_case("cff-index-count-65535", b"\x01\x00\x04\x02" + struct.pack(">HB", 65535, 1) + b"\x01\x02\x03" * 10, "an INDEX of 65,535 elements in 30 bytes")
    cff_case("cff-index-offsets-decreasing", b"\x01\x00\x04\x02" + struct.pack(">HB", 3, 1) + bytes([9, 5, 200, 1]) + b"abcdefgh", "INDEX offsets that decrease and point past the data")
    cff_case("cff-charstrings-index-count-65535", build_cff([cs(ENDCHAR)] * 3 + [b""] * 1)[:-2].replace(struct.pack(">HB", 4, 2), struct.pack(">HB", 65535, 2), 1), "a CharStrings INDEX whose count was patched to 65,535")
    cff_case("cff-top-dict-charstrings-offset-zero-and-negative", build_cff(gl(simple)).replace(b"\x1d", b"\x1d\xff\xff\xff\xff", 1)[:80], "a Top DICT whose first offset operand is -1 and whose data ends early")
    cff_case("cff-private-dict-size-and-offset-past-the-end", build_cff(gl(simple), lsubrs=[cs(RET)]) [:-30] + b"\x00" * 3, "the Private DICT and local subroutines cut off by 27 bytes")
    cff_case("cff-top-dict-real-number-garbage", build_cff(gl(simple), top_extra=b"\x1e\xff\xff\xff\xff\xff" + b"\x0d"), "a real-number operand made of reserved nibbles")
    cff_case("cff-top-dict-with-5000-operands", build_cff(gl(simple), top_extra=b"\x8b" * 5000 + b"\x0f"), "5,000 operands in front of one operator: the DICT operand stack")
    cff_case("cff-top-dict-ros-and-fdarray-pointing-at-nothing", build_cff(gl(simple), top_extra=n5(1) + n5(1) + n5(0) + b"\x0c\x1e" + n5(0x7fffffff) + b"\x0c\x24" + n5(0x7fffffff) + b"\x0c\x25"), "ROS present, FDArray and FDSelect offsets 2^31-1")
    cff_case("cff-charset-format-2-ranges-to-65535", build_cff(gl(simple), top_extra=n5(0x7f) + b"\x0f")[:-1] + b"\x00", "a charset operator whose offset leads into the middle of the file")

    # charstring programs
    cff_case("cff-subr-calls-itself", build_cff(gl(cs(-107, CALLSUBR, ENDCHAR)), lsubrs=[cs(-107, CALLSUBR, RET)]), "a local subroutine that calls itself (bias 107, so -107 is subr 0)")
    cff_case("cff-global-and-local-subrs-call-each-other", build_cff(gl(cs(-107, CALLGSUBR, ENDCHAR)), gsubrs=[cs(-107, CALLSUBR, RET)], lsubrs=[cs(-107, CALLGSUBR, RET)]), "a global subr that calls a local one that calls the global one")
    chain = [cs(-107 + i + 1, CALLSUBR, RET) for i in range(200)] + [cs(RET)]
    cff_case("cff-subr-chain-200-deep", build_cff(gl(cs(-107, CALLSUBR, ENDCHAR)), lsubrs=chain), "a chain of 200 subroutines, each calling the next (past the 10-deep limit of the format)")
    fan = [cs(-106, CALLSUBR, -106, CALLSUBR, RET) if i < 40 else cs(RET) for i in range(41)]
    fan = [cs(*([-107 + i + 1, CALLSUBR] * 2), RET) for i in range(40)] + [cs(RET)]
    cff_case("cff-subr-doubling-40-deep", build_cff(gl(cs(-107, CALLSUBR, ENDCHAR)), lsubrs=fan), "each of 40 subroutines calls the next twice: 2^40 returns")
    cff_case("cff-subr-number-out-of-range", build_cff(gl(cs(30000, CALLSUBR, -30000, CALLGSUBR, ENDCHAR)), lsubrs=[cs(RET)]), "callsubr with 30000 and callgsubr with -30000")
    cff_case("cff-stack-overflow-60000-numbers", build_cff(gl(cs(*([1] * 60000), RMOVETO, ENDCHAR))), "60,000 numbers pushed before one operator (the limit is 48)")
    cff_case("cff-stack-underflow-operators", build_cff(gl(cs(RLINETO, RMOVETO, b"\x0c\x0c", b"\x0c\x1b", b"\x0c\x1c", b"\x0c\x12", ENDCHAR))), "operators that need operands, with an empty stack")
    cff_case("cff-division-by-zero-and-sqrt-negative", build_cff(gl(cs(1, 0, b"\x0c\x0c", -5, b"\x0c\x1a", 0, b"\x0c\x0b", 0, b"\x0c\x0c", ENDCHAR))), "div by zero, sqrt of -5 and abs of 0 then div")
    cff_case("cff-roll-with-huge-counts", build_cff(gl(cs(1, 2, 3, 30000, 30000, b"\x0c\x1e", 3, -30000, b"\x0c\x1e", 0, 0, b"\x0c\x1e", ENDCHAR))), "roll with counts of 30000 and -30000")
    cff_case("cff-index-and-put-get-out-of-range", build_cff(gl(cs(30000, b"\x0c\x1d", -5, b"\x0c\x1d", 1, 99, b"\x0c\x14", 99, b"\x0c\x15", ENDCHAR))), "index, put and get with out-of-range slots")
    cff_case("cff-hintmask-with-1000-stems-and-no-data", build_cff(gl(cs(*([1] * 40), b"\x12", b"\x13", ENDCHAR))), "hintmask after 20 stems with the mask bytes missing")
    cff_case("cff-seac-endchar-with-glyph-codes-out-of-range", build_cff(gl(cs(0, 0, 255 - 100, 255 - 100, ENDCHAR), cs(0, 0, 65, 65, ENDCHAR))), "endchar with four arguments (accented-character form) naming standard codes 155 and 65")
    cff_case("cff-flex-operators-with-short-stacks", build_cff(gl(cs(1, 2, 3, b"\x0c\x23", 1, b"\x0c\x24", 1, 2, 3, 4, 5, b"\x0c\x25", 1, b"\x0c\x22", ENDCHAR))), "flex, hflex, flex1 and hflex1 with too few operands")
    cff_case("cff-blend-with-huge-counts", build_cff(gl(cs(30000, 30000, b"\x10", 1, 1, 1, 1, b"\x10", 0, b"\x10", ENDCHAR))), "blend with counts of 30,000 and a stack that cannot hold them")
    cff_case("cff-charstring-without-endchar-and-a-million-lines", build_cff(gl(cs(*([1, 1, RLINETO] * 1000000)) if False else cs(*([1, 1, RLINETO] * 21000)))), "21,000 line operators with no endchar")
    cff_case("cff-reserved-operators-and-escape-gaps", build_cff(gl(b"\x00\x02\x09\x0f\x10\x11\x17\x0c\xff\x0c\x00\x0c\x2a\x0c\x63" + ENDCHAR)), "reserved single and two-byte operators")
    cff_case("cff-real-number-in-charstring-and-32-bit-fixed", build_cff(gl(b"\xff\x7f\xff\xff\xff\xff\x00\x00\x00\x01" + RMOVETO + b"\xff\x80\x00\x00\x00" + RLINETO + ENDCHAR)), "32-bit 16.16 fixed numbers at both ends of the range")
    cff_case("cff-4000-glyphs-of-1-byte", build_cff([cs(ENDCHAR)] * 4000), "4,000 glyphs, each a single endchar")
    cff_case("cff-glyphs-with-64000-charstrings-sharing-no-data", build_cff([b""] * 20000), "20,000 empty charstrings")
    cff_case("cff-offsize-4-index-with-offsets-2-31", b"\x01\x00\x04\x04" + struct.pack(">HB", 2, 4) + struct.pack(">III", 1, 0x7FFFFFFF, 0xFFFFFFFF) + b"abc", "a four-byte-offset INDEX with offsets 2^31-1 and 2^32-1")

    # ---- Type 1 built byte by byte ------------------------------------------------------------------------------------------------
    def eexec(data: bytes) -> bytes:
        r, out = 55665, bytearray()
        for ch in b"\x01\x02\x03\x04" + data:
            c = ch ^ (r >> 8)
            out.append(c)
            r = ((c + r) * 52845 + 22719) & 0xFFFF
        return bytes(out)

    def csenc(data: bytes, leniv: int = 4) -> bytes:
        r, out = 4330, bytearray()
        for ch in b"\x00" * leniv + data:
            c = ch ^ (r >> 8)
            out.append(c)
            r = ((c + r) * 52845 + 22719) & 0xFFFF
        return bytes(out)

    def t1num(v):
        if -107 <= v <= 107:
            return bytes([v + 139])
        if 108 <= v <= 1131:
            v -= 108
            return bytes([247 + (v >> 8), v & 255])
        if -1131 <= v <= -108:
            v = -v - 108
            return bytes([251 + (v >> 8), v & 255])
        return b"\xff" + struct.pack(">i", v)

    def t1(*parts):
        return b"".join(t1num(x) if isinstance(x, int) else x for x in parts)

    HSBW, T1RET, T1CALL, T1END, T1CLOSE, T1HL, T1RM = b"\x0d", b"\x0b", b"\x0a", b"\x0e", b"\x09", b"\x06", b"\x15"

    def build_t1(chars, subrs=(), leniv=4, subrs_count=None, chars_count=None, rd_len=None, private_extra=b"", head_extra=b"", tail=True, binary_len=None):
        priv = (b"dup /Private 8 dict dup begin\n/RD {string currentfile exch readstring pop} executeonly def\n/ND {noaccess def} executeonly def\n"
                b"/NP {noaccess put} executeonly def\n/BlueValues [] def\n/lenIV %d def\n" % leniv + private_extra)
        n = len(subrs) if subrs_count is None else subrs_count
        priv += b"/Subrs %d array\n" % n
        for i, s in enumerate(subrs):
            e = csenc(s, max(leniv, 0))
            priv += b"dup %d %d RD " % (i, len(e) if rd_len is None else rd_len) + e + b" NP\n"
        priv += b"ND\n"
        m = len(chars) if chars_count is None else chars_count
        priv += b"2 index /CharStrings %d dict dup begin\n" % m
        for nm, c in chars:
            e = csenc(c, max(leniv, 0))
            priv += b"/" + nm + b" %d RD " % (len(e) if rd_len is None else rd_len) + e + b" ND\n"
        priv += b"end end\nreadonly put\nnoaccess put\ndup /FontName get exch definefont pop\nmark currentfile closefile\n"
        clear = (b"%!PS-AdobeFont-1.0: KitFont 1.0\n11 dict begin\n/FontName /KitFont def\n/PaintType 0 def\n/FontType 1 def\n"
                 b"/FontMatrix [0.001 0 0 0.001 0 0] readonly def\n/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\ndup 65 /A put\ndup 66 /B put\ndup 67 /C put\nreadonly def\n"
                 b"/FontBBox {0 0 1000 1000} readonly def\n" + head_extra + b"currentdict end\ncurrentfile eexec\n")
        body = eexec(priv)
        if binary_len is not None:
            body = body[:binary_len]
        return clear + body + (b"\n" + (b"0" * 64 + b"\n") * 8 + b"cleartomark\n" if tail else b"")

    def t1_case(name, data, attack, **kw):
        l1 = data.find(b"eexec") + 6
        add(name, font_pdf("t1", data), attack, [ISO_T1])

    g = lambda *body: (b"A", t1(0, 500, HSBW, *body, T1END))
    chars = [(b".notdef", t1(0, 500, HSBW, T1END)), (b"A", t1(0, 500, HSBW, 100, 100, T1RM, 200, T1HL, T1CLOSE, T1END)), (b"B", t1(0, 500, HSBW, T1END)), (b"C", t1(0, 500, HSBW, T1END))]
    t1_case("type1-built-control", build_t1(chars), "a minimal Type 1 font built here: the control")
    t1_case("type1-subr-calls-itself", build_t1([(b".notdef", t1(0, 500, HSBW, 0, T1CALL, T1END))] + chars[1:], subrs=[t1(0, T1CALL, T1RET)]), "subroutine 0 calls subroutine 0")
    t1_case("type1-subr-chain-3000-deep", build_t1([(b".notdef", t1(0, 500, HSBW, 0, T1CALL, T1END))] + chars[1:], subrs=[t1(i + 1, T1CALL, T1RET) for i in range(3000)] + [t1(T1RET)]), "3,000 subroutines each calling the next")
    t1_case("type1-subr-doubling-40-deep", build_t1([(b".notdef", t1(0, 500, HSBW, 0, T1CALL, T1END))] + chars[1:], subrs=[t1(i + 1, T1CALL, i + 1, T1CALL, T1RET) for i in range(40)] + [t1(T1RET)]), "each of 40 subroutines calls the next twice")
    t1_case("type1-subr-index-out-of-range", build_t1([(b".notdef", t1(0, 500, HSBW, 30000, T1CALL, -5, T1CALL, T1END))] + chars[1:], subrs=[t1(T1RET)]), "callsubr with 30000 and -5")
    t1_case("type1-division-by-zero-and-stack-underflow", build_t1([(b".notdef", t1(0, 500, HSBW, 1, 0, b"\x0c\x0c", b"\x0c\x0c", T1HL, T1RM, b"\x0c\x11", T1END))] + chars[1:]), "div by zero, div on an empty stack, and `pop` with nothing from a PostScript procedure")
    t1_case("type1-stack-overflow-3000-numbers", build_t1([(b".notdef", t1(0, 500, HSBW, *([7] * 3000), T1RM, T1END))] + chars[1:]), "3,000 numbers before an operator (the limit is 24)")
    t1_case("type1-callothersubr-with-huge-argument-counts", build_t1([(b".notdef", t1(0, 500, HSBW, 1, 2147483647, 3, b"\x0c\x10", 1, 99, 0, b"\x0c\x10", b"\x0c\x11", b"\x0c\x11", 0, 30000, 12, b"\x0c\x10", T1END))] + chars[1:]), "callothersubr with an argument count of 2^31-1, subr 99 and 30,000")
    t1_case("type1-flex-sequence-never-finished", build_t1([(b".notdef", t1(0, 500, HSBW, 1, 1, 0, b"\x0c\x10", *([1, 1, T1RM, 2, 0, b"\x0c\x10"] * 10000), T1END))] + chars[1:]), "a flex sequence that begins and then makes 10,000 more moves without ending")
    t1_case("type1-seac-with-itself-as-base-and-accent", build_t1([(b".notdef", t1(0, 500, HSBW, 0, 0, 0, 65, 65, b"\x0c\x06", T1END)), (b"A", t1(0, 500, HSBW, 0, 0, 0, 65, 65, b"\x0c\x06", T1END))] + chars[2:]), "seac whose base and accent are the glyph that contains the seac")
    t1_case("type1-seac-with-codes-out-of-range", build_t1([(b".notdef", t1(0, 500, HSBW, 0, 0, 0, 1000, -5, b"\x0c\x06", T1END))] + chars[1:]), "seac with character codes 1000 and -5")
    t1_case("type1-sbw-and-setcurrentpoint-extremes", build_t1([(b".notdef", t1(2147483647, -2147483647, 1000, 0, b"\x0c\x07", 2147483647, 2147483647, b"\x0c\x21", 2147483647, T1HL, T1END))] + chars[1:]), "32-bit extremes in sbw, setcurrentpoint and hlineto")
    t1_case("type1-charstring-of-300000-lines", build_t1([(b".notdef", t1(0, 500, HSBW, *([1, T1HL] * 140000), T1END))] + chars[1:]), "280,000 operators in one charstring and no closepath")
    t1_case("type1-len-iv-negative", build_t1(chars, leniv=-1), "/lenIV -1 (a cleartext charstring)")
    t1_case("type1-len-iv-1000000", build_t1(chars, private_extra=b"/lenIV 1000000 def\n"), "/lenIV 1000000 after the real one")
    t1_case("type1-subrs-count-2-31", build_t1(chars, subrs=[t1(T1RET)], subrs_count=2147483647), "/Subrs 2147483647 array over one subroutine")
    t1_case("type1-charstrings-count-2-31", build_t1(chars, chars_count=2147483647), "/CharStrings 2147483647 dict over four glyphs")
    t1_case("type1-rd-length-2-31", build_t1(chars, rd_len=2147483647), "every RD length is 2^31-1")
    t1_case("type1-rd-length-negative", build_t1(chars, rd_len=-5), "every RD length is -5")
    t1_case("type1-eexec-section-cut-in-the-middle-of-a-charstring", build_t1(chars, binary_len=420, tail=False), "the eexec section cut after 420 bytes with no trailer")
    t1_case("type1-eexec-key-wrong", b"%!PS-AdobeFont-1.0: X\ncurrentfile eexec\n" + bytes((i * 7 + 3) % 256 for i in range(3000)), "an eexec section of 3,000 bytes that does not decrypt to anything")
    t1_case("type1-encoding-array-with-100000-puts", build_t1(chars, head_extra=b"".join(b"dup %d /A%d put\n" % (i % 256, i) for i in range(20000))), "20,000 `dup n /name put` lines in the clear-text part")
    t1_case("type1-font-matrix-zero-and-bbox-huge", build_t1(chars, head_extra=b"/FontMatrix [0 0 0 0 0 0] def /FontBBox {1e30 -1e30 1e30 1e30} def /FontMatrix [1e30 0 0 1e-30 0 0] def\n"), "a zero font matrix, then 1e30 and 1e-30 matrices")
    t1_case("type1-clear-text-with-a-million-token-characters", b"%!PS-AdobeFont-1.0: X\n" + b"/" + b"a" * 300000 + b" 1 def\n" + b"(" * 20000 + b"currentfile eexec\n" + bytes(300), "a 300,000-character name and 20,000 open parentheses before eexec")
    t1_case("type1-procedure-nesting-100000-deep", b"%!PS-AdobeFont-1.0: X\n/Encoding " + b"{" * 100000 + b"\ncurrentfile eexec\n" + bytes(300), "100,000 nested procedure braces in the font header")
    pfb = lambda t, body: b"\x80" + bytes([t]) + struct.pack("<I", len(body)) + body
    t1_case("type1-pfb-segment-length-4-billion", b"\x80\x01\xff\xff\xff\xff%!PS-AdobeFont-1.0\ncurrentfile eexec\n" + bytes(400), "a PFB segment header with length 2^32-1")
    t1_case("type1-pfb-segments-of-length-zero-100000-times", (b"\x80\x01\x00\x00\x00\x00" * 100000) + b"\x80\x03", "100,000 empty PFB segments")

    # ---- CMaps -----------------------------------------------------------------------------------------------------------------
    head = b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo 3 dict dup begin /Registry (Adobe) def /Ordering (UCS) def /Supplement 0 def end def /CMapName /Kit def /CMapType 2 def\n"
    foot = b"endcmap CMapName currentdict /CMap defineresource pop end end\n"
    bodies = {
        "codespace-range-of-4-bytes-full": b"1 begincodespacerange <00000000> <ffffffff> endcodespacerange 1 begincidrange <00000000> <ffffffff> 0 endcidrange",
        "cid-range-over-the-whole-2-byte-space-1000-times": b"1 begincodespacerange <0000> <ffff> endcodespacerange 1000 begincidrange " + b"<0000> <ffff> 0\n" * 1000 + b"endcidrange",
        "bf-range-4-billion-wide": b"1 begincodespacerange <00000000> <ffffffff> endcodespacerange 1 beginbfrange <00000000> <ffffffff> <0041> endbfrange",
        "bf-range-with-an-array-of-70000-strings": b"1 begincodespacerange <0000> <ffff> endcodespacerange 1 beginbfrange <0000> <ffff> [" + b"<0041> " * 70000 + b"] endbfrange",
        "bf-char-destination-of-100000-bytes": b"1 begincodespacerange <00> <ff> endcodespacerange 1 beginbfchar <41> <" + b"0041" * 100000 + b"> endbfchar",
        "bf-char-destination-with-lone-surrogates": b"1 begincodespacerange <00> <ff> endcodespacerange 3 beginbfchar <41> <d800> <42> <dc00d800> <43> <d800dc> endbfchar",
        "codespace-with-100000-ranges": b"100000 begincodespacerange " + b"<00> <ff> " * 100000 + b"endcodespacerange",
        "codespace-with-nine-byte-codes": b"2 begincodespacerange <000000000000000000> <ffffffffffffffffff> <> <> endcodespacerange 1 begincidrange <000000000000000000> <ffffffffffffffffff> 0 endcidrange",
        "counts-larger-than-the-data": b"2147483647 begincodespacerange <00> <ff> endcodespacerange 2147483647 begincidrange <00> <ff> 0 endcidrange 2147483647 beginbfchar <41> <0041> endbfchar",
        "negative-and-non-numeric-counts": b"-5 begincodespacerange <00> <ff> endcodespacerange abc begincidrange <00> <ff> 0 endcidrange 1e30 beginbfchar <41> <0041> endbfchar",
        "cid-range-with-cid-4-billion": b"1 begincodespacerange <0000> <ffff> endcodespacerange 2 begincidrange <0000> <ffff> 4294967295 <0000> <0001> -5 endcidrange",
        "unterminated-sections": b"1 begincodespacerange <00> <ff> 100 begincidrange <00> <ff> 0 beginbfrange <00",
        "operators-in-the-wrong-places": b"endcodespacerange endcidrange endbfchar begincidchar begincidchar <00> 1 beginnotdefrange <00> <ff> 1 endnotdefrange 1 beginnotdefchar <00> 1 endnotdefchar usecmap def def def",
        "usecmap-of-unknown-and-long-names": b"/" + b"N" * 100000 + b" usecmap /Identity-H usecmap /Identity-V usecmap /Identity-H usecmap",
        "dictionary-and-array-nesting-in-the-cmap": b"[" * 100000 + b"] " + b"<<" * 50000 + b" 1 begincodespacerange <00> <ff> endcodespacerange",
        "binary-and-nul-bytes": bytes(range(256)) * 40,
        "wmode-and-name-nonsense": b"/WMode 99 def /WMode -1 def /CMapName 1 def /CMapType (x) def /Registry [1 2] def /Supplement 1e999 def 1 begincodespacerange <00> <ff> endcodespacerange",
        "notdef-ranges-over-everything": b"1 begincodespacerange <0000> <ffff> endcodespacerange 100000 beginnotdefrange " + b"<0000> <ffff> 1\n" * 100000 + b"endnotdefrange",
    }
    for name, body in bodies.items():
        cmap = head + body + b"\n" + foot
        p = skeleton(font=False, content=b"BT /F0 12 Tf 20 700 Td <00410042004300440000ff> Tj ET")
        p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding 12 0 R/DescendantFonts[11 0 R]>>")
        p.add(11, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(UCS)/Supplement 0>>/DW 500>>")
        p.stream(12, b"/Type/CMap/CMapName/Kit/CIDSystemInfo<</Registry(Adobe)/Ordering(UCS)/Supplement 0>>", cmap, z=True)
        p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F0 10 0 R>>>>>>")
        add(f"cmap-as-encoding-{name}", p.build(), f"an embedded character-code map used as a Type 0 /Encoding: {name.replace('-', ' ')}", [ISO_CM])
        p = skeleton(font=False, content=b"BT /F0 12 Tf 20 700 Td <00410042004300440000ff> Tj ET")
        p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding/Identity-H/DescendantFonts[11 0 R]/ToUnicode 12 0 R>>")
        p.add(11, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(UCS)/Supplement 0>>/DW 500>>")
        p.stream(12, b"", cmap, z=True)
        p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F0 10 0 R>>>>>>")
        add(f"cmap-as-tounicode-{name}", p.build(), f"the same map used as a /ToUnicode CMap: {name.replace('-', ' ')}", [ISO_CM])
    return out
