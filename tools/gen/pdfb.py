"""A PDF writer whose every byte we choose and whose content we know by construction.

Values are written in the kit's canonical JSON form (docs/canonical-json.md), so the same value is both what goes
into the file and what a library must report. A body can also be given as raw bytes with its canonical value stated
separately, for the lexing cases where the point is the spelling. Every call that writes an object also updates the
truth: the objects as of the newest revision and as of each revision that has been closed.
"""

from __future__ import annotations

import copy
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from onepdf_kit.canon import name_text, sha256  # noqa: E402


def N(text: str) -> dict:
    return {"name": text}


def S(raw: bytes) -> dict:
    return {"string": raw.hex()}


def Rl(x: float) -> dict:
    return {"real": x}


def Ref(n: int, g: int = 0) -> dict:
    return {"ref": [n, g]}


def D(**kw) -> dict:
    return {"dict": kw}


def Dm(m: dict) -> dict:
    return {"dict": m}


def fmt_real(x: float) -> bytes:
    s = f"{x:.10f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    return s.encode()


def ser(v) -> bytes:
    """A canonical value as PDF syntax (one conventional spelling)."""
    if v is None:
        return b"null"
    if v is True:
        return b"true"
    if v is False:
        return b"false"
    if isinstance(v, int):
        return str(v).encode()
    if isinstance(v, list):
        return b"[" + b" ".join(ser(x) for x in v) + b"]"
    (kind, body), = v.items()
    if kind == "name":
        return b"/" + body.encode("ascii")
    if kind == "string":
        return b"<" + body.encode() + b">"
    if kind == "real":
        return fmt_real(body)
    if kind == "ref":
        return f"{body[0]} {body[1]} R".encode()
    if kind == "dict":
        return b"<<" + b"".join(b"/" + k.encode("ascii") + b" " + ser(x) for k, x in body.items()) + b">>"
    raise ValueError(f"cannot write {kind}")


def stream_truth(dict_body: dict, raw: bytes, decoded: bytes, filters: list[str], undecoded: str | None = None) -> dict:
    dict_body = {k: v for k, v in dict_body.items() if v is not None}
    s = {"dict": dict_body, "raw": {"length": len(raw), "sha256": sha256(raw)},
         "decoded": {"length": len(decoded), "sha256": sha256(decoded)}, "filters": filters}
    if undecoded:
        s["undecoded_filter"] = undecoded
    return {"stream": s}


class Doc:
    def __init__(self, version: str = "1.7", binary: bool = True, header: bytes | None = None):
        self.buf = bytearray(header if header is not None else b"%PDF-" + version.encode() + b"\n")
        if binary and header is None:
            self.buf += b"%\xe2\xe3\xcf\xd3\n"
        self.version = version
        self.dirty: dict[int, tuple] = {}     # xref entries written since the last section
        self.cur: dict[int, dict] = {}        # truth: number -> {"generation", "value"}
        self.gens: dict[int, int] = {}        # generation to use for the next entry of a number
        self.revisions: list[dict] = []
        self.last_xref: int | None = None
        self.max_num = 0
        self.bias = 0                          # junk before the header whose offsets the file leaves out (PDF 2.0 7.5.2)
        self.hidden: dict[int, tuple] = {}    # object-stream members hidden from table-only readers (7.5.8.4)

    # -- low level -----------------------------------------------------------------------
    def pos(self) -> int:
        return len(self.buf)

    def put(self, num: int, gen: int, value, body: bytes | None = None, sep: bytes = b"\n") -> int:
        """Write `num gen obj <body> endobj`; `value` is the canonical truth (a null value records nothing)."""
        off = self.pos()
        self.buf += f"{num} {gen} obj".encode() + sep + (ser(value) if body is None else body) + b"\nendobj\n"
        self.dirty[num] = ("n", off, gen)
        self.max_num = max(self.max_num, num)
        if value is None:
            self.cur.pop(num, None)
        else:
            self.cur[num] = {"generation": gen, "value": value, "offset": off, "container": -1}
        return off

    def put_raw(self, num: int, gen: int, text: bytes, value) -> int:
        """An object written exactly as given, from its header to `endobj`, with its canonical value stated."""
        off = self.pos()
        self.buf += text
        self.dirty[num] = ("n", off, gen)
        self.max_num = max(self.max_num, num)
        if value is None:
            self.cur.pop(num, None)
        else:
            self.cur[num] = {"generation": gen, "value": value, "offset": off, "container": -1}
        return off

    def put_stream(self, num: int, gen: int, dict_body: dict, raw: bytes, decoded: bytes | None = None,
                   filters: list[str] | None = None, undecoded: str | None = None, length=None,
                   stream_eol: bytes = b"\n", pre: bytes = b"", dict_bytes: bytes | None = None,
                   end_eol: bytes = b"\n") -> int:
        """A stream object. `length` is None (direct /Length), or a reference whose object the caller writes."""
        d = dict(dict_body)
        d["Length"] = len(raw) if length is None else length
        decoded = raw if decoded is None else decoded
        off = self.pos()
        body = ser({"dict": d}) if dict_bytes is None else dict_bytes
        self.buf += f"{num} {gen} obj\n".encode() + body + b"\nstream" + stream_eol + raw + pre + end_eol + b"endstream\nendobj\n"
        self.dirty[num] = ("n", off, gen)
        self.max_num = max(self.max_num, num)
        self.cur[num] = {"generation": gen, "value": stream_truth(d, raw, decoded, filters or [], undecoded),
                         "offset": off, "container": -1}
        return off

    def declare_free(self, num: int, gen: int) -> None:
        """A free entry for a number that never held an object here (a deleted one in an earlier file)."""
        self.dirty[num] = ("f", 0, gen)
        self.gens[num] = gen
        self.max_num = max(self.max_num, num)

    def free(self, num: int, next_free: int = 0) -> None:
        """Delete an object: a free entry whose generation is one more (ISO 32000-2 7.5.4)."""
        g = self.cur[num]["generation"] if num in self.cur else self.gens.get(num, 0)
        self.dirty[num] = ("f", next_free, g + 1)
        self.gens[num] = g + 1
        self.cur.pop(num, None)

    def put_objstm(self, num: int, members: list[tuple], flate: bool = True, extends: int | None = None,
                   extra: dict | None = None, gap: bytes = b" ", hidden: bool = False) -> None:
        """An object stream (7.5.7): `members` are (number, value, body-or-None). Members get type-2 entries."""
        heads, bodies, pos = [], [], 0
        for n, v, b in members:
            body = ser(v) if b is None else b
            heads.append(f"{n} {pos}".encode())
            bodies.append(body)
            pos += len(body) + len(gap)
        head = b" ".join(heads) + b"\n"
        data = head + b"".join(b + gap for b in bodies)
        d: dict = {"Type": N("ObjStm"), "N": len(members), "First": len(head)}
        if extends is not None:
            d["Extends"] = Ref(extends)
        if extra:
            d.update(extra)
        if flate:
            raw = zlib.compress(data, 6)
            d["Filter"] = N("FlateDecode")
            self.put_stream(num, 0, d, raw, data, ["FlateDecode"])
        else:
            self.put_stream(num, 0, d, data, data, [])
        for i, (n, v, b) in enumerate(members):
            self.max_num = max(self.max_num, n)
            if hidden:
                # Table-only readers see a free entry with generation 65535; the stream entry comes with `hybrid`.
                self.dirty[n] = ("f", 0, 65535)
                self.hidden[n] = ("c", num, i, v)
                continue
            self.dirty[n] = ("c", num, i)
            self.cur[n] = {"generation": 0, "value": v, "offset": -1, "container": num}

    # -- sections ------------------------------------------------------------------------
    def _trailer(self, root=1, info=None, ident=None, extra=None, size=None) -> dict:
        t: dict = {"Size": size if size is not None else self.max_num + 1, "Root": Ref(root)}
        if info:
            t["Info"] = Ref(info)
        if ident:
            t["ID"] = ident
        if self.last_xref is not None:
            t["Prev"] = self.last_xref
        if extra:
            t.update(extra)
        return t

    def _close(self, xref_off: int, is_stream: bool, trailer: dict, page_count: int, eof: bytes = b"%%EOF\n",
               tail_sep: bytes = b"\n") -> None:
        self.buf += b"startxref" + tail_sep + str(xref_off - self.bias).encode() + tail_sep
        self.buf += eof
        end = self.pos() - (len(eof) - len(eof.rstrip(b"\r\n")))
        self._eol_after_eof = len(eof) - len(eof.rstrip(b"\r\n"))
        self.revisions.append({
            "xref_offset": xref_off, "xref_stream": is_stream, "end_offset": end, "eol_after_eof": self._eol_after_eof,
            "trailer": copy.deepcopy(trailer), "page_count": page_count,
            "objects": copy.deepcopy([{"number": n, **e} for n, e in sorted(self.cur.items())])})
        self.last_xref = xref_off
        self.dirty = {}

    def xref_table(self, root=1, info=None, ident=None, extra=None, page_count=1, entry_eol: bytes = b" \n",
                   eof: bytes = b"%%EOF\n", first_free: bool = True, subsection_gaps: bool = True,
                   size=None, tail_sep: bytes = b"\n", trailer_dict_bytes: bytes | None = None,
                   line_eol: bytes = b"\n") -> int:
        entries = dict(self.dirty)
        first_section = not self.revisions
        if first_section and first_free and 0 not in entries:
            entries[0] = ("f", 0, 65535)
        # Chain the free entries: each points at the next free number, the last at 0 (7.5.4).
        frees = sorted(n for n, e in entries.items() if e[0] == "f" and n != 0)
        chain = ([0] if (first_section and first_free) else []) + frees
        for a, b in zip(chain, chain[1:] + [0]):
            e = entries[a]
            entries[a] = ("f", b, e[2])
        off = self.pos()
        out = b"xref" + line_eol
        nums = sorted(entries)
        runs, run = [], []
        for n in nums:
            if run and n == run[-1] + 1:
                run.append(n)
            else:
                if run:
                    runs.append(run)
                run = [n]
        if run:
            runs.append(run)
        for run in runs:
            out += f"{run[0]} {len(run)}".encode() + line_eol
            for n in run:
                k, a, b = entries[n]
                if k == "n":
                    out += f"{a - self.bias:010d} {b:05d} n".encode() + entry_eol
                elif k == "f":
                    out += f"{a:010d} {b:05d} f".encode() + entry_eol
                else:  # a compressed object has no classic entry: the caller marks it free in a hybrid file
                    raise ValueError("an object-stream member has no entry in a classic table")
        t = self._trailer(root, info, ident, extra, size)
        out += b"trailer" + line_eol + (trailer_dict_bytes if trailer_dict_bytes is not None else ser({"dict": t})) + line_eol
        self.buf += out
        self._close(off, False, t, page_count, eof, tail_sep)
        return off

    @staticmethod
    def _runs(nums):
        runs, run = [], []
        for n in sorted(nums):
            if run and n == run[-1] + 1:
                run.append(n)
            else:
                if run:
                    runs.append(run)
                run = [n]
        if run:
            runs.append(run)
        return runs

    def _emit_xref_stream(self, num, entries, w, trailer, flate, predictor, index_default, extra_dict) -> tuple[int, dict]:
        """Write the xref stream object for `entries` at the current position; return its offset and dictionary."""
        from . import enc
        off = self.pos()
        runs = self._runs(entries)
        rows = bytearray()
        for n in sorted(entries):
            k, a, b = entries[n]
            for field, (width, val) in enumerate(zip(w, ({"f": 0, "n": 1, "c": 2}[k], a, b))):
                if width == 0:
                    # A zero width means "the default": type 1 for field 0, 0 for the others (7.5.8.2).
                    if (field == 0 and k != "n") or (field > 0 and val != 0):
                        raise ValueError(f"object {n}: {k} entry does not fit width 0 of field {field}")
                    continue
                if val >= 1 << (8 * width):
                    if n == 0 and field == 2:   # the head of the free list: its generation is only a convention
                        val = (1 << (8 * width)) - 1
                    else:
                        raise ValueError(f"object {n}: {val} does not fit {width} bytes")
                rows += val.to_bytes(width, "big")
        rowlen = sum(w)
        d = {"Type": N("XRef"), "Size": trailer["Size"], "W": list(w)}
        if not (index_default and runs == [list(range(0, max(entries) + 1))]):
            d["Index"] = [x for r in runs for x in (r[0], len(r))]
        for k in ("Root", "Info", "ID", "Prev"):
            if k in trailer:
                d[k] = trailer[k]
        if extra_dict:
            d.update(extra_dict)
        data = bytes(rows)
        if flate:
            d["Filter"] = N("FlateDecode")
            if predictor:
                d["DecodeParms"] = D(Predictor=predictor, Columns=rowlen)
                raw = zlib.compress(enc.png_predict(data, rowlen, 1, 8, None, predictor), 6)
            else:
                raw = zlib.compress(data, 6)
        else:
            raw = data
        d["Length"] = len(raw)
        self.buf += f"{num} 0 obj\n".encode() + ser({"dict": d}) + b"\nstream\n" + raw + b"\nendstream\nendobj\n"
        return off, d

    def xref_stream(self, num: int, w=(1, 2, 1), root=1, info=None, ident=None, extra=None, page_count=1,
                    flate=True, predictor: int | None = 12, index_default: bool = False,
                    eof: bytes = b"%%EOF\n", first_free: bool = True, extra_dict: dict | None = None) -> int:
        """A cross-reference stream (7.5.8) holding every entry written since the last section."""
        entries = dict(self.dirty)
        first_section = not self.revisions
        entries[num] = ("n", self.pos(), 0)
        self.max_num = max(self.max_num, num)
        if first_section and first_free and 0 not in entries:
            entries[0] = ("f", 0, 65535)
        frees = sorted(n for n, e in entries.items() if e[0] == "f" and n != 0)
        chain = ([0] if (first_section and first_free) else []) + frees
        for a, b in zip(chain, chain[1:] + [0]):
            entries[a] = ("f", b, entries[a][2])
        t = self._trailer(root, info, ident, extra, size=max(entries) + 1)
        off, d = self._emit_xref_stream(num, entries, w, t, flate, predictor, index_default, {**(extra or {}), **(extra_dict or {})})
        self._close(off, True, {k: v for k, v in d.items() if k != "Length"}, page_count, eof)
        return off

    def hybrid(self, num: int, w=(1, 2, 1), root=1, info=None, ident=None, page_count=1, flate=True,
               eof: bytes = b"%%EOF\n", extra=None) -> int:
        """An update section of a hybrid-reference file (7.5.8.4): a classic table of the entries written since the last
        section, whose trailer's /XRefStm names a stream with the entries of the hidden object-stream members. Table-only
        readers find those members' free entries in the previous section; the others find them here first."""
        if not self.revisions:
            raise ValueError("a hybrid update follows a main section")
        c_entries = {n: (k, a, b) for n, (k, a, b, _) in self.hidden.items()}
        t = self._trailer(root, info, ident, extra, size=max(self.max_num, num) + 1)
        off, d = self._emit_xref_stream(num, c_entries, w, t, flate, 12 if flate else None, False, None)
        for n, (k, a, b, v) in self.hidden.items():
            self.cur[n] = {"generation": 0, "value": v, "offset": -1, "container": a}
        self.hidden = {}
        self.max_num = max(self.max_num, num)
        return self.xref_table(root, info, ident, {**(extra or {}), "XRefStm": off}, page_count, eof=eof,
                               size=self.max_num + 1)

    def finish(self) -> bytes:
        return bytes(self.buf)


def base_doc(doc: Doc, start: int = 1, content: bytes = b"BT ET") -> dict:
    """Catalog, page tree, one page and its content: numbers start, start+1, start+2, start+3."""
    c, p, pg, ct = start, start + 1, start + 2, start + 3
    doc.put(c, 0, D(Type=N("Catalog"), Pages=Ref(p)))
    doc.put(p, 0, D(Type=N("Pages"), Kids=[Ref(pg)], Count=1))
    doc.put(pg, 0, D(Type=N("Page"), Parent=Ref(p), MediaBox=[0, 0, 200, 200], Resources=D(), Contents=Ref(ct)))
    doc.put_stream(ct, 0, {}, content)
    return {"catalog": c, "pages": p, "page": pg, "content": ct}
