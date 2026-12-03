"""Operation `layout_doc`: a laid-out document judged as a whole file (docs/suite-layout.md, "Documents").

The adapter lays out `args.document` (the element-tree schema of the `layout` operation), applies `args.after` calls to the
finished document, produces the file through the route in `args.output` (`bytes`, `stream`, `path`, `pdf_document`,
`render_document`, `render_writer`, `save_options`, `pdf_document_save`) and answers the bytes twice, the diagnostics with
their element paths, a read-back of the document model, and, when layout refuses, the refusal with its path and sizes.

The case's `expect` has the keys of the `layout` operation (`pages`, `page_size`, `checks`, `invariants`, `overflow_ok`,
`overlap_ok`) and:

    refused          {kind, path, path_contains, available: [w, h], requested: [w, h], message_contains: [...]}: layout must refuse
    doc              what the file says (see `_doc`): info, xmp, catalog, boxes, labels, stream_filter, xref, id, debug, marks (printer's
                     marks against the boxes), tokens (word counts), toc_lines, outline, all_marked (every painted mark is tagged content or an
                     artifact), and struct: flat, count, has, tree, chains (parent-to-child element types with properties), texts, no_lang_on
    model            subset of the adapter's read-back of the LayoutDocument (document, options, pages)
    diagnostics      {expect: [{path, path_prefix, message_contains}]} each must match one diagnostic; `none: true` for none
    probe            {from_page, min_ratio}: bytes already written when a page is drawn (streaming)
    pages_returned   the page count Render answers
    other_id         the second file made with another document id: `differs: true`
    verapdf          flavour or list: veraPDF must call the file compliant
    encryption       {R, V, bits, P, streammethod, stringmethod, capabilities, opens_with, refuses}: what qpdf reports for an encrypted file
    pdftotext        {order: [tokens]}: pdftotext's text holds the tokens in order
    password         the user password of an encrypted output; the file is decrypted by qpdf before it is read

Every file is also read by `qpdf --check` (clean unless `expect.qpdf: false`). Nothing here uses another library's bytes.
"""

from __future__ import annotations

import base64
import re

from .. import readback, verapdf
from . import layout as L
from . import layout_doc_read as R
from . import layout_pdf

request = L.request
TOL = 0.011


def check(case):
    L.request(case)


def _num(a, b, tol=TOL):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol


def sub(exp, act, path="") -> str | None:
    """`exp` is a subset of `act`: dicts by key, lists element by element (same length), numbers within a hundredth."""
    if isinstance(exp, dict):
        if set(exp) == {"$absent"}:
            return f"{path}: present ({act!r}), expected absent" if act is not None else None
        if not isinstance(act, dict):
            return f"{path or 'value'}: expected an object, got {act!r}"
        for k, v in exp.items():
            if isinstance(v, dict) and set(v) == {"$absent"}:
                if act.get(k) is not None:
                    return f"{path}/{k}: present ({act.get(k)!r}), expected absent"
                continue
            if k not in act:
                return f"{path}/{k}: missing (have {sorted(act)[:12]})"
            w = sub(v, act[k], f"{path}/{k}")
            if w:
                return w
        return None
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return f"{path}: expected {exp!r}, got {act!r}"
        for i, (x, y) in enumerate(zip(exp, act)):
            w = sub(x, y, f"{path}[{i}]")
            if w:
                return w
        return None
    if isinstance(exp, (int, float)) and not isinstance(exp, bool):
        return None if _num(exp, act) else f"{path}: expected {exp!r}, got {act!r}"
    return None if exp == act else f"{path}: expected {exp!r}, got {act!r}"


def _refused(exp, resp) -> str | None:
    r = resp.get("refused")
    if not r:
        return "expected the library to refuse this document, it laid it out"
    if "kind" in exp and r["kind"] != exp["kind"]:
        return f"refusal kind {r['kind']!r}, expected {exp['kind']!r}: {r['message'][:200]}"
    if "path" in exp and r.get("path") != exp["path"]:
        return f"element path {r.get('path')!r}, expected {exp['path']!r}"
    if "path_prefix" in exp and not (r.get("path") or "").startswith(exp["path_prefix"]):
        return f"element path {r.get('path')!r} does not start with {exp['path_prefix']!r}"
    if "path_contains" in exp and exp["path_contains"] not in (r.get("path") or ""):
        return f"element path {r.get('path')!r} does not contain {exp['path_contains']!r}"
    for key in ("available", "requested"):
        if key in exp:
            got = [r.get(key + "_width"), r.get(key + "_height")]
            for g, w in zip(got, exp[key]):
                if w is not None and not _num(g, w, 0.02):
                    return f"{key} size {got}, expected {exp[key]}"
    for s in exp.get("message_contains", []):
        if s.lower() not in r["message"].lower():
            return f"refusal message {r['message'][:200]!r} does not contain {s!r}"
    return None


def _diagnostics(exp, diags) -> str | None:
    if exp.get("none"):
        return f"unexpected diagnostics: {diags}" if diags else None
    for want in exp.get("expect", []):
        ok = any(("path" not in want or d["path"] == want["path"]) and ("path_prefix" not in want or d["path"].startswith(want["path_prefix"]))
                 and ("message_contains" not in want or want["message_contains"] in d["message"]) for d in diags)
        if not ok:
            return f"no diagnostic matches {want}: {diags}"
    return None


def _boxes(rd: R.Doc, exp, tol=TOL) -> str | None:
    for page, boxes in exp.items():
        d = rd.page_dict(int(page))
        for name, want in boxes.items():
            got = d.get(name)
            if want is None:
                if got is not None:
                    return f"page {page}: /{name} is {got}, expected none"
                continue
            if not isinstance(got, list) or len(got) != 4 or not all(_num(a, b, tol) for a, b in zip(got, want)):
                return f"page {page}: /{name} is {got}, expected {want}"
    return None


def _struct(rd: R.Doc, doc, exp) -> str | None:
    tree = rd.struct(doc)
    if tree is None:
        return "the file has no structure tree"
    if "flat" in exp:
        got = R.flat(tree)
        if got != exp["flat"]:
            return f"structure types in order {got}, expected {exp['flat']}"
    for typ, n in exp.get("count", {}).items():
        got = sum(1 for x in R.walk(tree) if x["S"] == typ)
        if got != n:
            return f"{got} structure element(s) of type {typ}, expected {n}"
    if "tree" in exp:
        w = _tree(exp["tree"], tree, "Root")
        if w:
            return w
    for want in exp.get("has", []):
        if not [x for x in R.walk(tree) if all(x.get(k) == v for k, v in want.items())]:
            return f"no structure element with {want}; types: {R.flat(tree)[:30]}"
    for want in exp.get("chains", []):
        # a parent-to-child run of element types; the last element of the run carries the stated properties
        types, props = want["S"], {k: v for k, v in want.items() if k != "S"}
        ends = []
        for start in R.walk(tree):
            front = [start] if start["S"] == types[0] else []
            for t in types[1:]:
                front = [k for n in front for k in n["kids"] if k["S"] == t]
            ends += front
        if not [e for e in ends if all(e.get(k) == v for k, v in props.items())]:
            return f"no run of structure elements {'>'.join(types)} with {props}; found {[{k: e.get(k) for k in ['text', *props]} for e in ends][:6]}"
    if "texts" in exp:
        got = [n["text"] for n in R.walk(tree) if n["text"]]
        if got != exp["texts"]:
            return f"the elements' own marked text in order is {got}, expected {exp['texts']}"
    for t in exp.get("no_lang_on", []):
        for n in R.walk(tree):
            if n["text"] == t and n.get("Lang") is not None:
                return f"the element with text {t!r} has /Lang {n['Lang']!r}, which equals what it inherits and need not be written"
    return None


def _tree(want, got, path) -> str | None:
    """`want`: {"S": ..., optional Alt/Lang/Scope/text/objr/mcids, optional kids [...]}; every key stated must match."""
    stack = [(want, got, path)]
    while stack:
        w, g, p = stack.pop()
        for k, v in w.items():
            if k != "kids" and g.get(k) != v:
                return f"{p}: {k} is {g.get(k)!r}, expected {v!r}"
        if "kids" in w:
            if len(w["kids"]) != len(g["kids"]):
                return f"{p}: children {[c['S'] for c in g['kids']]}, expected {[c['S'] for c in w['kids']]}"
            for i, (wk, gk) in enumerate(zip(w["kids"], g["kids"])):
                stack.append((wk, gk, f"{p}/{gk['S']}[{i}]"))
    return None


def _doc(exp, pdf, doc: layout_pdf.Document) -> str | None:
    rd = R.Doc(pdf)
    info = doc.info
    for k, v in exp.get("info", {}).items():
        if info.get(k) != v:
            return f"Info /{k} is {info.get(k)!r}, expected {v!r}"
    for k in exp.get("info_absent", []):
        if k in info:
            return f"Info /{k} is {info[k]!r}, expected none"
    if "xmp" in exp:
        x = R.xmp(rd)
        if exp["xmp"] is None:
            if x:
                return f"expected no XMP packet, found {x}"
        else:
            if x is None:
                return "the file has no XMP packet"
            for k, v in exp["xmp"].items():
                if v is None and k in x:
                    return f"XMP {k} is {x[k]!r}, expected none"
                if v is not None and x.get(k) != v:
                    return f"XMP {k} is {x.get(k)!r}, expected {v!r}; properties {x}"
    if "catalog" in exp:
        w = sub(exp["catalog"], rd.catalog(), "Catalog")
        if w:
            return w
    for k in exp.get("catalog_absent", []):
        if k in rd.catalog():
            return f"the catalog has /{k}, expected none"
    if "boxes" in exp:
        w = _boxes(rd, exp["boxes"], exp.get("boxes_tol", TOL))
        if w:
            return w
    for page, want in exp.get("page_dicts", {}).items():
        w = sub(want, rd.page_dict(int(page)), f"Page {page}")
        if w:
            return w
    if "labels" in exp:
        got = rd.label_ranges()
        want = exp["labels"]
        if want is None:
            if got is not None:
                return f"the catalog has /PageLabels {got}, expected none"
        else:
            if got is None:
                return "the catalog has no /PageLabels"
            want = [(i, dict(d)) for i, d in want]
            if [(i, d) for i, d in got] != want:
                return f"page label ranges {got}, expected {want}"
    if "label_strings" in exp and rd.labels() != exp["label_strings"]:
        return f"page labels {rd.labels()}, expected {exp['label_strings']}"
    if "struct" in exp:
        s = exp["struct"]
        if s is False:
            if rd.struct(doc) is not None:
                return "the file has a structure tree, expected none"
            if rd.catalog().get("MarkInfo", {}).get("Marked") is True:
                return "the catalog says /MarkInfo /Marked true, expected untagged"
            for p in doc.pages:
                for it in p.items:
                    if it.get("tag") is not None or it.get("mcid") is not None:
                        return f"page {p.index} has marked content ({it.get('tag')}), expected none"
        else:
            w = _struct(rd, doc, s)
            if w:
                return w
    if "stream_filter" in exp:
        # The filter as stored: qpdf's decoded view has none, so the undecoded reading is used.
        want = exp["stream_filter"]
        for i in range(rd.n_pages()):
            c = rd.r.pages()[i]["dict"].get("/Contents") or rd.r.pages()[i]["inherited"].get("/Contents")
            for ref in c if isinstance(c, list) else [c]:
                m = readback.REF.fullmatch(ref) if isinstance(ref, str) else None
                ent = rd.r.raw_objs.get((int(m.group(1)), int(m.group(2)))) if m else None
                if not ent or "stream" not in ent:
                    return f"page {i}: /Contents {ref!r} is not a stream"
                f = ent["stream"]["dict"].get("/Filter")
                f = f[0] if isinstance(f, list) and f else f
                if (f or "none").lstrip("/") != want:
                    return f"page {i} content stream filter {f!r}, expected {want}"
    if "xref" in exp:
        got = readback._startxref_kind(pdf)
        if got != exp["xref"]:
            return f"cross-reference is a {got}, expected a {exp['xref']}"
    if "object_streams" in exp:
        n = sum(1 for v in rd.r.objs.values() if isinstance(v, dict) and isinstance(v.get("stream"), dict) and v["stream"]["dict"].get("/Type") == "/ObjStm")
        if (n > 0) != exp["object_streams"]:
            return f"{n} object stream(s), expected {'some' if exp['object_streams'] else 'none'}"
    if "version" in exp:
        got = readback._header_version(pdf)
        if got != exp["version"]:
            return f"header version {got}, expected {exp['version']}"
    if "id" in exp:
        ident = rd.tree(rd.r.trailer.get("/ID"))
        first = ident[0] if isinstance(ident, list) and ident else None
        if first not in ("hex:" + exp["id"], exp["id"]):
            return f"trailer /ID[0] is {first!r}, expected hex {exp['id']}"
    if "debug" in exp:
        w = _debug(exp["debug"], doc)
        if w:
            return w
    if exp.get("all_marked"):
        # Nothing is left untagged: every painted mark is either marked content of a structure element or an artifact (ISO 32000-2 14.8.2.2).
        for p in doc.pages:
            for it in p.items:
                if it["op"] != "text" and it["op"] not in ("fill", "stroke", "fillstroke", "image", "shading"):
                    continue
                if not it.get("artifact") and it.get("mcid") is None:
                    return f"page {p.index}: a {it['op']} {it.get('text', it.get('bbox'))!r} is neither tagged content nor an artifact"
    if "outline" in exp:
        got = rd.r.outlines()
        want = exp["outline"]
        if len(got) != len(want) or any(g.get("title") != w["title"] or g.get("page") != w["page"] for g, w in zip(got, want)):
            return f"outline entries {[(g.get('title'), g.get('page')) for g in got]}, expected {[(w['title'], w['page']) for w in want]} (title, page from 1)"
    if "marks" in exp:
        w = _marks(exp["marks"], rd, doc)
        if w:
            return w
    if "tokens" in exp:
        words = [t for p in doc.pages for it in p.items if it["op"] == "text" for t in it["text"].split()]
        for tok, n in exp["tokens"].items():
            if words.count(tok) != n:
                return f"the word {tok!r} occurs {words.count(tok)} time(s) in the document text, expected {n}"
    for want in exp.get("toc_lines", []):
        w = _toc_line(want, doc)
        if w:
            return w
    if exp.get("no_dates"):
        for k in ("CreationDate", "ModDate"):
            if k in info:
                return f"Info /{k} is written ({info[k]!r}); output must not depend on the clock"
        for k in R.xmp(rd) or {}:
            if "Date" in k:
                return f"XMP {k} is written; output must not depend on the clock"
    return None


def _lines(page) -> list[str]:
    """The text runs of a page joined into lines: runs on one baseline (within half a point), left to right."""
    runs = sorted((it for it in page.items if it["op"] == "text"), key=lambda it: (round(it["baseline"] * 2), it["x0"]))
    out, cur = [], None
    for it in runs:
        key = round(it["baseline"] * 2)
        if cur is None or key != cur[0]:
            cur = [key, []]
            out.append(cur)
        cur[1].append(it["text"])
    return [" ".join(c[1]) for c in out]


def _toc_line(want, doc) -> str | None:
    lines = _lines(doc.pages[want["page"]])
    ok = [ln for ln in lines if ln.startswith(want["starts"]) and ln.endswith(want["ends"])]
    return None if ok else f"page {want['page']} has no line that starts with {want['starts']!r} and ends with {want['ends']!r}; lines: {lines}"


def _marks(m, rd, doc) -> str | None:
    """Printer's marks (PdfPrinterMarks): crop marks are a horizontal and a vertical line at each trim corner reaching away from the page,
    registration marks a circle of `circle` points with a cross hair one and a half times as long, centred on each side's trim edge; every
    mark is an artifact, `offset` points from the bleed box and inside the media box. Expected shapes are built from the boxes and compared
    with the artifact strokes outside the bleed box, in device space (y down)."""
    if "media" in m:
        w = _boxes(rd, {"0": {"MediaBox": m["media"], "BleedBox": m["bleed"], **({"TrimBox": m["trim"]} if "trim" in m else {})}})
        if w:
            return w
    H = m["media"][3] - m["media"][1]
    bx0, by0, bx1, by1 = m["bleed"]
    got = []
    for p in doc.pages[:1]:
        for it in p.items:
            if it["op"] != "stroke":
                continue
            x0, y0, x1, y1 = it["bbox"]
            inside = bx0 <= x0 and x1 <= bx1 and by0 <= H - y1 and H - y0 <= by1
            if not inside:
                if not it.get("artifact"):
                    return f"a stroke {it['bbox']} in the slug is not marked as an artifact"
                got.append(tuple(round(v, 2) for v in it["bbox"]))
    if m.get("none"):
        return f"{len(got)} stroke(s) in the slug, expected none: {got[:4]}" if got else None
    off, ln = m["offset"], m["length"]
    tx0, ty0, tx1, ty1 = m["trim"]
    want = []

    def seg(xa, ya, xb, yb):  # y up -> y down; the reader reports a bounding box with min first
        ya, yb = H - ya, H - yb
        want.append((min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)))
    if m.get("crop"):
        for cy in (ty0, ty1):
            seg(bx0 - off - ln, cy, bx0 - off, cy)
            seg(bx1 + off, cy, bx1 + off + ln, cy)
        for cx in (tx0, tx1):
            seg(cx, by0 - off - ln, cx, by0 - off)
            seg(cx, by1 + off, cx, by1 + off + ln)
    if m.get("registration"):
        c, cr = m["circle"], m["cross"]
        mx, my = (tx0 + tx1) / 2, (ty0 + ty1) / 2
        for cx, cy in ((bx0 - off - cr / 2, my), (bx1 + off + cr / 2, my), (mx, by0 - off - cr / 2), (mx, by1 + off + cr / 2)):
            want.append((cx - c / 2, H - cy - c / 2, cx + c / 2, H - cy + c / 2))
            seg(cx - cr / 2, cy, cx + cr / 2, cy)
            seg(cx, cy - cr / 2, cx, cy + cr / 2)
    for g in got:
        if not any(all(abs(a - b) <= 0.02 for a, b in zip(g, w)) for w in want):
            return f"unexpected mark {g}; expected shapes {sorted(round(v, 2) for v in want[0])} ... ({len(want)} in all)"
    for w in want:
        if not any(all(abs(a - b) <= 0.02 for a, b in zip(g, w)) for g in got):
            return f"no mark at {tuple(round(v, 2) for v in w)}; slug strokes: {sorted(got)[:12]}"
    return None


def _debug(d, doc) -> str | None:
    """The debug overlay: red strokes around the element boxes, the element names as red text; all of it artifacts."""
    red = "#ff0000"
    strokes = [(p.index, it) for p in doc.pages for it in p.items if it["op"] == "stroke" and it.get("stroke_color") == red]
    texts = [(p.index, it) for p in doc.pages for it in p.items if it["op"] == "text" and it.get("color") == red]
    if d.get("absent"):
        return f"{len(strokes)} red stroke(s) and {len(texts)} red text run(s) drawn with debug off" if strokes or texts else None
    for b in d.get("boxes", []):
        if not any(all(_num(x, y, 0.02) for x, y in zip(it["bbox"], b)) for _, it in strokes):
            return f"no red stroke around the box {b}; red strokes: {[[round(v, 2) for v in it['bbox']] for _, it in strokes][:8]}"
    for n in d.get("names", []):
        if not any(n in it["text"] for _, it in texts):
            return f"no red text names {n!r}; red text: {[it['text'] for _, it in texts][:8]}"
    if d.get("artifacts") and not all(it.get("artifact") for _, it in strokes + texts):
        return "debug drawing is not marked as artifact"
    return None


def judge(case, resp):
    exp = case.expect
    if resp["status"] == "error":
        return f"the adapter failed: {resp['error'].get('message', '')[:300]}"
    if "refused" in exp:
        return _refused(exp["refused"], resp)
    if resp.get("refused"):
        r = resp["refused"]
        return f"the library refused the document ({r['kind']}): {r['message'][:300]}"
    pdf = base64.b64decode(resp["pdf"])
    password = exp.get("password")
    shown = pdf
    try:
        if password is not None:
            # Encryption draws fresh random numbers (ISO 32000-2 7.6.4.4: the AES initialisation vector), so two encrypted files differ
            # in bytes; what must not differ is the file once it is decrypted.
            # The second element of /ID is made up of that same randomness, so it is masked; the rest must match.
            shown = R.decrypt(pdf, password)
            mask = lambda b: re.sub(rb"(/ID\s*\[\s*<[0-9a-fA-F]*>\s*)<[0-9a-fA-F]*>", rb"\1<>", b)
            if mask(shown) != mask(R.decrypt(base64.b64decode(resp["pdf_again"]), password)):
                return "two layouts of the same description are not identical once decrypted"
            if "encryption" in exp:
                why = _encryption(exp["encryption"], pdf, password)
                if why:
                    return why
        elif pdf != base64.b64decode(resp["pdf_again"]):
            return "two layouts of the same description are not byte-identical"
        if "other_id" in exp and exp["other_id"].get("differs") and base64.b64decode(resp["pdf_other_id"]) == pdf:
            return "a different document id gave the same bytes"
        if exp.get("qpdf", True):
            rc, txt = readback.qpdf_check(pdf, password)
            if rc != 0:
                return f"qpdf --check rejects the file ({rc}): {txt[-300:]}"
        try:
            doc = layout_pdf.read(shown)
        except (ValueError, KeyError, TypeError, IndexError, RecursionError) as e:
            return f"the output PDF cannot be read: {type(e).__name__}: {e}"
        diags = resp.get("diagnostics", [])
        why = L.evaluate(case, doc, [d["message"] for d in diags])
        if why:
            return why
        if "doc" in exp:
            why = _doc(exp["doc"], shown, doc)
            if why:
                return why
        if "model" in exp:
            why = sub(exp["model"], resp["model"], "model")
            if why:
                return why
        if "diagnostics" in exp:
            why = _diagnostics(exp["diagnostics"], diags)
            if why:
                return why
        if "pages_returned" in exp and resp.get("pages_returned") != exp["pages_returned"]:
            return f"Render answered {resp.get('pages_returned')} pages, expected {exp['pages_returned']}"
        if "probe" in exp:
            why = _probe(exp["probe"], resp["probe"], len(pdf))
            if why:
                return why
        fl = exp.get("verapdf", [])
        for f in [fl] if isinstance(fl, str) else fl:
            rep = verapdf.validate(shown, f)
            if not rep.compliant:
                return f"veraPDF {verapdf.version()} rejects the file for {f}: {rep.summary()}"
        if "pdftotext" in exp:
            pages = readback.pdftotext_pages(shown, password)
            if pages is not None:
                full = " ".join(pages)
                last = -1
                for tok in exp["pdftotext"]["order"]:
                    j = full.find(tok, last + 1)
                    if j < 0:
                        return f"pdftotext's text {full[:200]!r} has no {tok!r} after position {last}"
                    last = j
    except (readback.ToolMissing, RuntimeError) as e:
        return f"witness: {e}"
    return L.invariants(case, doc)


class _Shim:
    def __init__(self, j):
        self.j = j


def _encryption(want, pdf, password) -> str | None:
    """What qpdf reports for the encrypted file: R, V, bits, P, ciphers, permission capabilities; passwords that open it and ones that do not."""
    enc = readback.qpdf_json(pdf, password, True, keys=("encrypt",))
    return readback._judge_encrypt(None, {"encrypt": want}, pdf, _Shim(enc), None, None)


def _probe(e, pr, size) -> str | None:
    """The adapter lists the probes of both layouts it makes; the first `pages` belong to the file judged. A streaming writer hands
    finished pages to the stream while later pages are still being laid out, in whatever block size it buffers: bytes appear well
    before the last page, never shrink, and most of the file is out by the last page."""
    n = e["pages"]
    if len(pr) < n:
        return f"{len(pr)} probes recorded, expected one per page ({n})"
    pr = pr[:n]
    k = e.get("from_page", n // 2)
    if pr[k] <= 0:
        return f"no byte is on the stream when page {k} of {n} is drawn: {pr[k - 2:k + 3]}; the pages are not written as they are laid out"
    if any(b < a for a, b in zip(pr, pr[1:])):
        return f"the output stream shrinks: {pr[:8]}"
    if pr[-1] < e.get("min_ratio", 0.5) * size:
        return f"at the last page {pr[-1]} of {size} bytes are written, expected at least {e.get('min_ratio', 0.5):.0%}"
    return None
