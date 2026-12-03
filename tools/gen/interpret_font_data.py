"""The glyphs of the test fonts (suites/interpret/fonts): name -> (advance, contour points in a 1000-unit em)."""

GLYPHS = {
    ".notdef": (500, [(50, 0), (450, 0), (450, 700), (50, 700)]),
    "space": (300, []),
    "A": (600, [(50, 0), (550, 0), (550, 700), (50, 700)]),
    "B": (700, [(100, 0), (600, 0), (350, 800)]),
    "C": (800, [(0, 0), (700, 0), (700, 300), (0, 300)]),
    "eacute": (650, [(60, 0), (500, 0), (500, 500), (60, 500)]),
    "bullet": (400, [(100, 100), (300, 100), (300, 300), (100, 300)]),
}
UNI = {"space": 0x20, "A": 0x41, "B": 0x42, "C": 0x43, "eacute": 0xE9, "bullet": 0x2022}
ORDER = list(GLYPHS)
