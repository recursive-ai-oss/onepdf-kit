"""Cases of the `layout` suite for images, SVG pictures and their descriptions (feature rows `layoutmedia.image`,
`.image.fit`, `.image.shared`, `.svg`, `.svg.limits.*`, `.access`).

Pictures are generated here (PNG, with every filter type and Adam7 interlacing) or recorded once (JPEG,
tools/record/media_images.py); their pixels are functions of the coordinates, so the decoded samples every case expects are
known by construction. SVG documents are authored with known shapes, so where a fill must land follows from the viewBox
arithmetic of the SVG specification (CSS pixel = 0.75 pt).
"""

from __future__ import annotations

import base64
import hashlib
import struct
import zlib
from pathlib import Path

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, doc, item, page, spans
from .layout_dyn import mcase

DATA = Path(__file__).resolve().parent / "data" / "media"
DREF = "onepdf-csharp docs/layout.md, Rows, columns, layers, lists, images"
R_IMG = [f"{DREF}: Image(bytes | path) for JPEG and PNG, with FitWidth (the default), FitHeight, Contain, Cover, Stretch, Dpi and Align"]
R_SVG = ["onepdf-csharp docs/layout-svg.md: SVG as native vector content, sized like an image; one CSS pixel is 0.75 pt"]
R_ACC = [f"{DREF}: give figures AltText(...), or Artifact() for decoration"]


# -- pictures ---------------------------------------------------------------------------------------------------------

def px_rgb(x, y):
    return ((x * 16 + 3) % 256, (y * 32 + 5) % 256, (x * y * 4 + 7) % 256)


def px_alpha(x, y):
    return (x * 37 + y * 11 + 20) % 256


def _chunk(t: bytes, d: bytes) -> bytes:
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)


def _stored(data: bytes) -> bytes:
    """zlib stream of stored blocks: byte-identical on every platform (RFC 1950, RFC 1951 3.2.4)."""
    out = bytearray(b"\x78\x01")
    for i in range(0, max(len(data), 1), 65535):
        blk = data[i:i + 65535]
        out += bytes([1 if i + 65535 >= len(data) else 0]) + struct.pack("<HH", len(blk), len(blk) ^ 0xFFFF) + blk
    return bytes(out + struct.pack(">I", zlib.adler32(data)))


def _filter_row(f: int, row: bytes, prev: bytes, bpp: int) -> bytes:
    out = bytearray()
    for i, v in enumerate(row):
        a = row[i - bpp] if i >= bpp else 0
        b = prev[i]
        c = prev[i - bpp] if i >= bpp else 0
        if f == 0:
            p = 0
        elif f == 1:
            p = a
        elif f == 2:
            p = b
        elif f == 3:
            p = (a + b) // 2
        else:
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            p = a if pa <= pb and pa <= pc else b if pb <= pc else c
        out.append((v - p) & 255)
    return bytes([f]) + bytes(out)


ADAM7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def png(w, h, ctype, interlace=False, palette=None, trns=None):
    """An 8-bit PNG. Colour type 0 grey, 2 RGB, 3 palette, 4 grey + alpha, 6 RGBA; rows use filter types 0 to 4 in turn."""
    nch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]

    def pix(x, y):
        r, g, b = px_rgb(x, y)
        a = px_alpha(x, y)
        return {0: (r,), 2: (r, g, b), 3: ((x + 2 * y) % 4,), 4: (r, a), 6: (r, g, b, a)}[ctype]

    raw = bytearray()
    passes = ADAM7 if interlace else [(0, 0, 1, 1)]
    n = 0
    for x0, y0, dx, dy in passes:
        xs = list(range(x0, w, dx))
        prev = bytes(len(xs) * nch)
        for y in range(y0, h, dy):
            if not xs:
                break
            row = bytes(v for x in xs for v in pix(x, y))
            raw += _filter_row(n % 5, row, prev, nch)
            prev = row
            n += 1
    ihdr = struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 1 if interlace else 0)
    out = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
    if palette:
        out += _chunk(b"PLTE", bytes(v for c in palette for v in c))
    if trns:
        out += _chunk(b"tRNS", bytes(trns))
    return out + _chunk(b"IDAT", _stored(bytes(raw))) + _chunk(b"IEND", b"")


PAL = [(200, 30, 30), (30, 200, 30), (30, 30, 200), (230, 230, 40)]


def expected(w, h, ctype):
    """(RGB samples, alpha samples or None) of what `png` drew."""
    rgb = bytearray()
    al = bytearray()
    for y in range(h):
        for x in range(w):
            r, g, b = px_rgb(x, y)
            if ctype == 0 or ctype == 4:
                rgb += bytes((r, r, r))
            elif ctype == 3:
                rgb += bytes(PAL[(x + 2 * y) % 4])
            else:
                rgb += bytes((r, g, b))
            al.append(px_alpha(x, y))
    return base64.b64encode(bytes(rgb)).decode(), (base64.b64encode(bytes(al)).decode() if ctype in (4, 6) else None)


def jpg(name):
    return (DATA / name).read_bytes()


def with_files(spec, files: dict):
    """Attach picture files to a case: {input name: (file name, bytes)}."""
    for key, (fname, data) in files.items():
        spec.files[fname] = data
        spec.operation_extra["inputs"][key] = {"file": fname}
    return spec


def media(path, rows, refs, document, checks, files, **kw):
    s = mcase(path, rows, refs, document, checks, **kw)
    return with_files(s, files)


def IMG(inp="img", *calls, path=None, **kw):
    c = [list(x) if isinstance(x, (list, tuple)) else [x] for x in calls]
    d = {"input": inp, "calls": c}
    if path:
        d["path"] = path
    return N(image=d, **kw)


def SVG(text=None, *calls, inp=None, limits=None, **kw):
    c = [list(x) if isinstance(x, (list, tuple)) else [x] for x in calls]
    d = {"calls": c}
    if text is not None:
        d["text"] = text
    if inp:
        d["input"] = inp
    if limits:
        d["limits"] = limits
    return N(svg=d, **kw)


def one(path, rows, refs, node, checks, files=None, w=200, h=200, **kw):
    return media(path, rows, refs, doc([page(COL(node), w, h, 0)]), checks, files or {}, pages=1, **kw)


def cases():
    return image_cases() + fit_cases() + shared_cases() + svg_cases() + limit_cases() + access_cases()


# -- images -----------------------------------------------------------------------------------------------------------

def image_cases():
    out = []
    rows = "layoutmedia.image"
    # JPEG: the file is stored as it is (DCTDecode), size and colour space from its header.
    for name, w, h, cs in (("photo-rgb-16x8.jpg", 16, 8, "DeviceRGB"), ("photo-gray-8x8.jpg", 8, 8, "DeviceGray")):
        data = jpg(name)
        import hashlib
        out.append(one(f"media/image/jpeg-{cs.lower()}", rows, R_IMG + ["ISO 32000-2 7.4.8 DCTDecode: a JPEG is stored as it is"], IMG("img", decorate=[("width", 100)]),
                       [{"images": {"images": [{"width": w, "height": h, "filter": "DCTDecode", "colorspace": cs, "raw_sha256": hashlib.sha256(data).hexdigest()}], "distinct": 1}},
                        {"image": {"bbox": [0, 0, 100, 100 * h / w]}}], files={"img": (name, data)}))
    # PNG, every colour type; every row filter; with and without interlacing. Alpha becomes a soft mask (ISO 32000-2 11.6.5.3).
    for ctype, nm in ((2, "rgb"), (0, "gray"), (3, "palette"), (4, "gray-alpha"), (6, "rgba")):
        for il in (False, True):
            kw = {"palette": PAL} if ctype == 3 else {}
            data = png(16, 8, ctype, il, **kw)
            rgb, alpha = expected(16, 8, ctype)
            img = {"width": 16, "height": 8, "rgb_b64": rgb, "smask": ({"alpha_b64": alpha} if alpha else None)}
            if ctype in (0, 2) and not il:
                img["predictor"] = True
            out.append(one(f"media/image/png-{nm}{'-interlaced' if il else ''}", rows, R_IMG + ["PNG (ISO 15948) filters 0 to 4 and Adam7 interlacing; alpha becomes /SMask"],
                           IMG("img", decorate=[("width", 64)]),
                           [{"images": {"images": [img], "count": 1}}, {"image": {"bbox": [0, 0, 64, 32]}}], files={"img": (f"{nm}.png", data)}))
    # A path, as a file is read now.
    data = png(16, 8, 2)
    rgb, _ = expected(16, 8, 2)
    out.append(one("media/image/from-a-path", rows, R_IMG + ["Slot.Image(string): a JPEG or PNG read from a file"], IMG("img", path="onepdf-kit-picture.png", decorate=[("width", 64)]),
                   [{"images": {"images": [{"width": 16, "height": 8, "rgb_b64": rgb}]}}, {"image": {"bbox": [0, 0, 64, 32]}}], files={"img": ("rgb.png", data)}))
    # A picture made through the document-creation API first, then placed: Slot.Image(PdfCreatedImage).
    R_CR = R_IMG + ["Slot.Image(PdfCreatedImage): a picture created by a document writer is placed like bytes; its size and samples are those it was created with"]

    def created(kind, **c):
        return N(image={"created": dict(kind=kind, **c), "calls": []}, decorate=[("width", 64)])

    rgb, _ = expected(16, 8, 2)
    out.append(one("media/image/created-raw-rgb", rows, R_CR, created("raw", width=16, height=8, color="rgb", samples_b64=rgb),
                   [{"images": {"images": [{"width": 16, "height": 8, "rgb_b64": rgb}]}}, {"image": {"bbox": [0, 0, 64, 32]}}]))
    gray = base64.b64encode(bytes(px_rgb(x, y)[0] for y in range(8) for x in range(16))).decode()
    grgb, _ = expected(16, 8, 0)
    out.append(one("media/image/created-raw-gray", rows, R_CR, created("raw", width=16, height=8, color="gray", samples_b64=gray),
                   [{"images": {"images": [{"width": 16, "height": 8, "rgb_b64": grgb}]}}, {"image": {"bbox": [0, 0, 64, 32]}}]))
    rgb6, al6 = expected(16, 8, 6)
    out.append(one("media/image/created-raw-rgb-with-alpha", rows, R_CR + ["ISO 32000-2 11.6.5.3: alpha is a soft mask"], created("raw", width=16, height=8, color="rgb", samples_b64=rgb6, alpha_b64=al6),
                   [{"images": {"images": [{"width": 16, "height": 8, "rgb_b64": rgb6, "smask": {"alpha_b64": al6}}]}}, {"image": {"bbox": [0, 0, 64, 32]}}]))
    out.append(one("media/image/created-from-png", rows, R_CR, created("png", input="img"),
                   [{"images": {"images": [{"width": 16, "height": 8, "rgb_b64": rgb}]}}, {"image": {"bbox": [0, 0, 64, 32]}}], files={"img": ("rgb.png", png(16, 8, 2))}))
    jdata = jpg("photo-rgb-16x8.jpg")
    out.append(one("media/image/created-from-jpeg", rows, R_CR + ["ISO 32000-2 7.4.8 DCTDecode: a JPEG is stored as it is"], created("jpeg", input="img"),
                   [{"images": {"images": [{"width": 16, "height": 8, "filter": "DCTDecode", "colorspace": "DeviceRGB", "raw_sha256": hashlib.sha256(jdata).hexdigest()}], "distinct": 1}},
                    {"image": {"bbox": [0, 0, 64, 32]}}], files={"img": ("photo.jpg", jdata)}))
    out.append(one("media/image/not-a-picture-is-refused", rows, R_IMG + ["Slot.Image: the bytes are neither JPEG nor PNG"], IMG("img"), [], files={"img": ("junk.bin", b"not a picture at all")},
                   status="error"))
    # Natural size at a resolution: pixels per inch give the natural size, one pixel one point at 72.
    for dpi, (bw, bh) in ((72, (16, 8)), (144, (8, 4)), (36, (32, 16)), (96, (12, 6))):
        out.append(one(f"media/image/dpi-{dpi}", rows, R_IMG + ["ImageDescriptor.Dpi: pixels per inch that give the natural size (default 72); FitHeight takes the natural height when unbounded"],
                       IMG("img", "fit_height", ("dpi", dpi), decorate=[("unconstrained",)]), [{"image": {"bbox": [0, 0, bw, bh]}}], files={"img": ("rgb.png", png(16, 8, 2))}))
    out.append(one("media/image/dpi-default-is-72", rows, R_IMG, IMG("img", "fit_height", decorate=[("unconstrained",)]), [{"image": {"bbox": [0, 0, 16, 8]}}], files={"img": ("rgb.png", png(16, 8, 2))}))
    return out


def fit_cases():
    out = []
    rows = "layoutmedia.image.fit"
    f = {"img": ("rgb.png", png(16, 8, 2))}
    R = R_IMG + ["ImageFit: FitWidth fills the width and the height follows; FitHeight the height (natural when unbounded); Contain keeps proportions inside the box; Cover covers and clips; Stretch ignores proportions"]
    box = lambda w, h, *c: IMG("img", *c, decorate=[("width", w), ("height", h)])  # noqa: E731
    out.append(one("media/fit/fit-width-is-the-default", rows, R, IMG("img", decorate=[("width", 100)]), [{"image": {"bbox": [0, 0, 100, 50]}}], files=f))
    out.append(one("media/fit/fit-width-explicit", rows, R, IMG("img", "fit_width", decorate=[("width", 64)]), [{"image": {"bbox": [0, 0, 64, 32]}}], files=f))
    out.append(one("media/fit/fit-height", rows, R, IMG("img", "fit_height", decorate=[("height", 40)]), [{"image": {"bbox": [0, 0, 80, 40]}}], files=f))
    out.append(one("media/fit/fit-height-reduced-to-the-width", rows, R + ["FitHeight: the width is reduced if it exceeds the offered width"], IMG("img", "fit_height", decorate=[("width", 50), ("height", 40)]),
                   [{"image": {"bbox": [0, 0, 50, 25]}}], files=f))
    out.append(one("media/fit/fit-height-natural-when-unbounded", rows, R, IMG("img", "fit_height", decorate=[("unconstrained",)]), [{"image": {"bbox": [0, 0, 16, 8]}}], files=f))
    # Contain: proportions kept; where the picture sits in the box is the alignment (default centred).
    out.append(one("media/fit/contain-default-is-centred", rows, R, box(100, 100, "contain"), [{"image": {"bbox": [0, 25, 100, 75]}}], files=f))
    for v, y in (("top", 0), ("middle", 37.5), ("bottom", 75)):
        out.append(one(f"media/fit/contain-vertical-{v}", rows, R, box(50, 100, "contain", ("align", "center", v)), [{"image": {"bbox": [0, y, 50, y + 25]}}], files=f))
    for h_, x in (("start", 0), ("center", 50), ("end", 100), ("left", 0), ("right", 100)):
        out.append(one(f"media/fit/contain-horizontal-{h_}", rows, R, box(200, 50, "contain", ("align", h_, "middle")), [{"image": {"bbox": [x, 0, x + 100, 50]}}], files=f))
    out.append(one("media/fit/contain-wider-picture-is-limited-by-the-height", rows, R, box(300, 40, "contain", ("align", "start", "top")), [{"image": {"bbox": [0, 0, 80, 40]}}], files=f))
    out.append(one("media/fit/stretch", rows, R, box(100, 100, "stretch"), [{"image": {"bbox": [0, 0, 100, 100]}}], files=f))
    out.append(one("media/fit/stretch-wide", rows, R, box(150, 20, "stretch"), [{"image": {"bbox": [0, 0, 150, 20]}}], files=f))
    out.append(one("media/fit/cover-is-clipped-to-the-box", rows, R, box(100, 100, "cover"),
                   [{"images": {"placements": [{"w": 200, "h": 100, "clip": [0, 0, 100, 100]}]}}], files=f))
    out.append(one("media/fit/cover-tall-box", rows, R, box(40, 80, "cover"), [{"images": {"placements": [{"w": 160, "h": 80, "clip": [0, 0, 40, 80]}]}}], files=f))
    out.append(one("media/fit/cover-keeps-the-proportions", rows, R, box(80, 80, "cover"), [{"images": {"placements": [{"ratio": 2.0}]}}], files=f))
    return out


def shared_cases():
    out = []
    rows = "layoutmedia.image.shared"
    R = R_IMG + ["Slot.Image: the picture is added to the file once however often the bytes are used; equal content from different arrays, other pages and sections shares one image (and one soft mask for a PNG with alpha)"]
    data = png(16, 8, 2)
    ia = lambda k: IMG(k, decorate=[("width", 32)])  # noqa: E731
    out.append(one("media/shared/the-same-bytes-three-times", rows, R, COL(ia("a"), ia("a"), ia("a")), [{"images": {"distinct": 1, "count": 1}}], files={"a": ("a.png", data)}))
    out.append(media("media/shared/equal-content-from-different-arrays", rows, R, doc([page(COL(ia("a"), ia("b")), 200, 200, 0)]), [{"images": {"distinct": 1}}],
                     {"a": ("a.png", data), "b": ("b.png", bytes(data))}, pages=1))
    out.append(media("media/shared/across-pages-and-sections", rows, R, doc([page(COL(ia("a")), 200, 200, 0), page(COL(ia("b")), 200, 200, 0), page(COL(ia("a"), N(page_break={}), ia("b")), 200, 200, 0)]),
                     [{"images": {"distinct": 1}}], {"a": ("a.png", data), "b": ("b.png", bytes(data))}, pages=4))
    out.append(media("media/shared/different-pictures-are-different-objects", rows, R, doc([page(COL(ia("a"), ia("b")), 200, 200, 0)]), [{"images": {"distinct": 2, "count": 2}}],
                     {"a": ("a.png", data), "b": ("b.png", png(16, 8, 0))}, pages=1))
    rgba = png(16, 8, 6)
    out.append(media("media/shared/one-soft-mask-for-a-shared-png-with-alpha", rows, R, doc([page(COL(ia("a"), ia("b"), ia("a")), 200, 200, 0)]),
                     [{"images": {"distinct": 1, "masks": 1}}], {"a": ("a.png", rgba), "b": ("b.png", bytes(rgba))}, pages=1))
    jp = jpg("photo-rgb-16x8.jpg")
    out.append(media("media/shared/jpeg-bytes-once", rows, R, doc([page(COL(ia("a"), ia("b"), ia("a")), 200, 200, 0)]), [{"images": {"distinct": 1}}],
                     {"a": ("a.jpg", jp), "b": ("b.jpg", bytes(jp))}, pages=1))
    return out


# -- SVG --------------------------------------------------------------------------------------------------------------

def svg_doc(body="", w=100, h=50, vb=None, extra=""):
    vb = vb or f"0 0 {w} {h}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">{extra}{body}</svg>'


RECT = '<rect x="10" y="5" width="30" height="20" fill="#ff0000"/>'


def svg_cases():
    out = []
    rows = "layoutmedia.svg"
    S = svg_doc(RECT)                      # natural size 75 x 37.5 pt; the red rectangle is 30 x 20 user units at (10, 5)
    px = 0.75

    def red(scale_x, scale_y, ox=0.0, oy=0.0):
        return {"fill": {"color": "#ff0000", "bbox": [ox + 10 * px * scale_x, oy + 5 * px * scale_y, ox + 40 * px * scale_x, oy + 25 * px * scale_y]}}

    out.append(one("media/svg/fit-width-is-the-default", rows, R_SVG + ["SvgDescriptor: FitWidth (default), FitHeight, Contain, Cover, Stretch, Dpi, Align"], SVG(S, decorate=[("width", 150)]), [red(2, 2)]))
    out.append(one("media/svg/from-bytes", rows, R_SVG + ["Slot.Svg(bytes)"], SVG(None, inp="svg", decorate=[("width", 150)]), [red(2, 2)], files={"svg": ("a.svg", S.encode())}))
    out.append(one("media/svg/from-a-parsed-image", rows, R_SVG + ["SvgImage.Parse: a parsed document placed with Slot.Svg(SvgImage)"], SVG(S, limits={}, decorate=[("width", 150)]), [red(2, 2)]))
    out.append(one("media/svg/natural-size-is-css-pixels-times-0-75", rows, R_SVG + ["SvgImage.Width and Height: the natural size in points (0.75 per CSS pixel)"], SVG(S, "fit_height", decorate=[("unconstrained",)]), [red(1, 1)]))
    out.append(one("media/svg/fit-height", rows, R_SVG, SVG(S, "fit_height", decorate=[("height", 75)]), [red(2, 2)]))
    out.append(one("media/svg/contain-centred", rows, R_SVG, SVG(S, "contain", decorate=[("width", 150), ("height", 150)]), [red(2, 2, 0, 37.5)]))
    for h_, x in (("start", 0), ("center", 25), ("end", 50)):
        out.append(one(f"media/svg/contain-horizontal-{h_}", rows, R_SVG, SVG(S, "contain", ("align", h_, "top"), decorate=[("width", 200), ("height", 75)]), [red(2, 2, x, 0)]))
    for v_, y in (("top", 0), ("middle", 56.25), ("bottom", 112.5)):
        out.append(one(f"media/svg/contain-vertical-{v_}", rows, R_SVG, SVG(S, "contain", ("align", "start", v_), decorate=[("width", 75), ("height", 150)]), [red(1, 1, 0, y)]))
    out.append(one("media/svg/stretch-ignores-the-proportions", rows, R_SVG, SVG(S, "stretch", decorate=[("width", 150), ("height", 150)]), [red(2, 4)]))
    out.append(one("media/svg/cover-fills-and-clips", rows, R_SVG, SVG(S, "cover", decorate=[("width", 75), ("height", 75)]), [red(2, 2, -37.5, 0)]))
    for dpi, k in ((96, 1.0), (192, 0.5), (48, 2.0)):
        out.append(one(f"media/svg/dpi-{dpi}", rows, R_SVG + ["SvgDescriptor.Dpi: CSS pixels per inch that give the natural size (default 96)"], SVG(S, "fit_height", ("dpi", dpi), decorate=[("unconstrained",)]), [red(k, k)]))
    # Shapes: positions follow the viewBox; a viewBox scales user units.
    out.append(one("media/svg/viewbox-scales-user-units", rows, R_SVG, SVG(svg_doc(RECT, 50, 25, "0 0 100 50"), decorate=[("width", 75)]), [{"fill": {"color": "#ff0000", "bbox": [7.5, 3.75, 30, 18.75]}}]))
    out.append(one("media/svg/circle-and-stroke", rows, R_SVG, SVG(svg_doc('<circle cx="50" cy="25" r="20" fill="#0000ff"/><line x1="0" y1="0" x2="100" y2="0" stroke="#00aa00" stroke-width="4"/>'), decorate=[("width", 75)]),
                   [{"fill": {"color": "#0000ff", "bbox": [22.5, 3.75, 52.5, 33.75]}}, {"stroke": {"stroke_color": "#00aa00"}}]))
    out.append(one("media/svg/text-is-real-text", rows, R_SVG + ["layout-svg.md: text is shaped with the layout's registered fonts and is extractable"],
                   SVG(svg_doc('<text x="10" y="30" font-family="Kit Mono" font-size="20" fill="#112233">HELLO</text>'), decorate=[("width", 75)]),
                   [{"text": {"text": "HELLO", "size": 15, "color": "#112233", "x0": 7.5, "baseline": 22.5, "run": True}}]))
    out.append(one("media/svg/is-vector-not-raster", rows, R_SVG + ["layout-svg.md: nothing is rasterised except the pictures the SVG itself embeds"], SVG(S, decorate=[("width", 150)]), [{"images": {"count": 0}}]))
    out.append(one("media/svg/never-splits-a-picture-taller-than-a-page-is-refused", rows, R_SVG + ["SvgPicture: never splits; a picture taller than a page raises PdfLayoutException"],
                   SVG(S, "fit_width", decorate=[("width", 200)]), [], h=60, status="error"))
    out.append(one("media/svg/not-svg-is-refused", rows, R_SVG + ["SvgImage.Parse: a document that is not well-formed XML, or whose root is not an svg element, is refused"], SVG("<html/>"), [], status="error", extra_expect={"error_category": "format"}))
    out.append(one("media/svg/malformed-xml-is-refused", rows, R_SVG, SVG("<svg xmlns='http://www.w3.org/2000/svg'><g></svg>"), [], status="error", extra_expect={"error_category": "format"}))
    out.append(one("media/svg/entities-and-dtd-are-refused", rows, R_SVG + ["layout-svg.md: the XML reader refuses DTD entity expansion and external entities"],
                   SVG('<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "x">]><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><text>&a;</text></svg>'), [], status="error"))
    out.append(one("media/svg/dropped-features-are-noted", rows, R_SVG + ["layout-svg.md: foreignObject, scripts and filters are dropped or approximated with a note"],
                   SVG(svg_doc('<foreignObject width="10" height="10"/>' + RECT)), [{"diagnostic": {"contains": ""}}, {"fill": {"color": "#ff0000"}}]))
    out.append(one("media/svg/embedded-png-picture", rows, R_SVG + ["layout-svg.md: data: URIs holding PNG or JPEG are drawn through the PNG reader"],
                   SVG(svg_doc('<image x="0" y="0" width="50" height="25" href="data:image/png;base64,' + base64.b64encode(png(16, 8, 2)).decode() + '"/>'), decorate=[("width", 75)]),
                   [{"images": {"count": 1, "images": [{"width": 16, "height": 8, "rgb_b64": expected(16, 8, 2)[0]}]}}]))
    return out


# -- SVG limits ------------------------------------------------------------------------------------------------------------

def limit_cases():
    out = []
    R = ["onepdf-csharp docs/layout-svg.md, Limits: every bound is checked before the work it guards; a document over one fails with PdfLimitException"]

    def pair(name, row, prop, limit, make, below=2, above=2, extra_limits=None):
        lim = {prop: limit, **(extra_limits or {})}
        out.append(one(f"media/svg-limits/{name}-within", row, R, SVG(make(limit - below), limits=lim, decorate=[("width", 50)]), [{"images": {"count": 0}}]))
        out.append(one(f"media/svg-limits/{name}-over", row, R, SVG(make(limit + above), limits=lim, decorate=[("width", 50)]), [], status="error", extra_expect={"error_category": "limit"}))

    doc_ = "layoutmedia.svg.limits.document"
    pair("document-bytes", doc_, "max_document_bytes", 400, lambda n: svg_doc('<!--' + 'x' * max(0, n - len(svg_doc('<!---->'))) + '-->'), 1, 1)
    pair("elements", doc_, "max_elements", 20, lambda n: svg_doc('<g/>' * (n - 1)))
    pair("depth", doc_, "max_depth", 12, lambda n: svg_doc('<g>' * (n - 1) + '</g>' * (n - 1)))
    pair("attributes-per-element", doc_, "max_attributes_per_element", 16, lambda n: svg_doc('<g ' + ' '.join(f'a{i}="1"' for i in range(n - 1)) + '/>'))
    pair("name-length", doc_, "max_name_length", 20, lambda n: svg_doc('<' + 'e' * n + '/>'))
    pair("namespace-bindings", doc_, "max_namespace_bindings", 10, lambda n: svg_doc('<g ' + ' '.join(f'xmlns:p{i}="urn:p{i}"' for i in range(n - 1)) + '/>'))
    css = "layoutmedia.svg.limits.css"
    pair("css-bytes", css, "max_css_bytes", 200, lambda n: svg_doc(f'<style>{"/*" + "x" * max(0, n - 4) + "*/"}</style>'), 20, 20)
    pair("css-rules", css, "max_css_rules", 10, lambda n: svg_doc('<style>' + ' '.join(f'.c{i}{{fill:red}}' for i in range(n)) + '</style>'))
    pair("css-match-steps", css, "max_css_match_steps", 200, lambda n: svg_doc('<style>' + ' '.join(f'g g g .c{i}{{fill:red}}' for i in range(max(1, n // 20))) + '</style>' + '<g><g><g>' + '<rect class="c0" width="1" height="1"/>' * max(1, n // 2) + '</g></g></g>'), 150, 2000)
    gr = "layoutmedia.svg.limits.graphics"
    pair("path-segments", gr, "max_path_segments", 50, lambda n: svg_doc('<path d="M0 0' + ' L1 1' * (n - 1) + '"/>'))
    pair("instances", gr, "max_instances", 30, lambda n: svg_doc('<defs><g id="a"><rect width="1" height="1"/></g></defs>' + '<use href="#a"/>' * (n // 3)), 4, 20)
    pair("reference-depth", gr, "max_reference_depth", 6, lambda n: svg_doc('<defs><rect id="u0" width="1" height="1"/>' + ''.join(f'<g id="u{i}"><use href="#u{i - 1}"/></g>' for i in range(1, n)) + f'</defs><use href="#u{n - 1}"/>'), 2, 3)
    pair("layer-depth", gr, "max_layer_depth", 6, lambda n: svg_doc('<g opacity="0.5">' * n + '<rect width="1" height="1"/>' + '</g>' * n), 2, 2)
    ct = "layoutmedia.svg.limits.content"
    pair("text-characters", ct, "max_text_characters", 50, lambda n: svg_doc(f'<text x="1" y="9">{"a" * n}</text>'), 2, 2)
    one_png = base64.b64encode(png(16, 8, 2)).decode()
    sized = len(png(16, 8, 2))
    img = lambda k: svg_doc(f'<image width="10" height="5" href="data:image/png;base64,{one_png}"/>' * k)  # noqa: E731
    out.append(one("media/svg-limits/image-bytes-within", ct, R, SVG(img(1), limits={"max_image_bytes": sized + 10}, decorate=[("width", 50)]), [{"images": {"count": 1}}]))
    out.append(one("media/svg-limits/image-bytes-over", ct, R, SVG(img(1), limits={"max_image_bytes": sized - 10}, decorate=[("width", 50)]), [], status="error", extra_expect={"error_category": "limit"}))
    out.append(one("media/svg-limits/total-image-bytes-within", ct, R, SVG(img(2), limits={"max_total_image_bytes": 2 * sized + 20}, decorate=[("width", 50)]), [{"images": {"count": 1}}]))
    out.append(one("media/svg-limits/total-image-bytes-over", ct, R, SVG(img(2), limits={"max_total_image_bytes": 2 * sized - 20}, decorate=[("width", 50)]), [], status="error", extra_expect={"error_category": "limit"}))
    out.append(one("media/svg-limits/default-limits-take-an-ordinary-document", doc_, R + ["SvgLimits.Default: 32 MiB, 500,000 elements, depth 256"], SVG(svg_doc('<g>' * 50 + RECT + '</g>' * 50), decorate=[("width", 50)]), [{"fill": {"color": "#ff0000"}}]))
    out.append(one("media/svg-limits/default-depth-is-256", doc_, R, SVG(svg_doc('<g>' * 300 + '</g>' * 300), decorate=[("width", 50)]), [], status="error", extra_expect={"error_category": "limit"}))
    out.append(one("media/svg-limits/default-element-count-is-500000", doc_, R, SVG(svg_doc('<g/>' * 500_001), decorate=[("width", 50)]), [], status="error", extra_expect={"error_category": "limit"}))
    return out


# -- access -----------------------------------------------------------------------------------------------------------

def access_cases():
    out = []
    rows = "layoutmedia.access"
    f = {"img": ("rgb.png", png(16, 8, 2))}
    w = [("width", 64)]
    out.append(one("media/access/image-alt-text", rows, R_ACC, IMG("img", ("alt_text", "A small picture"), decorate=w), [{"figures": {"alts": ["A small picture"], "count": 1, "tagged_images": 1}}], files=f))
    out.append(one("media/access/image-artifact", rows, R_ACC + ["ImageDescriptor.Artifact: decoration, no description needed, out of the structure tree"], IMG("img", "artifact", decorate=w),
                   [{"figures": {"count": 0, "artifact_images": 1}}], files=f))
    out.append(one("media/access/image-without-alt-text-is-reported", rows, R_ACC + ["Tagged documents report a picture without one"], IMG("img", decorate=w),
                   [{"diagnostic": {"contains": ""}}, {"figures": {"count": 1, "without_alt": 1}}], files=f))
    S = svg_doc(RECT, extra="<title>Red box</title><desc>A red box on white</desc>")
    S2 = svg_doc(RECT, extra="<desc>Only a description</desc>")
    out.append(one("media/access/svg-alt-text-wins", rows, R_ACC + ["SvgDescriptor.AltText wins over the SVG's own title and description"], SVG(S, ("alt_text", "Chosen"), decorate=w), [{"figures": {"alts": ["Chosen"]}}]))
    out.append(one("media/access/svg-title-is-the-default", rows, R_ACC + ["layout-svg.md Tagging: alternate text is the author's AltText, else the SVG's title, else its description"], SVG(S, decorate=w), [{"figures": {"alts": ["Red box"]}}]))
    out.append(one("media/access/svg-description-when-no-title", rows, R_ACC, SVG(S2, decorate=w), [{"figures": {"alts": ["Only a description"]}}]))
    out.append(one("media/access/svg-artifact", rows, R_ACC, SVG(S, "artifact", decorate=w), [{"figures": {"count": 0}}]))
    out.append(one("media/access/svg-without-any-text-is-reported", rows, R_ACC, SVG(svg_doc(RECT), decorate=w), [{"diagnostic": {"contains": ""}}, {"figures": {"count": 1, "without_alt": 1}}]))
    bcn = lambda *c: N(barcode={"symbology": "code39", "value": "AB12", "calls": [list(x) if isinstance(x, (list, tuple)) else [x] for x in c]})  # noqa: E731
    out.append(one("media/access/barcode-alt-text-is-the-value-by-default", rows, R_ACC + ["BarcodeDescriptor.AltText: the default is the value"], bcn(("bar_height", 20)), [{"figures": {"alts": ["AB12"]}}]))
    out.append(one("media/access/barcode-alt-text", rows, R_ACC, bcn(("alt_text", "Order number")), [{"figures": {"alts": ["Order number"]}}]))
    out.append(one("media/access/barcode-artifact", rows, R_ACC, bcn("artifact"), [{"figures": {"count": 0}}]))
    out.append(one("media/access/barcode-human-readable-text-is-an-artifact", rows, R_ACC + ["Tagging: the human-readable text is an artifact inside the figure (the figure carries the value)"],
                   bcn(("human_readable_text",), ("text_font", "Kit Mono", 8)), [{"figures": {"alts": ["AB12"]}}, {"text": {"text": "AB12", "artifact": True, "run": True}}]))
    inl = lambda part: N(text={"spans": [{"span": "x "}, part, {"span": " y"}], "format": [["font_size", 10], ["line_height", 1.0]]})  # noqa: E731
    canvas = {"inline_canvas": {"width": 10, "height": 10, "ops": [["set_fill_rgb", 0.1, 0.6, 0.2], ["ellipse", 0, 0, 10, 10], ["fill"]]}}
    out.append(one("media/access/inline-canvas-alt-text", rows, R_ACC + ["layout.md Inline objects: an object with AltText is a Figure inside the paragraph with /Alt"], inl(dict(canvas, format=[["alt_text", "passing"]])), [{"figures": {"alts": ["passing"], "count": 1}}]))
    out.append(one("media/access/inline-canvas-without-description-is-an-artifact", rows, R_ACC + ["Inline objects: a drawn canvas without a description is an artifact"], inl(dict(canvas)), [{"figures": {"count": 0}}]))
    out.append(one("media/access/inline-canvas-explicit-artifact", rows, R_ACC, inl(dict(canvas, format=[["artifact"]])), [{"figures": {"count": 0}}]))
    out.append(one("media/access/inline-image-alt-text", rows, R_ACC, inl({"inline_image": {"input": "img", "width": 12, "height": 12}, "format": [["alt_text", "Company logo"]]}), [{"figures": {"alts": ["Company logo"]}}], files=f))
    out.append(one("media/access/inline-image-artifact", rows, R_ACC, inl({"inline_image": {"input": "img", "width": 12, "height": 12}, "format": [["artifact"]]}), [{"figures": {"count": 0, "artifact_images": 1}}], files=f))
    out.append(one("media/access/inline-image-without-description-is-reported", rows, R_ACC + ["Inline objects: a picture with neither description nor Artifact() is reported"],
                   inl({"inline_image": {"input": "img", "width": 12, "height": 12}}), [{"diagnostic": {"contains": ""}}], files=f))
    badge = {"inline": {"text": {"content": "NEW", "format": [["font_size", 8], ["line_height", 1.0]]}}, "format": [["alt_text", "new"]]}
    out.append(one("media/access/inline-element-alt-text", rows, R_ACC, inl(badge), [{"figures": {"alts": ["new"]}}]))
    return out
