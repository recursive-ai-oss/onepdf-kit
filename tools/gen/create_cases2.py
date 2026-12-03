"""Cases of the `create` suite, part two: images, gradients, forms, stamps, embedded fonts and shaped glyph runs."""

from __future__ import annotations

import struct

from gen import create_common as cc
from gen import images_make as im
from gen.create_cases import OP, SPECS, G, c, draw, CRES, REF_GS, REF_TEXT
from gen.create_common import ISO, case, drawn_ref
from gen.interpret_pdf import Pdf

IMG = "ISO 32000-2 8.9 (images)"


def png_pixels(fn_rgb=im.rgb, w=im.W, h=im.H):
    return "".join(bytes(fn_rgb(x, y)).hex() for y in range(h) for x in range(w))


def packed_rows(rows):
    return "".join(rows)


RGB_HEX = png_pixels()
GRAY_HEX = "".join(f"{im.gray(x, y):02x}" for y in range(im.H) for x in range(im.W))
ALPHA_HEX = "".join(f"{im.alpha(x, y):02x}" for y in range(im.H) for x in range(im.W))
PAL = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (200, 200, 10)]


def img_case(cid, rows, refs, kind, fname, expect_items, *, extra_files=None, **kw):
    files = {fname: cc.IMAGES_DIR_READ(fname)}
    files.update(extra_files or {})
    case(SPECS, cid, "create", rows, refs,
         [{"do": kind, "file": "img", "as": "i"}, draw([c("draw_image", 10, 10, 50, 40, var="i")])],
         op=OP, inputs={"img": fname}, files=files, outputs=[{"images": {"count": 1, "items": expect_items}}], **kw)


def images():
    PNG = "W3C PNG specification (ISO 15948) 7.2, 11.2"
    ref = "docs/content-creation.md, PNG images"
    rgb_cs = "/DeviceRGB"
    it = lambda **k: [dict(width=im.W, height=im.H, **k)]  # noqa: E731
    pt = {"raw_equals": None}
    def ptf(fname):
        return {"raw_equals": {"kind": "png_idat", "file": fname}}
    img_case("image/png-rgb8-passthrough", "create.image.png", [PNG, ref], "png", "rgb8.png",
             it(bpc=8, cs=rgb_cs, samples=RGB_HEX, filter="/FlateDecode", parms={"/Predictor": 15, "/Colors": 3, "/Columns": im.W, "/BitsPerComponent": 8}, **ptf("rgb8.png")))
    img_case("image/png-split-idat-passthrough", "create.image.png", [PNG, ref], "png", "rgb8-split-idat.png",
             it(bpc=8, cs=rgb_cs, samples=RGB_HEX, **ptf("rgb8-split-idat.png")))
    img_case("image/png-gray8-passthrough", "create.image.png", [PNG, ref], "png", "gray8.png",
             it(bpc=8, cs="/DeviceGray", samples=GRAY_HEX, parms={"/Predictor": 15, "/Colors": 1, "/Columns": im.W, "/BitsPerComponent": 8}, **ptf("gray8.png")))
    g4 = "".join(f"{(im.gray(0, y) >> 4):x}{(im.gray(1, y) >> 4):x}{(im.gray(2, y) >> 4):x}{(im.gray(3, y) >> 4):x}{(im.gray(4, y) >> 4):x}0" for y in range(im.H))
    img_case("image/png-gray4-passthrough", "create.image.png", [PNG, ref], "png", "gray4.png",
             it(bpc=4, cs="/DeviceGray", samples=g4, **ptf("gray4.png")))
    g1 = "".join(f"{int(''.join(str((x + y) & 1) for x in range(im.W)) + '000', 2):02x}" for y in range(im.H))
    img_case("image/png-gray1-passthrough", "create.image.png", [PNG, ref], "png", "gray1.png",
             it(bpc=1, cs="/DeviceGray", samples=g1, **ptf("gray1.png")))
    rgb16 = "".join(f"{v * 257:04x}" for y in range(im.H) for x in range(im.W) for v in im.rgb(x, y))
    img_case("image/png-rgb16-passthrough", "create.image.png", [PNG, ref], "png", "rgb16.png",
             it(bpc=16, cs=rgb_cs, samples=rgb16, **ptf("rgb16.png")))
    idx = lambda bits: ["/Indexed", "/DeviceRGB", 2 ** bits - 1, "re:^(u|b):"]  # noqa: E731
    p8 = "".join(f"{(x + y) % 4:02x}" for y in range(im.H) for x in range(im.W))
    img_case("image/png-palette8-passthrough", "create.image.png", [PNG, ref], "png", "palette8.png",
             it(bpc=8, cs=["/Indexed", "/DeviceRGB", 255, "re:."], samples=p8, **ptf("palette8.png")))
    p2 = "".join(f"{int(''.join(format((x + y) % 4, '02b') for x in range(im.W)) + '000000', 2):04x}" for y in range(im.H))
    img_case("image/png-palette2-padded", "create.image.png", [PNG, ref, "ISO 32000-2 8.6.6.3 (Indexed: the table holds hival + 1 entries)"], "png", "palette2.png",
             it(bpc=2, cs=["/Indexed", "/DeviceRGB", 3, "re:."], samples=p2, **ptf("palette2.png")))
    img_case("image/png-rgba-soft-mask", "create.image.png", [PNG, ref, "ISO 32000-2 11.6.5.3 (soft-mask images)"], "png", "rgba8.png",
             it(bpc=8, cs=rgb_cs, samples=RGB_HEX, smask=dict(width=im.W, height=im.H, bpc=8, cs="/DeviceGray", samples=ALPHA_HEX)))
    img_case("image/png-gray-alpha-soft-mask", "create.image.png", [PNG, ref], "png", "gray-alpha8.png",
             it(bpc=8, cs="/DeviceGray", samples=GRAY_HEX, smask=dict(width=im.W, height=im.H, bpc=8, cs="/DeviceGray", samples=ALPHA_HEX)))
    img_case("image/png-interlaced-decoded", "create.image.png", [PNG + " 8 (Adam7)", ref], "png", "rgb8-interlaced.png",
             it(bpc=8, cs=rgb_cs, samples=RGB_HEX))
    key = list(im.rgb(1, 1))
    img_case("image/png-trns-rgb-color-key", "create.image.png", [PNG + " 11.3.2.1 (tRNS)", "ISO 32000-2 8.9.6.4 (colour key masking)", ref], "png", "rgb8-trns.png",
             it(bpc=8, cs=rgb_cs, samples=RGB_HEX, mask=[key[0], key[0], key[1], key[1], key[2], key[2]]))
    img_case("image/png-trns-gray-color-key", "create.image.png", [PNG, ref], "png", "gray8-trns.png",
             it(bpc=8, cs="/DeviceGray", samples=GRAY_HEX, mask=[im.gray(2, 2)] * 2))
    img_case("image/png-trns-palette-run", "create.image.png", [PNG, ref], "png", "palette8-trns-run.png",
             it(bpc=8, cs=["/Indexed", "/DeviceRGB", 255, "re:."], samples=p8, mask=[0, 1]))
    pa = "".join(f"{[128, 255, 30, 255][(x + y) % 4]:02x}" for y in range(im.H) for x in range(im.W))
    img_case("image/png-trns-palette-partial-soft-mask", "create.image.png", [PNG, ref, "docs/content-creation.md: partial palette transparency becomes an 8-bit soft mask"], "png", "palette8-trns-partial.png",
             it(smask=dict(width=im.W, height=im.H, bpc=8, samples=pa)))
    case(SPECS, "image/png-bad-crc-refused", "create", "create.image.png", [PNG + " 5 (CRC)", ref, "docs/content-creation.md: a CRC mismatch in IHDR is a format error"],
         [{"do": "png", "file": "img", "as": "i"}], op=OP, inputs={"img": "bad-ihdr-crc.png"}, files={"bad-ihdr-crc.png": cc.IMAGES_DIR_READ("bad-ihdr-crc.png")},
         failures=[{"step": 1, "kind": "format"}], outputs=[{}])
    case(SPECS, "image/png-not-a-png-refused", "create", "create.image.png", [PNG + " 5.2 (signature)"],
         [{"do": "png", "file": "img", "as": "i"}], op=OP, inputs={"img": "rgb.jpg"}, files={"rgb.jpg": cc.IMAGES_DIR_READ("rgb.jpg")},
         failures=[{"step": 1, "kind": "format"}], outputs=[{}])
    # JPEG: the file passes through (ISO 32000-2 7.4.8, DCTDecode)
    for fname, cs, extra in (("rgb.jpg", "/DeviceRGB", {}), ("gray.jpg", "/DeviceGray", {}), ("rgb-progressive.jpg", "/DeviceRGB", {}),
                             ("cmyk.jpg", "/DeviceCMYK", {"decode": [1, 0, 1, 0, 1, 0, 1, 0]})):
        case(SPECS, f"image/jpeg-{fname.split('.')[0]}", "create", "create.image.jpeg",
             [f"{ISO} 7.4.8 (DCTDecode)", "docs/content-creation.md: the JPEG file is embedded as it is; Adobe CMYK gets the inverting /Decode (ISO 32000-2 8.9.5.2)"],
             [{"do": "jpeg", "file": "img", "as": "i"}, draw([c("draw_image", 10, 10, 50, 25, var="i")])], op=OP, inputs={"img": fname},
             files={fname: cc.IMAGES_DIR_READ(fname)}, report={1: {"width": 16, "height": 8, "has_alpha": False}},
             outputs=[{"images": {"count": 1, "items": [dict(width=16, height=8, bpc=8, cs=cs, filter="/DCTDecode", raw_equals={"kind": "file", "file": fname}, **extra)]}}])
    # raw images
    rg = bytes(v for y in range(2) for x in range(3) for v in (x * 80, y * 100, 7)).hex()
    case(SPECS, "image/raw-rgb", "create", "create.image.raw", [IMG + " 8.9.5", "docs/content-creation.md: 8-bit samples"],
         [{"do": "raw_image", "width": 3, "height": 2, "color": "rgb", "samples": rg, "as": "i"}, draw([c("draw_image", 0, 0, 10, 10, var="i")])], op=OP, report={1: {"width": 3, "height": 2, "has_alpha": False}},
         outputs=[{"images": {"count": 1, "items": [dict(width=3, height=2, bpc=8, cs="/DeviceRGB", samples=rg)]}}])
    case(SPECS, "image/raw-gray", "create", "create.image.raw", [IMG], [{"do": "raw_image", "width": 2, "height": 2, "color": "gray", "samples": "00408020", "as": "i"}, draw([c("draw_image", 0, 0, 10, 10, var="i")])], op=OP,
         outputs=[{"images": {"count": 1, "items": [dict(width=2, height=2, bpc=8, cs="/DeviceGray", samples="00408020")]}}])
    case(SPECS, "image/raw-cmyk", "create", "create.image.raw", [IMG], [{"do": "raw_image", "width": 1, "height": 2, "color": "cmyk", "samples": "00102030ff804020", "as": "i"}, draw([c("draw_image", 0, 0, 10, 10, var="i")])], op=OP,
         outputs=[{"images": {"count": 1, "items": [dict(width=1, height=2, bpc=8, cs="/DeviceCMYK", samples="00102030ff804020")]}}])
    case(SPECS, "image/raw-with-alpha", "create", "create.image.raw", [IMG, "ISO 32000-2 11.6.5.3"],
         [{"do": "raw_image", "width": 2, "height": 1, "color": "gray", "samples": "2060", "alpha": "80ff", "as": "i"}, draw([c("draw_image", 0, 0, 10, 10, var="i")])], op=OP, report={1: {"has_alpha": True}},
         outputs=[{"images": {"count": 1, "items": [dict(width=2, height=1, bpc=8, cs="/DeviceGray", samples="2060", smask=dict(width=2, height=1, bpc=8, samples="80ff"))]}}])
    case(SPECS, "image/raw-wrong-size-refused", "create", "create.image.raw", ["docs/content-creation.md: the sample count must match the size"],
         [{"do": "raw_image", "width": 3, "height": 2, "color": "rgb", "samples": "0102", "as": "i"}], op=OP, failures=[{"step": 1, "kind": "argument"}], outputs=[{}])
    # drawing images: placement in the box and the decoded samples
    sm = bytes(v for y in range(2) for x in range(3) for v in (x * 80, y * 100, 7))
    def build(pdf):
        n = pdf.stream("/Type /XObject /Subtype /Image /Width 3 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8", sm)
        pdf.resources = f"/XObject << /Im0 {n} 0 R >>"
    G("image/draw-in-rectangle", "create.content.images", [IMG + " 8.9.5 (a unit square in user space)", "docs/content-creation.md: DrawImage(img, x, y, w, h) places the image in the box"],
      [c("draw_image", 20, 30, 90, 60, var="i")], "q 90 0 0 60 20 30 cm /Im0 Do Q", build=build, mask=["image_encoding"],
      steps_before=[{"do": "raw_image", "width": 3, "height": 2, "color": "rgb", "samples": sm.hex(), "as": "i"}])
    G("image/draw-under-transform", "create.content.images", [IMG, REF_GS],
      [c("translate", 100, 0), c("rotate", 90), c("draw_image", 10, 10, 40, 20, var="i")], "q 1 0 0 1 100 0 cm 0 1 -1 0 0 0 cm 40 0 0 20 10 10 cm /Im0 Do Q",
      build=build, mask=["image_encoding"], steps_before=[{"do": "raw_image", "width": 3, "height": 2, "color": "rgb", "samples": sm.hex(), "as": "i"}])


def gradients():
    GR = f"{ISO} 8.7.4.3 (shading types 2 and 3), 7.10 (functions)"
    red, blue = (1, 0, 0), (0, 0, 1)
    st2 = [{"position": 0, "space": "rgb", "color": [1, 0, 0]}, {"position": 1, "space": "rgb", "color": [0, 0, 1]}]
    fn2 = "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >>"
    def sh(body):
        return lambda pdf: setattr(pdf, "resources", f"/Shading << /Sh0 << {body} >> >>")
    base = lambda cs, coords, fn, ext, t=2: f"/ShadingType {t} /ColorSpace /{cs} /Coords [{coords}] /Function {fn} /Extend [{ext}]"  # noqa: E731
    G("gradient/axial-two-stops", "create.gradient.axial", [GR, "docs/content-creation.md, Gradients"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "20 0 180 0", fn2, "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": st2, "as": "g"}])
    G("gradient/axial-extend-flags", "create.gradient.axial", [GR],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "20 0 180 0", fn2, "false true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": st2, "extend_start": False, "as": "g"}])
    G("gradient/axial-no-extend", "create.gradient.axial", [GR],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "20 20 180 120", fn2, "false false")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 20, "x1": 180, "y1": 120, "stops": st2, "extend_start": False, "extend_end": False, "as": "g"}])
    G("gradient/radial-two-circles", "create.gradient.radial", [f"{ISO} 8.7.4.5.4 (radial shadings)"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "60 100 10 140 100 40", fn2, "true true", 3)),
      steps_before=[{"do": "gradient", "kind": "radial", "x0": 60, "y0": 100, "r0": 10, "x1": 140, "y1": 100, "r1": 40, "stops": st2, "as": "g"}])
    G("gradient/radial-no-extend", "create.gradient.radial", [f"{ISO} 8.7.4.5.4"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "100 100 0 100 100 50", fn2, "false false", 3)),
      steps_before=[{"do": "gradient", "kind": "radial", "x0": 100, "y0": 100, "r0": 0, "x1": 100, "y1": 100, "r1": 50, "stops": st2, "extend_start": False, "extend_end": False, "as": "g"}])
    # stops: three stops make a stitching function (type 3); a hard edge is two stops at one position
    st3 = [{"position": 0, "space": "rgb", "color": [1, 0, 0]}, {"position": 0.25, "space": "rgb", "color": [0, 1, 0]}, {"position": 1, "space": "rgb", "color": [0, 0, 1]}]
    fn3 = ("<< /FunctionType 3 /Domain [0 1] /Functions [<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 1 0] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [0 1 0] /C1 [0 0 1] /N 1 >>] "
           "/Bounds [0.25] /Encode [0 1 0 1] >>")
    G("gradient/stops-three-stitched", "create.gradient.stops", [GR + " (type 3 functions)", "docs/content-creation.md: more than two stops become a stitching function"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceRGB", "20 0 180 0", fn3, "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": st3, "as": "g"}])
    sg = [{"position": 0.2, "space": "gray", "color": [0.1]}, {"position": 0.8, "space": "gray", "color": [0.9]}]
    G("gradient/stops-gray-colorspace", "create.gradient.stops", [GR, "ISO 32000-2 8.6.4.2 (DeviceGray)"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceGray", "20 0 180 0", "<< /FunctionType 3 /Domain [0 1] /Functions [<< /FunctionType 2 /Domain [0 1] /C0 [0.1] /C1 [0.1] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [0.1] /C1 [0.9] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [0.9] /C1 [0.9] /N 1 >>] /Bounds [0.2 0.8] /Encode [0 1 0 1 0 1] >>", "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": sg, "as": "g"}], mask=["shading_function"])
    sc = [{"position": 0, "space": "cmyk", "color": [0, 0, 0, 0]}, {"position": 1, "space": "cmyk", "color": [1, 0.5, 0, 0.2]}]
    G("gradient/stops-cmyk-colorspace", "create.gradient.stops", [GR, "ISO 32000-2 8.6.4.4 (DeviceCMYK)"],
      [{"op": "paint_gradient", "var": "g"}], "/Sh0 sh", build=sh(base("DeviceCMYK", "20 0 180 0", "<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 0.5 0 0.2] /N 1 >>", "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": sc, "as": "g"}])
    G("gradient/fill-rectangle", "create.content.gradient", [GR, "docs/content-creation.md: FillRectangle is a rectangle clip plus the gradient"],
      [{"op": "fill_rectangle", "a": [30, 40, 100, 50], "var": "g"}, c("rect", 150, 150, 10, 10), c("fill")], "q 30 40 100 50 re W n /Sh0 sh Q 150 150 10 10 re f",
      build=sh(base("DeviceRGB", "20 0 180 0", fn2, "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": st2, "as": "g"}])
    G("gradient/paint-over-clip", "create.content.gradient", [GR, "docs/content-creation.md: PaintGradient paints over the clipping region"],
      [c("save"), c("rect", 40, 40, 60, 60), c("clip"), c("end_path"), {"op": "paint_gradient", "var": "g"}, c("restore")],
      "q 40 40 60 60 re W n /Sh0 sh Q", build=sh(base("DeviceRGB", "20 0 180 0", fn2, "true true")),
      steps_before=[{"do": "gradient", "kind": "axial", "x0": 20, "y0": 0, "x1": 180, "y1": 0, "stops": st2, "as": "g"}])
    for cid, stops in (("stops-decreasing-refused", [{"position": 0.8, "space": "rgb", "color": [1, 0, 0]}, {"position": 0.2, "space": "rgb", "color": [0, 0, 1]}]),
                       ("stops-mixed-spaces-refused", [{"position": 0, "space": "rgb", "color": [1, 0, 0]}, {"position": 1, "space": "gray", "color": [0]}]),
                       ("stops-too-few-refused", [{"position": 0, "space": "rgb", "color": [1, 0, 0]}])):
        case(SPECS, f"gradient/{cid}", "create", "create.gradient.stops", ["docs/content-creation.md: stops must be in one space and not decrease; bad input is an ArgumentException"],
             [{"do": "gradient", "kind": "axial", "x0": 0, "y0": 0, "x1": 1, "y1": 0, "stops": stops, "as": "g"}], op=OP, failures=[{"step": 1, "kind": "argument"}], outputs=[{}])
