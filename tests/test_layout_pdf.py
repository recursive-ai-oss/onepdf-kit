"""The layout suite's reader (tools/onepdf_kit/ops/layout_pdf.py) checked against two independent readers on files the test builds:
pdftotext -bbox (word boxes) and pdfium (character boxes, through pypdfium2). Both are skipped when not installed.

The page uses the suite's Kit Mono font, embedded whole as a simple TrueType font: 1000 units per em, ascent 800, descent 200, every
glyph 600 wide, so a word's horizontal extent is exact and a baseline is the bottom of the word box minus 0.2 em.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
from onepdf_kit import readback
from onepdf_kit.ops import layout_pdf

FONT = Path(support.ROOT) / "suites" / "layout" / "fonts" / "kit-mono-regular.ttf"
PAGE_H = 200


def build_pdf() -> bytes:
    font = FONT.read_bytes()
    content = (b"1 0 0 rg 10 10 60 30 re f 0 g\n"
               b"BT /F1 10 Tf 20 150 Td (Hello) Tj ET\n"
               b"BT /F1 20 Tf 1 0 0 1 40 100 Tm (Kit Mono) Tj ET\n"
               b"BT /F1 10 Tf 0 0 1 rg 1 0 0 1 20 60 Tm 2 Tc (AB) Tj ET\n")
    widths = b" ".join([b"600"] * 95)
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
            b"<< /Type /Font /Subtype /TrueType /BaseFont /KitMono /FirstChar 32 /LastChar 126 /Widths [" + widths + b"] /FontDescriptor 6 0 R /Encoding /WinAnsiEncoding >>",
            b"<< /Type /FontDescriptor /FontName /KitMono /Flags 32 /FontBBox [0 -200 600 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 7 0 R >>",
            b"<< /Length %d /Length1 %d >>\nstream\n" % (len(font), len(font)) + font + b"\nendstream"]
    out, offs = bytearray(b"%PDF-1.7\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf = build_pdf()
        cls.doc = layout_pdf.read(cls.pdf)
        cls.words = {}
        for it in cls.doc.pages[0].items:
            if it["op"] == "text":
                cls.words[it["text"]] = it

    def test_positions_from_the_content_stream(self):
        hello = self.words["Hello"]
        self.assertAlmostEqual(hello["x0"], 20)
        self.assertAlmostEqual(hello["x1"], 50)
        self.assertAlmostEqual(hello["baseline"], PAGE_H - 150)
        big = self.words["Kit Mono"]
        self.assertAlmostEqual(big["x0"], 40)
        self.assertAlmostEqual(big["x1"], 40 + 8 * 12)
        self.assertAlmostEqual(big["baseline"], PAGE_H - 100)
        self.assertAlmostEqual(big["size"], 20)
        spaced = self.words["AB"]   # character spacing is added after each glyph (ISO 32000-2 9.3.2)
        self.assertAlmostEqual(spaced["x1"], 20 + 2 * 6 + 2 * 2)
        self.assertEqual(spaced["color"], "#0000ff")
        fills = [i for i in self.doc.pages[0].items if i["op"] == "fill"]
        self.assertEqual([[round(v, 3) for v in f["bbox"]] for f in fills], [[10, 160, 70, 190]])
        self.assertEqual(fills[0]["color"], "#ff0000")

    def test_against_pdftotext_word_boxes(self):
        exe = shutil.which("pdftotext")
        if exe is None:
            self.skipTest("pdftotext is not installed")
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            p = Path(d) / "in.pdf"
            p.write_bytes(self.pdf)
            out = subprocess.run([exe, "-bbox", str(p), "-"], capture_output=True, text=True, check=True).stdout
        boxes = {m.group(5): tuple(float(m.group(i)) for i in range(1, 5))
                 for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', out)}
        for word in ("Hello", "Kit", "Mono"):
            self.assertIn(word, boxes)
        hello = boxes["Hello"]
        ours = self.words["Hello"]
        self.assertAlmostEqual(hello[0], ours["x0"], delta=0.05)
        self.assertAlmostEqual(hello[2], ours["x1"], delta=0.05)
        self.assertAlmostEqual(hello[3] - 0.2 * ours["size"], ours["baseline"], delta=0.05)
        mono = boxes["Mono"]
        glyphs = self.words["Kit Mono"]["glyphs"]
        self.assertAlmostEqual(mono[0], glyphs[4]["x"], delta=0.05)
        self.assertAlmostEqual(mono[3] - 0.2 * 20, self.words["Kit Mono"]["baseline"], delta=0.05)

    def test_against_pdfium_character_boxes(self):
        py = readback.cache_dir() / "venv" / "bin" / "python"
        if not py.exists():
            self.skipTest("the pypdfium2 environment is not installed (tools/fetch-tools.sh)")
        script = ("import json,sys,pypdfium2 as p\n"
                  "pdf=p.PdfDocument(sys.argv[1]); page=pdf[0]; tp=page.get_textpage(); n=tp.count_chars()\n"
                  "print(json.dumps([[tp.get_text_range(i,1)]+list(tp.get_charbox(i, loose=True)) for i in range(n)]))\n")
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            f = Path(d) / "in.pdf"
            f.write_bytes(self.pdf)
            r = subprocess.run([str(py), "-c", script, str(f)], capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("pypdfium2 is not importable: " + r.stderr[-200:])
        chars = json.loads(r.stdout)
        text = "".join(c[0] for c in chars)
        self.assertIn("Hello", text)
        i = text.index("Hello")
        ours = self.words["Hello"]
        l0, b0, r4, t0 = chars[i][1:]
        self.assertAlmostEqual(l0, ours["glyphs"][0]["x"], delta=0.05)
        self.assertAlmostEqual(chars[i + 4][3], ours["x1"], delta=0.05)
        self.assertAlmostEqual(PAGE_H - b0 - 0.2 * ours["size"], ours["baseline"], delta=0.3)


if __name__ == "__main__":
    unittest.main()
