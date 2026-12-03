"""What the `create` and `fonts` cases judge beyond the read-back of docs/suite-write.md (docs/suite-create.md).

A script answers with the saved files and a report per step. The kit reads each file with qpdf (readback.py), then
checks the keys of `expect` that belong to these suites:

* `report`: `{"<step>": subset}` compared with the step's report, numbers within 1e-6, strings that start with `re:` as regular
  expressions.
* `failure_codes`: `{"<step>": "1,2"}` for refusals that name codes.
* `drawn`: `[{page, file, mask?}]`: the page of the saved file, run through qpdf's `--qdf` form, is interpreted by the recorder
  (tools/record, from ISO 32000-2) and compared with the display list the generator recorded from a reference document that
  states the operators and geometry the script asked for (docs/suite-interpret.md, docs/tolerance.md).
* `fonts`: `{count, items}`: every font dictionary of the file read with qpdf and, for embedded programs, with fontTools
  (tools/onepdf_kit/fontinspect.py), compared item by item (see `font_infos`).
* `verapdf`: `{flavour, absent, present}` clauses the output file must pass or fail by veraPDF (tools/onepdf_kit/verapdf.py); `input_verapdf`
  the same for the case's input, so a case shows the defect it repairs.
* `words`: positions of words as `pdftotext -bbox` reads them.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import readback, verapdf
from ..cases import read_ref
from . import interpret_dlist as dl

TOL = 1e-6


# ---- comparing -----------------------------------------------------------------------------------------------

def match(exp, act, path: str = "") -> str | None:
    """Subset comparison with a tolerance on numbers and `re:` patterns on strings."""
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return f"{path}: expected an object, got {act!r}"
        for k, v in exp.items():
            if k not in act:
                return f"{path}/{k}: missing"
            d = match(v, act[k], f"{path}/{k}")
            if d:
                return d
        return None
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return f"{path}: expected {exp!r}, got {act!r}"
        for i, (a, b) in enumerate(zip(exp, act)):
            d = match(a, b, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, bool) or isinstance(act, bool):
        return None if exp == act else f"{path}: expected {exp!r}, got {act!r}"
    if isinstance(exp, (int, float)) and isinstance(act, (int, float)):
        return None if abs(exp - act) <= TOL else f"{path}: expected {exp}, got {act}"
    if isinstance(exp, str) and exp.startswith("re:"):
        return None if isinstance(act, str) and re.search(exp[3:], act) else f"{path}: expected /{exp[3:]}/, got {act!r}"
    return None if exp == act else f"{path}: expected {exp!r}, got {act!r}"


# ---- tools ---------------------------------------------------------------------------------------------------

def qdf(pdf: bytes) -> bytes:
    """The file with its streams uncompressed and no object streams, so the recorder's own reader can read it."""
    with tempfile.TemporaryDirectory(dir=None) as t:
        src, dst = Path(t) / "a.pdf", Path(t) / "b.pdf"
        src.write_bytes(pdf)
        subprocess.run([readback.qpdf_path(), "--qdf", "--object-streams=disable", "--stream-data=uncompress", "--no-warn", str(src), str(dst)],
                       capture_output=True, timeout=60)
        return dst.read_bytes() if dst.exists() else pdf


def venv_python() -> str:
    p = readback.cache_dir() / "venv" / "bin" / "python"
    if not p.exists():
        raise readback.ToolMissing("the witness venv is not installed: run tools/fetch-tools.sh (docs/running.md)")
    return str(p)


def inspect_program(data: bytes) -> dict:
    out = subprocess.run([venv_python(), str(Path(__file__).resolve().parents[1] / "fontinspect.py")], input=data, capture_output=True, timeout=60)
    try:
        return json.loads(out.stdout)
    except ValueError:
        return {"error": out.stderr.decode("utf-8", "replace")[:200]}


# ---- fonts ---------------------------------------------------------------------------------------------------

def _nm(v):
    return v[1:] if isinstance(v, str) and v.startswith("/") else v


def _text(v):
    if isinstance(v, str):
        if v.startswith("u:"):
            return v[2:]
        if v.startswith("b:"):
            return bytes.fromhex(v[2:]).decode("latin-1")
    return v


def parse_tounicode(data: bytes) -> dict:
    """code -> text from the bfchar and bfrange sections of a CMap (Adobe Technical Note 5014)."""
    out: dict[str, str] = {}

    def u(h: str) -> str:
        return bytes.fromhex(h).decode("utf-16-be", "replace")

    s = data.decode("latin-1")
    for sec in re.findall(r"beginbfchar(.*?)endbfchar", s, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]*)>\s*<([0-9A-Fa-f]*)>", sec):
            out[str(int(a, 16))] = u(b)
    for sec in re.findall(r"beginbfrange(.*?)endbfrange", s, re.S):
        for m in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\[[^\]]*\]|<[0-9A-Fa-f]*>)", sec):
            lo, hi, dst = int(m.group(1), 16), int(m.group(2), 16), m.group(3)
            if dst.startswith("["):
                for k, h in enumerate(re.findall(r"<([0-9A-Fa-f]*)>", dst)):
                    out[str(lo + k)] = u(h)
            else:
                base = bytes.fromhex(dst[1:-1])
                for c in range(lo, min(hi, lo + 70000) + 1):
                    cp = bytearray(base)
                    if cp:
                        cp[-1] = (cp[-1] + (c - lo)) & 0xFF
                    out[str(c)] = bytes(cp).decode("utf-16-be", "replace")
    return out


def _w_map(w) -> dict:
    out, i = {}, 0
    w = w or []
    while i < len(w):
        if i + 1 < len(w) and isinstance(w[i + 1], list):
            for k, x in enumerate(w[i + 1]):
                out[str(w[i] + k)] = x
            i += 2
        elif i + 2 < len(w):
            for c in range(w[i], w[i + 1] + 1):
                out[str(c)] = w[i + 2]
            i += 3
        else:
            break
    return out


def font_infos(pdf: bytes, r: readback.Reading) -> list[dict]:
    infos = []
    for (n, g), ent in sorted(r.objs.items()):
        d = ent.get("value")
        if not isinstance(d, dict) or d.get("/Type") != "/Font" or d.get("/Subtype") not in ("/Type1", "/TrueType", "/Type0", "/MMType1", "/Type3"):
            continue
        info = {"object": n, "subtype": _nm(d.get("/Subtype")), "base_font": _nm(d.get("/BaseFont")) or "", "encoding": None}
        bf = info["base_font"]
        info["has_tag"] = bool(re.match(r"^[A-Z]{6}\+", bf))
        info["name_without_tag"] = bf.split("+", 1)[1] if info["has_tag"] else bf
        enc = r.deref(d.get("/Encoding"))
        info["encoding"] = _nm(enc) if isinstance(enc, str) else None
        info["differences"] = {}
        if isinstance(enc, dict):
            info["encoding"] = _nm(enc.get("/BaseEncoding")) if enc.get("/BaseEncoding") else None
            code = 0
            for it in r.deref(enc.get("/Differences")) or []:
                if isinstance(it, int):
                    code = it
                elif isinstance(it, str):
                    info["differences"][str(code)] = it[1:]
                    code += 1
        info["first_char"] = d.get("/FirstChar")
        widths = r.deref(d.get("/Widths"))
        info["widths"] = widths if isinstance(widths, list) else None
        tu = r.stream_bytes(d.get("/ToUnicode")) if d.get("/ToUnicode") else None
        info["to_unicode"] = parse_tounicode(tu) if tu is not None else None
        df = d
        cid = None
        if info["subtype"] == "Type0":
            desc = r.deref(d.get("/DescendantFonts"))
            df = r.dict_of(desc[0]) if isinstance(desc, list) and desc else {}
            info["descendant_subtype"] = _nm(df.get("/Subtype"))
            info["encoding"] = _nm(d.get("/Encoding")) if isinstance(d.get("/Encoding"), str) else None
            c2g = r.deref(df.get("/CIDToGIDMap"))
            info["cid_to_gid"] = _nm(c2g) if isinstance(c2g, str) else ("stream" if c2g is not None else None)
            info["w_map"] = _w_map(r.deref(df.get("/W")))
            info["dw"] = df.get("/DW")
            cid = {"c2g": r.stream_bytes(df.get("/CIDToGIDMap")) if isinstance(c2g, dict) else None}
            info["cid_system_info"] = None
        fd = r.dict_of(df.get("/FontDescriptor"))
        info["descriptor"] = None
        prog = None
        if fd:
            info["descriptor"] = {"flags": fd.get("/Flags"), "font_name": _nm(fd.get("/FontName")), "has_ascent": "/Ascent" in fd,
                                  "file_key": next((k[1:] for k in ("/FontFile", "/FontFile2", "/FontFile3") if k in fd), None)}
            key = next((k for k in ("/FontFile", "/FontFile2", "/FontFile3") if k in fd), None)
            if key:
                data = r.stream_bytes(fd[key])
                prog = inspect_program(data) if data is not None else None
                if prog is not None:
                    prog["length"] = len(data or b"")
                    if "nonempty" in prog:
                        prog["nonempty_count"] = len(prog["nonempty"])
                    if info["subtype"] == "Type0":
                        wm = info["w_map"]
                        prog["advances_match_widths"] = _cid_match(prog, wm, cid["c2g"], info.get("dw"))
                    else:
                        prog["advances_match_widths"] = _simple_match(prog, info)
                    prog["bounds_of"] = _bounds_of(prog, info, cid["c2g"] if cid else None)
        info["program"] = prog
        infos.append(info)
    infos.sort(key=lambda i: (i["base_font"], i["object"]))
    return infos


def _glyph_unicode(name: str):
    """The code point a glyph name stands for: `uniXXXX` and the one-letter names of the Adobe Glyph List."""
    m = re.fullmatch(r"uni([0-9A-F]{4})", name)
    if m:
        return int(m.group(1), 16)
    return ord(name) if len(name) == 1 and name.isalpha() else None


def _simple_gid(prog: dict, info: dict, code: int):
    """The glyph a simple font's code selects in an embedded sfnt (ISO 32000-2 9.6.5.4): a glyph name of `/Differences` or the
    WinAnsi or MacRoman character through the (3,1) cmap, else the symbolic cmaps."""
    cm = prog.get("cmap", {})
    name = info.get("differences", {}).get(str(code))
    if name is not None:
        u = _glyph_unicode(name)
        return cm.get("3,1", {}).get(str(u)) if u is not None else None
    if info["encoding"] in ("WinAnsiEncoding", "MacRomanEncoding") or (info["encoding"] is None and "3,1" in cm and "3,0" not in cm):
        try:
            ch = bytes([code]).decode("cp1252" if info["encoding"] != "MacRomanEncoding" else "mac_roman")
        except UnicodeDecodeError:
            return None
        return cm.get("3,1", {}).get(str(ord(ch)))
    return cm.get("3,0", {}).get(str(0xF000 + code), cm.get("1,0", {}).get(str(code)))


def _simple_match(prog: dict, info: dict):
    """7.21.5 for a simple font: the program's advance of the glyph each code selects equals the code's /Widths entry."""
    adv = prog.get("advances")
    if adv is None or info["widths"] is None or info["first_char"] is None:
        return None
    upem = prog.get("units_per_em") or 1000
    bad = []
    for k, wd in enumerate(info["widths"]):
        code = info["first_char"] + k
        if not wd:
            continue
        gid = _simple_gid(prog, info, code)
        if gid is None or gid >= len(adv):
            continue
        if abs(adv[gid] * 1000 / upem - wd) > 0.51:
            bad.append((code, wd, adv[gid]))
    return not bad


def _bounds_of(prog: dict, info: dict, c2g) -> dict:
    """Code (or CID) -> bounding box of the glyph the font draws for it, for every code the font gives a width."""
    bounds = prog.get("bounds")
    if bounds is None:
        return {}
    out = {}
    if info["subtype"] == "Type0":
        for cid_s in info["w_map"]:
            cid = int(cid_s)
            gid = cid if c2g is None else (int.from_bytes(c2g[2 * cid:2 * cid + 2], "big") if 2 * cid + 2 <= len(c2g) else None)
            out[cid_s] = bounds[gid] if gid is not None and gid < len(bounds) else None
    elif info["widths"] is not None and info["first_char"] is not None:
        for k in range(len(info["widths"])):
            gid = _simple_gid(prog, info, info["first_char"] + k)
            out[str(info["first_char"] + k)] = bounds[gid] if gid is not None and gid < len(bounds) else None
    return out


def _cid_match(prog: dict, wm: dict, c2g, dw):
    adv = prog.get("advances")
    if adv is None:
        return None
    upem = prog.get("units_per_em") or 1000
    for cid_s, wd in wm.items():
        cid = int(cid_s)
        gid = cid if c2g is None else (int.from_bytes(c2g[2 * cid:2 * cid + 2], "big") if 2 * cid + 2 <= len(c2g) else None)
        if gid is None or gid >= len(adv):
            return False
        if abs(adv[gid] * 1000 / upem - wd) > 0.51:
            return False
    return True


def _judge_boxes(boxes: dict, info: dict) -> str | None:
    """`boxes`: `{code: [candidate boxes]}`: the outline box the font's program draws for each code, divided by its units per em, is one of the
    candidates (the box of that character's glyph in a face the package may use) within 0.002 em. `null` as the only candidate means no outline."""
    prog = info["program"] or {}
    upem = prog.get("units_per_em") or 1000
    got = prog.get("bounds_of", {})
    for code, cands in boxes.items():
        b = got.get(code)
        nb = [v / upem for v in b] if b else None
        ok = any((c is None and nb is None) or (c is not None and nb is not None and all(abs(x - y) <= 0.002 for x, y in zip(c, nb))) for c in cands)
        if not ok:
            return f"font[{info['base_font']}]: the glyph for code {code} has box {nb and [round(x, 4) for x in nb]}, expected one of {cands}"
    return None


def judge_fonts(e: dict, pdf: bytes, r: readback.Reading) -> str | None:
    spec = e["fonts"]
    infos = font_infos(pdf, r)
    if "count" in spec and len(infos) != spec["count"]:
        return f"fonts: expected {spec['count']} font dictionaries, found {len(infos)} ({[i['base_font'] for i in infos]})"
    for k, item in enumerate(spec.get("items", [])):
        want = item.get("match")
        cands = infos
        if want:
            cands = [i for i in infos if re.search(want, i["base_font"])]
        pos = item.get("nth", 0)
        if pos >= len(cands):
            return f"fonts item {k}: no font matches {want!r} (have {[i['base_font'] for i in infos]})"
        d = match(item["expect"], cands[pos], f"font[{cands[pos]['base_font']}]")
        if d:
            return d
        if "boxes" in item:
            d = _judge_boxes(item["boxes"], cands[pos])
            if d:
                return d
    return None


# ---- images --------------------------------------------------------------------------------------------------

def _png_idat(data: bytes) -> bytes:
    out, i = b"", 8
    while i + 8 <= len(data):
        n = int.from_bytes(data[i:i + 4], "big")
        if data[i + 4:i + 8] == b"IDAT":
            out += data[i + 8:i + 8 + n]
        i += 12 + n
    return out


def image_infos(r: readback.Reading) -> list[dict]:
    smasks = set()
    for ent in r.objs.values():
        st = ent.get("stream")
        if st and st["dict"].get("/Subtype") == "/Image" and isinstance(st["dict"].get("/SMask"), str):
            smasks.add(st["dict"]["/SMask"])

    def one(key, ent):
        st = ent["stream"]
        d = st["dict"]
        raw = r.raw_objs.get(key, {}).get("stream", {})
        info = {"object": key[0], "width": d.get("/Width"), "height": d.get("/Height"), "bpc": d.get("/BitsPerComponent"),
                "cs": r.deref(d.get("/ColorSpace")) if not isinstance(d.get("/ColorSpace"), str) or not d["/ColorSpace"].endswith(" R") else r.deref(d["/ColorSpace"]),
                "decode": d.get("/Decode"), "mask": d.get("/Mask"), "image_mask": d.get("/ImageMask"),
                "filter": raw.get("dict", {}).get("/Filter", d.get("/Filter")), "samples": base64.b64decode(st["data"]).hex() if raw.get("dict", {}).get("/Filter") not in ("/DCTDecode", ["/DCTDecode"]) else None}
        info["raw"] = base64.b64decode(raw["data"]) if raw.get("data") else b""
        info["raw_length"] = len(info["raw"])
        parms = r.deref(raw.get("dict", {}).get("/DecodeParms")) if raw else None
        info["parms"] = r.deref(parms[0]) if isinstance(parms, list) and parms else parms
        sm = d.get("/SMask")
        if isinstance(sm, str):
            k = tuple(int(x) for x in sm.split()[:2])
            if k in r.objs and "stream" in r.objs[k]:
                info["smask"] = one(k, r.objs[k])
        return info
    out = []
    for key, ent in sorted(r.objs.items()):
        st = ent.get("stream")
        if st and st["dict"].get("/Subtype") == "/Image" and f"{key[0]} {key[1]} R" not in smasks:
            out.append(one(key, ent))
    return out


def judge_images(case, e: dict, r: readback.Reading) -> str | None:
    spec = e["images"]
    infos = image_infos(r)
    if "count" in spec and len(infos) != spec["count"]:
        return f"images: expected {spec['count']} image XObjects, found {len(infos)}"
    for k, item in enumerate(spec.get("items", [])):
        if k >= len(infos):
            return f"images item {k}: missing"
        info = infos[k]
        exp = dict(item)
        rawcheck = exp.pop("raw_equals", None)
        if rawcheck:
            data = read_ref(case.base, {"file": rawcheck["file"]})
            want = _png_idat(data) if rawcheck["kind"] == "png_idat" else data
            if info["raw"] != want:
                return f"image {k}: the stored stream ({info['raw_length']} bytes) is not the {rawcheck['kind']} of {rawcheck['file']} ({len(want)} bytes)"
        info = {kk: vv for kk, vv in info.items() if kk != "raw"}
        d = match(exp, info, f"image[{k}]")
        if d:
            return d
    return None


# ---- drawn content -------------------------------------------------------------------------------------------

def judge_drawn(case, e: dict, pdf: bytes) -> str | None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "record"))
    import record_interpret_core as core  # noqa: E402
    data = qdf(pdf)
    for item in e["drawn"]:
        expected = read_ref(case.base, {"file": item["file"]}).decode("utf-8")
        got = core.record(data, {"page": item.get("page", 0), **item.get("options", {})})
        # the name a builder gives a font in the page's resources is its own choice
        def norm(t, mask=set(item.get("mask", []))):
            t = re.sub(r"font=/\S+", "font=/_", t)
            t = re.sub(r"^(\s*image) /\S+", r"\1 /_", t, flags=re.M)
            if "image_encoding" in mask:
                # how an image is stored (filters, parameters, soft-mask entries) is judged by `images`; the samples and the placement here
                t = re.sub(r" bytes=\d+ fnv=\w+", "", t)
                t = re.sub(r" dict=<<.*>>$", "", t, flags=re.M)
                t = re.sub(r" smask=\S+| mask=\S+", "", t)
            if "group_cs" in mask:
                t = re.sub(r"(begin-group .*) cs=\S+", r"\1 cs=_", t)
            return t
        why = dl.compare(norm(expected), norm(got), set(item.get("mask", [])))
        if why:
            return f"drawn page {item.get('page', 0)}: {why}"
    return None


def judge_records(e: dict, pdf: bytes) -> str | None:
    """`records`: `{kind, gs_contains, angle}`: the first record of that kind in the page's display list carries these
    graphics-state fragments, and (for text) its baseline runs at `angle` degrees in user space, within 0.01."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "record"))
    import math
    import record_interpret_core as core  # noqa: E402
    for item in e["records"]:
        text = core.record(qdf(pdf), {"page": item.get("page", 0)})
        lines = [ln.strip() for ln in text.split("\n")]
        gs, hit = "", None
        for ln in lines:
            if ln.startswith("gs "):
                gs = ln
            elif ln.startswith(item["kind"] + " "):
                hit = (ln, gs)
                break
        if hit is None:
            return f"records: no `{item['kind']}` record on page {item.get('page', 0)}"
        for frag in item.get("gs_contains", []):
            if frag not in hit[1]:
                return f"records: the state of the first `{item['kind']}` record lacks `{frag}`: {hit[1][:240]}"
        if "angle" in item:
            tm = [float(x) for x in re.search(r"tm=\[([^\]]*)\]", hit[0]).group(1).split()]
            ctm = [float(x) for x in re.search(r"ctm=\[([^\]]*)\]", hit[1]).group(1).split()]
            a = tm[0] * ctm[0] + tm[1] * ctm[2]
            b = tm[0] * ctm[1] + tm[1] * ctm[3]
            ang = -math.degrees(math.atan2(b, a))      # the device space is flipped (y down)
            diff = (ang - item["angle"] + 180) % 360 - 180
            if abs(diff) > 0.01:
                return f"records: the text runs at {ang:.3f} degrees, expected {item['angle']}"
    return None


def judge_order(e: dict, pdf: bytes) -> str | None:
    """`order`: `{page, kinds}`: the first record of each kind appears in the page's display list in the order given
    (`fill` before `text` means the text is painted over the fill)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "record"))
    import record_interpret_core as core  # noqa: E402
    item = e["order"]
    lines = [ln.strip() for ln in core.record(qdf(pdf), {"page": item.get("page", 0)}).split("\n")]
    at = []
    for kind in item["kinds"]:
        idx = next((i for i, ln in enumerate(lines) if ln.startswith(kind + " ")), None)
        if idx is None:
            return f"order: no `{kind}` record on page {item.get('page', 0)}"
        at.append(idx)
    if at != sorted(at):
        return f"order: the first records of {item['kinds']} are at lines {at}, not in that order"
    return None


def judge_objects(e: dict, steps: list, r: readback.Reading) -> str | None:
    """`objects`: `[{step, key, is: "page" | "form", page?, bbox?}]`: the object number the library reported in `steps[step][key]`
    is the page (index `page`) or the Form XObject (with `/BBox`) of the saved file."""
    for item in e["objects"]:
        if item["step"] >= len(steps) or item["key"] not in steps[item["step"]]:
            return f"objects: step {item['step']} reported no {item['key']}"
        ref = f"{int(steps[item['step']][item['key']])} 0 R"
        if item["is"] == "page":
            idx = r.page_index_of(ref)
            if idx is None or idx - 1 != item["page"]:
                return f"objects: {ref} (step {item['step']} {item['key']}) is page {None if idx is None else idx - 1}, expected page {item['page']}"
        else:
            d = r.dict_of(ref)
            if not isinstance(d, dict) or d.get("/Subtype") != "/Form":
                return f"objects: {ref} (step {item['step']} {item['key']}) is not a Form XObject: {d!r}"
            if "bbox" in item:
                got = [float(x) for x in d.get("/BBox", [])]
                if got != [float(x) for x in item["bbox"]]:
                    return f"objects: {ref} has /BBox {got}, expected {item['bbox']}"
    return None


def judge_compare(items: list, steps: list) -> str | None:
    """`compare`: `[{a, op, b}]` over the step reports (`"3/bytes_written"`, or a number): the library's own figures agree with each other."""
    import operator
    ops = {"==": operator.eq, "<": operator.lt, "<=": operator.le, ">": operator.gt}
    def val(x):
        if isinstance(x, (int, float)):
            return x
        i, k = x.split("/")
        if int(i) >= len(steps) or k not in steps[int(i)]:
            return None
        return steps[int(i)][k]
    for it in items:
        a, b = val(it["a"]), val(it["b"])
        if a is None or b is None:
            return f"compare {it['a']} {it['op']} {it['b']}: a figure is missing ({a!r}, {b!r})"
        if not ops[it["op"]](a, b):
            return f"compare: {it['a']} = {a}, {it['b']} = {b}; expected {it['op']}"
    return None


# ---- words ---------------------------------------------------------------------------------------------------

def judge_words(e: dict, pdf: bytes) -> str | None:
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    for item in e["words"]:
        page = item.get("page", 0) + 1
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.pdf"
            p.write_bytes(pdf)
            out = subprocess.run([exe, "-bbox", "-f", str(page), "-l", str(page), str(p), "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
        words = [(m.group(5), float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)))
                 for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', out)]
        hit = [w for w in words if w[0] == item["text"]]
        if not hit:
            return f"words page {page}: {item['text']!r} not found in {[w[0] for w in words][:12]}"
        w = hit[0]
        tol = item.get("tol", 1.5)
        for k, idx in (("x_min", 1), ("y_min", 2), ("x_max", 3), ("y_max", 4)):
            if k in item and abs(item[k] - w[idx]) > tol:
                return f"words page {page} {item['text']!r}: {k} expected {item[k]}, pdftotext says {w[idx]}"
    return None


def judge_ptext(e: dict, pdf: bytes) -> str | None:
    """`ptext`: `{page, contains | equals}`: the page's text as pdftotext reads it, whitespace collapsed."""
    pages = readback.pdftotext_pages(pdf, None)
    if pages is None:
        return None
    for item in e["ptext"]:
        got = " ".join(pages[item.get("page", 0)].split()) if item.get("page", 0) < len(pages) else ""
        if "equals" in item and got != " ".join(item["equals"].split()):
            return f"text of page {item.get('page', 0)} by pdftotext: expected {item['equals']!r}, got {got!r}"
        if "contains" in item and " ".join(item["contains"].split()) not in got:
            return f"text of page {item.get('page', 0)} by pdftotext lacks {item['contains']!r}: {got!r}"
    return None


# ---- shown codes ---------------------------------------------------------------------------------------------

_TOKEN = re.compile(rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>|\[|\]|[A-Za-z'\"*]+|[-+]?\d*\.?\d+|/[^\s/\[\]()<>]*", re.S)
_ESC = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12, ord("("): 40, ord(")"): 41, ord("\\"): 92}


def _string_codes(tok: bytes) -> list[int]:
    if tok[:1] == b"<":
        h = re.sub(rb"\s", b"", tok[1:-1])
        return list(bytes.fromhex((h + b"0" * (len(h) % 2)).decode()))
    body, out, i = tok[1:-1], [], 0
    while i < len(body):
        c = body[i]
        if c == 92 and i + 1 < len(body):
            n = body[i + 1]
            if 48 <= n <= 55:
                j = i + 1
                while j < len(body) and j < i + 4 and 48 <= body[j] <= 55:
                    j += 1
                out.append(int(body[i + 1:j], 8) & 255)
                i = j
                continue
            out.append(_ESC.get(n, n))
            i += 2
        else:
            out.append(c)
            i += 1
    return out


def shown_codes(content: bytes) -> list[list[int]]:
    """The character codes each text-showing operator (Tj, TJ, ', ") of a content stream shows, in order, however it spells the strings."""
    out, pending = [], []
    for m in _TOKEN.finditer(content):
        t = m.group(0)
        if t[:1] in (b"(", b"<") and not t.startswith(b"<<"):
            pending.append(_string_codes(t))
        elif t in (b"Tj", b"TJ", b"'", b'"'):
            out.append([c for s in pending for c in s])
            pending = []
        elif t.isalpha() or t in (b"T*",):
            pending = []
    return out


def judge_shown(e: dict, pdf: bytes) -> str | None:
    """`shown`: `{page: [[codes]...], forms: [[[codes]...]...], annots: [...]}`: the codes shown by each text operator of the page's content, of each
    Form XObject that has text (in object order) and of each annotation's normal appearance, read from the qpdf-uncompressed file."""
    r = readback.Reading(qdf(pdf))
    got: dict = {"page": [], "forms": [], "annots": []}
    pm = r.page_model(0)
    got["page"] = shown_codes(pm["content"])
    ap_ids = set()
    for ent in r.objs.values():
        v = ent.get("value")
        if isinstance(v, dict) and v.get("/Subtype") not in (None,) and "/AP" in v:
            ap = r.deref(v["/AP"])
            n = ap.get("/N") if isinstance(ap, dict) else None
            if isinstance(n, str):
                ap_ids.add(n)
    for key, ent in sorted(r.objs.items()):
        st = ent.get("stream")
        if st and st["dict"].get("/Subtype") == "/Form":
            codes = shown_codes(r.stream_bytes(f"{key[0]} {key[1]} R") or b"")
            if not codes:
                continue
            (got["annots"] if f"{key[0]} {key[1]} R" in ap_ids else got["forms"]).append(codes)
    for k, want in e["shown"].items():
        if got[k] != want:
            return f"shown codes ({k}): expected {want}, got {got[k]}"
    return None


# ---- the judge -----------------------------------------------------------------------------------------------

def judge(case, resp, input_pdf=None) -> str | None:
    exp = case.expect
    why = readback.judge(case, resp, input_pdf)
    if why or exp.get("status") == "error":
        return why
    for i, f in enumerate(resp.get("failures", [])):
        want = exp.get("failure_codes", {}).get(str(f["step"]))
        if want is not None and f.get("codes", "") != want:
            return f"step {f['step']} refusal codes: expected {want!r}, got {f.get('codes', '')!r}"
    for key, e in exp.get("report", {}).items():
        got = resp.get("steps", [])
        if int(key) >= len(got):
            return f"report step {key}: no report"
        d = match(e, got[int(key)], f"step {key}")
        if d:
            return d
    d = judge_compare(exp.get("compare", []), resp.get("steps", []))
    if d:
        return d
    outs = resp.get("_outputs", [])
    if "input_verapdf" in exp and input_pdf is not None:
        try:
            d = verapdf.judge(exp["input_verapdf"], input_pdf)
        except readback.ToolMissing as ex:
            return str(ex)
        if d:
            return "the input: " + d
    if "form_xobjects" in exp and outs:
        r0 = readback.Reading(outs[0])
        n = sum(1 for ent in r0.objs.values() if ent.get("stream") and ent["stream"]["dict"].get("/Subtype") == "/Form")
        if n != exp["form_xobjects"]:
            return f"{n} Form XObjects in the file, expected {exp['form_xobjects']}"
    for i, pdf in enumerate(outs):
        eo = exp.get("outputs", [{}] * len(outs))[i] if exp.get("outputs") else {}
        pre = f"output {i}: " if len(outs) > 1 else ""
        try:
            if "objects" in eo:
                d = judge_objects(eo, resp.get("steps", []), readback.Reading(pdf, eo.get("password")))
                if d:
                    return pre + d
            if "order" in eo:
                d = judge_order(eo, pdf)
                if d:
                    return pre + d
            if "drawn" in eo:
                d = judge_drawn(case, eo, pdf)
                if d:
                    return pre + d
            if "fonts" in eo:
                d = judge_fonts(eo, pdf, readback.Reading(pdf, eo.get("password")))
                if d:
                    return pre + d
            if "images" in eo:
                d = judge_images(case, eo, readback.Reading(pdf, eo.get("password")))
                if d:
                    return pre + d
            if "records" in eo:
                d = judge_records(eo, pdf)
                if d:
                    return pre + d
            if "words" in eo:
                d = judge_words(eo, pdf)
                if d:
                    return pre + d
            if "ptext" in eo:
                d = judge_ptext(eo, pdf)
                if d:
                    return pre + d
            if "program_is" in eo:
                d = _program_is(case, eo, pdf)
                if d:
                    return pre + d
            if "shown" in eo:
                d = judge_shown(eo, pdf)
                if d:
                    return pre + d
            if "verapdf" in eo:
                d = verapdf.judge(eo["verapdf"], pdf)
                if d:
                    return pre + d
        except readback.ToolMissing as ex:
            return str(ex)
    return None


def _program_is(case, e: dict, pdf: bytes) -> str | None:
    """`program_is`: the font program embedded for the font matching `font` is byte-identical to a file of the case."""
    want = read_ref(case.base, {"file": e["program_is"]["file"]})
    r = readback.Reading(pdf)
    for (n, g), ent in sorted(r.objs.items()):
        d = ent.get("value")
        if isinstance(d, dict) and d.get("/Type") == "/FontDescriptor" and re.search(e["program_is"]["font"], _nm(d.get("/FontName")) or ""):
            for key in ("/FontFile2", "/FontFile3", "/FontFile"):
                if key in d:
                    got = r.stream_bytes(d[key])
                    return None if got == want else f"the embedded program has {len(got or b'')} bytes, the case's file {len(want)}; they differ"
    return f"no font descriptor with an embedded program matches {e['program_is']['font']!r}"
