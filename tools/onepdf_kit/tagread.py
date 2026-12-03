"""Reading a tagged file the way an independent tool sees it: the structure tree and its consistency, and the marked content of
the page streams. The file is read through qpdf's JSON (editread.Reading); nothing here asks the library under test.

* `Tree(pdf).build()` is the canonical tree: `{"t": type, "k": [children], ...}` where a child is a nested element or a string:
  `mc:<page>:<mcid>` (marked content, with `:stm` when the reference names a form stream), `objr:<page>:<annotation index>`.
  Element properties that are set appear under their short names (`alt`, `actual`, `lang`, `title`, `exp`, `id`, `scope`,
  `colspan`, `rowspan`, `list`, `ns`, `headers`).
* `Tree(pdf).consistency()` lists the ways the tree and the parent tree disagree (ISO 32000-2 14.7.4.4, 14.7.5).
* `sequences(content)` lists the marked-content operators of a content stream, in order, and `straddles(content)` the
  sequences that open and close in different graphics-state or text-object scopes (ISO 32000-2 14.6, 8.4.2, 9.4.1).
"""

from __future__ import annotations

import re

from .editread import REF, Reading, text_value


def _name(v):
    return v[1:] if isinstance(v, str) and v.startswith("/") else None


def _kids(r: Reading, d: dict) -> list:
    k = d.get("/K")
    k = r.deref(k) if not isinstance(k, list) else k
    if k is None:
        return []
    return k if isinstance(k, list) else [d.get("/K")]


def _str(r: Reading, v):
    v = r.deref(v)
    if isinstance(v, str) and not v.startswith("/"):
        return text_value(v)
    return None


class Tree:
    def __init__(self, pdf: bytes):
        self.r = Reading(pdf)
        self.pdf = pdf
        root = self.r.root() or {}
        self.root_ref = root.get("/StructTreeRoot")
        self.root = self.r.dict_of(self.root_ref) if self.root_ref else None
        self.pages = self.r.pages()
        self._ops: dict = {}
        self.page_of = {p["ref"]: i for i, p in enumerate(self.pages)}
        self.annot_index: dict[int, tuple[int, int]] = {}
        for i in range(len(self.pages)):
            for j, a in enumerate(self.r.annotations(i)):
                self.annot_index.setdefault(a["number"], (i, j))

    def page_index(self, ref) -> int | None:
        return self.page_of.get(ref) if isinstance(ref, str) else None

    def label(self, page: int | None, mcid, stm=None) -> str:
        """What a marked-content reference points at, by the content itself: `<page>|<text shown>`, or `<page>|<gfx>` for a
        sequence that shows no text. The number an MCID has is the writer's choice; the content it names is not."""
        if page is None or not isinstance(mcid, int):
            return f"{page}|<missing>"
        if stm is not None:
            data = self.r.stream_data(stm)
            tag = ":stm"
        else:
            data = self.r.page_content(page)
            tag = ""
        if data is None:
            return f"{page}|<missing>{tag}"
        key = (page, stm)
        if key not in self._ops:
            self._ops[key] = operators(data)
        ops = self._ops[key]
        seqs = [q for q in sequences(data) if q["mcid"] == mcid]
        if not seqs:
            return f"{page}|<missing>{tag}"
        q = seqs[0]
        text, shown, depth = [], False, 0
        for i in range(q["begin"] + 1, (q["end"] if q["end"] is not None else len(ops))):
            op, a = ops[i]
            if op in ("BMC", "BDC"):
                depth += 1
            elif op == "EMC":
                depth -= 1
            elif op in ("Tj", "'", '"') and a:
                text.append(string_text(a[-1]))
                shown = True
            elif op == "TJ" and a and isinstance(a[0], list):
                text.append("".join(string_text(x) for x in a[0] if isinstance(x, tuple)))
                shown = True
        return f"{page}|" + ("".join(text).strip() if shown else "<gfx>") + tag

    # -- the canonical tree --------------------------------------------------------------------------
    def attrs(self, d: dict) -> list[dict]:
        a = d.get("/A")
        a = self.r.deref(a) if not isinstance(a, list) else a
        items = a if isinstance(a, list) else ([d.get("/A")] if a is not None else [])
        out = []
        for it in items:
            if isinstance(it, int):         # revision number after an attribute object
                continue
            dd = self.r.dict_of(it)
            if dd is not None:
                out.append(dd)
        return out

    def attr(self, d: dict, key: str):
        """An attribute from the element's own /A entries, then from the classes named by /C (ISO 32000-2 14.7.6.2)."""
        for a in self.attrs(d):
            if "/" + key in a:
                return self.r.deref(a["/" + key])
        cm = self.r.dict_of(self.root.get("/ClassMap")) if self.root and "/ClassMap" in self.root else None
        c = self.r.deref(d.get("/C"))
        names = c if isinstance(c, list) else ([c] if c is not None else [])
        for nm in names:
            if isinstance(nm, str) and nm.startswith("/") and cm:
                e = self.r.deref(cm.get(nm))
                for dd in (e if isinstance(e, list) else [e]):
                    dd = self.r.dict_of(dd)
                    if dd and "/" + key in dd:
                        return self.r.deref(dd["/" + key])
        return None

    def node(self, ref, inherited_pg) -> dict | None:
        d = self.r.dict_of(ref)
        if d is None:
            return None
        n: dict = {"t": _name(self.r.deref(d.get("/S"))) or "?"}
        pg = d.get("/Pg", inherited_pg)
        for key, short in (("Alt", "alt"), ("ActualText", "actual"), ("Lang", "lang"), ("T", "title"), ("E", "exp"), ("ID", "id")):
            if "/" + key in d:
                n[short] = _str(self.r, d["/" + key])
        if "/NS" in d:
            ns = self.r.dict_of(d["/NS"])
            n["ns"] = _str(self.r, ns.get("/NS")) if ns else None
        sc = self.attr(d, "Scope")
        if sc is not None:
            n["scope"] = _name(sc)
        for key, short in (("ColSpan", "colspan"), ("RowSpan", "rowspan")):
            v = self.attr(d, key)
            if v is not None:
                n[short] = v
        ln = self.attr(d, "ListNumbering")
        if ln is not None:
            n["list"] = _name(ln)
        hd = self.attr(d, "Headers")
        if isinstance(hd, list):
            n["headers"] = [_str(self.r, h) for h in hd]
        n["k"] = []
        n["_pg"] = pg
        return n

    def build(self) -> dict | None:
        if self.root is None:
            return None
        top = {"t": "<root>", "k": []}
        seen: set = set()
        work = [(top, kid, None) for kid in reversed(_kids(self.r, self.root))]
        guard = 0
        while work and guard < 200000:
            guard += 1
            parent, kid, pg = work.pop()
            self._place(parent, kid, pg, work, seen)
        return self._strip(top)

    def _place(self, parent: dict, kid, pg, work, seen) -> None:
        if isinstance(kid, int):
            parent["k"].append(self.label(self.page_index(pg), kid))
            return
        if isinstance(kid, str) and REF.fullmatch(kid):
            if kid in seen:
                parent["k"].append("<repeat>")
                return
            seen.add(kid)
        d = self.r.dict_of(kid)
        if d is None:
            parent["k"].append("<missing>")
            return
        ty = _name(self.r.deref(d.get("/Type")))
        if ty == "MCR":
            page = self.page_index(d.get("/Pg", pg))
            parent["k"].append(self.label(page, self.r.deref(d.get("/MCID")), d.get("/Stm")))
            return
        if ty == "OBJR":
            num = self.r.ref_number(d.get("/Obj"))
            if num in self.annot_index:
                p, j = self.annot_index[num]
                parent["k"].append(f"objr:{p}:{j}")
            else:
                parent["k"].append(f"objr:obj{num}")
            return
        n = self.node(kid, pg)
        parent["k"].append(n)
        for k in reversed(_kids(self.r, d)):
            work.append((n, k, n["_pg"]))

    @staticmethod
    def _strip(n):
        stack = [n]
        while stack:
            x = stack.pop()
            x.pop("_pg", None)
            for k in x["k"]:
                if isinstance(k, dict):
                    stack.append(k)
        return n

    # -- consistency ---------------------------------------------------------------------------------
    def parent_tree(self) -> dict:
        """Key -> value of the number tree, any depth."""
        out: dict = {}
        if self.root is None:
            return out
        stack = [self.root.get("/ParentTree")]
        n = 0
        while stack and n < 1000:
            n += 1
            t = self.r.dict_of(stack.pop())
            if t is None:
                continue
            nums = self.r.deref(t.get("/Nums"))
            if isinstance(nums, list):
                for i in range(0, len(nums) - 1, 2):
                    out[nums[i]] = nums[i + 1]
            for k in reversed(self.r.deref(t.get("/Kids")) or []):
                stack.append(k)
        return out

    def consistency(self) -> list[str]:
        """Each way the tree, the /P links and the parent tree disagree; empty when they agree."""
        problems: list[str] = []
        if self.root is None:
            return problems
        pt = self.parent_tree()
        elements: dict[str, dict] = {}
        stack = [self.root_ref]
        n = 0
        while stack and n < 100000:
            n += 1
            ref = stack.pop()
            d = self.r.dict_of(ref)
            if d is None:
                continue
            for k in _kids(self.r, d):
                if isinstance(k, str) and REF.fullmatch(k):
                    kd = self.r.dict_of(k)
                    if kd is not None and _name(self.r.deref(kd.get("/Type"))) not in ("MCR", "OBJR"):
                        if kd.get("/P") != ref:
                            problems.append(f"{k}: /P is {kd.get('/P')}, the element that lists it is {ref}")
                        elements[k] = kd
                        stack.append(k)
        mcids: dict[tuple, str] = {}
        for ref, d in elements.items():
            pg = d.get("/Pg")
            for k in _kids(self.r, d):
                if isinstance(k, int):
                    mcids[(self.page_index(pg), k)] = ref
                    continue
                kd = self.r.dict_of(k) if isinstance(k, (str, dict)) else None
                ty = _name(self.r.deref(kd.get("/Type"))) if kd is not None else None
                if ty == "MCR" and "/Stm" not in kd:
                    mcids[(self.page_index(kd.get("/Pg", pg)), self.r.deref(kd.get("/MCID")))] = ref
                elif ty == "OBJR":
                    o = self.r.dict_of(kd.get("/Obj"))
                    key = o.get("/StructParent") if o else None
                    if key is None or pt.get(key) != ref:
                        problems.append(f"{ref}: an OBJR whose annotation has /StructParent {key}, the parent tree gives {pt.get(key)}")
        for (pi, mcid), ref in sorted(mcids.items(), key=lambda kv: (kv[0][0] if kv[0][0] is not None else -1, kv[0][1])):
            if pi is None:
                problems.append(f"{ref}: MCID {mcid} names no page")
                continue
            sp = self.r.deref(self.pages[pi]["dict"].get("/StructParents"))
            arr = self.r.deref(pt.get(sp)) if sp is not None else None
            got = arr[mcid] if isinstance(arr, list) and isinstance(mcid, int) and 0 <= mcid < len(arr) else None
            if got != ref:
                problems.append(f"page {pi} MCID {mcid}: the parent tree gives {got}, the listing element is {ref}")
        for key, v in sorted(pt.items(), key=lambda kv: str(kv[0])):
            vals = self.r.deref(v)
            for x in (vals if isinstance(vals, list) else [v]):
                if isinstance(x, str) and REF.fullmatch(x) and x not in elements and x != self.root_ref:
                    problems.append(f"parent tree key {key}: {x} is not an element of the tree")
        return problems


# -- content streams -----------------------------------------------------------------------------------

_TOKEN = re.compile(rb"""
   (?P<ws>\s+|%[^\r\n]*)
 | (?P<dictopen><<) | (?P<dictclose>>>)
 | (?P<hex><[0-9A-Fa-f\s]*>)
 | (?P<str>\((?:\\.|[^\\()])*\))
 | (?P<name>/[^\s/<>\[\]()%]*)
 | (?P<arr>[\[\]])
 | (?P<num>[+-]?(?:\d+\.?\d*|\.\d+))
 | (?P<op>[A-Za-z'"*]+[0-9]*)
""", re.X | re.S)


def string_text(tok) -> str:
    """The text of a string operand as the generator wrote it (Latin-1 literal or hex)."""
    if not (isinstance(tok, tuple) and tok[0] == "s"):
        return ""
    b = tok[1]
    if b[:1] == b"<":
        h = re.sub(rb"\s", b"", b[1:-1])
        return bytes.fromhex((h + b"0" * (len(h) % 2)).decode()).decode("cp1252", "replace")
    body = b[1:-1]
    simple = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}
    return re.sub(rb"\\([nrtbf()\\]|[0-7]{1,3})", lambda x: simple.get(x.group(1), bytes([int(x.group(1), 8) & 255])), body).decode("cp1252", "replace")


def operators(content: bytes) -> list[tuple[str, list]]:
    """(operator, operands) pairs; a dictionary operand is a dict of name -> value, an array a list. Inline image data is skipped."""
    out: list = []
    stack: list = [[]]
    kinds: list = ["top"]
    pos, n = 0, len(content)
    while pos < n:
        m = _TOKEN.match(content, pos)
        if not m:
            pos += 1
            continue
        pos = m.end()
        k, v = m.lastgroup, m.group()
        if k == "ws":
            continue
        if k == "dictopen":
            stack.append([])
            kinds.append("dict")
        elif k == "dictclose":
            if kinds[-1] == "dict" and len(stack) > 1:
                items = stack.pop()
                kinds.pop()
                stack[-1].append({items[i]: items[i + 1] for i in range(0, len(items) - 1, 2) if isinstance(items[i], str)})
        elif k == "arr":
            if v == b"[":
                stack.append([])
                kinds.append("arr")
            elif kinds[-1] == "arr":
                items = stack.pop()
                kinds.pop()
                stack[-1].append(items)
        elif k == "name":
            stack[-1].append(v.decode("latin-1"))
        elif k == "num":
            f = float(v)
            stack[-1].append(int(f) if f == int(f) and b"." not in v else f)
        elif k in ("str", "hex"):
            stack[-1].append(("s", v))
        else:
            op = v.decode("latin-1")
            if op == "BI":
                end = re.search(rb"\sEI(?=\s|$)", content[pos:])
                pos = pos + end.end() if end else n
                out.append(("BI", []))
                stack, kinds = [[]], ["top"]
                continue
            if kinds[-1] == "top":
                out.append((op, stack[0]))
                stack[0] = []
    return out


def sequences(content: bytes) -> list[dict]:
    """Every marked-content sequence in order of its BMC/BDC: tag, operator, mcid, artifact subtype, begin and end index, depth."""
    out, open_ = [], []
    for i, (op, a) in enumerate(operators(content)):
        if op in ("BMC", "BDC"):
            tag = a[0][1:] if a and isinstance(a[0], str) else ""
            props = a[1] if op == "BDC" and len(a) > 1 and isinstance(a[1], dict) else {}
            st = props.get("/Subtype")
            seq = {"tag": tag, "op": op, "mcid": props.get("/MCID"), "subtype": st[1:] if isinstance(st, str) else None,
                   "props": props, "begin": i, "end": None, "depth": len(open_)}
            out.append(seq)
            open_.append(seq)
        elif op == "EMC" and open_:
            open_.pop()["end"] = i
    return out


def straddles(content: bytes) -> list[str]:
    """Sequences that begin in one q level or text object and end in another, and sequences that never end."""
    problems = []
    q, in_bt = 0, False
    open_: list[tuple[int, bool]] = []
    for op, _ in operators(content):
        if op == "q":
            q += 1
        elif op == "Q":
            if open_ and open_[-1][0] >= q:
                problems.append("a marked-content sequence is still open at Q")
            q = max(0, q - 1)
        elif op == "BT":
            in_bt = True
        elif op == "ET":
            if open_ and open_[-1][1]:
                problems.append("a marked-content sequence begun inside a text object is still open at ET")
            in_bt = False
        elif op in ("BMC", "BDC"):
            open_.append((q, in_bt))
        elif op == "EMC" and open_:
            lq, lbt = open_.pop()
            if lq != q or lbt != in_bt:
                problems.append("a marked-content sequence ends in a different q level or text object than it began in")
    if open_:
        problems.append(f"{len(open_)} marked-content sequences never end")
    return problems
