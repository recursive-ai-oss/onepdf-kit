"""A small writer of tagged and untagged PDFs for the `pdfua`, `tagging` and `structure` suites.

Every byte is chosen here. Text is set in a monospaced embedded TrueType font (every advance is 600 units), so the
position of every glyph, and with it the blocks, lines and cells a text extraction must find, follow from the
construction. Structure elements are a small model (type, kids, properties) written as StructElem dictionaries, so a
case can say exactly which element holds which marked content, and `finish(tweak=...)` can damage the result on purpose.
"""

from __future__ import annotations

from .extract_pdf import Name, Pdf, Raw, Ref, pt, utf16
from .extract_ttf import build_ttf

SIZE = 12.0
PITCH = 14.4          # lines closer than this stay in one block
BLOCK_GAP = 30.0      # extra space that starts a new block
ADVANCE = 0.6 * SIZE  # width of one glyph at SIZE
CHARS = [chr(c) for c in range(32, 127)] + ["\u2022"]
_FONT = build_ttf(CHARS, advance=600)


def encode(s: str) -> bytes:
    return s.encode("cp1252")


def lit(s: str) -> bytes:
    b = encode(s)
    return b"(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def xmp(title: str | None, ua: int = 1, extra_ns: str = "", extra: str = "") -> bytes:
    t = f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>' if title else ""
    rev = '<pdfuaid:rev>2024</pdfuaid:rev>' if ua == 2 else ""
    body = f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdfuaid="http://www.aiim.org/pdfua/ns/id/"{extra_ns}>{t}<pdfuaid:part>{ua}</pdfuaid:part>{rev}{extra}</rdf:Description></rdf:RDF></x:xmpmeta>
<?xpacket end="w"?>"""
    return body.encode("utf-8")


LEGACY_TYPES = {"TOC", "TOCI", "Reference", "Art", "BlockQuote", "Code", "Index", "Quote", "BibEntry", "Private"}


class Elem:
    def __init__(self, doc, type_: str, parent, props: dict):
        self.doc, self.type, self.parent, self.props = doc, type_, parent, dict(props)
        self.kids: list = []
        self.page: int | None = props.pop("page", None)
        self.ref: int = doc.pdf.reserve()
        self.style = props.pop("style", None)      # None, "int" (integer MCIDs) or "mcr" (MCR dictionaries)
        self.dict_hook = props.pop("hook", None)

    def add(self, type_: str, **props) -> "Elem":
        e = Elem(self.doc, type_, self, props)
        self.kids.append(e)
        return e

    def content_pages(self) -> set:
        return {k[1] for k in self.kids if isinstance(k, tuple) and k[0] in ("mc", "mcs")}


class Page:
    def __init__(self, doc, index: int, size=(612, 792)):
        self.doc, self.index, self.size = doc, index, size
        self.ops: list[str] = []
        self.y = size[1] - 72.0
        self.mcid = 0
        self.annots: list[int] = []
        self.xobjects: dict[str, int] = {}
        self.extra: dict = {}
        self.resources: dict[str, dict] = {}     # more resource categories (patterns, graphics states, fonts) by name
        self.struct_key: int | None = None
        self.mc_owner: dict[int, Elem] = {}     # MCID -> element
        self.share_contents_with: int | None = None   # use another page's content stream object

    # -- cursor ------------------------------------------------------------------------------------------
    def gap(self, extra: float = BLOCK_GAP) -> "Page":
        self.y -= extra
        return self

    def _wrap(self, body: str, owner, tag: str | None = None) -> str:
        if owner is None:
            return body
        if owner == "artifact" or (isinstance(owner, tuple) and owner[0] == "artifact"):
            sub = owner[1] if isinstance(owner, tuple) else None
            if sub:
                return f"/Artifact <</Type /Pagination /Subtype /{sub}>> BDC\n{body}\nEMC"
            return f"/Artifact BMC\n{body}\nEMC"
        if owner == "span":
            return f"/Span BMC\n{body}\nEMC"
        mcid = self.mcid
        self.mcid += 1
        self.mc_owner[mcid] = owner
        owner.kids.append(("mc", self.index, mcid))
        if owner.page is None:
            owner.page = self.index
        t = tag or owner.type
        return f"/{t} <</MCID {mcid}>> BDC\n{body}\nEMC"

    # -- drawing -----------------------------------------------------------------------------------------
    def text_at(self, x: float, y: float, s: str, owner=None, tag: str | None = None, raw_tj: bytes | None = None) -> "Page":
        show = raw_tj if raw_tj is not None else lit(s).decode("latin-1")
        if isinstance(show, bytes):
            show = show.decode("latin-1")
        body = f"BT /F1 {SIZE:g} Tf {x:g} {y:g} Td {show} Tj ET"
        self.ops.append(self._wrap(body, owner, tag))
        return self

    def line(self, s: str, owner=None, x: float = 72.0, tag: str | None = None) -> "Page":
        self.text_at(x, self.y, s, owner, tag)
        self.y -= PITCH
        return self

    def cells(self, texts: list[str], owners: list, x0: float = 72.0, step: float = 130.0) -> "Page":
        """One table row: every cell is its own text object, `step` apart, so extraction finds a wide gap between cells."""
        for k, (s, o) in enumerate(zip(texts, owners)):
            self.text_at(x0 + k * step, self.y, s, o)
        self.y -= PITCH
        return self

    def words_line(self, words: list[str], owners: list, x: float = 72.0) -> "Page":
        """A line whose words are separate show operators, each with its own owner."""
        for w_, o in zip(words, owners):
            self.text_at(x, self.y, w_, o)
            x += (len(w_) + 1) * ADVANCE
        self.y -= PITCH
        return self

    def rect(self, x: float, y: float, w: float, h: float, owner=None, fill: str = "0.6 g") -> "Page":
        body = f"{fill} {x:g} {y:g} {w:g} {h:g} re f"
        self.ops.append(self._wrap(body, owner, "Figure"))
        return self

    def raw(self, ops: str) -> "Page":
        self.ops.append(ops)
        return self

    def link(self, rect, uri: str, owner: Elem | None = None, contents: str | None = None, subtype: str = "Link", extra: dict | None = None) -> int:
        d = {"Type": Name("Annot"), "Subtype": Name(subtype), "Rect": list(rect), "Border": [0, 0, 0], "F": 4}
        if subtype == "Link":
            d["A"] = {"S": Name("URI"), "URI": Raw(lit(uri))}
        if contents is not None:
            d["Contents"] = Raw(lit(contents))
        d.update(extra or {})
        n = self.doc.pdf.reserve()
        self.doc.annot_dicts[n] = d
        self.annots.append(n)
        if owner is not None:
            key = self.doc.next_key()
            d["StructParent"] = key
            self.doc.annot_keys[key] = owner
            owner.kids.append(("objr", n, self.index))
            if owner.page is None:
                owner.page = self.index
        return n

    def use_form(self, name: str, ops: str, owner=None) -> "Page":
        self.xobjects[name] = self.doc.form(ops)
        self.ops.append(self._wrap(f"/{name} Do", owner))
        return self


class TaggedDoc:
    """`ua`: 0 writes no PDF/UA identification, 1 or 2 writes `pdfuaid:part`. `tagged` False writes no structure at all."""

    def __init__(self, title: str | None = "Kit document", lang: str | None = "en-US", ua: int = 1, tagged: bool = True,
                 markinfo: bool = True, display_title: bool = True, version: str | None = None, info_title: bool = True,
                 embed_font: bool = True, role_map: dict | None = None, ns: bool | None = None, no_tabs: bool = False):
        self.no_tabs = no_tabs
        self.title, self.lang, self.ua, self.tagged, self.markinfo = title, lang, ua, tagged, markinfo
        self.display_title, self.info_title, self.embed_font = display_title, info_title, embed_font
        self.version = version or ("2.0" if ua == 2 else "1.7")
        self.pdf = Pdf(self.version)
        self.role_map = dict(role_map or {})
        self.ns = (ua == 2) if ns is None else ns
        self.pages: list[Page] = []
        self.root_elem = Elem(self, "Document", None, {}) if tagged else None
        self.annot_dicts: dict[int, dict] = {}
        self.annot_keys: dict[int, Elem] = {}
        self._keys = 0
        self.forms: list[tuple[int, str]] = []
        self.catalog_extra: dict = {}
        self.page_extra: dict = {}
        self.struct_extra: dict = {}
        self.extra_xmp = ""
        self.extra_xmp_ns = ""
        self.font_name = "KitMono"
        self.font_dict_extra: dict = {}
        self.ns17 = False                            # PDF 2.0 documents using types only the PDF 1.7 namespace defines (TOC, TOCI, ...)
        self.ns_extra: dict[str, str] = {}          # more namespaces by key; an element names its key with nskey=
        self.ns_extra_refs: dict[str, int] = {}
        self.font_dict_full: dict | None = None     # replaces the simple TrueType font dictionary (a Type 0 font, say)
        self.outline_items: list = []

    # -- model -------------------------------------------------------------------------------------------
    def next_key(self) -> int:
        self._keys += 1
        return 1000 + self._keys - 1       # keys for annotations; pages use their index

    def page(self, size=(612, 792)) -> Page:
        p = Page(self, len(self.pages), size)
        self.pages.append(p)
        return p

    def form(self, ops: str) -> int:
        n = self.pdf.reserve()
        self.forms.append((n, ops))
        return n

    # -- writing -----------------------------------------------------------------------------------------
    def finish(self, tweak=None, tweak_forms: dict | None = None) -> bytes:
        pdf = self.pdf
        cat = pdf.reserve()
        pages_root = pdf.reserve()
        font = pdf.reserve()
        fdesc = pdf.reserve()
        fontfile = pdf.reserve()
        # the font
        fd = {"Type": Name("FontDescriptor"), "FontName": Name(self.font_name), "Flags": 32, "FontBBox": [0, -200, 600, 800],
              "ItalicAngle": 0, "Ascent": 800, "Descent": -200, "CapHeight": 700, "StemV": 80}
        if self.embed_font:
            fd["FontFile2"] = Ref(fontfile)
            pdf.stream({"Length1": len(_FONT)}, _FONT, flate=True, n=fontfile)
        else:
            pdf.set(fontfile, b"null")
        pdf.set(fdesc, fd)
        fdict = {"Type": Name("Font"), "Subtype": Name("TrueType"), "BaseFont": Name(self.font_name), "FirstChar": 32, "LastChar": 149,
                 "Widths": [600] * (149 - 32 + 1), "FontDescriptor": Ref(fdesc), "Encoding": Name("WinAnsiEncoding")}
        fdict.update(self.font_dict_extra)
        if self.font_dict_full is not None:
            fdict = dict(self.font_dict_full)
        pdf.set(font, fdict)
        # forms
        for n, ops in self.forms:
            res = {"Font": {"F1": Ref(font)}}
            if tweak_forms and n in tweak_forms:
                res["XObject"] = {k: Ref(v) for k, v in tweak_forms[n].items()}
            pdf.stream({"Type": Name("XObject"), "Subtype": Name("Form"), "BBox": [0, 0, 612, 792], "Resources": res}, ops.encode("latin-1"), n=n)
        # pages
        page_refs = []
        parent_nums: dict[int, list] = {}
        content_refs: dict[int, int] = {}
        for p in self.pages:
            ref = pdf.reserve()
            page_refs.append(ref)
        for i, p in enumerate(self.pages):
            content = content_refs[p.share_contents_with] if p.share_contents_with is not None else pdf.stream({}, "\n".join(p.ops).encode("latin-1"))
            content_refs[i] = content
            res = {"Font": {"F1": Ref(font)}}
            if p.xobjects:
                res["XObject"] = {k: Ref(v) for k, v in p.xobjects.items()}
            for category, ents in p.resources.items():
                res.setdefault(category, {}).update(ents)
            d = {"Type": Name("Page"), "Parent": Ref(pages_root), "MediaBox": [0, 0, p.size[0], p.size[1]],
                 "Resources": res, "Contents": Ref(content)}
            if p.annots:
                d["Annots"] = [Ref(a) for a in p.annots]
                d["Tabs"] = Name("S")
            if self.tagged and (p.mcid or any("StructParent" in self.annot_dicts[a] for a in p.annots)):
                d["StructParents"] = i
            if self.no_tabs:
                d.pop("Tabs", None)
            d.update(p.extra)
            d.update(self.page_extra.get(i, {}))
            pdf.set(page_refs[i], d)
        for n, d in self.annot_dicts.items():
            pdf.set(n, _resolve(dict(d), page_refs))
        pdf.set(pages_root, {"Type": Name("Pages"), "Kids": [Ref(r) for r in page_refs], "Count": len(page_refs)})
        # the structure tree
        struct_root = None
        if self.tagged:
            struct_root = self._structure(page_refs, parent_nums, tweak)
        catd = {"Type": Name("Catalog"), "Pages": Ref(pages_root)}
        if self.lang:
            catd["Lang"] = Raw(lit(self.lang))
        if self.markinfo:
            catd["MarkInfo"] = {"Marked": True}
        if struct_root:
            catd["StructTreeRoot"] = Ref(struct_root)
        if self.display_title:
            catd["ViewerPreferences"] = {"DisplayDocTitle": True}
        if self.ua:
            m = pdf.stream({"Type": Name("Metadata"), "Subtype": Name("XML")}, xmp(self.title, self.ua, self.extra_xmp_ns, self.extra_xmp))
            catd["Metadata"] = Ref(m)
        catd.update(_resolve(self.catalog_extra, page_refs))
        pdf.set(cat, catd)
        extra = {}
        if self.title and self.info_title:
            extra["Info"] = Ref(pdf.add({"Title": Raw(lit(self.title))}))
        extra["ID"] = [Raw(b"<" + b"4B4954" * 5 + b">"), Raw(b"<" + b"4B4954" * 5 + b">")]
        return pdf.finish(cat, extra)

    def _elem_dict(self, e: Elem, parent_ref, page_refs) -> dict:
        d: dict = {"Type": Name("StructElem"), "S": Name(e.type), "P": Ref(parent_ref)}
        if self.ns:
            d["NS"] = Ref(self.ns17_ref if self.ns17 and e.type in LEGACY_TYPES else self.ns_ref)
        props = dict(e.props)
        if "nskey" in props:
            d["NS"] = Ref(self.ns_extra_refs[props.pop("nskey")])
        attrs = props.pop("attrs", None)
        for k, v in props.items():
            if isinstance(v, str) and not isinstance(v, Name):
                d[k] = Raw(utf16(v)) if not v.isascii() else Raw(lit(v))
            else:
                d[k] = v
        if attrs:
            d["A"] = attrs
        pages = e.content_pages()
        pg = e.page
        if pg is None and pages:
            pg = min(pages)
        if pg is not None:
            d["Pg"] = Ref(page_refs[pg])
        kids = []
        for k in e.kids:
            if isinstance(k, Elem):
                kids.append(Ref(k.ref))
            elif k[0] == "mc":
                style = e.style or ("int" if k[1] == pg else "mcr")
                if style == "int":
                    kids.append(k[2])
                else:
                    kids.append({"Type": Name("MCR"), "Pg": Ref(page_refs[k[1]]), "MCID": k[2]})
            elif k[0] == "objr":
                kids.append({"Type": Name("OBJR"), "Obj": Ref(k[1]), "Pg": Ref(page_refs[k[2]])})
            elif k[0] == "raw":
                kids.append(k[1])
        if kids:
            d["K"] = kids[0] if len(kids) == 1 else kids
        if e.dict_hook:
            e.dict_hook(d)
        return d

    def _structure(self, page_refs, parent_nums, tweak) -> int:
        pdf = self.pdf
        root = pdf.reserve()
        if self.ns:
            self.ns_ref = pdf.add({"Type": Name("Namespace"), "NS": Raw(lit("http://iso.org/pdf2/ssn"))})
            for key, uri in self.ns_extra.items():
                self.ns_extra_refs[key] = pdf.add({"Type": Name("Namespace"), "NS": Raw(lit(uri))})
            if self.ns17:
                self.ns17_ref = pdf.add({"Type": Name("Namespace"), "NS": Raw(lit("http://iso.org/pdf/ssn"))})
        # element dictionaries, depth first, parent before children
        dicts: dict[int, dict] = {}
        order: list[Elem] = []
        stack = [self.root_elem]
        self.root_elem.parent_ref = root
        while stack:
            e = stack.pop()
            order.append(e)
            for k in reversed(e.kids):
                if isinstance(k, Elem):
                    k.parent_ref = e.ref
                    stack.append(k)
        for e in order:
            dicts[e.ref] = self._elem_dict(e, e.parent_ref, page_refs)
        # parent tree: page key -> array of owners by MCID; annotation key -> owner
        nums: list = []
        for i, p in enumerate(self.pages):
            if p.mcid:
                nums += [i, [Ref(p.mc_owner[m].ref) if m in p.mc_owner else Raw(b'null') for m in range(p.mcid)]]
        for key in sorted(self.annot_keys):
            nums += [key, Ref(self.annot_keys[key].ref)]
        pt_ref = pdf.reserve()
        sd = {"Type": Name("StructTreeRoot"), "K": Ref(self.root_elem.ref), "ParentTree": Ref(pt_ref),
              "ParentTreeNextKey": 1000 + self._keys}
        if self.role_map:
            sd["RoleMap"] = {k: Name(v) for k, v in self.role_map.items()}
        if self.ns:
            sd["Namespaces"] = [Ref(self.ns_ref)] + ([Ref(self.ns17_ref)] if self.ns17 else []) + [Ref(x) for x in self.ns_extra_refs.values()]
        sd.update(self.struct_extra)
        ctx = type("Ctx", (), {})()
        ctx.dicts, ctx.root_dict, ctx.root, ctx.nums, ctx.parent_tree = dicts, sd, root, nums, pt_ref
        ctx.doc = self
        ctx.page_refs = page_refs
        if tweak:
            tweak(ctx)
        pdf.set(root, sd)
        if getattr(ctx, "kids", False):
            leaf = pdf.add({"Nums": ctx.nums, "Limits": [0, 2000]})
            pdf.set(pt_ref, {"Kids": [Ref(leaf)]})
        else:
            pdf.set(pt_ref, {"Nums": ctx.nums})
        for ref, d in dicts.items():
            pdf.set(ref, d)
        return root


def _resolve(v, page_refs):
    """Values that need an object number only known while writing (a page's) are given as functions of the page references."""
    if callable(v):
        return v(page_refs)
    if isinstance(v, dict):
        return {k: _resolve(x, page_refs) for k, x in v.items()}
    if isinstance(v, list):
        return [_resolve(x, page_refs) for x in v]
    return v


def untagged(blocks: list, title: str | None = "Kit document", lang: str | None = "en-US", ua: int = 0, size=(612, 792), **kw) -> TaggedDoc:
    """An untagged document: `blocks` is a list of pages, each a list of blocks, each a list of lines (or rows for tables:
    a line given as a list is one row of cells). Blocks are a BLOCK_GAP apart."""
    d = TaggedDoc(title=title, lang=lang, ua=ua, tagged=False, markinfo=False, display_title=False, **kw)
    for blocks_of_page in blocks:
        p = d.page(size)
        for bi, block in enumerate(blocks_of_page):
            if bi:
                p.gap()
            for ln in block:
                if isinstance(ln, list):
                    p.cells(ln, [None] * len(ln))
                else:
                    p.line(ln)
    return d
