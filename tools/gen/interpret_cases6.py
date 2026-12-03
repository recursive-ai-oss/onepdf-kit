"""Interpretation cases, sixth part: the decoded data of mesh shadings (types 4 to 7).

The streams are packed here bit by bit and the expectation is decoded by ISO 32000-2 8.7.4.5.5 to 8.7.4.5.8: the
vertex data with the /Decode mapping, the triangles of a free-form mesh by edge flag, the lattice rows, and the control
points and corner values of every patch, with the edge-flag sharing and the Coons interior points.
"""

from __future__ import annotations

S32 = "ISO 32000-2"


class Bits:
    def __init__(self):
        self.v = 0
        self.n = 0

    def put(self, value, bits):
        self.v = (self.v << bits) | (value & ((1 << bits) - 1))
        self.n += bits

    def align(self):
        pad = (-self.n) % 8
        self.v <<= pad
        self.n += pad

    def bytes(self):
        self.align()
        return self.v.to_bytes(self.n // 8, "big") if self.n else b""


class Lcg:
    def __init__(self, seed):
        self.s = seed

    def next(self, bits):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        return (self.s >> 20) & ((1 << bits) - 1)


def mapv(raw, bits, lo, hi):
    return lo + raw * (hi - lo) / ((1 << bits) - 1)


def shading_dict(st, extra, decode, cs="/DeviceRGB", fn=None):
    return f"ShadingType {st} /ColorSpace {cs} /Decode [{' '.join(str(x) for x in decode)}] {extra}" + (f" /Function {fn} 0 R" if fn else "")


class Spec:
    def __init__(self, bpc, bpcomp, bpf, nc, decode):
        self.bpc, self.bpcomp, self.bpf, self.nc, self.decode = bpc, bpcomp, bpf, nc, decode

    def xy(self, rx, ry):
        d = self.decode
        return [mapv(rx, self.bpc, d[0], d[1]), mapv(ry, self.bpc, d[2], d[3])]

    def comps(self, raws):
        d = self.decode
        return [mapv(r, self.bpcomp, d[4 + 2 * i], d[5 + 2 * i]) for i, r in enumerate(raws)]


def free_form(sp: Spec, verts, rng):
    """`verts`: list of flags. Returns (stream bytes, vertices [x, y, params...] in stream order, triangles by the flag rules)."""
    bw = Bits()
    vs = []
    tris = []
    for k, f in enumerate(verts):
        rx, ry = rng.next(sp.bpc), rng.next(sp.bpc)
        cr = [rng.next(sp.bpcomp) for _ in range(sp.nc)]
        bw.put(f, sp.bpf)
        bw.put(rx, sp.bpc)
        bw.put(ry, sp.bpc)
        for c in cr:
            bw.put(c, sp.bpcomp)
        bw.align()
        vs.append(sp.xy(rx, ry) + sp.comps(cr))
    i = 0
    prev = None
    while i < len(verts):
        f = verts[i]
        if f == 0 or prev is None:
            if i + 2 >= len(verts):
                break
            prev = [vs[i], vs[i + 1], vs[i + 2]]
            i += 3
        else:
            if f == 1:
                prev = [prev[1], prev[2], vs[i]]
            else:
                prev = [prev[0], prev[2], vs[i]]
            i += 1
        tris.append(prev)
    return bw.bytes(), vs, tris


def lattice(sp: Spec, rows, vpr, rng):
    bw = Bits()
    vs = []
    for _ in range(rows * vpr):
        rx, ry = rng.next(sp.bpc), rng.next(sp.bpc)
        cr = [rng.next(sp.bpcomp) for _ in range(sp.nc)]
        bw.put(rx, sp.bpc)
        bw.put(ry, sp.bpc)
        for c in cr:
            bw.put(c, sp.bpcomp)
        bw.align()
        vs.append(sp.xy(rx, ry) + sp.comps(cr))
    return bw.bytes(), vs


STREAM_ORDER = [(0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3), (3, 3), (3, 2), (3, 1), (3, 0), (2, 0), (1, 0), (1, 1), (1, 2), (2, 2), (2, 1)]
EDGE = {1: [(0, 3), (1, 3), (2, 3), (3, 3)], 2: [(3, 3), (3, 2), (3, 1), (3, 0)], 3: [(3, 0), (2, 0), (1, 0), (0, 0)]}
CORNER = {1: ("c03", "c33"), 2: ("c33", "c30"), 3: ("c30", "c00")}


def patches(sp: Spec, flags, tensor, rng):
    """Returns (stream bytes, patch_points flat, patch_parameters flat)."""
    bw = Bits()
    pp, pc = [], []
    prev = None
    npts = 16 if tensor else 12
    for f in flags:
        if prev is None:
            f = 0
        P = {}
        C = {}
        take = list(range(npts)) if f == 0 else list(range(4, npts))
        if f:
            for (a, b), src in zip(STREAM_ORDER[:4], EDGE[f]):
                P[(a, b)] = prev[0][src]
            C["c00"] = prev[1][CORNER[f][0]]
            C["c03"] = prev[1][CORNER[f][1]]
        bw.put(f, sp.bpf)
        for idx in take:
            rx, ry = rng.next(sp.bpc), rng.next(sp.bpc)
            bw.put(rx, sp.bpc)
            bw.put(ry, sp.bpc)
            P[STREAM_ORDER[idx]] = sp.xy(rx, ry)
        for name in (["c00", "c03", "c33", "c30"] if f == 0 else ["c33", "c30"]):
            cr = [rng.next(sp.bpcomp) for _ in range(sp.nc)]
            for c in cr:
                bw.put(c, sp.bpcomp)
            C[name] = sp.comps(cr)
        bw.align()
        if not tensor:
            def comb(k, terms):
                return [sum(w * P[t][axis] for w, t in terms) / 9.0 for axis in (0, 1)] if k else None
            P[(1, 1)] = comb(1, [(-4, (0, 0)), (6, (0, 1)), (6, (1, 0)), (-2, (0, 3)), (-2, (3, 0)), (3, (3, 1)), (3, (1, 3)), (-1, (3, 3))])
            P[(1, 2)] = comb(1, [(-4, (0, 3)), (6, (0, 2)), (6, (1, 3)), (-2, (0, 0)), (-2, (3, 3)), (3, (3, 2)), (3, (1, 0)), (-1, (3, 0))])
            P[(2, 1)] = comb(1, [(-4, (3, 0)), (6, (3, 1)), (6, (2, 0)), (-2, (3, 3)), (-2, (0, 0)), (3, (0, 1)), (3, (2, 3)), (-1, (0, 3))])
            P[(2, 2)] = comb(1, [(-4, (3, 3)), (6, (3, 2)), (6, (2, 3)), (-2, (3, 0)), (-2, (0, 3)), (3, (0, 2)), (3, (2, 0)), (-1, (0, 0))])
        prev = (P, C)
        for i in range(4):
            for j in range(4):
                pp += P[(i, j)]
        for name in ("c00", "c03", "c33", "c30"):
            pc += C[name]
    return bw.bytes(), pp, pc


def build(m) -> None:
    Pdf, add = m.Pdf, m.add
    req = ["interpret:meshes"]
    refs = [f"{S32} 8.7.4.5.5 (type 4), 8.7.4.5.6 (type 5), 8.7.4.5.7 (type 6), 8.7.4.5.8 (type 7), Tables 83 to 86 (decode of coordinates and colours)"]
    # ---- free-form triangle meshes: every bits-per-flag and several coordinate and component widths
    pdf = Pdf()
    res, content, expect = [], "", []
    combos = [(2, 8, 8, 3), (4, 12, 4, 3), (8, 16, 16, 3), (2, 24, 12, 1), (8, 32, 8, 3), (4, 1, 1, 3), (2, 4, 2, 1)]
    flag_runs = [[0, 0, 0, 1, 2, 1], [0, 0, 0, 2, 2, 1, 0, 0, 0], [0, 0, 0, 1, 1, 2, 1, 2], [0, 0, 0, 0, 0, 0, 1], [0, 0, 0, 2, 1, 1, 2], [0, 0, 0, 1, 2], [0, 0, 0, 1, 2, 2, 1]]
    for k, (bpf, bpc, bpcomp, nc) in enumerate(combos):
        rng = Lcg(100 + k)
        if nc == 1:
            fn = pdf.add("<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >>")
            dec = [0, 100, 0, 100, 0, 1]
            sp = Spec(bpc, bpcomp, bpf, 1, dec)
        else:
            fn = None
            dec = [-10, 110, 5, 95, 0, 1, 0.5, 1, 0, 0.25]
            sp = Spec(bpc, bpcomp, bpf, 3, dec)
        data, vs, tris = free_form(sp, flag_runs[k], rng)
        sd = pdf.stream(shading_dict(4, f"/BitsPerCoordinate {bpc} /BitsPerComponent {bpcomp} /BitsPerFlag {bpf}", dec, fn=fn), data)
        res.append(f"/S{k} {sd} 0 R")
        content += f"/S{k} sh\n"
        expect.append({"stride": 2 + nc, "triangles": tris, "triangle_count": len(tris), "truncated": False})
    pdf.content = content.encode()
    pdf.resources = "/Shading << " + " ".join(res) + " >>"
    add("shading/mesh4-decoded", "interpret.shading.mesh", refs, pdf, mask=["mesh_hash"], args={"meshes": True},
        expect_extra={"meshes": expect}, requires=req)
    # ---- lattice meshes
    pdf = Pdf()
    res, content, expect = [], "", []
    for k, (rows, vpr, bpc, bpcomp, nc) in enumerate([(3, 4, 16, 8, 3), (2, 5, 12, 4, 1), (4, 2, 8, 16, 3), (3, 3, 32, 12, 1)]):
        rng = Lcg(200 + k)
        dec = [0, 100, 0, 100, 0, 1] if nc == 1 else [0, 100, 0, 100, 0, 1, 0, 1, 0, 1]
        fn = pdf.add("<< /FunctionType 2 /Domain [0 1] /C0 [0 1 0] /C1 [1 0 1] /N 1 >>") if nc == 1 else None
        data, vs = lattice(Spec(bpc, bpcomp, 0, nc, dec), rows, vpr, rng)
        sd = pdf.stream(shading_dict(5, f"/BitsPerCoordinate {bpc} /BitsPerComponent {bpcomp} /VerticesPerRow {vpr}", dec, fn=fn), data)
        res.append(f"/S{k} {sd} 0 R")
        content += f"/S{k} sh\n"
        expect.append({"stride": 2 + nc, "lattice": {"vpr": vpr, "vertices": vs}, "triangle_count": 2 * (rows - 1) * (vpr - 1)})
    pdf.content = content.encode()
    pdf.resources = "/Shading << " + " ".join(res) + " >>"
    add("shading/mesh5-decoded", "interpret.shading.mesh", refs, pdf, mask=["mesh_hash"], args={"meshes": True},
        expect_extra={"meshes": expect}, requires=req)
    # ---- Coons and tensor patches: edge flags 0 to 3, every bits-per-flag, with and without a function
    for name, tensor, st in (("mesh6-decoded", False, 6), ("mesh7-decoded", True, 7)):
        pdf = Pdf()
        res, content, expect = [], "", []
        runs = [[0, 1, 2, 3], [0, 3, 3, 1, 2], [0, 0, 2, 1]]
        for k, (bpf, bpc, bpcomp, nc) in enumerate([(2, 16, 8, 3), (4, 12, 4, 1), (8, 8, 8, 3)]):
            rng = Lcg(300 + k + st)
            if nc == 1:
                dec = [0, 100, 0, 100, 0, 1]
                fn = pdf.add("<< /FunctionType 2 /Domain [0 1] /C0 [1 1 0] /C1 [0 0 1] /N 1 >>")
            else:
                dec = [0, 100, 0, 100, 0, 1, 0, 1, 0, 1]
                fn = None
            sp = Spec(bpc, bpcomp, bpf, nc, dec)
            data, pp, pc = patches(sp, runs[k], tensor, rng)
            sd = pdf.stream(shading_dict(st, f"/BitsPerCoordinate {bpc} /BitsPerComponent {bpcomp} /BitsPerFlag {bpf}", dec, fn=fn), data)
            res.append(f"/S{k} {sd} 0 R")
            content += f"/S{k} sh\n"
            expect.append({"stride": 2 + nc, "patch_count": len(runs[k]), "patch_points": pp, "patch_parameters": pc, "divisions_in": [8, 4, 2]})
        pdf.content = content.encode()
        pdf.resources = "/Shading << " + " ".join(res) + " >>"
        add(f"shading/{name}", "interpret.shading.mesh", refs, pdf, mask=["mesh_hash", "mesh_div"], args={"meshes": True},
            expect_extra={"meshes": expect}, requires=req)
    # ---- the divisions per patch side: one of 8, 4 or 2, never more as the patch count grows, and the tessellation stays within the triangle cap.
    # Where the counts change is left to each library, so no case asserts a boundary (docs/suite-interpret.md, Meshes).
    pdf = Pdf()
    res, content, expect = [], "", []
    for k, n in enumerate([1, 16, 17, 256, 257, 8192, 8193, 32768, 32769]):
        sp = Spec(8, 8, 8, 3, [0, 100, 0, 100, 0, 1, 0, 1, 0, 1])
        one, pp, pc = patches(sp, [0], False, Lcg(400))
        sd = pdf.stream(shading_dict(6, "/BitsPerCoordinate 8 /BitsPerComponent 8 /BitsPerFlag 8", sp.decode), one * n, flate=True)
        res.append(f"/S{k} {sd} 0 R")
        content += f"/S{k} sh\n"
        e = {"stride": 5, "patch_count": n, "divisions_in": [8, 4, 2], "within_cap": True}
        if n == 1:
            e.update({"patch_points": pp, "patch_parameters": pc})
        expect.append(e)
    pdf.content = content.encode()
    pdf.resources = "/Shading << " + " ".join(res) + " >>"
    add("shading/mesh-divisions", "interpret.shading.mesh",
        ["family design: Coons and tensor patches are tessellated at 8, 4 or 2 divisions per side by patch count, within a cap of 2^20 triangles; the boundaries are not fixed by the standard or the docs",
         f"{S32} 8.7.4.5.7"], pdf, mask=["mesh_hash", "mesh_div"], args={"meshes": True},
        expect_extra={"meshes": expect, "meshes_divisions_monotone": True}, requires=req)
