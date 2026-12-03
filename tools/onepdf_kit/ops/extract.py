"""`extract`: text extraction, judged on the versioned extraction JSON (docs/extraction-json.md).

Request: the PDF as `input` (none for `via: analyze`, which carries the glyphs in `args.page`). `args`:
`via` (page, document, extractor, try-create, extractor-document, analyze), `options` (the extraction options by
name), `pages`, `json` (`includeGlyphs`, `indented`), `texts` (modes whose plain text to report per page),
`readGlyphs`, `flag`, `raw` (also report the JSON text as written), `open.password`.

Judging (docs/suite-extract.md): only what an expectation states is compared. Text and order are exact;
geometry is within the precision of the form.
"""

from __future__ import annotations

import json
import re

from ..cases import read_ref, CaseError, b64

VIA = {"page", "document", "extractor", "try-create", "extractor-document", "analyze"}
GEOM_TOL = 0.0011          # one unit of the last decimal the form writes, plus rounding noise
ERROR_CATEGORIES = {"format", "limit", "password", "encryption", "other"}


def request(case):
    op = case.operation
    args = dict(op.get("args", {}))
    via = args.get("via", "page")
    if via not in VIA:
        raise CaseError(f"{case.where}: unknown via {via!r}")
    if via == "analyze":
        if "page" not in args:
            raise CaseError(f"{case.where}: via analyze needs args.page")
        return {"input": ""}, args
    if "input" not in op:
        raise CaseError(f"{case.where}: an extraction needs an input")
    return {"input": b64(read_ref(case.base, op["input"]))}, args


def near(a, b, tol=GEOM_TOL) -> bool:
    return isinstance(b, (int, float)) and not isinstance(b, bool) and abs(a - b) <= tol


def seq_near(exp, act, tol=GEOM_TOL) -> bool:
    return isinstance(act, list) and len(act) == len(exp) and all(near(x, y, tol) for x, y in zip(exp, act))


def norm_text(s: str) -> str:
    """Plain text compared without trailing white space on any line and without trailing line feeds."""
    return "\n".join(l.rstrip(" \t") for l in s.split("\n")).rstrip("\n")


def _glyph(i, e, a, extra, where):
    for k, v in e.items():
        if k in ("fontGroup", "span", "copy_text"):
            continue
        src = extra if k in ("actualText", "ascent", "descent", "origin", "quad", "clipped", "fillColor", "applied") else a
        if src is None:
            return f"{where}: glyph {i} {k}: the answer has no such member"
        got = src.get(k)
        if k in ("size", "advance", "ascent", "descent"):
            if not near(v, got):
                return f"{where}: glyph {i} {k}: expected {v}, got {got!r} (text {a.get('text')!r})"
        elif k in ("matrix", "bounds", "origin", "quad", "applied"):
            if not seq_near(v, got):
                return f"{where}: glyph {i} {k}: expected {v}, got {got!r} (text {a.get('text')!r})"
        elif got != v:
            return f"{where}: glyph {i} {k}: expected {v!r}, got {got!r} (text {a.get('text')!r})"
    return None


def _glyphs(exp, act, extras, where, groups):
    if not isinstance(act, list):
        return f"{where}: no glyph list"
    if len(exp) != len(act):
        return f"{where}: expected {len(exp)} glyphs, got {len(act)}: {''.join(g.get('text', '?') for g in act)[:80]!r}"
    fmap, rmap, smap = groups
    spans = {}
    for i, (e, a) in enumerate(zip(exp, act)):
        d = _glyph(i, e, a, extras[i] if extras and i < len(extras) else None, where)
        if d:
            return d
        if "fontGroup" in e:
            fid = a.get("fontId")
            if not isinstance(fid, int) or fid < 0:
                return f"{where}: glyph {i} has no font id ({fid!r})"
            if fmap.setdefault(e["fontGroup"], fid) != fid:
                return f"{where}: glyph {i}: font group {e['fontGroup']} has font ids {fmap[e['fontGroup']]} and {fid}"
            if rmap.setdefault(fid, e["fontGroup"]) != e["fontGroup"]:
                return f"{where}: glyph {i}: font id {fid} stands for groups {rmap[fid]} and {e['fontGroup']}"
        if "copy_text" in e:
            ex = extras[i] if extras and i < len(extras) else {}
            if ex.get("copyText") != e["copy_text"] or ex.get("copySameMatrix") is not True:
                return f"{where}: glyph {i}: WithText gave {ex.get('copyText')!r} (same geometry: {ex.get('copySameMatrix')}), expected {e['copy_text']!r} with the same geometry"
        if "span" in e:
            s = extras[i]["span"] if extras else None
            if (e["span"] == 0) != (s == 0):
                return f"{where}: glyph {i}: expected span {'none' if e['span'] == 0 else 'some'}, got {s}"
            if e["span"]:
                if spans.setdefault(e["span"], s) != s or smap.setdefault(s, e["span"]) != e["span"]:
                    return f"{where}: glyph {i}: span numbers do not follow the spans' membership"
    return None


def _words(exp, act, where):
    if not isinstance(act, list) or len(exp) != len(act):
        return f"{where}: expected {len(exp)} words {[w['text'] for w in exp]!r}, got {[w.get('text') for w in act] if isinstance(act, list) else act!r}"
    for i, (e, a) in enumerate(zip(exp, act)):
        w = f"{where}/word {i}"
        if "text" in e and a.get("text") != e["text"]:
            return f"{w}: expected text {e['text']!r}, got {a.get('text')!r}"
        if "bounds" in e and not seq_near(e["bounds"], a.get("bounds")):
            return f"{w} ({e.get('text')!r}): expected bounds {e['bounds']}, got {a.get('bounds')}"
        if "visible" in e and a.get("visible") != e["visible"]:
            return f"{w} ({e.get('text')!r}): expected visible {e['visible']}, got {a.get('visible')}"
        if "glyph_set" in e and sorted(a.get("glyphs", [])) != e["glyph_set"]:
            return f"{w} ({e.get('text')!r}): expected glyph indices {e['glyph_set']} in any order, got {a.get('glyphs')}"
        if "glyphs" in e and a.get("glyphs") != e["glyphs"]:
            return f"{w} ({e.get('text')!r}): expected glyph indices {e['glyphs']}, got {a.get('glyphs')}"
    return None


def _lines(exp, act, where):
    if not isinstance(act, list) or len(exp) != len(act):
        return f"{where}: expected {len(exp)} lines {[l['text'] for l in exp]!r}, got {[l.get('text') for l in act] if isinstance(act, list) else act!r}"
    for i, (e, a) in enumerate(zip(exp, act)):
        w = f"{where}/line {i}"
        for k in ("text", "direction", "vertical", "cells"):
            if k in e and a.get(k) != e[k]:
                return f"{w}: expected {k} {e[k]!r}, got {a.get(k)!r}"
        if "bounds" in e and not seq_near(e["bounds"], a.get("bounds")):
            return f"{w} ({e.get('text')!r}): expected bounds {e['bounds']}, got {a.get('bounds')}"
        if "words" in e:
            d = _words(e["words"], a.get("words"), w)
            if d:
                return d
    return None


def _blocks(exp, act, where):
    if not isinstance(act, list) or len(exp) != len(act):
        return f"{where}: expected {len(exp)} blocks, got {len(act) if isinstance(act, list) else act!r}: " \
               f"expected {[[l['text'] for l in b['lines']] for b in exp]!r}, got {[[l.get('text') for l in b.get('lines', [])] for b in act] if isinstance(act, list) else ''!r}"
    for i, (e, a) in enumerate(zip(exp, act)):
        w = f"{where}/block {i}"
        for k in ("role", "table"):
            if k in e and a.get(k) != e[k]:
                return f"{w}: expected {k} {e[k]!r}, got {a.get(k)!r}"
        if "bounds" in e and not seq_near(e["bounds"], a.get("bounds")):
            return f"{w}: expected bounds {e['bounds']}, got {a.get('bounds')}"
        if "lines" in e:
            d = _lines(e["lines"], a.get("lines"), w)
            if d:
                return d
    return None


NUMBER = re.compile(r'(?<![\w."])-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w."])')
ORDER = {"page": ["index", "width", "height", "usedStructureTree", "diagnostics", "text", "blocks", "glyphs"],
         "block": ["role", "table", "bounds", "lines"],
         "line": ["direction", "vertical", "bounds", "cells", "text", "words"],
         "word": ["text", "bounds", "visible", "glyphs"],
         "glyph": ["text", "font", "fontId", "size", "matrix", "advance", "bounds", "vertical", "color", "renderMode", "visible", "mcid"]}


def _form(raw: str, indented: bool, where: str):
    """The written form: member order, number spelling and white space (docs/extraction-json.md)."""
    if raw.startswith("\ufeff"):
        return f"{where}: the text starts with a byte-order mark"
    try:
        doc = json.loads(raw, object_pairs_hook=lambda pairs: pairs)
    except ValueError as e:
        return f"{where}: not JSON: {e}"
    top = [k for k, _ in doc]
    if top[:4] != ["format", "version", "pageCount", "pages"]:
        return f"{where}: top-level members {top}"
    bad = []

    def visit(v, kind):
        if isinstance(v, list) and v and isinstance(v[0], tuple):      # an object
            keys = [k for k, _ in v]
            order = ORDER.get(kind)
            if order:
                want = [k for k in order if k in keys]
                if keys != want:
                    bad.append(f"{kind} members {keys}, expected the order {want}")
            for k, x in v:
                visit(x, {"blocks": "block", "lines": "line", "words": "word", "glyphs": "glyph", "pages": "page"}.get(k, ""))
        elif isinstance(v, list):
            for x in v:
                visit(x, kind[:-1] if kind.endswith("s") else kind)

    visit(doc, "")
    if bad:
        return f"{where}: {bad[0]}"
    # numbers: outside strings
    stripped = re.sub(r'"(?:[^"\\]|\\.)*"', '""', raw)
    for m in NUMBER.finditer(stripped):
        t = m.group(0)
        if "e" in t or "E" in t:
            return f"{where}: number {t} has an exponent"
        if t == "-0" or t.startswith("-0."):
            if float(t) == 0:
                return f"{where}: negative zero written as {t}"
        if "." in t:
            frac = t.split(".")[1]
            if len(frac) > 3:
                return f"{where}: number {t} has more than three decimals"
            if frac.endswith("0"):
                return f"{where}: number {t} has a trailing zero"
    for m in re.finditer(r'\\u([0-9a-fA-F]{4})', raw):
        if int(m.group(1), 16) >= 0x20:
            return f"{where}: the escape {m.group(0)} is not needed (only control characters are escaped)"
    has_ws = bool(re.search(r"\s", stripped))
    if indented and not ("\n" in raw and re.search(r"\n\s+\"", raw)):
        return f"{where}: expected indented output"
    if not indented and has_ws:
        return f"{where}: expected compact output, found white space"
    return None


def _page(i, e, resp, groups):
    where = f"page {i}"
    ex = resp["extraction"]["pages"]
    if i >= len(ex):
        return f"{where}: the answer has {len(ex)} pages"
    a = ex[i]
    extra = resp.get("pages", [{}] * (i + 1))[i] if resp.get("pages") else {}
    for k, jk in (("width", "width"), ("height", "height")):
        if k in e and not near(e[k], a.get(jk), 0.0011):
            return f"{where}: expected {k} {e[k]}, got {a.get(jk)!r}"
    if "index" in e and a.get("index") != e["index"]:
        return f"{where}: expected index {e['index']}, got {a.get('index')}"
    if "used_structure_tree" in e and a.get("usedStructureTree") != e["used_structure_tree"]:
        return f"{where}: expected usedStructureTree {e['used_structure_tree']}, got {a.get('usedStructureTree')}"
    if "diagnostics" in e:
        n = len(a.get("diagnostics", []))
        if (e["diagnostics"] == "none") != (n == 0):
            return f"{where}: expected diagnostics {e['diagnostics']!r}, got {a.get('diagnostics')}"
    if "text" in e and norm_text(a.get("text", "")) != norm_text(e["text"]):
        return f"{where}: expected text {e['text']!r}, got {a.get('text')!r}"
    text = a.get("text", "")
    if "squeezed" in e and re.sub(r"\s+", "", text) != re.sub(r"\s+", "", e["squeezed"]):
        return f"{where}: expected text without white space {e['squeezed']!r}, got {text!r}"
    for sub in e.get("contains", []):
        if sub not in text:
            return f"{where}: the text lacks {sub!r}: {text!r}"
    at = 0
    for sub in e.get("in_order", []):
        k = text.find(sub, at)
        if k < 0:
            return f"{where}: expected {sub!r} in the text after position {at}; text is {text[:300]!r}"
        at = k + len(sub)
    for sub in e.get("absent", []):
        if sub in text:
            return f"{where}: the text holds {sub!r}: {text!r}"
    if "blocks" in e:
        d = _blocks(e["blocks"], a.get("blocks"), where)
        if d:
            return d
    if "wordCount" in extra:
        n = sum(len(l.get("words", [])) for b in a.get("blocks", []) for l in b.get("lines", []))
        if extra["wordCount"] != n:
            return f"{where}: PdfPageText.Words has {extra['wordCount']} words, the blocks hold {n}"
    if "page_text" in e and norm_text(extra.get("text", "")) != norm_text(e["page_text"]):
        return f"{where}: PdfPageText.Text: expected {e['page_text']!r}, got {extra.get('text')!r}"
    if "glyph_count" in extra or "glyph_count" in e:
        if "glyph_count" in e and extra.get("glyphCount") != e["glyph_count"]:
            return f"{where}: expected {e['glyph_count']} glyphs kept, got {extra.get('glyphCount')}"
    if "json_glyph_count" in e and len(a.get("glyphs", [])) != e["json_glyph_count"]:
        return f"{where}: expected {e['json_glyph_count']} glyphs in the JSON, got {len(a.get('glyphs', []))}"
    if "glyph_texts" in e:
        got = [g.get("text") for g in a.get("glyphs", [])]
        if got != e["glyph_texts"]:
            return f"{where}: expected glyph texts {e['glyph_texts']!r}, got {got!r}"
    if "glyphs" in e:
        d = _glyphs(e["glyphs"], a.get("glyphs"), extra.get("glyphs"), where, groups)
        if d:
            return d
    return None


def judge(case, resp) -> str | None:
    exp = case.expect
    if exp["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {exp['category']!r}, the library answered"
        cat = resp["error"]["category"]
        return None if cat == exp["category"] else f"expected error category {exp['category']!r}, got {cat!r}: {resp['error'].get('message', '')[:200]}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    ext = resp.get("extraction")
    if not isinstance(ext, dict):
        return "no extraction in the answer"
    if ext.get("format") != "onepdf.extraction" or ext.get("version") != 1:
        return f"format {ext.get('format')!r} version {ext.get('version')!r}, expected onepdf.extraction 1"
    if "page_count" in exp and ext.get("pageCount") != exp["page_count"]:
        return f"pageCount: expected {exp['page_count']}, got {ext.get('pageCount')}"
    if ext.get("pageCount") != len(ext.get("pages", [])):
        return f"pageCount {ext.get('pageCount')} but {len(ext.get('pages', []))} pages"
    if "extractor_page_count" in exp and resp.get("extractorPageCount") != exp["extractor_page_count"]:
        return f"extractor PageCount: expected {exp['extractor_page_count']}, got {resp.get('extractorPageCount')}"
    groups = ({}, {}, {})
    pages = exp.get("pages", [])
    if pages and len(pages) != len(ext["pages"]):
        return f"expected {len(pages)} pages, got {len(ext['pages'])}"
    for i, e in enumerate(pages):
        d = _page(i, e, resp, groups)
        if d:
            return d
    for i, t in enumerate(exp.get("texts", [])):
        got = (resp.get("texts") or [])[i] if i < len(resp.get("texts") or []) else {}
        for mode, text in t.items():
            if mode not in got:
                return f"page {i}: no {mode} text in the answer"
            if norm_text(got[mode]) != norm_text(text):
                return f"page {i}: {mode} text: expected {text!r}, got {got[mode]!r}"
    for i, e in enumerate(exp.get("read_glyphs", [])):
        got = (resp.get("readGlyphs") or [])[i] if i < len(resp.get("readGlyphs") or []) else None
        if got is None or got["count"] != e["count"] or got["text"] != e["text"]:
            return f"page {i}: ReadGlyphs: expected {e['count']} glyphs {e['text']!r}, got {got!r}"
    if "json_form" in exp:
        spec = exp["json_form"]
        if resp.get("jsonFormat") != "onepdf.extraction" or resp.get("jsonVersion") != 1:
            return f"PdfExtractionJson.Format/Version: got {resp.get('jsonFormat')!r} {resp.get('jsonVersion')!r}"
        for key in ("jsonText", "jsonWritten"):
            if key in resp:
                d = _form(resp[key], spec.get("indented", False), key)
                if d:
                    return d
        if "jsonText" not in resp or ("jsonWritten" not in resp and spec.get("written", True)):
            return "the answer lacks the written JSON"
        if spec.get("written", True) and resp["jsonText"] != resp["jsonWritten"]:
            return "Write and ToJson wrote different text"
        if json.loads(resp["jsonText"]) != ext:
            return "the JSON text and the reported extraction differ"
    return None
