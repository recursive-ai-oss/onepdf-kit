"""Page fixtures for the annotate suite: pages of Courier text (every glyph 0.6 em wide, so the geometry is exact), with the
annotations, images, forms and metadata a case needs."""

from __future__ import annotations

from .editpdf import Pdf
from .forms_common import nums, pstr

COURIER = 0.6


class AnnotDoc:
    def __init__(self, pages: int = 1, size=(300, 400), content: list | None = None, rotate: int = 0):
        self.p = Pdf()
        self.catalog, self.pages_obj, self.courier, self.helv = (self.p.reserve() for _ in range(4))
        self.size = size
        self.page_nums = [self.p.reserve() for _ in range(pages)]
        default = "BT /F1 10 Tf 20 360 Td (Plain page text) Tj ET"
        self.content = [(content[i] if content and i < len(content) and content[i] is not None else default) for i in range(pages)]
        self.annots = [[] for _ in range(pages)]
        self.extra = ["" for _ in range(pages)]
        self.res_extra = ["" for _ in range(pages)]
        self.rotate = rotate
        self.catalog_extra = ""
        self.info = None
        self.shared_content: dict[int, int] = {}

    def annot(self, body: str, page: int = 0) -> int:
        n = self.p.add(body)
        self.annots[page].append(n)
        return n

    def pg(self, page: int = 0) -> str:
        return f"{self.page_nums[page]} 0 R"

    def form(self, bbox, content: str, resources: str = "", extra: str = "") -> int:
        res = f"/Resources << /Font << /F1 {self.courier} 0 R /F2 {self.helv} 0 R >> {resources} >>"
        return self.p.stream(f"/Type /XObject /Subtype /Form /BBox {nums(bbox)} {res} {extra}", content)

    def finish(self) -> bytes:
        p = self.p
        p.set(self.courier, "<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
        p.set(self.helv, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        p.set(self.pages_obj, f"<< /Type /Pages /Kids [{' '.join(f'{n} 0 R' for n in self.page_nums)}] /Count {len(self.page_nums)} >>")
        for i, n in enumerate(self.page_nums):
            c = self.shared_content.get(i) or p.stream("", self.content[i])
            annots = f" /Annots [{' '.join(f'{a} 0 R' for a in self.annots[i])}]" if self.annots[i] else ""
            rot = f" /Rotate {self.rotate}" if self.rotate else ""
            p.set(n, f"<< /Type /Page /Parent {self.pages_obj} 0 R /MediaBox {nums([0, 0, *self.size])}{rot} /Contents {c} 0 R "
                     f"/Resources << /Font << /F1 {self.courier} 0 R /F2 {self.helv} 0 R >> {self.res_extra[i]} >>{annots} {self.extra[i]} >>")
        p.set(self.catalog, f"<< /Type /Catalog /Pages {self.pages_obj} 0 R {self.catalog_extra} >>")
        return p.finish(self.catalog, info=self.info)


def line(x: float, y: float, text: str, size: float = 10) -> str:
    return f"BT /F1 {size:g} Tf {x:g} {y:g} Td ({text}) Tj ET"


def word_box(x: float, y: float, text: str, word: str, size: float = 10, shrink: float = 0.5) -> list:
    """The region around `word` in a Courier line starting at (x, y): the glyph boxes run 0.2 em below the baseline to 0.9 em
    above, so the region is a little inside the word's own boxes, which no neighbour touches."""
    i = text.index(word)
    x0 = x + i * COURIER * size
    x1 = x0 + len(word) * COURIER * size
    return [x0 + shrink, y - 0.1 * size, x1 - shrink, y + 0.8 * size]


def word_x(x: float, text: str, word: str, size: float = 10) -> float:
    return x + text.index(word) * COURIER * size


def str_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
