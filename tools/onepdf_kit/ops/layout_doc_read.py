"""Reading a laid-out file back for the `layout_doc` judge: catalog, boxes, page labels, the structure tree with the
text of its marked content, XMP, encryption. Everything goes through qpdf's JSON (an independent reader) except the
text of marked content, which comes from the kit's own content recorder (`layout_pdf`), whose MCID per run is read from
the content stream (ISO 32000-2 14.7.4.2).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .. import readback

REF = readback.REF


class Doc:
    def __init__(self, pdf: bytes, password=None):
        self.r = readback.Reading(pdf, password)

    # -- generic values ----------------------------------------------------------------------------------------
    def tree(self, v, depth=0):
        """A qpdf JSON value with references followed (to depth 6), strings as text, names as `/Name`, streams as `{"__stream__": dict}`."""
        v = self.r.deref(v) if isinstance(v, str) and REF.fullmatch(v) else v
        if depth > 8:
            return "..."
        if isinstance(v, dict) and "__stream__" in v:
            return {"__stream__": self.tree(v["__stream__"]["dict"], depth + 1)}
        if isinstance(v, dict):
            return {k[1:] if k.startswith("/") else k: self.tree(x, depth + 1) for k, x in v.items()}
        if isinstance(v, list):
            return [self.tree(x, depth + 1) for x in v]
        if isinstance(v, str):
            if v.startswith("u:"):
                return v[2:]
            if v.startswith("b:"):
                return "hex:" + v[2:]
            return v
        return v

    def at(self, path: str):
        return self.tree(self.r.at(path))

    def catalog(self):
        return self.tree(self.r.get(self.r.trailer, "Root")) or {}

    # -- boxes -------------------------------------------------------------------------------------------------
    def page_dict(self, i: int) -> dict:
        p = self.r.pages()[i]
        d = {k[1:]: self.tree(v, 2) for k, v in p["dict"].items()}
        for k, v in p["inherited"].items():
            d.setdefault(k, self.tree(v, 2))
        return d

    def n_pages(self) -> int:
        return len(self.r.pages())

    # -- page labels -------------------------------------------------------------------------------------------
    def label_ranges(self):
        """[(first page index, {"S": style or None, "P": prefix, "St": start})] sorted, or None when the catalog has no /PageLabels."""
        root = self.r.get(self.r.trailer, "Root") or {}
        if "/PageLabels" not in root:
            return None
        out = []
        for r in self.r.j.get("pagelabels", []):
            lab = r["label"]
            pre = lab.get("/P", "")
            pre = pre[2:] if pre[:2] in ("u:", "b:") else pre
            out.append((r["index"], {"S": (lab.get("/S") or "/")[1:] or None, "P": pre, "St": int(lab.get("/St", 1))}))
        return sorted(out, key=lambda x: x[0])

    def labels(self) -> list[str]:
        return self.r.page_labels()

    # -- structure ---------------------------------------------------------------------------------------------
    def struct(self, doc) -> dict | None:
        """The structure tree as nested dicts `{"S", "Alt", "Lang", "Scope", "text", "kids"}`; `text` is the element's own
        marked content (not its descendants'), `kids` its child elements in order. None without a /StructTreeRoot."""
        r = self.r
        root = r.get(r.trailer, "Root") or {}
        st = root.get("/StructTreeRoot")
        if st is None:
            return None
        mc = {}
        for p in doc.pages:
            for it in p.items:
                if it["op"] == "text" and it.get("mcid") is not None:
                    mc.setdefault((p.index, it["mcid"]), []).append(it["text"])
        counter = [0]

        def build(node_ref, inherited_pg):
            d = r.dict_of(node_ref)
            if d is None:
                return None
            node = {"S": readback._name(d["/S"][1:]) if "/S" in d and isinstance(d["/S"], str) else None, "kids": [], "objr": 0, "mcids": 0}
            for key, out in (("Alt", "Alt"), ("Lang", "Lang"), ("ActualText", "ActualText")):
                if "/" + key in d:
                    node[out] = self.tree(d["/" + key])
            a = self.tree(d.get("/A"), 4) if "/A" in d else None
            for attr in (a if isinstance(a, list) else [a] if a else []):
                if isinstance(attr, dict):
                    for k in ("Scope", "ColSpan", "RowSpan", "ListNumbering"):
                        if k in attr:
                            node[k] = attr[k]
            pg = d.get("/Pg", inherited_pg)
            pgi = (r.page_index_of(pg) or 0) - 1 if pg is not None else None
            texts = []
            return node, d, pg, pgi, texts

        counter[0] = 0
        top = build(st, None)
        if top is None:
            return None
        root_node, d0, pg0, pgi0, texts0 = top
        stack = [(root_node, d0, pg0, pgi0, texts0)]
        while stack:
            node, d, pg, pgi, texts = stack.pop()
            counter[0] += 1
            if counter[0] > 20000:
                break
            k = d.get("/K")
            items = k if isinstance(k, list) else [k] if k is not None else []
            children = []
            for it in items:
                it = r.deref(it) if isinstance(it, str) and REF.fullmatch(it) and not _is_elem(r, it) else it
                if isinstance(it, int):
                    node["mcids"] += 1
                    texts.extend(mc.get((pgi, it), []))
                elif isinstance(it, dict) and it.get("/Type") == "/MCR":
                    node["mcids"] += 1
                    ipg = r.page_index_of(it["/Pg"]) - 1 if "/Pg" in it and r.page_index_of(it["/Pg"]) else pgi
                    texts.extend(mc.get((ipg, it.get("/MCID")), []))
                elif isinstance(it, dict) and it.get("/Type") == "/OBJR":
                    node["objr"] += 1
                else:
                    sub = build(it, pg)
                    if sub:
                        children.append(sub)
                        node["kids"].append(sub[0])
            node["_texts"] = texts
            for c in reversed(children):
                stack.append(c)
        _finish(root_node, self.catalog().get("Lang"))
        return root_node


def _is_elem(r, ref) -> bool:
    d = r.dict_of(ref)
    return isinstance(d, dict) and ("/S" in d or d.get("/Type") == "/StructTreeRoot")


def _finish(node, doc_lang):
    """Turns collected texts into the `text` member and works out `eff_lang`, the language an element has: its own /Lang, else its
    nearest ancestor's, else the catalog's (ISO 32000-2 14.9.2.2); walks without recursion."""
    stack = [(node, doc_lang)]
    while stack:
        n, inherited = stack.pop()
        n["text"] = "".join(n.pop("_texts", []))
        n["eff_lang"] = n.get("Lang") or inherited
        stack.extend((k, n["eff_lang"]) for k in n["kids"])


def flat(node, out=None):
    """Element types in document order (pre-order), without the tree root."""
    out = [] if out is None else out
    stack = list(reversed(node["kids"]))
    while stack:
        n = stack.pop()
        out.append(n["S"])
        stack.extend(reversed(n["kids"]))
    return out


def walk(node):
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n["kids"]))


# -- XMP ----------------------------------------------------------------------------------------------------------

NS = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "dc": "http://purl.org/dc/elements/1.1/", "pdf": "http://ns.adobe.com/pdf/1.3/",
      "xmp": "http://ns.adobe.com/xap/1.0/", "pdfaid": "http://www.aiim.org/pdfa/ns/id/", "pdfuaid": "http://www.aiim.org/pdfua/ns/id/"}


def xmp(doc: Doc) -> dict | None:
    """Selected XMP properties as text: dc:title, dc:creator (first), dc:description, pdf:Keywords; None without /Metadata."""
    md = doc.r.get(doc.r.get(doc.r.trailer, "Root") or {}, "Metadata")
    data = doc.r.stream_bytes(md) if md is not None else None
    if data is None:
        root = doc.r.get(doc.r.trailer, "Root") or {}
        data = doc.r.stream_bytes(root.get("/Metadata"))
    if not data:
        return None
    try:
        root = ET.fromstring(data[data.find(b"<x:xmpmeta"):] if b"<x:xmpmeta" in data else data)
    except ET.ParseError:
        return {"_unparsable": True}
    out = {}
    for el in root.iter():
        tag = el.tag
        for pfx, uri in NS.items():
            if tag.startswith("{" + uri + "}"):
                name = pfx + ":" + tag[len(uri) + 2:]
                li = el.find(".//rdf:li", NS)
                if li is not None:
                    out.setdefault(name, (li.text or ""))
                elif (el.text or "").strip():
                    out.setdefault(name, el.text.strip())
                # properties written as attributes of rdf:Description
        for k, v in el.attrib.items():
            for pfx, uri in NS.items():
                if k.startswith("{" + uri + "}"):
                    out.setdefault(pfx + ":" + k[len(uri) + 2:], v)
    return out


def encryption(pdf: bytes, password) -> dict:
    """What qpdf says about the encryption of a file (`qpdf --show-encryption`): R, method for strings and streams, permissions."""
    import subprocess

    t, p = readback._tmp(pdf)
    with t:
        r = subprocess.run([readback.qpdf_path(), "--show-encryption", *readback._pw(password), p], capture_output=True)
    txt = (r.stdout + r.stderr).decode("utf-8", "replace")
    out = {"text": txt}
    m = re.search(r"R = (\d+)", txt)
    if m:
        out["R"] = int(m.group(1))
    m = re.search(r"stream encryption method: (\S+)", txt)
    if m:
        out["stream"] = m.group(1)
    m = re.search(r"User password = (.*)", txt)
    out["encrypted"] = "File is not encrypted" not in txt
    out["user_password_ok"] = r.returncode in (0, 3) and "invalid password" not in txt
    return out


def decrypt(pdf: bytes, password) -> bytes:
    import subprocess

    t, p = readback._tmp(pdf)
    with t:
        out = p + ".dec.pdf"
        r = subprocess.run([readback.qpdf_path(), "--decrypt", f"--password={password}", "--warning-exit-0", p, out], capture_output=True)
        if r.returncode not in (0, 3):
            raise RuntimeError(f"qpdf could not decrypt: {r.stderr.decode('utf-8', 'replace')[:200]}")
        with open(out, "rb") as f:
            return f.read()
