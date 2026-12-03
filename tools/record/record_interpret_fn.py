"""PDF functions (ISO 32000-2 7.10), evaluated from the specification's definitions."""

from __future__ import annotations

import math

from record_interpret_pdf import Lexer, Op, Pdf, Stream, decode_stream


def clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def num_list(pdf: Pdf, v) -> list[float]:
    v = pdf.res(v)
    return [float(pdf.res(x)) for x in v] if isinstance(v, list) else []


class Function:
    def __init__(self, pdf: Pdf, obj) -> None:
        self.pdf = pdf
        o = pdf.res(obj)
        self.d = o.d if isinstance(o, Stream) else o
        self.stream = o if isinstance(o, Stream) else None
        self.type = pdf.res(self.d.get("FunctionType"))
        self.domain = num_list(pdf, self.d.get("Domain"))
        self.range = num_list(pdf, self.d.get("Range"))
        self.m = len(self.domain) // 2
        if self.type == 0:
            self._init0()
        elif self.type == 2:
            self.c0 = num_list(pdf, self.d.get("C0")) or [0.0]
            self.c1 = num_list(pdf, self.d.get("C1")) or [1.0]
            self.n = float(pdf.res(self.d.get("N", 1)))
        elif self.type == 3:
            self.fns = [Function(pdf, f) for f in pdf.res(self.d["Functions"])]
            self.bounds = num_list(pdf, self.d.get("Bounds"))
            self.encode = num_list(pdf, self.d.get("Encode"))
        elif self.type == 4:
            data = decode_stream(pdf, self.stream)[0]
            self.prog = _parse_ps(data)

    @property
    def n_out(self) -> int:
        if self.range:
            return len(self.range) // 2
        if self.type == 2:
            return len(self.c0)
        if self.type == 3:
            return self.fns[0].n_out
        return 1

    def _init0(self) -> None:
        pdf, d = self.pdf, self.d
        self.size = [int(x) for x in num_list(pdf, d["Size"])]
        self.bps = int(pdf.res(d["BitsPerSample"]))
        self.encode = num_list(pdf, d.get("Encode")) or [v for s in self.size for v in (0, s - 1)]
        self.n = len(self.range) // 2
        self.decode = num_list(pdf, d.get("Decode")) or self.range
        raw = decode_stream(pdf, self.stream)[0]
        total = self.n
        for s in self.size:
            total *= s
        bits = int.from_bytes(raw, "big") if raw else 0
        nbits = len(raw) * 8
        self.samples = []
        for i in range(total):
            off = i * self.bps
            self.samples.append((bits >> (nbits - off - self.bps)) & ((1 << self.bps) - 1) if off + self.bps <= nbits else 0)

    def __call__(self, xs: list[float]) -> list[float]:
        xs = [clip(x, self.domain[2 * i], self.domain[2 * i + 1]) for i, x in enumerate(xs[:self.m])]
        if self.type == 2:
            x = xs[0]
            out = [a + (x ** self.n) * (b - a) for a, b in zip(self.c0, self.c1)]
        elif self.type == 3:
            x = xs[0]
            k = len(self.fns)
            bounds = [self.domain[0]] + self.bounds + [self.domain[1]]
            i = 0
            while i < k - 1 and x >= bounds[i + 1]:
                i += 1
            lo, hi = bounds[i], bounds[i + 1]
            e0, e1 = self.encode[2 * i], self.encode[2 * i + 1]
            if hi == lo:
                xe = e0
            else:
                xe = e0 + (x - lo) * (e1 - e0) / (hi - lo)
            out = self.fns[i]([xe])
        elif self.type == 0:
            out = self._sampled(xs)
        elif self.type == 4:
            out = self._calc(xs)
        else:
            out = []
        if self.range:
            out = [clip(v, self.range[2 * i], self.range[2 * i + 1]) for i, v in enumerate(out[:len(self.range) // 2])]
        return out

    def _sampled(self, xs: list[float]) -> list[float]:
        m, n = self.m, self.n
        es = []
        for i in range(m):
            lo, hi = self.domain[2 * i], self.domain[2 * i + 1]
            e0, e1 = self.encode[2 * i], self.encode[2 * i + 1]
            e = e0 if hi == lo else e0 + (xs[i] - lo) * (e1 - e0) / (hi - lo)
            es.append(clip(e, 0, self.size[i] - 1))
        # Multilinear interpolation between the 2^m surrounding samples (the order-1 reading of 7.10.2).
        strides = [1]
        for i in range(m - 1):
            strides.append(strides[-1] * self.size[i])
        i0 = [min(int(math.floor(e)), self.size[i] - 1) for i, e in enumerate(es)]
        out = []
        for j in range(n):
            acc = 0.0
            for corner in range(1 << m):
                w, idx = 1.0, 0
                for i in range(m):
                    bit = (corner >> i) & 1
                    frac = es[i] - i0[i]
                    w *= frac if bit else 1 - frac
                    ii = min(i0[i] + bit, self.size[i] - 1)
                    idx += ii * strides[i]
                if w:
                    acc += w * self.samples[idx * n + j]
            d0, d1 = self.decode[2 * j], self.decode[2 * j + 1]
            out.append(d0 + acc * (d1 - d0) / ((1 << self.bps) - 1))
        return out

    def _calc(self, xs: list[float]) -> list[float]:
        st = list(xs)
        if _count(self.prog) > CALC_BUDGET:
            return [0.0] * (self.n_out or 0)     # a program past the budget fails; the result is not judged (docs/suite-interpret.md)
        try:
            _run(self.prog, st)
        except _StackLimit:
            return [0.0] * (self.n_out or 0)
        n = self.n_out
        return [float(v) for v in st[-n:]] if n else []


CALC_BUDGET = 100000      # operations in one evaluation (docs/suite-interpret.md, Limits)
STACK_LIMIT = 100         # operand stack elements (ISO 32000-2 Annex C)


class _StackLimit(Exception):
    pass


def _count(prog) -> int:
    n = 0
    for t in prog:
        n += _count(t) if isinstance(t, list) else 1
    return n


def _parse_ps(data: bytes):
    lx = Lexer(data)
    t = lx.token()
    assert isinstance(t, Op) and t == "{"

    def block():
        out = []
        while True:
            t = lx.token()
            if t is None or (isinstance(t, Op) and t == "}"):
                return out
            if isinstance(t, Op) and t == "{":
                out.append(block())
            else:
                out.append(t)
    return block()


def _run(prog: list, st: list) -> None:
    i = 0
    while i < len(prog):
        t = prog[i]
        i += 1
        if isinstance(t, list):
            nxt = prog[i] if i < len(prog) else None
            if nxt == "if":
                i += 1
                c = st.pop()
                if c:
                    _run(t, st)
            elif isinstance(nxt, list) and i + 1 < len(prog) and prog[i + 1] == "ifelse":
                i += 2
                c = st.pop()
                _run(t if c else nxt, st)
            continue
        if not isinstance(t, Op):
            st.append(t)
            if len(st) > STACK_LIMIT:
                raise _StackLimit()
            continue
        _op(str(t), st)
        if len(st) > STACK_LIMIT:
            raise _StackLimit()


def _tdiv(a, b):
    return int(a / b)


def _op(o: str, st: list) -> None:
    def pop2():
        b = st.pop()
        return st.pop(), b
    if o == "add":
        a, b = pop2(); st.append(a + b)
    elif o == "sub":
        a, b = pop2(); st.append(a - b)
    elif o == "mul":
        a, b = pop2(); st.append(a * b)
    elif o == "div":
        a, b = pop2(); st.append(a / b if b else 0.0)
    elif o == "idiv":
        a, b = pop2(); st.append(_tdiv(a, b) if b else 0)
    elif o == "mod":
        a, b = pop2(); st.append(int(math.fmod(a, b)) if b else 0)
    elif o == "neg":
        st.append(-st.pop())
    elif o == "abs":
        st.append(abs(st.pop()))
    elif o == "ceiling":
        st.append(float(math.ceil(st.pop())))
    elif o == "floor":
        st.append(float(math.floor(st.pop())))
    elif o == "round":
        st.append(float(math.floor(st.pop() + 0.5)))
    elif o == "truncate":
        st.append(float(int(st.pop())))
    elif o == "sqrt":
        st.append(math.sqrt(st.pop()))
    elif o == "sin":
        st.append(math.sin(math.radians(st.pop())))
    elif o == "cos":
        st.append(math.cos(math.radians(st.pop())))
    elif o == "atan":
        a, b = pop2()
        v = math.degrees(math.atan2(a, b))
        st.append(v + 360 if v < 0 else v)
    elif o == "exp":
        a, b = pop2(); st.append(a ** b)
    elif o == "ln":
        st.append(math.log(st.pop()))
    elif o == "log":
        st.append(math.log10(st.pop()))
    elif o == "cvi":
        st.append(int(st.pop()))
    elif o == "cvr":
        st.append(float(st.pop()))
    elif o == "eq":
        a, b = pop2(); st.append(a == b)
    elif o == "ne":
        a, b = pop2(); st.append(a != b)
    elif o == "gt":
        a, b = pop2(); st.append(a > b)
    elif o == "ge":
        a, b = pop2(); st.append(a >= b)
    elif o == "lt":
        a, b = pop2(); st.append(a < b)
    elif o == "le":
        a, b = pop2(); st.append(a <= b)
    elif o == "and":
        a, b = pop2(); st.append((a and b) if isinstance(a, bool) else int(a) & int(b))
    elif o == "or":
        a, b = pop2(); st.append((a or b) if isinstance(a, bool) else int(a) | int(b))
    elif o == "xor":
        a, b = pop2(); st.append((a != b) if isinstance(a, bool) else int(a) ^ int(b))
    elif o == "not":
        a = st.pop(); st.append((not a) if isinstance(a, bool) else ~int(a))
    elif o == "bitshift":
        a, b = pop2(); st.append(int(a) << int(b) if b >= 0 else int(a) >> -int(b))
    elif o == "true":
        st.append(True)
    elif o == "false":
        st.append(False)
    elif o == "pop":
        st.pop()
    elif o == "exch":
        st[-1], st[-2] = st[-2], st[-1]
    elif o == "dup":
        st.append(st[-1])
    elif o == "copy":
        n = int(st.pop())
        if n > 0:
            st.extend(st[-n:])
    elif o == "index":
        n = int(st.pop()); st.append(st[-1 - n])
    elif o == "roll":
        j = int(st.pop()); n = int(st.pop())
        if n > 0:
            j %= n
            if j:
                part = st[-n:]
                st[-n:] = part[-j:] + part[:-j]
