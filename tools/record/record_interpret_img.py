"""Image XObjects and inline images (ISO 32000-2 8.9): the finished sample buffer the display-list format hashes."""

from __future__ import annotations

from record_interpret_cs import CS
from record_interpret_fn import clip, num_list
from record_interpret_pdf import Name, Pdf, Ref, Stream, decode_stream

INLINE_KEYS = {"BPC": "BitsPerComponent", "CS": "ColorSpace", "D": "Decode", "DP": "DecodeParms", "F": "Filter", "H": "Height",
               "IM": "ImageMask", "I": "Interpolate", "W": "Width", "L": "Length"}
INLINE_VALUES = {"G": "DeviceGray", "RGB": "DeviceRGB", "CMYK": "DeviceCMYK", "I": "Indexed", "AHx": "ASCIIHexDecode",
                 "A85": "ASCII85Decode", "LZW": "LZWDecode", "Fl": "FlateDecode", "RL": "RunLengthDecode", "CCF": "CCITTFaxDecode",
                 "DCT": "DCTDecode"}
IMAGE_CODECS = {"DCTDecode", "JPXDecode", "JBIG2Decode", "CCITTFaxDecode"}


def expand_inline(d: dict) -> dict:
    out = {}

    def val(v):
        if isinstance(v, Name):
            return Name(INLINE_VALUES.get(str(v), str(v)))
        if isinstance(v, list):
            return [val(x) for x in v]
        return v
    for k, v in d.items():
        k2 = INLINE_KEYS.get(k, k)
        if k2 in ("ColorSpace", "Filter"):
            v = val(v)
        out[k2] = v
    return out


def fnv(data: bytes) -> str:
    from record_interpret_cs import fnv64
    return fnv64(data)


def xobject_line(rec, name: str, xo: Stream, res: dict, g) -> str:
    from record_interpret_core import obj_text
    body = describe(rec, xo.d, xo, res, xo.raw)
    return f"image /{name} bytes={len(xo.raw)} fnv={fnv(xo.raw)} data={body} dict={obj_text(rec.pdf, xo.d)}"


def inline_line(rec, d: dict, data: bytes, res: dict, g) -> str:
    from record_interpret_core import obj_text
    d = expand_inline(d)
    s = Stream(d, data)
    body = describe(rec, d, s, res, data)
    return f"image inline bytes={len(data)} fnv={fnv(data)} data={body} dict={obj_text(rec.pdf, d)}"


def bits_to_samples(raw: bytes, w: int, h: int, n: int, bpc: int) -> list[int]:
    """Row-padded packed samples to a flat list of integers."""
    out = []
    rowbytes = (w * n * bpc + 7) // 8
    for y in range(h):
        row = raw[y * rowbytes:(y + 1) * rowbytes]
        row = row + b"\x00" * (rowbytes - len(row))
        if bpc == 8:
            out += list(row)
        elif bpc == 16:
            out += [(row[2 * i] << 8) | row[2 * i + 1] for i in range(w * n)]
        else:
            bitstr = int.from_bytes(row, "big")
            total = rowbytes * 8
            for i in range(w * n):
                out.append((bitstr >> (total - (i + 1) * bpc)) & ((1 << bpc) - 1))
    return out


def describe(rec, d: dict, stream: Stream, res: dict, raw: bytes) -> str:
    pdf: Pdf = rec.pdf
    r = pdf.res
    w, h = int(r(d.get("Width", 0)) or 0), int(r(d.get("Height", 0)) or 0)
    if w <= 0 or h <= 0:
        return "none"
    decoded, stopped = decode_stream(pdf, stream)
    is_mask = bool(r(d.get("ImageMask", False)))
    dec = num_list(pdf, d.get("Decode"))
    bpc = int(r(d.get("BitsPerComponent", 8 if not is_mask else 1)) or 8)
    if stopped is not None:
        codec = stopped
        out = rec.decoder_output(codec, d, decoded, w, h, res)
        if out is None:
            return f"encoded:{w}x{h}"
        samples, ncomp, bpc2, adobe = out
        # a decoder reports the real size of what it decoded (the dictionary's /Width and /Height are hints)
        w, h = rec.decoder_dims(codec)
        if rec.decoder_alpha(codec):
            # the codestream's last channel is opacity: it counts only with SMaskInData 1 or 2 (ISO 32000-2 8.9.5.1)
            n0 = ncomp - 1
            colour = [samples[i] for i in range(len(samples)) if i % ncomp < n0]
            alpha = bytes(samples[i] for i in range(len(samples)) if i % ncomp == n0)
            body = finish(rec, d, stream, res, w, h, colour, n0, bpc2, dec, is_mask)
            if int(r(d.get("SMaskInData", 0)) or 0) in (1, 2):
                body += f":alpha={w}x{h}:{fnv(alpha)}"
            return body
        return finish(rec, d, stream, res, w, h, samples, ncomp, bpc2, dec, is_mask)
    if is_mask:
        samples = bits_to_samples(decoded, w, h, 1, 1)
        invert = dec[:2] == [1.0, 0.0]
        plane = bytes(255 if (s == (1 if invert else 0)) else 0 for s in samples)
        return f"stencil:{w}x{h}:{fnv(plane)}"
    cs = CS(pdf, d.get("ColorSpace"), res)
    if cs.kind == "pattern":
        return "none"
    samples = bits_to_samples(decoded, w, h, cs.n, bpc)
    return finish(rec, d, stream, res, w, h, samples, cs.n, bpc, dec, False)


def finish(rec, d, stream, res, w, h, samples, ncomp, bpc, dec, is_mask) -> str:
    pdf = rec.pdf
    r = pdf.res
    cs = CS(pdf, d.get("ColorSpace"), res)
    if is_mask:
        invert = dec[:2] == [1.0, 0.0]
        plane = bytes(255 if (s == (1 if invert else 0)) else 0 for s in samples)
        return f"stencil:{w}x{h}:{fnv(plane)}"
    n = cs.n
    mx = (1 << bpc) - 1
    if cs.kind == "indexed":
        base = cs.base
        out = bytearray()
        d0, d1 = (dec[0], dec[1]) if len(dec) >= 2 else (0.0, float(mx))
        for s in samples:
            idx = int(clip(round(d0 + s * (d1 - d0) / mx), 0, cs.hival))
            row = cs.table[idx * base.n:(idx + 1) * base.n]
            out += row + b"\x00" * (base.n - len(row))
        final = base
        name = base.text_name()
        data = bytes(out)
    elif cs.kind in ("sep", "devn"):
        # 8.6.6.4/8.6.6.5: each pixel's tints go through the tint transform into the alternate space, and that is the finished image
        base = cs.base
        out = bytearray()
        dd = dec or [v for _ in range(n) for v in (0.0, 1.0)]
        for i in range(0, len(samples), n):
            tints = [clip(dd[2 * k] + samples[i + k] / mx * (dd[2 * k + 1] - dd[2 * k]), 0.0, 1.0) for k in range(n)]
            comps = cs.fn(tints)
            if base.kind == "lab":
                rg = base.range
                lo, hi = [0.0, rg[0], rg[2]], [100.0, rg[1], rg[3]]
                out += bytes(int(clip(round((comps[k] - lo[k]) / (hi[k] - lo[k]) * 255), 0, 255)) for k in range(3))
            else:
                out += bytes(int(clip(_half_up(clip(v, 0.0, 1.0) * 255), 0, 255)) for v in comps[:base.n])
        final = base
        name = base.text_name()
        data = bytes(out)
    else:
        out = bytearray()
        if cs.kind == "lab":
            rg = cs.range
            dd = dec or [0.0, 100.0, rg[0], rg[1], rg[2], rg[3]]
            lo = [0.0, rg[0], rg[2]]
            hi = [100.0, rg[1], rg[3]]
            # samples map through Decode into the space's own range, then 8 bits across that range again
            for i, s in enumerate(samples):
                k = i % 3
                v = dd[2 * k] + s * (dd[2 * k + 1] - dd[2 * k]) / mx
                out.append(int(clip(round((v - lo[k]) / (hi[k] - lo[k]) * 255), 0, 255)))
        else:
            dd = dec or [v for _ in range(n) for v in (0.0, 1.0)]
            for i, s in enumerate(samples):
                k = i % n
                v = dd[2 * k] + s / mx * (dd[2 * k + 1] - dd[2 * k])
                out.append(int(clip(_half_up(v * 255), 0, 255)))
        data = bytes(out)
        name = cs.text_name()
    alpha = alpha_plane(rec, d, stream, res, w, h, samples, n, bpc)
    data = unmatte(pdf, d, cs, data, alpha, w, h, n)
    text = f"decoded:{w}x{h}:{name}:{fnv(data)}"
    if alpha is not None:
        aw, ah, plane = alpha
        text += f":alpha={aw}x{ah}:{fnv(plane)}"
    return text


def unmatte(pdf, d, cs, data: bytes, alpha, w: int, h: int, n: int) -> bytes:
    """11.6.5.3: the colours are preblended, c' = m + a (c - m); the finished image holds c = m + (c' - m) / a, clipped to the range."""
    sm = pdf.res(d.get("SMask"))
    if alpha is None or not isinstance(sm, Stream) or cs.kind not in ("gray", "rgb", "cmyk", "calgray", "calrgb"):
        return data
    matte = num_list(pdf, sm.d.get("Matte"))
    aw, ah, plane = alpha
    if len(matte) != n or (aw, ah) != (w, h):
        return data
    m8 = [v * 255 for v in matte]
    out = bytearray(data)
    for i in range(w * h):
        a = plane[i]
        if a == 0:
            continue
        for k in range(n):
            c = m8[k] + (data[i * n + k] - m8[k]) * 255.0 / a
            out[i * n + k] = int(clip(_half_up(c), 0, 255))
    return bytes(out)


def _half_up(x: float) -> int:
    import math
    return int(math.floor(x + 0.5))


def alpha_plane(rec, d, stream, res, w, h, samples, n, bpc):
    pdf = rec.pdf
    r = pdf.res
    m = r(d.get("Mask"))
    sm = r(d.get("SMask"))
    if isinstance(sm, Stream):
        sw, sh = int(r(sm.d.get("Width"))), int(r(sm.d.get("Height")))
        dec, stopped = decode_stream(pdf, sm)
        if stopped:
            return None
        sbpc = int(r(sm.d.get("BitsPerComponent", 8)))
        ss = bits_to_samples(dec, sw, sh, 1, sbpc)
        sd = num_list(pdf, sm.d.get("Decode")) or [0.0, 1.0]
        mx = (1 << sbpc) - 1
        plane = bytes(int(clip(_half_up((sd[0] + s / mx * (sd[1] - sd[0])) * 255), 0, 255)) for s in ss)
        return sw, sh, plane
    if isinstance(m, list):
        rng = [int(r(x)) for x in m]
        plane = bytearray()
        for i in range(w * h):
            px = samples[i * n:(i + 1) * n]
            masked = all(rng[2 * k] <= px[k] <= rng[2 * k + 1] for k in range(n))
            plane.append(0 if masked else 255)
        return w, h, bytes(plane)
    if isinstance(m, Stream):
        mw, mh = int(r(m.d.get("Width"))), int(r(m.d.get("Height")))
        dec, stopped = decode_stream(pdf, m)
        if stopped:
            return None
        ms = bits_to_samples(dec, mw, mh, 1, 1)
        md = num_list(pdf, m.d.get("Decode")) or [0.0, 1.0]
        invert = md[:2] == [1.0, 0.0]
        plane = bytes(255 if (s == (1 if invert else 0)) else 0 for s in ms)
        return mw, mh, plane
    return None


def decoder_alpha(self, codec):
    return any(x["filter"] == codec and x.get("has_alpha") for x in (self.args.get("decoders") or []))


def decoder_dims(self, codec):
    for x in self.args.get("decoders") or []:
        if x["filter"] == codec:
            return x["width"], x["height"]
    return 0, 0


def decoder_output(self, codec, d, data, w, h, res):
    """Samples from the case's fixed test decoder (docs/suite-interpret.md), or None when none is registered for the codec."""
    dec = self.args.get("decoders") or []
    for x in dec:
        if x["filter"] == codec:
            ncomp = x["components"] + (1 if x.get("has_alpha") else 0)
            bits = x.get("bits", 8)
            raw = bytes.fromhex(x["samples"])
            samples = bits_to_samples(raw, x["width"], x["height"], ncomp, bits)
            if codec == "JBIG2Decode" and bits == 1:
                # a JBIG2 decoder answers in JBIG2's convention, 1 is black; the filter inverts it (ISO 32000-2 7.4.7)
                samples = [1 - v for v in samples]
            return samples, ncomp, bits, x.get("adobe_transform")
    return None


from record_interpret_core import Rec  # noqa: E402

Rec.decoder_output = decoder_output
Rec.decoder_alpha = decoder_alpha
Rec.decoder_dims = decoder_dims
