"""Input documents for the write and pages suites: small multi-page files whose every page says which page it is.

`pages_doc` builds a document by construction, so a case knows each page's text, size and what points at what.
The pages are numbered "Page 1" ... and a case that reorders, deletes or imports pages states the expected texts.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

from .pdfb import Doc, D, Dm, N, S, Ref, Rl
from .pdfcrypt import Crypt


FONT = D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Helvetica"))


def text_content(label: str, mcid: int | None = None) -> bytes:
    body = f"BT /F1 12 Tf 20 100 Td ({label}) Tj ET".encode()
    if mcid is not None:
        return f"/P << /MCID {mcid} >> BDC\n".encode() + body + b"\nEMC"
    return body


class EncDoc(Doc):
    """A document builder that encrypts every string and stream as it writes (ISO 32000-2 7.6.2), except the encryption
    dictionary and, when asked, the metadata stream."""

    def __init__(self, version, crypt: Crypt):
        super().__init__(version)
        self.crypt = crypt
        self.plain: set = set()

    def _val(self, v, num, gen):
        if isinstance(v, list):
            return [self._val(x, num, gen) for x in v]
        if isinstance(v, dict):
            (kind, body), = v.items()
            if kind == "string":
                return {"string": self.crypt.encrypt(num, gen, bytes.fromhex(body)).hex()}
            if kind == "dict":
                return {"dict": {k: self._val(x, num, gen) for k, x in body.items()}}
        return v

    def put(self, num, gen, value, body=None, sep=b"\n"):
        if num not in self.plain and body is None:
            value = self._val(value, num, gen)
        return super().put(num, gen, value, body, sep)

    def put_stream(self, num, gen, dict_body, raw, decoded=None, filters=None, **kw):
        if num not in self.plain:
            dict_body = self._val({"dict": dict_body}, num, gen)["dict"]
            decoded = raw if decoded is None else decoded
            raw = self.crypt.encrypt(num, gen, raw)
        return super().put_stream(num, gen, dict_body, raw, decoded, filters, **kw)


@dataclass
class Built:
    pdf: bytes
    pages: list = field(default_factory=list)       # object numbers of the pages, in order
    labels: list = field(default_factory=list)
    nums: dict = field(default_factory=dict)        # named object numbers
    doc: Doc | None = None


def pages_doc(n: int = 5, *, prefix: str = "Page", size=(200, 200), version: str = "1.4", info: dict | None = None,
              tree: str = "flat", outlines: bool = False, links: bool = False, dests: str | None = None,
              page_labels: list | None = None, fields: bool = False, struct: bool = False, xmp: bool = False,
              orphan: bool = False, xref: str = "table", objstm: bool = False, compress_content: bool = False,
              rotate: int | None = None, viewer_prefs: dict | None = None, ident: list | None = None,
              extra_objects: int = 0, need_appearances: bool = False, labels_text: list | None = None,
              hidden_text: str | None = None, crypt: Crypt | None = None, pad: int = 0,
              extra_font: bool = False, open_action: int | None = None, inherit_crop: bool = False,
              link_names: bool = False) -> Built:
    """Numbers: 1 catalog, 2 page-tree root, then one number per object as built (`nums` names them)."""
    doc = EncDoc(version, crypt) if crypt else Doc(version)
    nums: dict = {}
    nxt = [3]

    def new(name=None):
        k = nxt[0]
        nxt[0] += 1
        if name:
            nums[name] = k
        return k

    root_pages = 2
    kids_parent = root_pages
    mid = None
    if tree in ("nested", "inherit"):
        mid = new("mid")
        kids_parent = mid
    font = new("font")
    font2 = new("font2") if extra_font else None
    page_nums = [new(f"page{i}") for i in range(n)]
    content_nums = [new(f"content{i}") for i in range(n)]
    labels = labels_text or [f"{prefix} {i + 1}" for i in range(n)]

    # shared resources
    objs: list = []     # (num, value) of plain objects, so an object stream can take them
    res = D(Font=Dm({"F1": Ref(font), **({"F2": Ref(font2)} if extra_font else {})}))
    cat: dict = {"Type": N("Catalog"), "Pages": Ref(root_pages)}

    # structure tree
    struct_nums = {}
    if struct:
        struct_nums["root"] = new("structroot")
        struct_nums["doc"] = new("structdoc")
        struct_nums["elems"] = [new(f"selem{i}") for i in range(n)]
        struct_nums["parent"] = new("parenttree")
        cat["StructTreeRoot"] = Ref(struct_nums["root"])
        cat["MarkInfo"] = D(Marked=True)

    # annotations: links and widgets
    annots: dict[int, list] = {i: [] for i in range(n)}
    link_nums, widget_nums = [], []
    if links:
        for i in range(n):
            ln = new(f"link{i}")
            link_nums.append(ln)
            annots[i].append(ln)
    field_nums = []
    if fields:
        for i in range(n):
            fn = new(f"field{i}")
            field_nums.append(fn)
            annots[i].append(fn)

    outline_nums = []
    if outlines:
        outline_root = new("outlines")
        outline_nums = [new(f"outline{i}") for i in range(n)]
        child = new("outlinechild")
        cat["Outlines"] = Ref(outline_root)
    if dests:
        dest_names = [f"dest{i + 1}" for i in range(n)]
    info_num = new("info") if info else None
    enc_num = new("encrypt") if crypt else None
    if crypt:
        doc.plain.add(enc_num)
        ident = [S(crypt.id), S(crypt.id)]
    meta_num = new("meta") if xmp else None
    if xmp:
        cat["Metadata"] = Ref(meta_num)
    if open_action is not None:
        cat["OpenAction"] = [Ref(page_nums[open_action]), N("Fit")]
    if viewer_prefs:
        cat["ViewerPreferences"] = Dm(viewer_prefs)
    if page_labels:
        cat["PageLabels"] = D(Nums=[x for pair in page_labels for x in pair])
    if rotate is not None and tree != "inherit":
        pass
    if dests == "names":
        cat["Names"] = D(Dests=D(Names=[x for i in range(n) for x in (S(dest_names[i].encode()), [Ref(page_nums[i]), N("Fit")])]))
    elif dests == "dict":
        cat["Dests"] = Dm({dest_names[i]: [Ref(page_nums[i]), N("Fit")] for i in range(n)})
    if fields:
        af = {"Fields": [Ref(f) for f in field_nums], "DA": S(b"/Helv 0 Tf 0 g"), "DR": D(Font=D(Helv=Ref(font)))}
        if need_appearances:
            af["NeedAppearances"] = True
        cat["AcroForm"] = Dm(af)
    if orphan:
        orphan_num = new("orphan")
    extra = [new(f"extra{i}") for i in range(extra_objects)]
    if extra:
        extra_arr = new("extraarr")
        cat["Extras"] = Ref(extra_arr)

    # -- write
    doc.put(1, 0, Dm(cat))
    pages_node: dict = {"Type": N("Pages"), "Kids": [Ref(mid)] if mid else [Ref(p) for p in page_nums], "Count": n}
    inh: dict = {}
    if tree == "inherit":
        inh = {"MediaBox": [0, 0, size[0], size[1]], "Resources": res}
        if rotate is not None:
            inh["Rotate"] = rotate
        if inherit_crop:
            inh["CropBox"] = [10, 10, size[0] - 10, size[1] - 10]
        pages_node_mid = {"Type": N("Pages"), "Parent": Ref(2), "Kids": [Ref(p) for p in page_nums], "Count": n, **inh}
    elif tree == "nested":
        pages_node_mid = {"Type": N("Pages"), "Parent": Ref(2), "Kids": [Ref(p) for p in page_nums], "Count": n}
    body_objs = []
    body_objs.append((2, Dm(pages_node)))
    if mid:
        body_objs.append((mid, Dm(pages_node_mid)))
    body_objs.append((font, FONT))
    if extra_font:
        body_objs.append((font2, D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Courier"))))
    for i, pn in enumerate(page_nums):
        pd: dict = {"Type": N("Page"), "Parent": Ref(kids_parent), "Contents": Ref(content_nums[i])}
        if tree != "inherit":
            pd["MediaBox"] = [0, 0, size[0], size[1]]
            pd["Resources"] = res
            if rotate is not None:
                pd["Rotate"] = rotate
        if annots[i]:
            pd["Annots"] = [Ref(a) for a in annots[i]]
        if struct:
            pd["StructParents"] = i
        body_objs.append((pn, Dm(pd)))
    if info:
        body_objs.append((info_num, Dm({k: S(v.encode("latin-1")) for k, v in info.items()})))
    for i in range(n):
        if links:
            tgt = (i + 1) % n
            body_objs.append((link_nums[i], D(Type=N("Annot"), Subtype=N("Link"), Rect=[10, 10, 60, 30], Border=[0, 0, 0],
                                              Dest=S(dest_names[tgt].encode()) if link_names else [Ref(page_nums[tgt]), N("Fit")])))
        if fields:
            body_objs.append((field_nums[i], D(Type=N("Annot"), Subtype=N("Widget"), FT=N("Tx"), T=S(f"f{i + 1}".encode()),
                                               Rect=[20, 20, 120, 40], F=4, P=Ref(page_nums[i]), V=S(f"v{i + 1}".encode()),
                                               DA=S(b"/Helv 12 Tf 0 g"))))
    if outlines:
        body_objs.append((outline_root, D(Type=N("Outlines"), First=Ref(outline_nums[0]), Last=Ref(outline_nums[-1]), Count=n + 1)))
        for i in range(n):
            o: dict = {"Title": S(f"Chapter {i + 1}".encode()), "Parent": Ref(outline_root), "Dest": [Ref(page_nums[i]), N("Fit")]}
            if i > 0:
                o["Prev"] = Ref(outline_nums[i - 1])
            if i < n - 1:
                o["Next"] = Ref(outline_nums[i + 1])
            if i == min(1, n - 1):
                o["First"] = o["Last"] = Ref(child)
                o["Count"] = 1
            body_objs.append((outline_nums[i], Dm(o)))
        pi = min(1, n - 1)
        body_objs.append((child, D(Title=S(b"Section"), Parent=Ref(outline_nums[pi]), Dest=[Ref(page_nums[-1]), N("Fit")])))
    if struct:
        sr, sd, ps = struct_nums["root"], struct_nums["doc"], struct_nums["parent"]
        body_objs.append((sr, D(Type=N("StructTreeRoot"), K=Ref(sd), ParentTree=Ref(ps), ParentTreeNextKey=n)))
        body_objs.append((sd, D(Type=N("StructElem"), S=N("Document"), P=Ref(sr), K=[Ref(e) for e in struct_nums["elems"]])))
        for i, e in enumerate(struct_nums["elems"]):
            body_objs.append((e, D(Type=N("StructElem"), S=N("P"), P=Ref(sd), Pg=Ref(page_nums[i]), K=0)))
        body_objs.append((ps, D(Nums=[x for i in range(n) for x in (i, [Ref(struct_nums["elems"][i])])])))
    if orphan:
        body_objs.append((orphan_num, D(Orphan=True, Note=S(b"nothing refers to this object"))))
    if extra:
        for i, e in enumerate(extra):
            body_objs.append((e, D(Index=i)))
        body_objs.append((extra_arr, [Ref(e) for e in extra]))

    stream_objs = [(content_nums[i], text_content(labels[i], 0 if struct else None) + b"\n% padding for compression" * pad)
                   for i in range(n)]
    if xmp:
        packet = (b"<?xpacket begin='\xef\xbb\xbf' id='W5M0MpCehiHzreSzNTczkc9d'?>\n<x:xmpmeta xmlns:x='adobe:ns:meta/'>"
                  b"<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'><rdf:Description rdf:about=''/></rdf:RDF>"
                  b"</x:xmpmeta>\n<?xpacket end='w'?>")
        stream_objs.append((meta_num, packet))

    use_stream = xref == "stream"
    members = []
    if crypt:
        doc.put(enc_num, 0, Dm(crypt.dict))
    for num, val in sorted(body_objs, key=lambda t: t[0]):
        if objstm and use_stream and num != 1:
            members.append((num, val, None))
        else:
            doc.put(num, 0, val)
    for num, data in stream_objs:
        if num == meta_num:
            if crypt and not crypt.em:
                doc.plain.add(num)
            doc.put_stream(num, 0, {"Type": N("Metadata"), "Subtype": N("XML")}, data)
        elif compress_content:
            z = zlib.compress(data, 9)
            doc.put_stream(num, 0, {"Filter": N("FlateDecode")}, z, data, ["FlateDecode"])
        else:
            doc.put_stream(num, 0, {}, data)
    if members:
        ost = nxt[0]
        nxt[0] += 1
        nums["objstm"] = ost
        doc.put_objstm(ost, members)
    ident_v = ident
    if use_stream:
        xr = nxt[0]
        nums["xref"] = xr
        doc.xref_stream(xr, root=1, info=info_num, ident=ident_v, page_count=n, extra={"Encrypt": Ref(enc_num)} if crypt else None)
    else:
        doc.xref_table(root=1, info=info_num, ident=ident_v, page_count=n, extra={"Encrypt": Ref(enc_num)} if crypt else None)
    return Built(pdf=doc.finish(), pages=page_nums, labels=labels, nums=nums, doc=doc)


def with_update(b: Built, edits, stream: bool = False, pages: int | None = None) -> Built:
    """Append an incremental update to a built document: `edits(doc)` writes objects, then a section follows."""
    doc = b.doc
    edits(doc)
    count = pages if pages is not None else len(b.pages)
    if stream:
        doc.xref_stream(doc.max_num + 1, root=1, info=b.nums.get("info"), page_count=count)
    else:
        doc.xref_table(root=1, info=b.nums.get("info"), page_count=count)
    return Built(pdf=doc.finish(), pages=b.pages, labels=b.labels, nums=b.nums, doc=doc)
