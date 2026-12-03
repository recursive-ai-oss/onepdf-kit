"""Form fixtures: a one-page document with an AcroForm whose fields the generator chooses one by one."""

from __future__ import annotations

from .editpdf import Pdf


def pstr(s: str) -> str:
    """A PDF text string: a literal for ASCII, UTF-16BE with a byte-order mark otherwise (ISO 32000-2 7.9.2.2)."""
    if all(32 <= ord(c) < 127 for c in s):
        return "(" + s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"
    return "<" + (b"\xfe\xff" + s.encode("utf-16-be")).hex().upper() + ">"


def nums(xs) -> str:
    return "[" + " ".join(f"{x:g}" for x in xs) + "]"


# Field flag bits (ISO 32000-2 Tables 226, 228, 230, 231): bit n is 1 << (n - 1).
RO, REQ = 1, 2
MULTILINE, PASSWORD, FILE_SELECT, NO_SPELL, NO_SCROLL, COMB, RICH = 1 << 12, 1 << 13, 1 << 20, 1 << 22, 1 << 23, 1 << 24, 1 << 25
NO_TOGGLE, RADIO, PUSH, RADIOS_UNISON = 1 << 14, 1 << 15, 1 << 16, 1 << 25
COMBO, EDIT, SORT, MULTISEL, COMMIT = 1 << 17, 1 << 18, 1 << 19, 1 << 21, 1 << 26


class FormDoc:
    def __init__(self, pages: int = 1, size=(300, 400), need: bool | None = None, da: str | None = "/Helv 12 Tf 0 g",
                 acro_extra: str = "", content: list[str] | None = None, page_extra: str = ""):
        self.p = Pdf()
        self.catalog, self.pages_obj, self.font = self.p.reserve(), self.p.reserve(), self.p.reserve()
        self.size, self.need, self.da, self.acro_extra, self.page_extra = size, need, da, acro_extra, page_extra
        self.page_nums, self.content_nums, self.annots = [], [], []
        for i in range(pages):
            pg = self.p.reserve()
            text = (content[i] if content else f"BT /F1 12 Tf 20 {size[1] - 30} Td (Static page text {i + 1}) Tj ET")
            c = self.p.stream("", text)
            self.page_nums.append(pg)
            self.content_nums.append(c)
            self.annots.append([])
        self.top: list[int] = []
        self.kids: dict[int, list[int]] = {}
        self.group_body: dict[int, str] = {}
        self.catalog_extra = ""

    # -- building blocks ------------------------------------------------------------------------------
    def widget(self, rect, page: int = 0, flags: int = 4) -> str:
        return f"/Type /Annot /Subtype /Widget /Rect {nums(rect)} /P {self.page_nums[page]} 0 R /F {flags}"

    def ap_stream(self, rect, content: str, extra: str = "") -> int:
        w, h = abs(rect[2] - rect[0]), abs(rect[3] - rect[1])
        return self.p.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 {w:g} {h:g}] /Resources << /Font << /Helv {self.font} 0 R >> >> {extra}", content)

    def _register(self, n: int, parent: int | None, page: int, widget: bool = True) -> int:
        if parent is None:
            self.top.append(n)
        else:
            self.kids[parent].append(n)
        if widget:
            self.annots[page].append(n)
        return n

    def group(self, name: str, parent: int | None = None, extra: str = "") -> int:
        """A non-terminal field; fields made with `parent=` become its kids."""
        n = self.p.reserve()
        self.kids[n] = []
        self.group_body[n] = f"/T {pstr(name)} {extra}" + (f" /Parent {parent} 0 R" if parent is not None else "")
        return self._register(n, parent, 0, widget=False)

    def _field(self, ft: str, name: str, rect, ff: int, extra: str, parent, page, ap: str = "", flags: int = 4) -> int:
        n = self.p.reserve()
        body = f"<< /FT /{ft} /T {pstr(name)}" + (f" /Ff {ff}" if ff else "") + f" {self.widget(rect, page, flags)} {extra} {ap}"
        if parent is not None:
            body += f" /Parent {parent} 0 R"
        self.p.set(n, body + " >>")
        return self._register(n, parent, page)

    # -- fields ---------------------------------------------------------------------------------------
    def text(self, name, rect, *, ff=0, maxlen=None, v=None, dv=None, extra="", ap_text=None, parent=None, page=0, da=None, mk=None, flags=4) -> int:
        e = extra
        if maxlen is not None:
            e += f" /MaxLen {maxlen}"
        if v is not None:
            e += f" /V {pstr(v)}"
        if dv is not None:
            e += f" /DV {pstr(dv)}"
        if da is not None:
            e += f" /DA {pstr(da)}"
        if mk is not None:
            e += f" /MK << {mk} >>"
        ap = ""
        if ap_text is not None:
            s = self.ap_stream(rect, f"/Tx BMC q BT /Helv 12 Tf 2 4 Td {pstr(ap_text)} Tj ET Q EMC")
            ap = f"/AP << /N {s} 0 R >>"
        return self._field("Tx", name, rect, ff, e, parent, page, ap, flags)

    def annot(self, body: str, page: int = 0) -> int:
        """Any annotation dictionary, written as given (the page's `/Annots` lists it)."""
        n = self.p.add(body)
        self.annots[page].append(n)
        return n

    def check(self, name, rect, *, on="Yes", checked=False, ff=0, ap=True, extra="", parent=None, page=0) -> int:
        w, h = abs(rect[2] - rect[0]), abs(rect[3] - rect[1])
        state = on if checked else "Off"
        e = f"/V /{state} /AS /{state} {extra}"
        apd = ""
        if ap:
            yes = self.ap_stream(rect, f"q 0 g 1 1 {w - 2:g} {h - 2:g} re S 2 2 m {w - 2:g} {h - 2:g} l S Q")
            off = self.ap_stream(rect, f"q 0 g 1 1 {w - 2:g} {h - 2:g} re S Q")
            apd = f"/AP << /N << /{on} {yes} 0 R /Off {off} 0 R >> >>"
        else:
            e = f"/V /{state} /AS /{state} {extra}" if checked else extra
        return self._field("Btn", name, rect, ff, e, parent, page, apd)

    def radio(self, name, rects, states, *, ff=RADIO, opt=None, selected=None, extra="", parent=None, page=0, unison=False) -> int:
        """A radio group: a parent field with one widget kid per state. With `opt` the states are indices."""
        n = self.p.reserve()
        self.kids[n] = []
        e = f"/FT /Btn /T {pstr(name)} /Ff {ff | (RADIOS_UNISON if unison else 0)} {extra}"
        if opt is not None:
            e += " /Opt [" + " ".join(pstr(o) for o in opt) + "]"
        if selected is not None:
            e += f" /V /{selected}"
        self.group_body[n] = e + (f" /Parent {parent} 0 R" if parent is not None else "")
        self._register(n, parent, page, widget=False)
        for rect, st in zip(rects, states):
            w, h = abs(rect[2] - rect[0]), abs(rect[3] - rect[1])
            on = self.ap_stream(rect, f"q 0 g 1 1 {w - 2:g} {h - 2:g} re S 3 3 {w - 6:g} {h - 6:g} re f Q")
            off = self.ap_stream(rect, f"q 0 g 1 1 {w - 2:g} {h - 2:g} re S Q")
            k = self.p.reserve()
            state = f"/{st}" if st == selected else "/Off"
            self.p.set(k, f"<< {self.widget(rect, page)} /Parent {n} 0 R /AS {state} /AP << /N << /{st} {on} 0 R /Off {off} 0 R >> >> >>")
            self.kids[n].append(k)
            self.annots[page].append(k)
        return n

    def choice(self, name, rect, opts, *, combo=True, ff=0, v=None, extra="", parent=None, page=0, multi=False, ap_text=None) -> int:
        """`opts` are strings or (export, display) pairs."""
        o = " ".join(pstr(x) if isinstance(x, str) else f"[{pstr(x[0])} {pstr(x[1])}]" for x in opts)
        flags = ff | (COMBO if combo else 0) | (MULTISEL if multi else 0)
        e = f"/Opt [{o}] {extra}"
        if v is not None:
            e += " /V " + (("[" + " ".join(pstr(x) for x in v) + "]") if isinstance(v, list) else pstr(v))
        ap = ""
        if ap_text is not None:
            s = self.ap_stream(rect, f"/Tx BMC q BT /Helv 12 Tf 2 4 Td {pstr(ap_text)} Tj ET Q EMC")
            ap = f"/AP << /N {s} 0 R >>"
        return self._field("Ch", name, rect, flags, e, parent, page, ap)

    def push(self, name, rect, caption="Go", *, extra="", parent=None, page=0, ap=False) -> int:
        e = f"/MK << /CA {pstr(caption)} /BG [0.8 0.8 0.8] >> {extra}"
        apd = ""
        if ap:
            s = self.ap_stream(rect, "q 0.8 g 0 0 50 20 re f Q")
            apd = f"/AP << /N {s} 0 R >>"
        return self._field("Btn", name, rect, PUSH, e, parent, page, apd)

    def sig(self, name, rect, *, signed=False, parent=None, page=0) -> int:
        e = ""
        if signed:
            e = ("/V << /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /ByteRange [0 0 0 0] "
                 "/Contents <00> /Name (Signer) >>")
        return self._field("Sig", name, rect, 0, e, parent, page)

    # -- finishing ------------------------------------------------------------------------------------
    def finish(self) -> bytes:
        p = self.p
        p.set(self.font, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        for n, kids in self.kids.items():
            if n not in p.objs:
                body = self.group_body[n]
                if kids:
                    body += " /Kids [" + " ".join(f"{k} 0 R" for k in kids) + "]"
                p.set(n, f"<< {body} >>")
        kids_pages = " ".join(f"{n} 0 R" for n in self.page_nums)
        p.set(self.pages_obj, f"<< /Type /Pages /Kids [{kids_pages}] /Count {len(self.page_nums)} >>")
        for i, pg in enumerate(self.page_nums):
            annots = f" /Annots [{' '.join(f'{a} 0 R' for a in self.annots[i])}]" if self.annots[i] else ""
            p.set(pg, f"<< /Type /Page /Parent {self.pages_obj} 0 R /MediaBox {nums([0, 0, *self.size])} /Contents {self.content_nums[i]} 0 R "
                      f"/Resources << /Font << /F1 {self.font} 0 R >> >>{annots} {self.page_extra} >>")
        af = f"/Fields [{' '.join(f'{n} 0 R' for n in self.top)}] /DR << /Font << /Helv {self.font} 0 R >> >>"
        if self.da:
            af += f" /DA {pstr(self.da)}"
        if self.need is not None:
            af += f" /NeedAppearances {'true' if self.need else 'false'}"
        af += " " + self.acro_extra
        acro = f" /AcroForm << {af} >>" if self.top or self.acro_extra else ""
        p.set(self.catalog, f"<< /Type /Catalog /Pages {self.pages_obj} 0 R{acro} {self.catalog_extra} >>")
        return p.finish(self.catalog)
