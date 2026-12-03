"""Damaged filter data keeps what decoded and is not an error (docs/suite-repair.md)."""

from __future__ import annotations

import hashlib
import zlib

from . import enc
from .casegen import Spec
from .filter_cases import fcase, TEXT, mixed, R_FLATE, R_A85, R_RL
from .pdfb import N, D

R_DAMAGE = "onepdf-csharp PdfStream.GetDecodedBytes: damaged filter data yields the part that decoded (the standard defines no result for damaged data, so only the bytes before the damage are judged)"


def yield_of(data: bytes) -> bytes:
    """What zlib, as an independent decoder, makes of damaged Flate data before it gives up."""
    d = zlib.decompressobj()
    out = b""
    for i in range(len(data)):
        try:
            out += d.decompress(data[i:i + 1])
        except zlib.error:
            break
    return out


def retarget(spec: Spec, cid: str, prefix: bytes | None = None) -> Spec:
    spec.id = cid
    spec.suite = "repair"
    spec.tags = ["feature:repair.filters"] + [t for t in spec.tags if t not in ("feature:repair.filters",) and not t.startswith("feature:filters.") and not t.startswith("feature:cos.")]
    if prefix is not None:
        stream = spec.expect["objects"][0]["value"]["stream"]
        stream.pop("decoded")
        stream["decoded_prefix"] = {"length": len(prefix), "sha256": hashlib.sha256(prefix).hexdigest()}
        spec.args["data_for"] = [5]
    return spec


def cases() -> list[Spec]:
    out: list[Spec] = []
    plain = mixed(6000, 21) + TEXT
    good = zlib.compress(plain, 6)
    FL = ["FlateDecode"]

    def fl(label, raw, expect_plain, prefix=None, refs=None):
        s = fcase("x", ["repair.filters"], refs or [R_FLATE, R_DAMAGE], N("FlateDecode"), None, raw, expect_plain, FL, witness=False)
        out.append(retarget(s, f"own:repair/filters/flate-{label}", prefix))

    fl("wrong-adler-32", good[:-4] + bytes(b ^ 0xFF for b in good[-4:]), plain, refs=[R_FLATE + ": the Adler-32 check value ends the stream (RFC 1950 2.2); every byte before it decoded", R_DAMAGE])
    fl("missing-adler-32", good[:-4], plain)
    fl("adler-32-cut-to-two-bytes", good[:-2], plain)
    half = good[: len(good) // 2]
    got = yield_of(half)
    assert len(got) > 500
    fl("truncated-in-the-middle", half, None, prefix=got[: len(got) // 2])
    quarter = good[: len(good) // 4]
    got = yield_of(quarter)
    assert len(got) > 200
    fl("truncated-after-a-quarter", quarter, None, prefix=got[: len(got) // 2])
    bad = bytearray(good)
    bad[len(good) // 2] ^= 0xFF
    got = yield_of(bytes(bad))
    fl("flipped-byte-in-the-middle", bytes(bad), None, prefix=got[: max(1, len(got) // 2)])
    # The data stored, not compressed, cut inside a block.
    st = zlib.compress(plain[:3000], 0)
    got = yield_of(st[:1500])
    fl("stored-block-cut-short", st[:1500], None, prefix=got[: len(got) // 2])

    def a85(label, raw, prefix, refs=None):
        s = fcase("x", ["repair.filters"], refs or [R_A85, R_DAMAGE], N("ASCII85Decode"), None, raw, b"", ["ASCII85Decode"], witness=False)
        out.append(retarget(s, f"own:repair/filters/ascii85-{label}", prefix))

    data = bytes(range(32, 120))
    e = enc.a85_encode(data, z=False, eod=b"~>")
    # A character outside ! to u, five groups in: the bytes of the first four groups were fine.
    bad = e[:20] + b"v" + e[21:]
    a85("character-above-u", bad, data[:16])
    bad = e[:20] + b"\x7f" + e[21:]
    a85("control-character", bad, data[:16])
    bad = e[:20] + b"{" + e[21:]
    a85("brace", bad, data[:16])
    a85("no-end-marker", e[:-2], data[: len(data) // 5 * 4 // 2])
    # A group that decodes above 2^32 - 1.
    a85("group-overflows-32-bits", e[:20] + b"uuuuu" + e[25:], data[:16])

    def rl(label, raw, prefix):
        s = fcase("x", ["repair.filters"], [R_RL, R_DAMAGE], N("RunLengthDecode"), None, raw, b"", ["RunLengthDecode"], witness=False)
        out.append(retarget(s, f"own:repair/filters/runlength-{label}", prefix))

    data = TEXT[:300]
    full = enc.rl_encode(data, eod=False, max_literal=100)
    # Cut inside the second literal run: its length byte promises more than is there.
    rl("literal-run-cut-short", full[:100 + 1 + 1 + 20], data[:100])
    # A repeat run whose byte is missing.
    rl("repeat-run-without-its-byte", full[:100 + 1] + bytes([257 - 20]), data[:100])
    rl("no-end-marker", full, data)
    return out
