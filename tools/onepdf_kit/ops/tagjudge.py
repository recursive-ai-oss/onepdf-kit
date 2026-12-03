"""Judging the `ua_work`, `tag_work` and `struct_work` operations (docs/suite-pdfua.md, suite-tagging.md, suite-structure.md).

All three send a script of steps against one document (extract, tag, edit the structure tree, check PDF/UA, remove tags,
save) and answer with what each step did plus the saved file. The kit judges:

* each step's answer against the step expectation (`expect.steps`), where `clauses` is the exact set of clauses a PDF/UA
  check names, `clauses_include` a subset, `error` the refusal of a call (`type`, `reason`);
* the library's reading of the tree (`tree` steps) against qpdf's reading of the same bytes (tagread.py);
* the saved file, independent of the library: `qpdf --check`, the tree and its consistency with the parent tree, the marked
  content of the page streams, the catalog, XMP, annotations, fonts, the text pdftotext reads, the display list the kit's
  own recorder computes (`visible`), and veraPDF at the pinned version (`vera`);
* the input where a case says it breaks one named clause (`input_vera`): veraPDF must name that clause, so a refusal case
  cannot pass by refusing a file that was never broken.

A key a case does not list is not judged, except the checks that always run on a saved file (qpdf, the tree's consistency).
"""

from __future__ import annotations

import base64
import re

from .. import editread, sigjudge, tagread, verapdf as pdfua_verapdf
from ..cases import CaseError, b64, read_ref
from .editjudge import norm, partial, show

OUTPUT_KEYS = {"tree", "consistency", "catalog", "xmp", "vera", "sequences", "pages", "annots", "fonts", "text", "text_same_as_input",
               "visible", "prefix_of_input", "deterministic", "clean", "qpdf", "no_structure", "struct_parents", "objects_absent",
               "version", "form_streams", "parent_tree", "elements_written_step", "contains", "signature_verifies"}
EXPECT_KEYS = {"status", "category", "steps", "save_error", "output", "input_vera", "tree_steps"}
STEP_KEYS = {"clauses", "clauses_include", "clauses_exclude", "empty", "error", "shape", "shape_contains", "count_at_least", "text_of", "at", "clause_max", "tree_count_max", "tree_diagnostics_min", "warnings_mention"}


def request(case):
    op = case.operation
    args = dict(op.get("args", {}))
    payload = {"input": b64(read_ref(case.base, op["input"])) if "input" in op else ""}
    if op.get("inputs"):
        payload["inputs"] = {k: b64(read_ref(case.base, v)) for k, v in op["inputs"].items()}
    return payload, args


def check(case):
    args = case.operation.get("args", {})
    if not isinstance(args.get("steps"), list):
        raise CaseError(f"{case.where}: args.steps must be a list")
    exp = case.expect
    bad = sorted(set(exp) - EXPECT_KEYS)
    if bad:
        raise CaseError(f"{case.where}: unknown expect key {bad[0]!r}")
    out = exp.get("output") or {}
    bad = sorted(set(out) - OUTPUT_KEYS)
    if bad:
        raise CaseError(f"{case.where}: unknown output key {bad[0]!r}")
    if exp.get("status") == "ok" and "steps" in exp and len(exp["steps"]) != len(args["steps"]):
        raise CaseError(f"{case.where}: {len(args['steps'])} steps, {len(exp['steps'])} expected outcomes")
    for s in exp.get("steps", []):
        if s:
            for k in s:
                if k not in STEP_KEYS and k not in ("do",):
                    pass


def execute(case, adapter, payload, args):
    resp = adapter.run(case.id, case.op, payload, args)
    if resp.get("status") == "ok" and (case.expect.get("output") or {}).get("deterministic") and "output" in resp:
        again = adapter.run(case.id + "#again", case.op, payload, args)
        resp["_again"] = again.get("output") if again.get("status") == "ok" else None
    return resp


# -- the library's reading of a tree, in the shape tagread builds from qpdf's ----------------------------------

LIB_PROPS = (("alt", "alt"), ("actual_text", "actual"), ("lang", "lang"), ("title", "title"), ("expansion", "exp"), ("id", "id"),
             ("scope", "scope"), ("col_span", "colspan"), ("row_span", "rowspan"), ("list_numbering", "list"))


def lib_shape(node: dict, T) -> dict:
    n = {"t": node["type"]}
    for src, dst in LIB_PROPS:
        v = node.get(src)
        if v is not None:
            n[dst] = v
    if node.get("headers"):
        n["headers"] = node["headers"]
    n["k"] = [lib_kid(k, T) for k in node["children"]]
    return n


def lib_kid(k: dict, T):
    if k["kind"] == "element":
        return lib_shape(k, T)
    if k["kind"] == "mcr":
        stm = f"{k['stream']} 0 R" if k.get("form") else None
        return T.label(k["page_index"], k["mcid"], stm)
    return f"objr:{k['page_index']}:{k.get('annot_index', -1)}"


def pdf_shape(tree: dict | None) -> dict | None:
    """qpdf's shape without the properties the library does not expose (the namespace)."""
    if tree is None:
        return None

    def strip(n):
        n = {k: v for k, v in n.items() if k != "ns"}
        n["k"] = [strip(c) if isinstance(c, dict) else c for c in n["k"]]
        return n
    return strip(tree)


def shape_diff(exp, act, path="") -> str | None:
    if isinstance(exp, dict) and isinstance(act, dict):
        for k in sorted(set(exp) | set(act)):
            if k == "headers":
                continue
            if exp.get(k) != act.get(k) and k != "k":
                return f"{path}/{exp.get('t')}.{k}: qpdf reads {show(exp.get(k))}, the library reports {show(act.get(k))}"
        if len(exp["k"]) != len(act["k"]):
            return f"{path}/{exp.get('t')}: qpdf reads {len(exp['k'])} children, the library reports {len(act['k'])} ({show(exp['k'])} against {show(act['k'])})"
        for i, (x, y) in enumerate(zip(exp["k"], act["k"])):
            d = shape_diff(x, y, f"{path}/{exp.get('t')}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, str) and isinstance(act, str):
        return None if exp == act or (exp.startswith("objr:") and act.startswith("objr:") and exp.split(":")[1] == act.split(":")[1]) else f"{path}: qpdf reads {exp}, the library reports {act}"
    return f"{path}: qpdf reads {show(exp)}, the library reports {show(act)}"


# -- steps ---------------------------------------------------------------------------------------------------

MUTATING = {"apply", "tag", "set_type", "set_prop", "set_attribute", "map_role", "move", "remove", "insert_child", "wrap", "remove_tags",
            "artifact_graphics", "prepare_ua", "overlay_text"}


def _has(clauses, c) -> bool:
    """A clause is named when the check reports it or a sub-clause of it (7.4 is named by 7.4.2)."""
    return any(g == c or g.startswith(c + ".") for g in clauses)


def judge_step(i: int, exp, got: dict) -> str | None:
    where = f"step {i} ({got.get('do')})"
    if exp == {"any": True}:
        return None
    if exp is None:
        if "error" in got:
            return f"{where}: the library refused: {got['error'].get('type')}: {got['error'].get('message', '')[:200]}"
        return None
    if "error" in exp:
        e = got.get("error")
        if e is None:
            return f"{where}: expected the refusal {show(exp['error'])}, the call succeeded"
        for k, v in exp["error"].items():
            if e.get(k) != v:
                return f"{where}: refusal {k}: expected {show(v)}, got {show(e.get(k))}"
        return None
    if "error" in got:
        return f"{where}: the library refused: {got['error'].get('type')}: {got['error'].get('message', '')[:200]}"
    v = got.get("violations")
    if "empty" in exp and (not v) != exp["empty"]:
        return f"{where}: expected {'no violations' if exp['empty'] else 'violations'}, got {show([x['clause'] + ' ' + x['message'][:70] for x in v or []])}"
    clauses = sorted({x["clause"] for x in v or []})
    if "clauses" in exp and clauses != sorted(exp["clauses"]):
        return f"{where}: expected clauses {sorted(exp['clauses'])}, got {clauses}: {show([x['message'][:80] for x in (v or [])[:3]])}"
    for c in exp.get("clauses_include", []):
        if not _has(clauses, c):
            return f"{where}: expected a violation of clause {c}, got {clauses}"
    for c in exp.get("clauses_exclude", []):
        if c in clauses:
            return f"{where}: unexpected violation of clause {c}: {show([x['message'][:80] for x in v if x['clause'] == c][:2])}"
    for a in exp.get("at", []):
        hits = [x for x in v or [] if x["clause"] == a["clause"] or x["clause"].startswith(a["clause"] + ".")]
        if not any(all(x.get(k) == a[k] for k in ("object_number", "page_index") if k in a) for x in hits):
            return f"{where}: expected a violation of clause {a['clause']} at {show({k: a[k] for k in a if k != 'clause'})}, got {show([(x['clause'], x['object_number'], x['page_index']) for x in hits])}"
    if "tree_count_max" in exp and got.get("tree", {}).get("element_count", 10**9) > exp["tree_count_max"]:
        return f"{where}: the tree reports {got['tree']['element_count']} elements, more than the {exp['tree_count_max']} the depth limit allows"
    if "tree_diagnostics_min" in exp and len(got.get("tree", {}).get("diagnostics", [])) < exp["tree_diagnostics_min"]:
        return f"{where}: expected at least {exp['tree_diagnostics_min']} diagnostics, got {len(got.get('tree', {}).get('diagnostics', []))}"
    for word in exp.get("warnings_mention", []):
        if not any(word.lower() in w.lower() for w in got.get("warnings", [])):
            return f"{where}: no warning mentions {word!r}: {show(got.get('warnings', []))}"
    for c, n in exp.get("clause_max", {}).items():
        listed = sum(1 for x in v or [] if x["clause"] == c or x["clause"].startswith(c + "."))
        if listed > n:
            return f"{where}: {listed} findings of clause {c} are listed, the documentation says at most {n} of one kind"
    rest = {k: x for k, x in exp.items() if k not in STEP_KEYS}
    if rest:
        d = partial(rest, got, where)
        if d:
            return d
    if "count_at_least" in exp:
        for k, n in exp["count_at_least"].items():
            if len(got.get(k, [])) < n:
                return f"{where}: expected at least {n} {k}, got {len(got.get(k, []))}"
    return None


# -- the saved file --------------------------------------------------------------------------------------------

def judge(case, resp):
    exp = case.expect
    if exp["status"] == "error":
        return None if resp["status"] == "error" and resp["error"]["category"] == exp["category"] else f"expected error {exp['category']!r}, got {resp.get('status')!r}"
    if resp["status"] == "error":
        return f"the adapter refused the script ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    op = case.operation
    original = read_ref(case.base, op["input"]) if "input" in op else b""
    problem = _input_vera(case, original)
    if problem:
        return problem
    steps = resp.get("steps", [])
    want = exp.get("steps")
    if want is not None:
        if len(steps) != len(want):
            return f"expected {len(want)} step answers, got {len(steps)}"
    for i, got in enumerate(steps):
        why = judge_step(i, want[i] if want else None, got)
        if why:
            return why
    out = base64.b64decode(resp["output"]) if resp.get("output") else None
    if "save_error" in exp:
        e = resp.get("save_error", {}).get("error")
        if e is None:
            return f"expected the save to be refused ({show(exp['save_error'])}), it wrote {'a file' if out else 'nothing'}"
        se = exp["save_error"]
        for k, v in se.items():
            if k in ("clauses", "clauses_include"):
                continue
            if e.get(k) != v:
                return f"save refusal {k}: expected {show(v)}, got {show(e.get(k))}"
        clauses = sorted({x["clause"] for x in e.get("violations", [])})
        if "clauses" in se and clauses != sorted(se["clauses"]):
            return f"save refusal clauses: expected {sorted(se['clauses'])}, got {clauses}"
        for c in se.get("clauses_include", []):
            if not _has(clauses, c):
                return f"save refusal: expected clause {c}, got {clauses}: {show([x['message'][:90] for x in e.get('violations', [])[:3]])}"
        return None
    if "save_error" in resp:
        e = resp["save_error"]["error"]
        return f"the save was refused: {e.get('type')}: {e.get('message', '')[:300]} {show([x['clause'] + ' ' + x['message'][:80] for x in e.get('violations', [])[:4]])}"
    o = exp.get("output")
    if o is None:
        return None
    if out is None:
        return "the case expects a saved file; the script saved none"
    why = judge_output(case, o, out, original, resp)
    if why:
        return why
    if o.get("tree_steps", True):
        return _tree_steps(case, steps, original, out)
    return None


def _input_vera(case, original: bytes) -> str | None:
    for flavour, want in (case.expect.get("input_vera") or {}).items():
        rep = pdfua_verapdf.validate(original, flavour)
        if want is True:
            if not rep.compliant:
                return f"input_vera {flavour}: the input should conform and does not: {rep.summary()}"
            continue
        if rep.compliant:
            return f"input_vera {flavour}: the input should break {want} and veraPDF finds it compliant"
        got = {r.clause for r in rep.rules}
        for c in want:
            if not any(g == c or g.startswith(c + ".") or c.startswith(g + ".") for g in got):
                return f"input_vera {flavour}: veraPDF does not name clause {c}; it names {sorted(got)}"
    return None


def _tree_steps(case, steps, original, out) -> str | None:
    """Every `tree` step answer must be what qpdf reads from the bytes in that state: the input before any edit, the saved
    file after the last one (a full save of the same document)."""
    mutated_before = False
    last_mut = max((i for i, s in enumerate(case.operation["args"]["steps"]) if s["do"] in MUTATING), default=-1)
    for i, (s, got) in enumerate(zip(case.operation["args"]["steps"], steps)):
        if s["do"] in MUTATING:
            mutated_before = True
        if s["do"] not in ("tree", "refresh") or "tree" not in got or got["tree"] is None:
            continue
        mode = (case.operation["args"].get("save") or {}).get("mode", "full")
        if not mutated_before:
            T = tagread.Tree(original)
        elif i > last_mut and mode == "full" and out:
            T = tagread.Tree(out)
        else:
            continue
        ref = T.build()
        lib = {"t": "<root>", "k": [lib_kid(k, T) for k in got["tree"]["children"]]}
        d = shape_diff(pdf_shape(ref), lib)
        if d:
            return f"step {i} tree: {d}"
    return None


# -- the sections of an output ---------------------------------------------------------------------------------

def judge_output(case, o: dict, out: bytes, original: bytes, resp: dict) -> str | None:
    if o.get("clean", True):
        code, text = editread.qpdf_check(out)
        if code not in (0, 3) or (code == 3 and o.get("qpdf") != "warnings"):
            return f"qpdf --check rejects the saved file ({code}): {text[-300:]}"
    t = tagread.Tree(out)
    if "version" in o and out[:8] != b"%PDF-" + o["version"].encode():
        return f"header: expected %PDF-{o['version']}, got {out[:8]!r}"
    if o.get("no_structure"):
        root = t.r.root() or {}
        for k in ("StructTreeRoot", "MarkInfo"):
            if "/" + k in root:
                return f"catalog still has /{k}"
        for i in range(len(t.pages)):
            if "/StructParents" in t.pages[i]["dict"]:
                return f"page {i} still has /StructParents"
            for s in tagread.sequences(t.r.page_content(i)):
                if s["mcid"] is not None:
                    return f"page {i} still has a sequence with /MCID {s['mcid']}"
    if t.root is not None and o.get("consistency", True) and not o.get("no_structure"):
        bad = t.consistency()
        if bad:
            return f"the structure tree and the parent tree disagree: {bad[0]}"
    if "parent_tree" in o:
        pt = t.r.dict_of(t.root.get("/ParentTree")) if t.root else None
        flat = bool(pt) and "/Nums" in pt and "/Kids" not in pt
        if "flat" in o["parent_tree"] and flat != o["parent_tree"]["flat"]:
            return f"parent_tree: flat is {flat}"
        if o["parent_tree"].get("same_as_input"):
            ti = tagread.Tree(original)
            before = ti.r.dict_of(ti.root.get("/ParentTree")) or {}
            if sorted(ti.parent_tree()) != sorted(t.parent_tree()) or sorted(before) != sorted(pt or {}):
                return "parent_tree: the saved parent tree differs from the original's"
    if "signature_verifies" in o:
        ranges = sigjudge.byte_ranges(out)
        ok = bool(ranges) and sigjudge.cms_verifies(out, ranges[0])
        if ok != o["signature_verifies"]:
            return f"the first signature {'verifies' if ok else 'does not verify'} (openssl cms -verify over its byte range)"
    for s in o.get("contains", []):
        if s.encode() not in out:
            return f"the saved file does not contain {s!r}"
    if "elements_written_step" in o:
        built = t.build()
        count = 0
        work = list((built or {}).get("k", []))
        while work:
            n = work.pop()
            if isinstance(n, dict) and "t" in n:
                count += 1
                work.extend(n.get("k", []))
        said = resp.get("steps", [])[o["elements_written_step"]].get("elements_written")
        if said != count:
            return f"elements_written: the library reports {said}, qpdf reads {count} structure elements in the saved file"
    if "tree" in o:
        got = pdf_shape(t.build()) if not o.get("tree_with_ns") else t.build()
        if got != o["tree"]:
            return f"tree: expected {show(o['tree'], 600)}, got {show(got, 600)}"
    for key in ("catalog", "xmp", "sequences", "pages", "annots", "fonts", "struct_parents", "objects_absent", "form_streams"):
        if key in o:
            why = globals()["section_" + key](t, o[key], out)
            if why:
                return f"{key}: {why}"
    if "text" in o or o.get("text_same_as_input"):
        got = editread.pdftotext_pages(out)
        want = o["text"] if "text" in o else editread.pdftotext_pages(original)
        want = [norm(x) for x in want]
        if [norm(x) for x in got] != want:
            return f"text: expected {show(want)}, pdftotext reads {show([norm(x) for x in got])}"
    if o.get("visible"):
        why = visible_same(original, out, len(t.pages))
        if why:
            return f"visible: {why}"
    if o.get("prefix_of_input") and out[:len(original)] != original:
        return "the saved file does not begin with the original bytes"
    if "vera" in o:
        for flavour, want in o["vera"].items():
            rep = pdfua_verapdf.validate(out, flavour)
            if want is True and not rep.compliant:
                return f"vera {flavour}: {rep.summary()}"
            if want is not True:
                if rep.compliant:
                    return f"vera {flavour}: expected failures of {want}, veraPDF finds the file compliant"
                got = {r.clause for r in rep.rules}
                for c in want:
                    if not any(g == c or g.startswith(c + ".") for g in got):
                        return f"vera {flavour}: veraPDF does not name clause {c}; it names {sorted(got)}"
    if o.get("deterministic"):
        if resp.get("_again") != resp.get("output"):
            return "a second run of the same script wrote different bytes"
    return None


def section_catalog(t, want, out) -> str | None:
    r = t.r
    root = r.root() or {}
    for k, v in want.items():
        if k == "lang":
            got = r.text(root, "Lang")
        elif k == "marked":
            mi = r.dict_of(root.get("/MarkInfo")) if "/MarkInfo" in root else None
            got = None if mi is None else mi.get("/Marked")
        elif k == "suspects":
            mi = r.dict_of(root.get("/MarkInfo")) if "/MarkInfo" in root else None
            got = None if mi is None else mi.get("/Suspects")
        elif k == "display_title":
            vp = r.dict_of(root.get("/ViewerPreferences")) if "/ViewerPreferences" in root else None
            got = None if vp is None else vp.get("/DisplayDocTitle")
        elif k == "struct_tree":
            got = "/StructTreeRoot" in root
        elif k == "metadata":
            got = "/Metadata" in root
        elif k == "info_title":
            info = r.dict_of(r.trailer.get("/Info")) if "/Info" in r.trailer else None
            got = r.text(info, "Title") if info else None
        elif k == "tabs":
            got = [(_nm(p["dict"].get("/Tabs"))) for p in r.pages()]
        elif k == "role_map":
            rm = r.dict_of(t.root.get("/RoleMap")) if t.root and "/RoleMap" in t.root else None
            got = {a[1:]: (b[1:] if isinstance(b, str) else b) for a, b in (rm or {}).items()}
        elif k == "namespaces":
            got = len(r.deref(t.root.get("/Namespaces")) or []) if t.root else 0
        elif k == "struct_parents_next":
            got = r.deref(t.root.get("/ParentTreeNextKey")) if t.root else None
        else:
            raise CaseError(f"catalog: unknown key {k!r}")
        if got != v:
            return f"{k}: expected {show(v)}, got {show(got)}"
    return None


def _nm(v):
    return v[1:] if isinstance(v, str) and v.startswith("/") else v


def _xmp_of(t, out: bytes) -> str | None:
    root = t.r.root() or {}
    data = t.r.stream_data(root.get("/Metadata")) if "/Metadata" in root else None
    return data.decode("utf-8", "replace") if data is not None else None


def section_xmp(t, want, out) -> str | None:
    x = _xmp_of(t, out)
    if x is None:
        return None if want is None else "no /Metadata stream"
    if want is None:
        return "expected no XMP packet"
    pats = {
        "pdfuaid_part": r"<pdfuaid:part>\s*(\d+)\s*</pdfuaid:part>",
        "pdfuaid_rev": r"<pdfuaid:rev>\s*(\d+)\s*</pdfuaid:rev>",
        "pdfaid_part": r"<pdfaid:part>\s*(\d+)\s*</pdfaid:part>",
        "pdfaid_conformance": r"<pdfaid:conformance>\s*(\w+)\s*</pdfaid:conformance>",
        "title": r"<dc:title>.*?<rdf:li[^>]*>(.*?)</rdf:li>",
    }
    for k, v in want.items():
        if k == "contains":
            for s in v:
                if s not in x:
                    return f"the XMP packet lacks {s!r}"
            continue
        m = re.search(pats[k], x, re.S)
        got = m.group(1) if m else None
        if k in ("pdfuaid_part", "pdfuaid_rev", "pdfaid_part") and got is not None:
            got = int(got)
        if got != v:
            return f"{k}: expected {show(v)}, got {show(got)}"
    return None


def _seq_name(s: dict) -> str:
    if s["tag"] == "Artifact":
        ty = s["props"].get("/Type")
        return "Artifact" + (f"[{ty[1:]}]" if isinstance(ty, str) else "") + (f"/{s['subtype']}" if s["subtype"] else "")
    return s["tag"]


def section_sequences(t, want, out) -> str | None:
    """`sequences`: per page the exact list of marked-content sequences in stream order (`H1#0`, `Artifact/Footer`, `Span`);
    every page's sequences must also begin and end in the same q level and text object (ISO 32000-2 14.6)."""
    for i, exp in enumerate(want):
        content = t.r.page_content(i)
        bad = tagread.straddles(content)
        if bad:
            return f"page {i}: {bad[0]}"
        if exp is None:
            continue
        got = [_seq_name(s) for s in tagread.sequences(content)]
        if got != exp:
            return f"page {i}: expected {show(exp)}, got {show(got)}"
    return None


def section_pages(t, want, out) -> str | None:
    """`pages`: per page counts over the page stream's sequences: `mcids` (sequences with /MCID, which must be 0..n-1 each once),
    `artifacts`, `plain` (BMC/BDC without MCID that are not artifacts), `struct_parents` (page has /StructParents), `tabs`."""
    conts = [repr(p["dict"].get("/Contents")) for p in t.pages]
    for i, exp in enumerate(want):
        if exp is None:
            continue
        seqs = tagread.sequences(t.r.page_content(i))
        ids = sorted(s["mcid"] for s in seqs if s["mcid"] is not None)
        got = {"mcids": len(ids), "artifacts": sum(1 for s in seqs if s["tag"] == "Artifact"),
               "plain": sum(1 for s in seqs if s["mcid"] is None and s["tag"] != "Artifact"),
               "own_content": conts.count(conts[i]) == 1,
               "struct_parents": "/StructParents" in t.pages[i]["dict"], "tabs": _nm(t.pages[i]["dict"].get("/Tabs"))}
        if ids != list(range(len(ids))) and "mcids" in exp:
            return f"page {i}: MCIDs are {ids}, not 0..{len(ids) - 1} once each"
        for k, v in exp.items():
            if k == "contains":
                c = t.r.page_content(i)
                for s in v:
                    if s.encode("latin-1") not in c:
                        return f"page {i}: the content lacks {s!r}"
                continue
            if k == "absent":
                c = t.r.page_content(i)
                for s in v:
                    if s.encode("latin-1") in c:
                        return f"page {i}: the content still has {s!r}"
                continue
            if got.get(k) != v:
                return f"page {i} {k}: expected {show(v)}, got {show(got.get(k))}"
    return None


def section_annots(t, want, out) -> str | None:
    """`annots`: per page a list, per annotation `contents` (text, or {"nonempty": true}), `struct_parent` (bool)."""
    for i, page in enumerate(want):
        if page is None:
            continue
        got = t.r.annotations(i)
        if len(got) != len(page):
            return f"page {i}: expected {len(page)} annotations, found {len(got)}"
        for j, (e, a) in enumerate(zip(page, got)):
            d = a["dict"]
            if e is None:
                continue
            for k, v in e.items():
                if k == "contents":
                    c = t.r.text(d, "Contents")
                    ok = bool(c) if v == {"nonempty": True} else c == v
                    if not ok:
                        return f"page {i} annotation {j} /Contents: expected {show(v)}, got {show(c)}"
                elif k == "struct_parent":
                    if ("/StructParent" in d) != v:
                        return f"page {i} annotation {j}: /StructParent {'present' if '/StructParent' in d else 'absent'}"
                elif k == "subtype":
                    if _nm(d.get("/Subtype")) != v:
                        return f"page {i} annotation {j}: subtype {_nm(d.get('/Subtype'))}"
                else:
                    raise CaseError(f"annots: unknown key {k!r}")
    return None


def _font_dicts(t, i: int) -> list[dict]:
    res = t.pages[i]["inherited"].get("Resources") or t.pages[i]["dict"].get("/Resources")
    res = t.r.dict_of(t.pages[i]["dict"].get("/Resources")) or t.r.dict_of(res)
    fonts = t.r.dict_of(res.get("/Font")) if res and "/Font" in res else {}
    return [t.r.dict_of(v) for _, v in sorted((fonts or {}).items())]


def section_fonts(t, want, out) -> str | None:
    """`fonts`: `all_embedded` (every font of page 0 has a font program), `count`, `names` (regexes on BaseFont, in order),
    `widths_of` (name -> the /Widths the file must have kept, so positions do not move)."""
    fonts = _font_dicts(t, 0)
    for k, v in want.items():
        if k == "count" and len(fonts) != v:
            return f"expected {v} fonts, found {len(fonts)}"
        if k == "all_embedded":
            for f in fonts:
                fd = t.r.dict_of(f.get("/FontDescriptor")) if f and "/FontDescriptor" in f else None
                if f and _nm(t.r.deref(f.get("/Subtype"))) == "Type0":
                    df = t.r.deref(f.get("/DescendantFonts"))
                    fd = t.r.dict_of(t.r.dict_of(df[0]).get("/FontDescriptor")) if df else None
                emb = bool(fd) and any(x in fd for x in ("/FontFile", "/FontFile2", "/FontFile3"))
                if emb != v:
                    return f"font {_nm(f.get('/BaseFont'))}: embedded is {emb}, expected {v}"
        if k == "names":
            got = [_nm(f.get("/BaseFont")) for f in fonts]
            for pat, g in zip(v, got):
                if not re.fullmatch(pat, g or ""):
                    return f"font names: expected {v}, got {got}"
        if k == "widths_of":
            for f in fonts:
                nm = re.sub(r"^[A-Z]{6}\+", "", _nm(f.get("/BaseFont")) or "")
                if nm in v:
                    w = t.r.deref(f.get("/Widths"))
                    if w != v[nm]:
                        return f"font {nm}: /Widths changed: expected {show(v[nm])}, got {show(w)}"
    return None


def section_struct_parents(t, want, out) -> str | None:
    pt = t.parent_tree()
    got = sorted(pt)
    return None if got == want else f"parent tree keys: expected {want}, got {got}"


def section_objects_absent(t, want, out) -> str | None:
    for s in want:
        if s.encode() in out:
            return f"the file still contains {s!r}"
    return None


def section_form_streams(t, want, out) -> str | None:
    """`form_streams`: number of Form XObjects in the file (a copy per use raises it), by qpdf's object list."""
    n = sum(1 for e in t.r.objs.values() if isinstance(e.get("stream"), dict) and t.r.name(e["stream"]["dict"].get("/Subtype")) == "Form")
    return None if n == want else f"expected {want} form XObjects, found {n}"


# -- visible output identical ----------------------------------------------------------------------------------

def normalized_display_list(text: str) -> list[str]:
    """The display list of a page without marked-content items and with text split to one entry per glyph, each carrying the state
    and the text style in force, so splitting a show operator or wrapping it in marked content changes nothing."""
    items: list[str] = []
    state = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("begin-mc", "end-mc")):
            continue
        if s.startswith("gs "):
            state = s
            continue
        if s.startswith("text "):
            m = re.match(r"text (.*?) tm=\[([^\]]*)\] (.*?) codes=\S+ glyphs=\[(.*)\]$", s)
            if not m:
                items.append(state + "|" + s)
                continue
            style, tm, rest, glyphs = m.groups()
            a, b, c, d, e, f = (float(x) for x in tm.split())
            for g in glyphs.split(" "):
                gm = re.match(r"(\d+)@(-?[\d.e+-]+),(-?[\d.e+-]+),([\d.e+-]+):(.*)", g)
                if not gm:
                    items.append(state + "|" + style + "|" + g)
                    continue
                code, gx, gy, adv, tail = gm.groups()
                x = e + a * float(gx) + c * float(gy)
                y = f + b * float(gx) + d * float(gy)
                items.append(f"{state}|{style}|{code}@{x:.4f},{y:.4f}:{tail}")
            continue
        items.append(state + "|" + s)
    return items


def visible_same(original: bytes, out: bytes, pages: int) -> str | None:
    import sys
    from pathlib import Path
    rec = Path(__file__).resolve().parents[3] / "tools" / "record"
    if str(rec) not in sys.path:
        sys.path.insert(0, str(rec))
    import record_interpret_core as core
    for p in range(pages):
        a = normalized_display_list(core.record(original, {"page": p}))
        b = normalized_display_list(core.record(out, {"page": p}))
        if a != b:
            for k, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    return f"page {p}: item {k} differs: {x[-160:]!r} against {y[-160:]!r}"
            return f"page {p}: {len(a)} items before, {len(b)} after"
    return None
