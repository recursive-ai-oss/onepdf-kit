"""What the `pdfa` and `convert` cases judge (docs/suite-pdfa.md, docs/suite-convert.md).

The saved files go through the shared read-back (readback.py: qpdf --check, the library reading its own output, the
refused calls) and then through veraPDF (verapdf.py), the witness for every claim of conformance. The case's `expect`:

* `failures`: `[{step, kind}]` (kind `pdfa` for a refusal that lists violations), as for every script.
* `outputs`: one entry per saved file, besides the keys of readback.py:
    `verapdf`        flavour or list of flavours (`2b`, `3u`, `ua1`, ...): veraPDF must call the file compliant for each.
    `verapdf_fails`  `{flavour: [clauses]}`: veraPDF must report each clause as failed (an output that must NOT conform).
    `xmp`            `{part, conformance, title, creator_tool, absent: [text]}` read from the stored metadata stream.
    `grep`           `{present: [regex], absent: [regex]}` over the file as qpdf writes it in QDF form (decoded streams).
    `count`          `{regex: n}`: occurrences in that same text.
* `reports`: `{"<step>": {violations, name, ...}}` compared with the step's report. `violations` is `{empty: true}` or
  `{clauses: [...], exact: bool, named_object: bool, objects: [n], object_any: [n], page: n}`: each expected clause (or a
  sub-clause of it) must be listed, every object in `objects` named, one of `object_any` named. `reports_equal: [[i, j]]`:
  those two steps listed the same violations.
* `input_verapdf`: `{flavour, compliant: bool, fails: [clauses]}`: the witness on the case's own input, so a refusal case
  proves the input really breaks the clause it names.
* `changes`: `{has: [{kind, min}], lacks: [kind], empty: bool}`; `warnings`: `{empty: bool, match: [regex]}`; `profile`;
  `bytes_written`; `existing_output_kept` (the converter's answer about what it wrote).
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import os
from pathlib import Path

from .. import readback, verapdf


def judge(case, resp, input_pdf):
    try:
        exp = case.expect
        if exp.get("either"):
            return _either(case, exp, resp, input_pdf)
        if exp.get("status") == "error":
            return readback.judge(case, resp, input_pdf)
        d = readback.judge(case, resp, input_pdf)
        if d:
            return d
        if resp.get("status") != "ok":
            return None
        d = _input(exp, input_pdf)
        if d:
            return d
        d = _reports(exp, resp)
        if d:
            return d
        outs = resp.get("_outputs", [])
        for i, o in enumerate(outs):
            e = (exp.get("outputs") or [{}] * len(outs))[i]
            d = _output(o, e)
            if d:
                return f"output {i}: {d}" if len(outs) > 1 else d
        return None
    except (verapdf.ToolMissing, readback.ToolMissing) as e:
        return str(e)
    except RuntimeError as e:
        return str(e)


def _either(case, exp, resp, input_pdf):
    """A conversion that may succeed or be refused: a converted file must satisfy veraPDF for the flavour; a refusal must list its reasons
    (each with a clause and a message), name no output and write nothing."""
    if resp.get("status") != "ok":
        return f"unexpected status {resp.get('status')!r}"
    d = _input(exp, input_pdf)
    if d:
        return d
    fails = resp.get("failures", [])
    step = (resp.get("steps") or [{}])[0]
    if fails:
        if [f["kind"] for f in fails] != ["pdfa"]:
            return f"the conversion failed with {[f['kind'] for f in fails]}, expected a refusal with violations or a converted file"
        v = step.get("violations") or []
        if not v or any(not x.get("message") or not x.get("clause") for x in v):
            return f"a refusal without reasons: {v}"
        if step.get("bytes_written", 0) != 0 or resp.get("outputs"):
            return "a refused conversion wrote output"
        return None
    outs = resp.get("_outputs", [])
    if len(outs) != 1:
        return f"expected one converted file, got {len(outs)}"
    d = readback.judge(case, resp, input_pdf)
    if d:
        return d
    return _output(outs[0], exp["output"])


# -- the witness on the input ------------------------------------------------------------------------------

def _clause_in(want: str, got) -> bool:
    return any(g == want or g.startswith(want + ".") or want.startswith(g + ".") for g in got)


def _input(exp, input_pdf):
    iv = exp.get("input_verapdf")
    if not iv:
        return None
    rep = verapdf.validate(input_pdf, iv["flavour"])
    if "compliant" in iv and rep.compliant != iv["compliant"]:
        return f"witness: veraPDF {'accepts' if rep.compliant else 'rejects'} the input for {iv['flavour']}: {rep.summary()}"
    for c in iv.get("fails", []):
        if c not in rep.clauses():
            return f"witness: veraPDF does not report clause {c} on the input for {iv['flavour']}: {rep.summary()}"
    return None


# -- the library's reports ---------------------------------------------------------------------------------

def _reports(exp, resp):
    steps = resp.get("steps", [])
    for key, e in exp.get("reports", {}).items():
        i = int(key)
        if i >= len(steps):
            return f"step {i}: no report"
        got = steps[i]
        for k, v in e.items():
            if k == "violations":
                d = _violations(v, got.get("violations"), i)
                if d:
                    return d
            elif got.get(k) != v:
                return f"step {i}: {k} expected {v!r}, got {got.get(k)!r}"
    d = _violations_top(exp, steps)
    if d:
        return d
    if "changes" in exp:
        d = _changes(exp["changes"], steps[0].get("changes", []) if steps else [])
        if d:
            return d
    if "warnings" in exp:
        d = _warnings(exp["warnings"], steps[0].get("warnings", []) if steps else [])
        if d:
            return d
    for k in ("profile", "bytes_written", "existing_output_kept"):
        if k in exp and (steps[0].get(k) if steps else None) != exp[k]:
            return f"{k}: expected {exp[k]!r}, got {(steps[0].get(k) if steps else None)!r}"
    return None


def _violations_top(exp, steps):
    """`reports_equal: [[i, j]]`: two steps listed the same violations (a second prepare changes nothing)."""
    for i, j in exp.get("reports_equal", []):
        if steps[i].get("violations") != steps[j].get("violations"):
            return f"steps {i} and {j} listed different violations"
    return None


def _violations(e, got, i):
    if got is None:
        return f"step {i}: no violations listed"
    if e.get("empty"):
        return None if not got else f"step {i}: expected no violations, got {len(got)}: {_show(got)}"
    if not got:
        return f"step {i}: expected violations {e.get('clauses')}, the library listed none"
    for v in got:
        if not v.get("message"):
            return f"step {i}: a violation without a message: {v}"
    clauses = [v["clause"] for v in got]
    for c in e.get("clauses", []):
        if not _clause_in(c, clauses):
            return f"step {i}: clause {c} not listed; the library listed {sorted(set(clauses))}"
    if e.get("exact") and set(clauses) != set(e["clauses"]):
        return f"step {i}: expected exactly {sorted(e['clauses'])}, got {sorted(set(clauses))}"
    if e.get("named_object") and not any(v["object"] > 0 for v in got if not e.get("clauses") or _clause_in(e["clauses"][0], [v["clause"]])):
        return f"step {i}: no violation {'of ' + e['clauses'][0] + ' ' if e.get('clauses') else ''}names an object: {_show(got)}"
    for n in e.get("objects", []):
        if not any(v["object"] == n for v in got):
            return f"step {i}: no violation names object {n}: {_show(got)}"
    if "object_any" in e and not any(v["object"] in e["object_any"] for v in got):
        return f"step {i}: no violation names one of the objects {e['object_any']}: {_show(got)}"
    if "page" in e and not any(v["page"] == e["page"] for v in got):
        return f"step {i}: no violation on page {e['page']}: {_show(got)}"
    return None


def _show(got):
    return "; ".join(f"{v['clause']} obj {v['object']} {v['message'][:70]}" for v in got[:4])


def _changes(e, got):
    kinds = {c["kind"]: c["count"] for c in got}
    if e.get("empty") and got:
        return f"expected no changes, got {sorted(kinds)}"
    for want in e.get("has", []):
        if want["kind"] not in kinds:
            return f"change {want['kind']} missing; the library listed {sorted(kinds)}"
        if kinds[want["kind"]] < want.get("min", 1):
            return f"change {want['kind']}: count {kinds[want['kind']]} below {want.get('min', 1)}"
    for k in e.get("lacks", []):
        if k in kinds:
            return f"change {k} listed, but nothing of that kind was in the input"
    for c in got:
        if not c.get("description"):
            return f"change {c['kind']} has no description"
    return None


def _warnings(e, got):
    if e.get("empty") and got:
        return f"expected no warnings, got {got}"
    for pat in e.get("match", []):
        if not any(re.search(pat, w, re.I) for w in got):
            return f"no warning matches {pat!r}: {got}"
    return None


# -- the files -----------------------------------------------------------------------------------------------

def qdf(pdf: bytes) -> bytes:
    """The file as `qpdf --qdf` writes it: object streams off, every stream decoded, so a regular expression sees the content."""
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "in.pdf"
        p.write_bytes(pdf)
        r = subprocess.run([readback.qpdf_path(), "--qdf", "--object-streams=disable", str(p), "-"], capture_output=True)
        if r.returncode not in (0, 3):
            raise RuntimeError(f"qpdf --qdf failed ({r.returncode}): {r.stderr[:160]!r}")
        return r.stdout


def xmp_fields(raw: bytes) -> dict:
    t = raw.decode("utf-8", "replace")
    out = {}
    for key, tag in (("part", "pdfaid:part"), ("conformance", "pdfaid:conformance"), ("creator_tool", "xmp:CreatorTool"),
                     ("producer", "pdf:Producer"), ("keywords", "pdf:Keywords")):
        m = re.search(rf"<{tag}>([^<]*)<", t) or re.search(rf'{tag}="([^"]*)"', t)
        if m:
            out[key] = m.group(1)
    m = re.search(r"<dc:title>.*?<rdf:li[^>]*>([^<]*)<", t, re.S)
    if m:
        out["title"] = m.group(1)
    m = re.search(r"<dc:creator>.*?<rdf:li[^>]*>([^<]*)<", t, re.S)
    if m:
        out["creator"] = m.group(1)
    m = re.search(r"<dc:description>.*?<rdf:li[^>]*>([^<]*)<", t, re.S)
    if m:
        out["description"] = m.group(1)
    return out


def _output(pdf: bytes, e: dict):
    fl = e.get("verapdf")
    for f in ([fl] if isinstance(fl, str) else fl or []):
        rep = verapdf.validate(pdf, f)
        if not rep.compliant:
            return f"veraPDF {verapdf.version()} rejects the file for {f}: {rep.summary()}"
    for f, clauses in e.get("verapdf_fails", {}).items():
        rep = verapdf.validate(pdf, f)
        for c in clauses:
            if not rep.failed(c):
                return f"veraPDF does not report clause {c} for {f}: {rep.summary()}"
    if "xmp" in e:
        raw = readback._metadata_raw(pdf)
        if raw is None:
            return "no metadata stream in the file"
        got = xmp_fields(raw)
        for k, v in e["xmp"].items():
            if k == "absent":
                for text in v:
                    if text.encode() in raw:
                        return f"the metadata still contains {text!r}"
            elif got.get(k) != v:
                return f"xmp {k}: expected {v!r}, got {got.get(k)!r}"
    if "grep" in e or "count" in e:
        text = qdf(pdf)
        for pat in e.get("grep", {}).get("present", []):
            if not re.search(pat.encode(), text, re.S):
                return f"the file does not contain {pat!r}"
        for pat in e.get("grep", {}).get("absent", []):
            m = re.search(pat.encode(), text, re.S)
            if m:
                return f"the file still contains {pat!r}: {text[max(0, m.start() - 30):m.end() + 30]!r}"
        for pat, n in e.get("count", {}).items():
            got = len(re.findall(pat.encode(), text, re.S))
            if got != n:
                return f"{pat!r} occurs {got} times, expected {n}"
    return None
