"""The documents the tagging and structure cases start from, and a short notation for the trees they expect."""

from __future__ import annotations

from .tagging_pdf import TaggedDoc, untagged


def N(t: str, *kids, **props) -> dict:
    """An expected element: type, properties (`alt`, `actual`, `lang`, `scope`, `colspan`, `rowspan`, `list`, `id`, `title`, `exp`),
    children (elements or `<page>|<text>` strings)."""
    d = {"t": t}
    d.update(props)
    d["k"] = list(kids)
    return d


def tree(*top) -> dict:
    return {"t": "<root>", "k": [N("Document", *top)]}


def article(extra=None, title: str = "Harbor tide tables", **kw) -> TaggedDoc:
    """One untagged page: a heading, a two-line paragraph, a two-item numbered list, a 3x2 table and a grey box.
    Extraction finds four blocks (0 heading, 1 paragraph, 2 list, 3 table)."""
    d = untagged([[["Heading one"], ["A paragraph of text", "second line here"], ["1. first item", "2. second item"],
                   [["Name", "Age"], ["Bob", "42"], ["Ann", "37"]]]], title=title, **kw)
    d.pages[0].rect(100, 150, 60, 40)
    if extra:
        extra(d)
    return d


ARTICLE_TREE = tree(
    N("H1", "0|Heading one"),
    N("P", "0|A paragraph of text", "0|second line here"),
    N("L", N("LI", N("Lbl", "0|1."), N("LBody", "0|first item")), N("LI", N("Lbl", "0|2."), N("LBody", "0|second item"))),
    N("Table", N("TR", N("TH", "0|Name", scope="Column"), N("TH", "0|Age", scope="Column")),
      N("TR", N("TD", "0|Bob"), N("TD", "0|42")), N("TR", N("TD", "0|Ann"), N("TD", "0|37"))))


def blocks_doc(lines: list[str], pages: int = 1, title: str = "Kit document", **kw) -> TaggedDoc:
    """`lines` as separate one-line blocks on every page."""
    return untagged([[[ln] for ln in lines] for _ in range(pages)], title=title, **kw)
