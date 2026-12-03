"""Encrypts a document built by `tagging_pdf.TaggedDoc` with the standard security handler (ISO 32000-2 7.6).

The input is the classic-table file the writer produces: every object is `N 0 obj ... endobj`, strings are literal
`(...)` (only `\\`, `(` and `)` are escaped) or hex `<...>`, and a stream is `dict\\nstream\\n<data>\\nendstream`. Strings
in dictionaries and stream data are encrypted with the object's key (7.6.2); the trailer's /ID and the Encrypt
dictionary stay in the clear. qpdf reads every output back, which is what proves this module (`build.py --witness`).
"""

from __future__ import annotations

import re

from . import crypto

ID0 = b"KIT" * 5
ACCESS = 512          # Table 22, bit 10: copy or extract text and graphics for accessibility


def p_value(flags: int) -> int:
    """/P of Table 22: bits 7-8 and 13-32 are reserved and set; the rest are the permission flags."""
    v = (0xFFFFF0C0 | flags) & 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def _strings(body: bytes, enc) -> bytes:
    out = bytearray()
    i, n = 0, len(body)
    while i < n:
        c = body[i:i + 1]
        if c == b"(":
            j, depth, raw = i + 1, 1, bytearray()
            while depth:
                ch = body[j:j + 1]
                if ch == b"\\":
                    raw += body[j + 1:j + 2]
                    j += 2
                    continue
                if ch == b"(":
                    depth += 1
                elif ch == b")":
                    depth -= 1
                    if not depth:
                        break
                raw += ch
                j += 1
            out += b"<" + enc(bytes(raw)).hex().upper().encode() + b">"
            i = j + 1
        elif c == b"<" and body[i + 1:i + 2] != b"<":
            j = body.index(b">", i)
            out += b"<" + enc(bytes.fromhex(body[i + 1:j].decode())).hex().upper().encode() + b">"
            i = j + 1
        elif c == b"<":
            out += b"<<"
            i += 2
        else:
            out += c
            i += 1
    return bytes(out)


def encrypt(pdf: bytes, *, kind: str = "rc4", flags: int = ACCESS, user: bytes = b"") -> bytes:
    """`kind` is `rc4` (V2, R3, 128 bits) or `aes256` (V5, R6); `flags` are the permission bits that are set."""
    if kind == "rc4":
        h = crypto.Handler(v=2, r=3, key_bits=128, p=p_value(flags), id0=ID0, user_pw=user)
        stm = "RC4"
    else:
        h = crypto.Handler(v=5, r=6, key_bits=256, p=p_value(flags), id0=ID0, user_pw=user)
        stm = "AESV3"
    head = pdf[:pdf.index(b"1 0 obj")]
    bodies: list[tuple[int, bytes]] = []
    for m in re.finditer(rb"^(\d+) 0 obj\n(.*?)\nendobj\n(?=\d+ 0 obj|xref)", pdf, re.S | re.M):
        num, body = int(m.group(1)), m.group(2)
        k = body.find(b"\nstream\n")
        if k >= 0:
            d, data = body[:k], body[k + 8:-len(b"\nendstream")]
            data = h.encrypt(data, num, 0, stm)
            d = re.sub(rb"/Length \d+", b"/Length " + str(len(data)).encode(), _strings(d, lambda s: h.encrypt(s, num, 0, stm)), count=1)
            body = d + b"\nstream\n" + data + b"\nendstream"
        else:
            body = _strings(body, lambda s: h.encrypt(s, num, 0, stm))
        bodies.append((num, body))
    out = bytearray(head)
    offs = {}
    for num, body in bodies:
        offs[num] = len(out)
        out += f"{num} 0 obj\n".encode() + body + b"\nendobj\n"
    size = max(offs) + 1
    xref = len(out)
    out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
    for n in range(1, size):
        out += f"{offs[n]:010d} 00000 n \n".encode()
    t = re.search(rb"trailer\n(<<.*>>)\nstartxref", pdf, re.S).group(1)
    if kind == "rc4":
        e = (b"<</Filter /Standard /V 2 /R 3 /Length 128 /O <" + h.o.hex().encode() + b"> /U <" + h.u.hex().encode() + b"> /P " + str(h.p).encode() + b">>")
    else:
        e = (b"<</Filter /Standard /V 5 /R 6 /Length 256 /CF <</StdCF <</CFM /AESV3 /AuthEvent /DocOpen /Length 32>>>> /StmF /StdCF /StrF /StdCF"
             b" /O <" + h.o.hex().encode() + b"> /U <" + h.u.hex().encode() + b"> /OE <" + h.oe.hex().encode() + b"> /UE <" + h.ue.hex().encode()
             + b"> /Perms <" + h.perms.hex().encode() + b"> /P " + str(h.p).encode() + b">>")
    t = t[:-2] + b" /Encrypt " + e + b">>"
    out += b"trailer\n" + t + f"\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
