# Sources

## Cases

- `suites/syntax/own/` and `suites/filters/own/`: written by `tools/gen/build.py` from the ISO 32000-2 clauses each case
  cites in `refs`. Every byte is chosen by the generator, so each expectation is the construction itself. CC0.
  `python3 tools/gen/build.py --check` regenerates in memory and reports 0 differ.
- `suites/syntax/seed/`: 43 files copied byte for byte by `tools/record/syntax_seeds.py` (`--check` reports 0 differ); each
  case's `provenance.sha256` is the file's digest. Expectations come from qpdf, not from any library under test.
  - `generated/*` and `repros/*`: Recursive AI's own files from the C# project's `testdata/` (`generated/README.md`), released here under CC0.
  - `pdf20examples/*` (7 files): the PDF Association's PDF 2.0 examples, https://github.com/pdf-association/pdf20examples, CC BY-SA 4.0, unmodified, attribution: PDF Association. Licence text: https://creativecommons.org/licenses/by-sa/4.0/ (the upstream `LICENSE.md` is in the source project's `testdata/pdf20examples/`).
  - `verapdf/*` (23 files): the veraPDF corpus, https://github.com/veraPDF/veraPDF-corpus at commit bb75f4f0073d9350dfd058c0162a367e6fadf25e, CC BY 4.0, unmodified, attribution: veraPDF Consortium, https://creativecommons.org/licenses/by/4.0/. Each file's upstream URL and SHA-256 are in the source project's `testdata/MANIFEST.csv`; the SHA-256 of each copy is in its `case.json`.

- `suites/extract/own/`: written by `tools/gen/extract_*.py` (CC0). Truth is the construction: a recorder follows each text
  operator through ISO 32000-2 9.3 and 9.4. Data the generator reads, all checked in:
  - `tools/gen/data/glyphlist.txt`: the Adobe Glyph List, https://github.com/adobe-type-tools/agl-aglfn (glyphlist.txt), BSD-3-Clause,
    (c) Adobe; the licence text is the file's own header.
  - `tools/gen/data/encodings.json`: the encoding tables of ISO 32000-1 Annex D (D.2, D.4, D.5, D.6) read by `tools/gen/extract_tables.py`
    from the text of the PDF published at https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf (tables of names and codes only).
  - `extract_ttf.py` writes a small TrueType file (square glyphs); fontTools and fontconfig read it back without complaint.
  Independent witnesses for 37 cases: pdftotext 26.01.0 (poppler) and pdfium via pypdfium2 5.9.0, run as black boxes by
  `python3 tools/gen/build.py --suite extract --witness` with `$KIT_CACHE/venv/bin/python`.

## Witness tools (`tools/fetch-tools.sh`)

| Tool | Version | Source | Used for |
|---|---|---|---|
| qpdf | 12.4.2 release zip (`qpdf --version` prints 12.3.2) | https://github.com/qpdf/qpdf/releases/tag/v12.4.2, SHA-256 `db367d897829f22c4198ce1094143c9d467bd6ee7dfabc44ba6f02056b24f8b1` | `--json=2 --json-stream-data=inline` with `--decode-level=none` and `all`: objects, stored and decoded stream bytes |
| pypdfium2 | 5.9.0 (PyPI) | https://pypi.org/project/pypdfium2/5.9.0/ | standing second witness: opens every generated file and compares the page count; renders every CCITT picture |
| Pillow (libtiff 4.7.0) | 11.3.0 (PyPI) | https://pypi.org/project/pillow/11.3.0/ | decodes the CCITT data in a TIFF wrapper where libtiff has the mode |

qpdf is run as a black box only. Where qpdf and the generator disagree and the standard decides, the case is marked
unwitnessed in the generator and named in its suite page.

## Library under test

`adapters/onepdf-csharp`: `RecursiveAI.OnePdf`, `.Fonts`, `.Hyphenation`, `.Layout`, `.Layout.Core` 1.25.2 from nuget.org.
