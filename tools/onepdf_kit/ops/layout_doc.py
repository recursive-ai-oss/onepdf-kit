"""Operation `layout_doc`: a laid-out document judged as a whole file (docs/suite-layout.md, "Documents").

The adapter lays out `args.document` (the element-tree schema of the `layout` operation), applies `args.after` calls to the
finished document, produces the file through the route in `args.output` (`bytes`, `stream`, `path`, `pdf_document`,
`render_document`, `render_writer`, `save_options`, `pdf_document_save`) and answers the bytes twice, the diagnostics with
their element paths, a read-back of the document model, and, when layout refuses, the refusal with its path and sizes.

The case's `expect` has the keys of the `layout` operation (`pages`, `page_size`, `checks`, `invariants`, `overflow_ok`,
`overlap_ok`) and:

    refused          {kind, path, path_contains, available: [w, h], requested: [w, h], message_contains: [...]}: layout must refuse
    doc              what the file says (see `_doc`): info, xmp, catalog, boxes, labels, struct, ...
    model            subset of the adapter's read-back of the LayoutDocument (document, options, pages)
    diagnostics      {expect: [{path, path_prefix, message_contains}]} each must match one diagnostic; `none: true` for none
    probe            {from_page, min_ratio}: bytes already written when a page is drawn (streaming)
    pages_returned   the page count Render answers
    other_id         the second file made with another document id: `differs: true`
    verapdf          flavour or list: veraPDF must call the file compliant
    pdftotext        {order: [tokens]}: pdftotext's text holds the tokens in order
    password         the user password of an encrypted output; the file is decrypted by qpdf before it is read

Every file is also read by `qpdf --check` (clean unless `expect.qpdf: false`). Nothing here uses another library's bytes.
"""

from __future__ import annotations

import base64

from .. import readback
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
        if s not in r["message"]:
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
        want = exp["stream_filter"]
        for i in range(rd.n_pages()):
            c = rd.page_dict(i).get("Contents")
            for s in ([c] if isinstance(c, dict) else c or []):
                f = (s.get("__stream__") or {}).get("Filter") if isinstance(s, dict) else None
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
    if exp.get("no_dates"):
        for k in ("CreationDate", "ModDate"):
            if k in info:
                return f"Info /{k} is written ({info[k]!r}); output must not depend on the clock"
        for k in R.xmp(rd) or {}:
            if "Date" in k:
                return f"XMP {k} is written; output must not depend on the clock"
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
            shown = R.decrypt(pdf, password)
            if shown != R.decrypt(base64.b64decode(resp["pdf_again"]), password):
                return "two layouts of the same description are not identical once decrypted"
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
            from .. import layout_vera
            rep = layout_vera.validate(shown, f)
            if not rep.compliant:
                return f"veraPDF {layout_vera.version()} rejects the file for {f}: {rep.summary()}"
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
    except Exception as e:  # layout_vera.ToolMissing
        if type(e).__name__ == "ToolMissing":
            return f"witness: {e}"
        raise
    return L.invariants(case, doc)


def _probe(e, pr, size) -> str | None:
    if len(pr) < e.get("min_count", 2):
        return f"{len(pr)} probes recorded"
    k = e.get("from_page", 2)
    if any(b <= 0 for b in pr[k:]):
        return f"bytes already written when pages {k}.. are drawn: {pr[k:k + 6]}, expected data on the stream"
    if any(b < a for a, b in zip(pr, pr[1:])):
        return f"the output stream shrinks: {pr[:8]}"
    if pr[-1] < e.get("min_ratio", 0.5) * size:
        return f"at the last page {pr[-1]} of {size} bytes are written, expected at least {e.get('min_ratio', 0.5):.0%}"
    return None
