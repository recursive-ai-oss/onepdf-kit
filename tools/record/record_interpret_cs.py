"""Colour spaces (ISO 32000-2 8.6) as the display-list format prints a colour: components in a final space."""

from __future__ import annotations

from record_interpret_fn import Function, clip, num_list
from record_interpret_pdf import Name, Pdf, Ref, Stream, decode_stream


def fnv64(data: bytes) -> str:
    h = 0xcbf29ce484222325
    for b in data:
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def fmt(x: float) -> str:
    from record_interpret_core import fmt as f
    return f(x)


DEVICE = {"DeviceGray": "gray", "G": "gray", "DeviceRGB": "rgb", "RGB": "rgb", "DeviceCMYK": "cmyk", "CMYK": "cmyk",
          "CalGray": "calgray", "CalRGB": "calrgb"}
DEFAULTS = {"gray": "DefaultGray", "rgb": "DefaultRGB", "cmyk": "DefaultCMYK"}
NCOMP = {"gray": 1, "rgb": 3, "cmyk": 4, "calgray": 1, "calrgb": 3, "lab": 3}


class CS:
    def __init__(self, pdf: Pdf, obj, res: dict | None, depth: int = 0) -> None:
        self.pdf = pdf
        self.kind = "gray"
        self.n = 1
        self.base: CS | None = None
        self.name = ""
        o = pdf.res(obj)
        if isinstance(o, Name):
            if o in DEVICE and o not in ("CalGray", "CalRGB"):
                self.kind = DEVICE[o]
                # 8.6.5.6: a Default* entry of the resources replaces the device space it is named for, when its component count agrees.
                dflt = pdf.res((pdf.res((res or {}).get("ColorSpace")) or {}).get(DEFAULTS[self.kind]))
                if isinstance(dflt, list) and depth < 8:
                    c = CS(pdf, dflt, res, depth + 1)
                    if c.n == NCOMP[self.kind] and c.kind not in ("pattern", "indexed"):
                        self.__dict__.update(c.__dict__)
                        return
            elif o == "Pattern":
                self.kind = "pattern"
            else:
                cso = pdf.res((pdf.res((res or {}).get("ColorSpace")) or {}).get(str(o)))
                if cso is None or depth > 8:
                    self.kind = "gray"
                else:
                    c = CS(pdf, cso, res, depth + 1)
                    self.__dict__.update(c.__dict__)
                    return
            self.n = NCOMP.get(self.kind, 0)
            return
        if not isinstance(o, list) or not o:
            return
        fam = str(pdf.res(o[0]))
        if fam in ("DeviceGray", "DeviceRGB", "DeviceCMYK", "G", "RGB", "CMYK"):
            self.kind = DEVICE[fam]
            self.n = NCOMP[self.kind]
        elif fam in ("CalGray", "CalRGB"):
            self.kind = DEVICE[fam]
            self.n = NCOMP[self.kind]
        elif fam == "Lab":
            self.kind = "lab"
            self.n = 3
            d = pdf.res(o[1]) if len(o) > 1 else {}
            self.range = num_list(pdf, d.get("Range")) or [-100.0, 100.0, -100.0, 100.0]
        elif fam == "ICCBased":
            s = pdf.res(o[1])
            self.kind = "icc"
            d = s.d if isinstance(s, Stream) else {}
            self.n = int(pdf.res(d.get("N", 3)))
            self.profile = decode_stream(pdf, s)[0] if isinstance(s, Stream) else b""
            self.range = num_list(pdf, d.get("Range")) or [v for _ in range(self.n) for v in (0.0, 1.0)]
            if not _valid_icc(self.profile, self.n):
                # Table 66: an unusable profile is replaced by /Alternate when it has N components, else by the device space of N.
                alt = CS(pdf, d.get("Alternate"), res, depth + 1) if d.get("Alternate") is not None and depth < 8 else None
                if alt is not None and alt.n == self.n and alt.kind not in ("pattern", "indexed", "icc"):
                    self.__dict__.update(alt.__dict__)
                    return
                self.kind = {1: "gray", 3: "rgb", 4: "cmyk"}.get(self.n, "gray")
        elif fam in ("Indexed", "I"):
            self.kind = "indexed"
            self.n = 1
            self.base = CS(pdf, o[1], res, depth + 1)
            self.hival = int(pdf.res(o[2]))
            t = pdf.res(o[3])
            self.table = decode_stream(pdf, t)[0] if isinstance(t, Stream) else (t or b"")
        elif fam in ("Separation", "DeviceN"):
            self.kind = "sep" if fam == "Separation" else "devn"
            names = pdf.res(o[1])
            self.colorants = [str(pdf.res(x)) for x in names] if isinstance(names, list) else [str(names)]
            self.n = len(self.colorants)
            self.base = CS(pdf, o[2], res, depth + 1)
            self.fn = Function(pdf, o[3])
        elif fam == "Pattern":
            self.kind = "pattern"
            self.base = CS(pdf, o[1], res, depth + 1) if len(o) > 1 else None
            self.n = self.base.n if self.base else 0

    def initial(self) -> list[float]:
        if self.kind == "cmyk":
            return [0.0, 0.0, 0.0, 1.0]
        if self.kind in ("sep", "devn"):
            return [1.0] * self.n
        if self.kind == "lab":
            r = self.range
            return [0.0, clip(0.0, r[0], r[1]), clip(0.0, r[2], r[3])]
        if self.kind == "icc":
            return [clip(0.0, self.range[2 * i], self.range[2 * i + 1]) for i in range(self.n)]
        return [0.0] * max(self.n, 0)

    def text(self, comps: list[float]) -> str:
        """The colour in the final space, as printed."""
        c = list(comps) + [0.0] * (self.n - len(comps))
        k = self.kind
        if k in ("gray", "rgb", "cmyk", "calgray", "calrgb"):
            v = [clip(x, 0.0, 1.0) for x in c[:self.n]]
            return f"{k}(" + " ".join(fmt(x) for x in v) + ")"
        if k == "lab":
            r = self.range
            v = [clip(c[0], 0.0, 100.0), clip(c[1], r[0], r[1]), clip(c[2], r[2], r[3])]
            return "lab(" + " ".join(fmt(x) for x in v) + ")"
        if k == "icc":
            v = [clip(c[i], self.range[2 * i], self.range[2 * i + 1]) for i in range(self.n)]
            return f"icc{self.n}:{len(self.profile)}:{fnv64(self.profile)}(" + " ".join(fmt(x) for x in v) + ")"
        if k == "indexed":
            i = int(clip(round(c[0]), 0, self.hival))
            n = self.base.n
            row = self.table[i * n:(i + 1) * n]
            row = row + b"\x00" * (n - len(row))
            return self.base.text(self.base_from_bytes(list(row)))
        if k in ("sep", "devn"):
            return self.base.text(self.fn([clip(x, 0.0, 1.0) for x in c[:self.n]]))
        return ""

    def base_from_bytes(self, row: list[int]) -> list[float]:
        b = self.base
        if b.kind == "lab":
            r = b.range
            return [row[0] / 255 * 100, r[0] + row[1] / 255 * (r[1] - r[0]), r[2] + row[2] / 255 * (r[3] - r[2])]
        return [x / 255 for x in row]


def _valid_icc(p: bytes, n: int) -> bool:
    """A profile whose header states its size, the 'acsp' signature and a colour space of n components."""
    if len(p) < 132 or p[36:40] != b"acsp":
        return False
    if int.from_bytes(p[0:4], "big") != len(p):
        return False
    space = p[16:20]
    return {b"GRAY": 1, b"RGB ": 3, b"CMYK": 4, b"Lab ": 3}.get(space) == n


def _text_name(self) -> str:
    """The final space's name as the shading record prints it."""
    if self.kind in ("indexed",):
        return self.base.text_name()
    if self.kind in ("sep", "devn"):
        return self.base.text_name()
    if self.kind == "icc":
        return f"icc{self.n}"
    return self.kind


def _text_comps(self, comps) -> str:
    t = self.text(comps)
    return t[t.index("(") + 1:-1] if "(" in t else ""


CS.text_name = _text_name
CS.text_comps = _text_comps
