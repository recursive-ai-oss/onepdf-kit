"""Mesh shadings (ISO 32000-2 8.7.4.5.5 to 8.7.4.5.8): the counts the `shading` record states for types 4 to 7."""

from __future__ import annotations

from record_interpret_fn import num_list
from record_interpret_pdf import Stream, decode_stream


def _bits(data: bytes):
    pos = 0
    total = len(data) * 8
    v = int.from_bytes(data, "big") if data else 0

    def read(n: int):
        nonlocal pos
        if pos + n > total:
            return None
        x = (v >> (total - pos - n)) & ((1 << n) - 1)
        pos += n
        return x

    def align():
        nonlocal pos
        pos = (pos + 7) // 8 * 8

    def left():
        return total - pos
    return read, align, left


def mesh_fields(pdf, sd, st, cs, fns) -> str:
    if not isinstance(sd, Stream):
        return ""
    d = sd.d
    r = pdf.res
    data = decode_stream(pdf, sd)[0]
    bpc = int(r(d.get("BitsPerCoordinate", 16)))
    bpcomp = int(r(d.get("BitsPerComponent", 8)))
    bpf = int(r(d.get("BitsPerFlag", 8))) if st != 5 else 0
    ncomp = 1 if fns is not None else cs.n
    if st == 5 and bpc % 8 == 0 and bpcomp % 8 == 0:
        vpr = int(r(d.get("VerticesPerRow", 2)))
        n_vert = len(data) // ((2 * bpc + ncomp * bpcomp) // 8)
        rows = n_vert // vpr if vpr else 0
        tris = max(0, rows - 1) * max(0, vpr - 1) * 2
        return _capped(rows * vpr, tris)
    read, align, left = _bits(data)
    if st == 4:
        n_vert = tris = 0
        have = 0
        while left() >= bpf + 2 * bpc + ncomp * bpcomp:
            f = read(bpf)
            read(bpc); read(bpc)
            for _ in range(ncomp):
                read(bpcomp)
            align()
            n_vert += 1
            if f == 0:
                have = 1 if have != 3 or True else 0
            # flag 0 starts a triangle (needs two more vertices, read as flag-ignored), 1 and 2 add one triangle
            if f == 0:
                for _ in range(2):
                    if left() >= bpf + 2 * bpc + ncomp * bpcomp:
                        read(bpf); read(bpc); read(bpc)
                        for _ in range(ncomp):
                            read(bpcomp)
                        align()
                        n_vert += 1
                tris += 1
            else:
                tris += 1
        return f" vertices={n_vert} triangles={tris}"
    if st == 5:
        vpr = int(r(d.get("VerticesPerRow", 2)))
        n_vert = 0
        while left() >= 2 * bpc + ncomp * bpcomp:
            read(bpc); read(bpc)
            for _ in range(ncomp):
                read(bpcomp)
            align()
            n_vert += 1
        rows = n_vert // vpr if vpr else 0
        return f" vertices={rows * vpr} triangles={max(0, rows - 1) * max(0, vpr - 1) * 2}"
    # patches
    patches = 0
    npts = 12 if st == 6 else 16
    first = True
    while left() >= bpf:
        f = read(bpf)
        points = npts if f == 0 else npts - 4
        colours = 4 if f == 0 else 2
        need = points * 2 * bpc + colours * ncomp * bpcomp
        if left() < need:
            break
        for _ in range(points * 2):
            read(bpc)
        for _ in range(colours * ncomp):
            read(bpcomp)
        align()
        patches += 1
    # the divisions per side shrink with the patch count so the tessellation stays within the triangle cap (docs/suite-interpret.md)
    div = 8 if patches * 128 <= MAX_TRIANGLES else (4 if patches * 32 <= MAX_TRIANGLES else 2)
    return f" vertices={patches * (div + 1) ** 2} triangles={patches * 2 * div * div} patches={patches} div={div}"


MAX_TRIANGLES = 1 << 20


def _capped(vertices: int, triangles: int) -> str:
    """Past 2^20 triangles the mesh is cut and the record says so (docs/suite-interpret.md, Meshes)."""
    if triangles > MAX_TRIANGLES:
        return f" vertices={vertices} triangles={MAX_TRIANGLES} truncated"
    return f" vertices={vertices} triangles={triangles}"
