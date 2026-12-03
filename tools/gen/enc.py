"""Stream filter encoders and predictors for the generator (ISO 32000-2 7.4). Each is written from the clause, so
a decoder is judged against data whose plain form we hold, not against another decoder's output."""

from __future__ import annotations

import struct
import zlib


# -- ASCIIHexDecode (7.4.2) ----------------------------------------------------------------
def ahx_encode(data: bytes, upper: bool = False, width: int = 0, eod: bool = True, junk_ws: bytes = b"") -> bytes:
    h = data.hex().upper() if upper else data.hex()
    if width:
        h = "\n".join(h[i:i + width] for i in range(0, len(h), width))
    if junk_ws:  # white space between digit pairs: any of the six white-space characters is skipped
        h = junk_ws.decode("latin-1").join(h[i:i + 2] for i in range(0, len(h), 2))
    return h.encode() + (b">" if eod else b"")


# -- ASCII85Decode (7.4.3) -----------------------------------------------------------------
def a85_encode(data: bytes, z: bool = True, width: int = 0, eod: bytes = b"~>") -> bytes:
    out = bytearray()
    for i in range(0, len(data), 4):
        chunk = data[i:i + 4]
        n = len(chunk)
        v = int.from_bytes(chunk + b"\0" * (4 - n), "big")
        if n == 4 and v == 0 and z:
            out += b"z"
            continue
        digits = []
        for _ in range(5):
            digits.append(v % 85)
            v //= 85
        s = bytes(33 + d for d in reversed(digits))
        out += s[: n + 1] if n < 4 else s
    out += eod
    if width:
        body = bytes(out)
        return b"\n".join(body[i:i + width] for i in range(0, len(body), width))
    return bytes(out)


# -- RunLengthDecode (7.4.5) ---------------------------------------------------------------
def rl_encode(data: bytes, eod: bool = True, max_literal: int = 128) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    lit = bytearray()

    def flush():
        while lit:
            part, lit[:] = lit[:max_literal], lit[max_literal:]
            out.append(len(part) - 1)
            out.extend(part)
    while i < n:
        j = i
        while j < n and data[j] == data[i] and j - i < 128:
            j += 1
        if j - i >= 2:
            flush()
            out.append(257 - (j - i))
            out.append(data[i])
            i = j
        else:
            lit.append(data[i])
            i += 1
    flush()
    if eod:
        out.append(128)
    return bytes(out)


# -- LZWDecode (7.4.4) ---------------------------------------------------------------------
def lzw_encode(data: bytes, early: int = 1, table_limit: int = 4094) -> bytes:
    """Variable-width codes from 9 to 12 bits, most significant bit first. Clear is 256, end of data 257.
    `early` is /EarlyChange: 1 widens the code one entry sooner than the table strictly requires."""
    bits = 0
    nbits = 0
    out = bytearray()

    def emit(code: int, width: int):
        nonlocal bits, nbits
        bits = (bits << width) | code
        nbits += width
        while nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)
        bits &= (1 << nbits) - 1

    def fresh():
        return {bytes([i]): i for i in range(256)}
    table, nxt, width = fresh(), 258, 9
    emit(256, width)
    w = b""
    for byte in data:
        c = bytes([byte])
        if w + c in table:
            w += c
            continue
        emit(table[w], width)
        table[w + c] = nxt
        nxt += 1
        # The decoder adds its entry one code later than the encoder, hence the +1 against the usual table size.
        if nxt + early - 1 >= (1 << width) and width < 12:
            width += 1
        if nxt >= table_limit:
            emit(256, width)
            table, nxt, width = fresh(), 258, 9
        w = c
    if w:
        emit(table[w], width)
        nxt += 1  # the decoder still adds an entry for this code before it reads the end-of-data code
        if nxt + early - 1 >= (1 << width) and width < 12:
            width += 1
    emit(257, width)
    if nbits:
        out.append((bits << (8 - nbits)) & 0xFF)
    return bytes(out)


def lzw_decode(data: bytes, early: int = 1) -> bytes:
    """A reference decoder used only to check the encoder above."""
    pos = 0
    nbits = len(data) * 8
    width, nxt = 9, 258
    table = {i: bytes([i]) for i in range(256)}
    out = bytearray()
    prev = None
    while pos + width <= nbits:
        code = 0
        for k in range(width):
            p = pos + k
            code = (code << 1) | ((data[p >> 3] >> (7 - (p & 7))) & 1)
        pos += width
        if code == 256:
            table = {i: bytes([i]) for i in range(256)}
            nxt, width, prev = 258, 9, None
            continue
        if code == 257:
            break
        if prev is None:
            entry = table[code]
        else:
            entry = table[code] if code in table else prev + prev[:1]
            table[nxt] = prev + entry[:1]
            nxt += 1
        out += entry
        prev = entry
        if nxt + early >= (1 << width) and width < 12:
            width += 1
    return bytes(out)


# -- predictors (7.4.4.4) ------------------------------------------------------------------
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def png_predict(data: bytes, rowlen: int, colors: int, bpc: int, tags, predictor: int) -> bytes:
    """Rows of `rowlen` bytes, each with a PNG filter-type byte in front. Predictors 10-14 fix the type; 15 lets each
    row choose (here: cycling through all five types, or `tags` when given)."""
    bpp = max(1, (colors * bpc + 7) // 8)
    rows = [data[i:i + rowlen] for i in range(0, len(data), rowlen)]
    out = bytearray()
    prior = bytes(rowlen)
    for i, row in enumerate(rows):
        if len(row) < rowlen:
            row = row + bytes(rowlen - len(row))
        if predictor == 15:
            t = tags[i % len(tags)] if tags else i % 5
        else:
            t = predictor - 10
        out.append(t)
        for x in range(rowlen):
            a = row[x - bpp] if x >= bpp else 0
            b = prior[x]
            c = prior[x - bpp] if x >= bpp else 0
            pred = (0, a, b, (a + b) // 2, _paeth(a, b, c))[t]
            out.append((row[x] - pred) & 0xFF)
        prior = row
    return bytes(out)


def tiff_predict(data: bytes, columns: int, colors: int, bpc: int) -> bytes:
    """Predictor 2: each sample minus the sample of the same colour to its left, per row (rows are byte aligned)."""
    rowlen = (columns * colors * bpc + 7) // 8
    out = bytearray()
    for r in range(0, len(data), rowlen):
        row = data[r:r + rowlen].ljust(rowlen, b"\0")
        if bpc == 8:
            enc = bytearray(row)
            for x in range(len(row) - 1, colors - 1, -1):
                enc[x] = (row[x] - row[x - colors]) & 0xFF
            out += enc
        elif bpc == 16:
            vals = list(struct.unpack(f">{len(row) // 2}H", row))
            for x in range(len(vals) - 1, colors - 1, -1):
                vals[x] = (vals[x] - vals[x - colors]) & 0xFFFF
            out += struct.pack(f">{len(vals)}H", *vals)
        else:
            n = columns * colors
            mask = (1 << bpc) - 1
            vals = [(row[(i * bpc) >> 3] >> (8 - bpc - ((i * bpc) & 7))) & mask for i in range(n)]
            enc = [vals[i] if i < colors else (vals[i] - vals[i - colors]) & mask for i in range(n)]
            acc, nb, buf = 0, 0, bytearray()
            for v in enc:
                acc = (acc << bpc) | v
                nb += bpc
                while nb >= 8:
                    nb -= 8
                    buf.append((acc >> nb) & 0xFF)
                acc &= (1 << nb) - 1
            if nb:
                buf.append((acc << (8 - nb)) & 0xFF)
            out += buf
    return bytes(out)


def flate(data: bytes, level: int = 6, wbits: int = 15, strategy: int = zlib.Z_DEFAULT_STRATEGY) -> bytes:
    c = zlib.compressobj(level, zlib.DEFLATED, wbits, 8, strategy)
    return c.compress(data) + c.flush()
