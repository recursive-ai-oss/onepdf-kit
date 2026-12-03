"""The sections of an output expectation (see editjudge.py): each reads the saved file through qpdf's reading and returns
a problem text, or None when what it finds is what the case lists."""

from __future__ import annotations

import re
import subprocess

from .. import editread
from ..editread import Reading
from .editjudge import norm, partial, show

_READINGS: dict = {}


def reading_of(original: bytes) -> Reading | None:
    if not original:
        return None
    key = hash(original)
    if key not in _READINGS:
        _READINGS[key] = Reading(original)
    return _READINGS[key]


def raw_string(pdf: bytes, number: int, key: str) -> bytes | None:
    """The bytes of a string-valued entry as the file stores them, from `qpdf --show-object` (it prints the parsed object,
    keeping every byte of a string)."""
    t, p = editread._file(pdf)
    with t:
        r = subprocess.run([editread.qpdf_path(), f"--show-object={number}", "--decode-level=none", p], capture_output=True)
    text = r.stdout
    m = re.search(rb"/" + re.escape(key.encode()) + rb"\s*(\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>)", text)
    if not m:
        return None
    tok = m.group(1)
    if tok[:1] == b"<":
        h = re.sub(rb"\s", b"", tok[1:-1])
        return bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
    body = tok[1:-1]
    simple = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}
    return re.sub(rb"\\([nrtbf()\\]|[0-7]{1,3}|\r?\n)", lambda x: simple.get(x.group(1), b"" if x.group(1)[:1] in (b"\r", b"\n") else bytes([int(x.group(1), 8) & 255])), body)


# -- form fields ---------------------------------------------------------------------------------------------

def _field_map(rd: Reading) -> dict:
    return {f["name"]: f for f in rd.fields()}


def section_field_names(rd, want, out, original):
    got = [f["name"] for f in rd.fields()]
    return None if got == want else f"expected the fields {want}, found {got}"


def section_fields(rd, want, out, original):
    fm = _field_map(rd)
    for name, spec in want.items():
        f = fm.get(name)
        if spec.get("present") is False:
            if f is not None:
                return f"{name}: the field is still in the form"
            continue
        if f is None:
            return f"{name}: no such field in the saved file (fields: {list(fm)})"
        if "value" in spec:
            got = rd.field_value(f)
            if got != spec["value"]:
                return f"{name}: /V is {show(got)}, expected {show(spec['value'])}"
        if "values_equal_array" in spec:
            got = rd.field_value(f)
            if got != spec["values_equal_array"]:
                return f"{name}: /V is {show(got)}, expected the array {show(spec['values_equal_array'])}"
        if "as" in spec:
            got = [rd.name(w["dict"].get("/AS")) for w in f["widgets"]]
            if got != spec["as"]:
                return f"{name}: the widgets' /AS are {got}, expected {spec['as']}"
        if "i" in spec:
            got = rd.deref(f["dict"].get("/I"))
            if spec["i"] is None:
                if got is not None:
                    return f"{name}: /I is {got}, expected none"
            elif got != spec["i"]:
                return f"{name}: /I is {got}, expected {spec['i']}"
        if "rv" in spec and spec["rv"] == "absent" and "/RV" in f["dict"]:
            return f"{name}: a stale /RV is still there"
        if "raw_v_hex" in spec:
            got = raw_string(out, f["number"], "V") if f["number"] else None
            if got is None or got.hex() != spec["raw_v_hex"]:
                return f"{name}: /V is stored as {got.hex() if got is not None else None}, expected {spec['raw_v_hex']}"
        if "dv" in spec:
            got = rd.text(f["dict"], "DV")
            if got != spec["dv"]:
                return f"{name}: /DV is {show(got)}, expected {show(spec['dv'])}"
        if "has_key" in spec:
            for k, present in spec["has_key"].items():
                if (("/" + k) in f["dict"]) != present:
                    return f"{name}: key /{k} {'is missing' if present else 'is present'}"
        if "aa_kept" in spec and ("/AA" in f["dict"]) != spec["aa_kept"]:
            return f"{name}: the /AA actions {'are gone' if spec['aa_kept'] else 'appeared'}"
    return None


def section_acroform(rd, want, out, original):
    af = rd.acroform()
    if want == "absent":
        return None if af is None else "the file still has an /AcroForm"
    if af is None:
        return "the file has no /AcroForm"
    if "need_appearances" in want:
        got = rd.deref(af.get("/NeedAppearances"))
        exp = want["need_appearances"]
        if exp == "absent":
            if "/NeedAppearances" in af:
                return f"/NeedAppearances is present ({got})"
        elif (got is True) != exp:
            return f"/NeedAppearances is {got}, expected {exp}"
    if "fields" in want:
        got = rd.deref(af.get("/Fields"))
        if not isinstance(got, list) or len(got) != want["fields"]:
            return f"/Fields has {len(got) if isinstance(got, list) else got} entries, expected {want['fields']}"
    if "co" in want:
        got = rd.deref(af.get("/CO"))
        if (got is not None) != want["co"]:
            return f"/CO is {'present' if got is not None else 'absent'}"
    return None


def _ap_n(rd: Reading, w: dict):
    ap = rd.dict_of(w.get("/AP"))
    return rd.deref(ap.get("/N")) if ap else None


def section_widgets(rd, want, out, original):
    fm = _field_map(rd)
    orig = reading_of(original)
    ofm = _field_map(orig) if orig else {}
    for name, specs in want.items():
        f = fm.get(name)
        if f is None:
            return f"{name}: no such field (fields: {list(fm)})"
        if len(specs) != len(f["widgets"]):
            return f"{name}: {len(f['widgets'])} widgets, expected {len(specs)}"
        for wi, (spec, w) in enumerate(zip(specs, f["widgets"])):
            at = f"{name} widget {wi}"
            d = w["dict"]
            n = _ap_n(rd, d)
            if "ap" in spec:
                kind = "none" if n is None else ("stream" if rd.is_stream(n) else "states")
                if isinstance(spec["ap"], dict):
                    states = sorted(k[1:] for k in n) if isinstance(n, dict) and not rd.is_stream(n) else None
                    if states != sorted(spec["ap"]["states"]):
                        return f"{at}: /AP /N has the states {states}, expected {spec['ap']['states']}"
                elif kind != spec["ap"]:
                    return f"{at}: /AP /N is {kind}, expected {spec['ap']}"
            stream = n if rd.is_stream(n) else None
            if "state_streams" in spec:
                if not isinstance(n, dict) or rd.is_stream(n):
                    return f"{at}: /AP /N is not a dictionary of states"
                for st in spec["state_streams"]:
                    if not rd.is_stream(rd.deref(n.get("/" + st))):
                        return f"{at}: state {st} has no appearance stream"
            if "as" in spec and rd.name(d.get("/AS")) != spec["as"]:
                return f"{at}: /AS is {d.get('/AS')}, expected {spec['as']}"
            content = rd.stream_data(stream) if stream else b""
            if "text" in spec:
                got = editread.shown_text(content or b"")
                if "".join(got.split()) != "".join(spec["text"].split()):
                    return f"{at}: the appearance shows {got!r}, expected {spec['text']!r}"
            for sub in spec.get("text_contains", []):
                if "".join(sub.split()) not in "".join(editread.shown_text(content or b"").split()):
                    return f"{at}: the appearance shows {editread.shown_text(content or b'')!r}, which lacks {sub!r}"
            if "min_text_ops" in spec and len(re.findall(rb"\bT[jJ]\b", content or b"")) < spec["min_text_ops"]:
                return f"{at}: the text is drawn with fewer than {spec['min_text_ops']} text operators"
            if "text_empty" in spec and spec["text_empty"] and editread.shown_text(content or b"").strip():
                return f"{at}: the appearance shows text"
            for s in spec.get("content_contains", []):
                if s.encode() not in (content or b""):
                    return f"{at}: the appearance stream lacks {s!r}: {(content or b'')[:300]!r}"
            for s in spec.get("content_absent", []):
                if s.encode() in (content or b""):
                    return f"{at}: the appearance stream has {s!r}"
            for rx in spec.get("content_regex", []):
                if not re.search(rx, (content or b"").decode("latin-1"), re.S):
                    return f"{at}: the appearance stream does not match {rx!r}: {(content or b'')[:300]!r}"
            if spec.get("bbox_fits"):
                if stream is None:
                    return f"{at}: no appearance stream to measure"
                sd = rd.dict_of(stream)
                bbox = rd.nums(sd.get("/BBox"))
                rect = rd.nums(d.get("/Rect"))
                if not bbox or not rect:
                    return f"{at}: appearance without /BBox or widget without /Rect"
                bw, bh = editread.transformed_size(bbox, rd.nums(sd.get("/Matrix")))
                rw, rh = abs(rect[2] - rect[0]), abs(rect[3] - rect[1])
                if abs(bw - rw) > 0.01 or abs(bh - rh) > 0.01:
                    return f"{at}: the appearance box is {bw:.3f} x {bh:.3f} after /Matrix, the widget is {rw:.3f} x {rh:.3f}"
            if "mk" in spec:
                mk = rd.dict_of(d.get("/MK")) or {}
                for k, v in spec["mk"].items():
                    got = rd.deref(mk.get("/" + k))
                    if v is None:
                        if k_present(mk, k):
                            return f"{at}: /MK /{k} is {got}, expected it removed"
                    elif not isinstance(got, list) or len(got) != len(v) or any(abs(a - b) > 1e-3 for a, b in zip(got, v)):
                        return f"{at}: /MK /{k} is {got}, expected {v}"
            if "da" in spec:
                got = effective_da(rd, f, d)
                if got != spec["da"]:
                    return f"{at}: /DA is {got!r}, expected {spec['da']!r}"
            if "da_contains" in spec:
                got = effective_da(rd, f, d)
                for s in spec["da_contains"]:
                    if s not in (got or ""):
                        return f"{at}: /DA {got!r} lacks {s!r}"
            if "da_regex" in spec:
                got = effective_da(rd, f, d)
                for rx in spec["da_regex"]:
                    if not re.search(rx, got or ""):
                        return f"{at}: /DA {got!r} does not match {rx!r}"
            if "da_own" in spec and (("/DA" in d) != spec["da_own"]):
                return f"{at}: the widget {'has' if '/DA' in d else 'has no'} /DA of its own"
            if spec.get("ap_unchanged"):
                of = ofm.get(spec["ap_unchanged"] if isinstance(spec["ap_unchanged"], str) else name)
                if not of or wi >= len(of["widgets"]):
                    return f"{at}: no original widget to compare"
                before = _ap_digest(orig, of["widgets"][wi]["dict"])
                after = _ap_digest(rd, d)
                if before != after:
                    return f"{at}: the stored appearance changed"
            if spec.get("ap_changed"):
                of = ofm.get(name)
                if of and _ap_digest(orig, of["widgets"][wi]["dict"]) == _ap_digest(rd, d):
                    return f"{at}: the appearance did not change"
            if "rect" in spec:
                got = rd.nums(d.get("/Rect"))
                if not got or any(abs(a - b) > 1e-3 for a, b in zip(got, spec["rect"])):
                    return f"{at}: /Rect is {got}"
    return None


def effective_da(rd: Reading, f: dict, d: dict):
    """/DA of a widget: its own, the field's (inherited from parents), then the AcroForm's (ISO 32000-2 12.7.4.3)."""
    for src in (d.get("/DA"), f["inherited"].get("DA"), (rd.acroform() or {}).get("/DA")):
        if src is not None:
            return text_value_of(rd, src)
    return None


def k_present(mk: dict, k: str) -> bool:
    return ("/" + k) in mk and mk["/" + k] not in ([],)


def text_value_of(rd: Reading, v):
    v = rd.deref(v)
    return editread.text_value(v) if isinstance(v, str) else None


def _ap_digest(rd: Reading, d: dict):
    n = _ap_n(rd, d)
    if rd.is_stream(n):
        return ("stream", rd.stream_data(n))
    if isinstance(n, dict):
        return ("states", tuple((k, rd.stream_data(v)) for k, v in sorted(n.items())))
    return ("none",)


# -- pages, annotations and content ------------------------------------------------------------------------

def pdf_date(text: str) -> str | None:
    """`D:YYYYMMDDHHmmSSOHH'mm'` (ISO 32000-2 7.9.4) as the UTC instant `YYYY-MM-DDTHH:MM:SSZ`."""
    import datetime as dt
    m = re.fullmatch(r"D:(\d{4})(\d\d)?(\d\d)?(\d\d)?(\d\d)?(\d\d)?(?:([Zz])(?:\d\d'?(?:\d\d'?)?)?|([+-])(\d\d)(?:'?(\d\d)'?)?)?", text.strip())
    if not m:
        return None
    y, mo, d, h, mi, se = (int(x) if x else (1 if i in (1, 2) else 0) for i, x in enumerate(m.groups()[:6]))
    off = dt.timedelta(0)
    if m.group(8):
        off = dt.timedelta(hours=int(m.group(9)), minutes=int(m.group(10) or 0)) * (1 if m.group(8) == "+" else -1)
    t = dt.datetime(y, mo, d, h, mi, se) - off
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def annot_view(rd: Reading, annots: list, a: dict) -> dict:
    """One annotation as the kit's expectation keys name it."""
    d = a["dict"]
    v = {"subtype": rd.name(d.get("/Subtype")), "number": a["number"]}
    for key, k in (("rect", "Rect"), ("quad_points", "QuadPoints"), ("c", "C"), ("rd", "RD"), ("ic", "IC")):
        n = rd.nums(d.get(f"/{k}"))
        if n is not None:
            v[key] = n
    if v["subtype"] == "Popup":
        v["open"] = False
    ca = rd.deref(d.get("/CA"))
    if isinstance(ca, (int, float)) and not isinstance(ca, bool):
        v["ca"] = float(ca)
    for key, k in (("contents", "Contents"), ("t", "T"), ("nm", "NM"), ("m", "M"), ("overlay_text", "OverlayText")):
        t = rd.text(d, k)
        if t is not None:
            v[key] = t
    f = rd.deref(d.get("/F"))
    if isinstance(f, int) and not isinstance(f, bool):
        v["f"] = f
    sy = rd.name(rd.deref(d.get("/Sy")))
    if sy:
        v["sy"] = sy
    op = rd.deref(d.get("/Open"))
    if isinstance(op, bool):
        v["open"] = op
    by_number = {x["number"]: i for i, x in enumerate(annots)}
    pn = rd.ref_number(d.get("/Popup"))
    if pn is not None:
        v["popup_index"] = by_number.get(pn, -1)
    pn = rd.ref_number(d.get("/Parent"))
    if pn is not None:
        v["parent_index"] = by_number.get(pn, -1)
    v["p"] = rd.ref_number(d.get("/P"))
    apd = rd.dict_of(d.get("/AP"))
    if apd is not None:
        v["ap_number"] = rd.ref_number(apd.get("/N"))
    if "m" in v:
        v["m"] = pdf_date(v["m"]) or v["m"]
    ap = _ap_n(rd, d)
    if rd.is_stream(ap):
        sd = rd.dict_of(ap)
        v["ap"] = {"bbox": rd.nums(sd.get("/BBox")), "matrix": rd.nums(sd.get("/Matrix")), "content": rd.stream_data(ap).decode("latin-1")}
        grp = rd.dict_of(sd.get("/Group"))
        res = rd.dict_of(sd.get("/Resources"))
        gs = rd.dict_of(res.get("/ExtGState")) if res else None
        v["ap"]["blend"] = sorted({rd.name(rd.dict_of(g).get("/BM")) for g in gs.values() if rd.dict_of(g) and "/BM" in rd.dict_of(g)}) if gs else []
        v["ap"]["ca"] = sorted({float(rd.dict_of(g)[k]) for g in gs.values() if rd.dict_of(g) for k in ("/ca", "/CA") if k in rd.dict_of(g)}) if gs else []
        v["ap"]["group"] = grp is not None
    return v


def section_pages(rd, want, out, original):
    pages = rd.pages()
    if "count" in want if isinstance(want, dict) else False:
        if len(pages) != want["count"]:
            return f"{len(pages)} pages, expected {want['count']}"
        want = want.get("each", [])
    for i, spec in enumerate(want):
        if spec is None:
            continue
        if i >= len(pages):
            return f"page {i}: the file has {len(pages)} pages"
        at = f"page {i}"
        annots = rd.annotations(i)
        if "annot_count" in spec and len(annots) != spec["annot_count"]:
            return f"{at}: {len(annots)} annotations ({[rd.name(a['dict'].get('/Subtype')) for a in annots]}), expected {spec['annot_count']}"
        if "annot_subtypes" in spec:
            got = [rd.name(a["dict"].get("/Subtype")) for a in annots]
            if got != spec["annot_subtypes"]:
                return f"{at}: annotations are {got}, expected {spec['annot_subtypes']}"
        if "annots" in spec:
            if len(spec["annots"]) != len(annots):
                return f"{at}: {len(annots)} annotations, expected {len(spec['annots'])}"
            for j, (e, a) in enumerate(zip(spec["annots"], annots)):
                if e is None:
                    continue
                view = annot_view(rd, annots, a)
                e = dict(e)
                apx = e.pop("ap", None)
                rc = e.pop("rect_contains", None)
                if rc is not None:
                    r = view.get("rect")
                    if not r or r[0] > rc[0] + 1e-3 or r[1] > rc[1] + 1e-3 or r[2] < rc[2] - 1e-3 or r[3] < rc[3] - 1e-3:
                        return f"{at} annotation {j}: /Rect {r} does not contain {rc}"
                if "p_page" in e:
                    if view.get("p") != pages[e.pop("p_page")]["number"]:
                        return f"{at} annotation {j}: /P is not the page"
                if "number" in e and e["number"] is not None and e["number"] < 0:
                    e.pop("number")
                d = partial(e, view, f"{at} annotation {j}")
                if d:
                    return d
                if apx is not None:
                    d = _check_ap(apx, view, f"{at} annotation {j} appearance")
                    if d:
                        return d
        if "content" in spec:
            c = rd.page_content(i)
            text = c.decode("latin-1")
            cs = spec["content"]
            if "starts_with" in cs and not text.lstrip().startswith(cs["starts_with"]):
                return f"{at}: the content starts with {text.lstrip()[:30]!r}, expected {cs['starts_with']!r}"
            if "ends_with" in cs and not text.rstrip().endswith(cs["ends_with"]):
                return f"{at}: the content ends with {text.rstrip()[-30:]!r}, expected {cs['ends_with']!r}"
            for s in cs.get("contains", []):
                if s not in text:
                    return f"{at}: the content lacks {s!r}"
            for s in cs.get("absent", []):
                if s in text:
                    return f"{at}: the content still has {s!r}"
            for rx in cs.get("regex", []):
                if not re.search(rx, text, re.S):
                    return f"{at}: the content does not match {rx!r}: {text[:200]!r}"
            for m6 in cs.get("cm", []):
                found = [[float(x) for x in g] for g in re.findall(r"([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+cm\b", text)]
                if not any(all(abs(a - b) < 1e-3 for a, b in zip(f, m6)) for f in found):
                    return f"{at}: no `cm` matrix {m6} in the content (found {found})"
            if "tf_at_most" in cs:
                for sz in re.findall(r"([\d.]+)\s+Tf\b", text):
                    if float(sz) > cs["tf_at_most"]:
                        return f"{at}: text set at {sz} pt, more than {cs['tf_at_most']}"
            if "q_balanced" in cs:
                ops = re.findall(r"(?<![\w/.])(q|Q)(?![\w.])", re.sub(r"\((?:\\.|[^\\()])*\)", "()", text))
                depth = 0
                for o in ops:
                    depth += 1 if o == "q" else -1
                    if depth < 0:
                        return f"{at}: Q without q in the content"
                if depth != 0:
                    return f"{at}: {depth} unbalanced q operators in the content"
        if "xobjects" in spec:
            pg = pages[i]
            res = rd.dict_of(pg["inherited"].get("Resources") or pg["dict"].get("/Resources"))
            xo = rd.dict_of(res.get("/XObject")) if res else None
            got = len(xo) if xo else 0
            if got != spec["xobjects"]:
                return f"{at}: {got} XObject resources, expected {spec['xobjects']}"
    return None


def _check_ap(e: dict, view: dict, at: str):
    ap = view.get("ap")
    if ap is None:
        return f"{at}: no normal appearance stream"
    if e.get("bbox_equals_rect") and (not ap["bbox"] or any(abs(a - b) > 1e-3 for a, b in zip(ap["bbox"], view["rect"]))):
        return f"{at}: /BBox {ap['bbox']} is not /Rect {view['rect']}"
    if e.get("bbox_within_rect"):
        bw, bh = editread.transformed_size(ap["bbox"], ap["matrix"])
        r = view["rect"]
        if bw > abs(r[2] - r[0]) + 0.01 or bh > abs(r[3] - r[1]) + 0.01:
            return f"{at}: the appearance is {bw:.2f} x {bh:.2f}, larger than /Rect {r}"
    if e.get("coords_in_bbox"):
        b = ap["bbox"]
        for m in re.finditer(r"([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+(?:m|l)\b", ap["content"]):
            x, y = float(m.group(1)), float(m.group(2))
            if not (b[0] - 0.5 <= x <= b[2] + 0.5 and b[1] - 0.5 <= y <= b[3] + 0.5):
                return f"{at}: the point ({x}, {y}) is outside /BBox {b}"
    for s in e.get("contains", []):
        if s not in ap["content"]:
            return f"{at}: the stream lacks {s!r}: {ap['content'][:300]!r}"
    for s in e.get("absent", []):
        if s in ap["content"]:
            return f"{at}: the stream has {s!r}"
    for rx in e.get("regex", []):
        if not re.search(rx, ap["content"], re.S):
            return f"{at}: the stream does not match {rx!r}: {ap['content'][:300]!r}"
    if "blend" in e and ap["blend"] != e["blend"]:
        return f"{at}: blend modes {ap['blend']}, expected {e['blend']}"
    if "ca" in e and ap["ca"] != e["ca"]:
        return f"{at}: constant opacity {ap['ca']}, expected {e['ca']}"
    return None


# -- the rest --------------------------------------------------------------------------------------------------

def section_objects(rd, want, out, original):
    """`[{"path": "Root/AcroForm/Fields/0/V", "equals": v | "absent": true}]`: keys and indexes followed through references."""
    for q in want:
        cur = rd.trailer
        ok = True
        for part in q["path"].split("/"):
            cur = rd.deref(cur)
            if rd.is_stream(cur):
                cur = cur["__stream__"]["dict"]
            if isinstance(cur, list):
                try:
                    cur = cur[int(part)]
                except (ValueError, IndexError):
                    ok = False
                    break
            elif isinstance(cur, dict) and "/" + part in cur:
                cur = cur["/" + part]
            else:
                ok = False
                break
        val = rd.deref(cur) if ok else None
        if q.get("absent"):
            if ok:
                return f"{q['path']}: present ({show(val)}), expected absent"
            continue
        if not ok:
            return f"{q['path']}: absent"
        if "equals" in q:
            if isinstance(val, str):
                val = editread.text_value(val)
            d = partial(q["equals"], val, q["path"])
            if d:
                return d
        if "not_equals" in q:
            v2 = editread.text_value(val) if isinstance(val, str) else val
            if v2 == q["not_equals"]:
                return f"{q['path']}: is {show(v2)}, which it must not be"
        if "length" in q and (not isinstance(val, (list, dict)) or len(val) != q["length"]):
            return f"{q['path']}: length {len(val) if isinstance(val, (list, dict)) else val!r}, expected {q['length']}"
    return None


def section_info(rd, want, out, original):
    info = rd.dict_of(rd.trailer.get("/Info")) or {}
    for k, v in want.items():
        got = rd.text(info, k) if "/" + k in info else None
        if got != v:
            return f"Info /{k} is {show(got)}, expected {show(v)}"
    return None


def section_names(rd, want, out, original):
    return section_objects(rd, want, out, original)


def section_catalog(rd, want, out, original):
    return section_objects(rd, want, out, original)


def section_text(want, out):
    readers = {"pdftotext": editread.pdftotext_pages(out), "pdfium": editread.pdfium_pages(out)}
    for kind in ("contains", "absent"):
        for page, s in want.get(kind, []):
            for name, pages in readers.items():
                if page >= len(pages):
                    return f"{name}: page {page} missing ({len(pages)} pages)"
                present = norm(s) in norm(pages[page])
                if kind == "contains" and not present:
                    return f"{name} finds no {s!r} on page {page}: {pages[page][:200]!r}"
                if kind == "absent" and present:
                    return f"{name} still finds {s!r} on page {page}"
    return None


def _forms_of(s: str) -> list[bytes]:
    b = s.encode("utf-8")
    return [b, s.encode("utf-16-be"), b.hex().encode(), b.hex().upper().encode(), s.encode("utf-16-le")]


def _all_streams(rd: Reading, out: bytes) -> list[bytes]:
    # Raw file bytes (strings in any object), every decoded stream, and every stream as stored.
    chunks = [out]
    for ent in rd.objs.values():
        if "stream" in ent:
            import base64
            chunks.append(base64.b64decode(ent["stream"]["data"]))
        elif "value" in ent:
            chunks.append(repr(ent["value"]).encode("utf-8", "replace"))
    return chunks


def section_bytes_absent(rd, want, out):
    chunks = _all_streams(rd, out)
    for s in want:
        for form in _forms_of(s):
            for c in chunks:
                if form in c:
                    return f"{s!r} is still in the file ({form[:20]!r}...)"
    return None


def section_bytes_present(rd, want, out):
    chunks = _all_streams(rd, out)
    for s in want:
        if not any(form in c for form in _forms_of(s) for c in chunks):
            return f"{s!r} is not in the file"
    return None


# -- pixels, positions, images, signatures -------------------------------------------------------------------

def section_pixels(rd, want, out, original):
    """`[{"page": 0, "at": [x, y], "colour": [r, g, b] | "white" | "dark"}]`: pdfium renders the page at 72 dpi."""
    res = editread.pdfium_run(out, {"samples": [[q["page"], q["at"][0], q["at"][1]] for q in want]})["samples"]
    for q, px in zip(want, res):
        c = q["colour"]
        if c == "white":
            ok = all(v >= 235 for v in px)
        elif c == "dark":
            ok = all(v <= 80 for v in px)
        else:
            ok = all(abs(a - b) <= 24 for a, b in zip(px, c))
        if not ok:
            return f"page {q['page']} at {q['at']}: pdfium draws {px}, expected {c}"
    return None


def section_positions(rd, want, out, original):
    """`[{"page": 0, "text": "keep", "same_as_original": true}]`: the first match of the text starts where it did in the original
    (both read by pdfium), or at `x`: glyphs that stay keep their places."""
    res = editread.pdfium_run(out, {"search": [[q["page"], q["text"]] for q in want]})["search"]
    ref = editread.pdfium_run(original, {"search": [[q["page"], q["text"]] for q in want]})["search"] if original else [None] * len(want)
    for q, box, rbox in zip(want, res, ref):
        if box is None:
            return f"pdfium finds no {q['text']!r} on page {q['page']}"
        x = rbox[0] if q.get("same_as_original") and rbox else q.get("x")
        if x is None:
            return f"no reference position for {q['text']!r}"
        if abs(box[0] - x) > q.get("tolerance", 0.6):
            return f"{q['text']!r} on page {q['page']} starts at x = {box[0]:.2f}, it started at {x:.2f}"
    return None


def _images_drawn(rd: Reading, page: int) -> list:
    """The image XObjects the page's own content paints, in order (`/Name Do` where the name is an image in the page's
    resources); resource names are the library's to choose, so cases name an image by its place in this list."""
    pg = rd.pages()[page]
    res = rd.dict_of(pg["inherited"].get("Resources") or pg["dict"].get("/Resources"))
    xo = rd.dict_of(res.get("/XObject")) if res else None
    out = []
    text = re.sub(rb"\((?:\\.|[^\\()])*\)", b"()", rd.page_content(page))
    for m in re.finditer(rb"/([^\s/<>\[\]()%]+)\s+Do\b", text):
        raw = xo.get("/" + m.group(1).decode("latin-1")) if xo else None
        v = rd.deref(raw)
        if rd.is_stream(v) and rd.name(rd.dict_of(v).get("/Subtype")) == "Image":
            out.append((rd.ref_number(raw), v))
    return out


def section_images(rd, want, out, original):
    """Each entry names an image by `page` and its `index` among the images the page paints. `{"gone": true}`: the page paints
    no image there any more. Otherwise its decoded samples are the original's (or `base_hex`) with the listed `blank_cells`
    set to `blank` and everything else unchanged; `filter` names the filter the stored stream must carry."""
    orig = reading_of(original)
    for q in want:
        i = q.get("index", 0)
        at = f"page {q['page']} image {i}"
        mine = _images_drawn(rd, q["page"])
        if q.get("gone"):
            if len(mine) > q.get("remaining", 0):
                return f"{at}: the page still paints {len(mine)} images"
            continue
        if i >= len(mine):
            return f"{at}: the page paints {len(mine)} images"
        number, img = mine[i]
        before = _images_drawn(orig, q["page"])[i][1]
        w, h, comps = q["of"]
        bpc = q.get("bpc", 8)
        d0, d1 = (bytes.fromhex(q["base_hex"]) if "base_hex" in q else orig.stream_data(before)), rd.stream_data(img)
        if len(d0) != len(d1):
            return f"{at}: {len(d1)} bytes of samples, the original has {len(d0)}"
        cells = {tuple(c) for c in q.get("blank_cells", [])}
        blank = q.get("blank", 0)
        stride = (w * comps * bpc + 7) // 8
        exp = bytearray(d0)
        for (c, r) in cells:
            if bpc == 8:
                for k in range(comps):
                    exp[r * stride + c * comps + k] = blank if isinstance(blank, int) else blank[k]
            elif bpc == 1:
                if blank:
                    exp[r * stride + c // 8] |= 0x80 >> (c % 8)
                else:
                    exp[r * stride + c // 8] &= ~(0x80 >> (c % 8)) & 255
        if bytes(exp) != d1:
            for k, (a, b) in enumerate(zip(exp, d1)):
                if a != b:
                    return f"{at}: sample byte {k} is {b}, expected {a} (row {k // stride}, column {(k % stride) // comps})"
        if "filter" in q:
            stored = Reading(out, decode=False)
            sd = stored.dict_of(stored.objs[number]["stream"] and {"__stream__": stored.objs[number]["stream"]})
            fl = stored.deref(sd.get("/Filter"))
            names = [x[1:] for x in fl] if isinstance(fl, list) else ([fl[1:]] if isinstance(fl, str) else [])
            if names != ([q["filter"]] if q["filter"] else []):
                return f"{at}: stored with the filters {names}, expected {q['filter']}"
    return None


def section_signatures(rd, want, out, original):
    """`{"intact": true}`: every signature's `/ByteRange` covers bytes of the saved file and `openssl cms -verify` accepts its
    `/Contents` over them (certificate trust is not asked: the signature itself must hold)."""
    import os
    import shutil
    import tempfile
    exe = shutil.which("openssl")
    if not exe:
        raise editread.ToolMissing("openssl is not installed")
    found = 0
    for m in re.finditer(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", out):
        a, b, c, d = (int(x) for x in m.groups())
        if b == 0:
            continue
        found += 1
        signed = out[a:a + b] + out[c:c + d]
        hexstart = out.index(b"<", a + b)
        hexend = out.index(b">", hexstart)
        sig = bytes.fromhex(out[hexstart + 1:hexend].decode().strip())
        # the DER structure ends before the zero padding
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            from pathlib import Path
            (Path(t) / "c.der").write_bytes(sig)
            (Path(t) / "d.bin").write_bytes(signed)
            r = subprocess.run([exe, "cms", "-verify", "-inform", "DER", "-in", str(Path(t) / "c.der"), "-content", str(Path(t) / "d.bin"),
                                "-binary", "-noverify", "-out", os.devnull], capture_output=True)
            if r.returncode:
                return f"openssl cms -verify rejects the signature over the saved bytes: {r.stderr.decode()[-200:]}"
    if found != want.get("count", found) or found == 0:
        return f"{found} signatures found, expected {want.get('count', 'at least one')}"
    return None
