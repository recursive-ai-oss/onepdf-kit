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
- `suites/model/own/`: written by `tools/gen/build.py --suite model` (`tools/gen/model_*.py`) from the ISO 32000-2 clauses each case
  cites in `refs`; every byte is chosen by the generator and the expected model is what the generator put in. CC0. Where the
  standard leaves a choice open, `refs` names the onepdf-csharp public documentation that states the behaviour. `build.py --witness`
  reads every file with `qpdf --check` and pdfium and compares the facts listed in `docs/suite-model.md`.
- `suites/model/seed/`: 27 cases written by `tools/record/model_seeds.py` (`--check` reports 0 differ) that name files already
  vendored under `suites/syntax/seed/` (no second copy; their sources and licences are listed above). The expectation of each is
  read from qpdf 12.4.2 (`--json=2`) and pypdfium2 5.9.0 and from the raw objects, never from a library under test.

- `suites/interpret/own/`: written by `tools/gen/build.py` from the ISO 32000-2 clauses each case cites. The PDFs are
  written by `tools/gen/interpret_*.py`; the expected display list of each is recorded by `tools/record/record_interpret.py`
  from the operator semantics of the standard (`record_interpret.py --check` reports 0 differ) and never from a library's
  output. CC0.
- `suites/interpret/fonts/`: five fonts made by `tools/gen/interpret_fonts_make.py` (fontTools 4.55.3 builds the TrueType and
  OpenType files, the Type 1 program is written by the script itself). Every glyph is a rectangle or triangle listed in
  `tools/gen/interpret_font_data.py`, so each outline is known by construction. CC0.

- `suites/extract/own/`: written by `tools/gen/extract_*.py` (CC0). Truth is the construction: a recorder follows each text
  operator through ISO 32000-2 9.3 and 9.4. Data the generator reads, all checked in:
  - `tools/gen/data/glyphlist.txt`: the Adobe Glyph List, https://github.com/adobe-type-tools/agl-aglfn (glyphlist.txt), BSD-3-Clause,
    (c) Adobe; the licence text is the file's own header.
  - `tools/gen/data/encodings.json`: the encoding tables of ISO 32000-1 Annex D (D.2, D.4, D.5, D.6) read by `tools/gen/extract_tables.py`
    from the text of the PDF published at https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf (tables of names and codes only).
  - `extract_ttf.py` writes a small TrueType file (square glyphs); fontTools and fontconfig read it back without complaint.
  Independent witnesses for 37 cases: pdftotext 26.01.0 (poppler) and pdfium via pypdfium2 5.9.0, run as black boxes by
  `python3 tools/gen/build.py --suite extract --witness` with `$KIT_CACHE/venv/bin/python`.

- `suites/layout/own/`: written by `tools/gen/layout_*.py`; expectations by construction from the test fonts' metrics and the documented box
  arithmetic. `suites/layout/fonts/kit-*.ttf|ttc|png`: written by `tools/record/layout_fonts.py` (fontTools 4.55.3 writes the tables; `--check`
  reports 0 differ), CC0. `suites/layout/fonts/noto/`: Noto Sans Arabic, Devanagari, Hebrew, Thai and CJK subsets copied byte for byte from the source
  project's `testdata/fonts` (upstream https://github.com/notofonts, SIL OFL 1.1, `OFL.txt` beside them; SHA-256 in that project's `fonts/README.md`).
  `NotoSansBengali-Subset-Regular.ttf` and `NotoSansTamil-Subset-Regular.ttf` (same directory) are subsets made here with fontTools `pyftsubset`
  4.55.3 (`--layout-features='*' --no-hinting`, the Bengali and Tamil blocks, digits, ZWJ/ZWNJ and the dotted circle) of the upstream
  `NotoSansBengali-Regular.ttf` (SHA-256 `67e3584988627749e701ef833e9cb1964cd17343867294cb833d3ffe2e23279f`) and `NotoSansTamil-Regular.ttf`
  (SHA-256 `0afbc221964b6048c6d771c525be474d21b288a621dce0fafedd695cc5c98e4e`) from
  https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts/NotoSansBengali/full/ttf/ and `.../NotoSansTamil/full/ttf/`
  (SIL OFL 1.1, `OFL.txt` beside them; Noto declares no reserved font name, so a modified subset keeps its name).
- `tools/gen/data/layout_shape.json`: written by `tools/record/layout_shape.py` (`--check` reports 0 differ): HarfBuzz 15.0.0 through uharfbuzz 0.57.0
  shapes each sample of the layout suite's fonts; the glyph advances and offsets are the witness for the shaping cases.

## Witness tools (`tools/fetch-tools.sh`)

| Tool | Version | Source | Used for |
|---|---|---|---|
| qpdf | 12.4.2 release zip (`qpdf --version` prints 12.3.2) | https://github.com/qpdf/qpdf/releases/tag/v12.4.2, SHA-256 `db367d897829f22c4198ce1094143c9d467bd6ee7dfabc44ba6f02056b24f8b1` | `--json=2 --json-stream-data=inline` with `--decode-level=none` and `all`: objects, stored and decoded stream bytes |
| pypdfium2 | 5.9.0 (PyPI) | https://pypi.org/project/pypdfium2/5.9.0/ | standing second witness: opens every generated file and compares the page count; renders every CCITT picture |
| fontTools | 4.55.3 (PyPI) | https://pypi.org/project/fonttools/4.55.3/ | builds the interpretation suite's test fonts (`tools/gen/interpret_fonts_make.py`); a build tool, not a witness |
| Pillow (libtiff 4.7.0) | 11.3.0 (PyPI) | https://pypi.org/project/pillow/11.3.0/ | decodes the CCITT data in a TIFF wrapper where libtiff has the mode |

qpdf is run as a black box only. Where qpdf and the generator disagree and the standard decides, the case is marked
unwitnessed in the generator and named in its suite page.

## Library under test

`adapters/onepdf-csharp`: `RecursiveAI.OnePdf`, `.Fonts`, `.Hyphenation`, `.Layout`, `.Layout.Core` 1.25.2 from nuget.org.

## write and pages suites

- `suites/write/own/` and `suites/pages/own/`: written by `tools/gen/write_cases*.py` and `pages_cases*.py`. Inputs are built byte by byte
  (`tools/gen/write_docs.py`; encrypted ones by `tools/gen/pdfcrypt.py`, our own RC4 and AES); expectations come from the clauses each
  case cites. CC0.
- `tools/gen/data/signer-cert.pem`, `signer-key.pem`: a self-signed test certificate and key, generated once with `openssl req -x509`,
  used only to sign the test input of `own:write/signed/*` (`openssl cms -sign -noattr`, OpenSSL 3.6.2). CC0; the key protects nothing.
- Witnesses at run time: qpdf (`--check`, `--json=2`, `--show-xref`; pin above), `openssl cms -verify` for signatures, `pdftotext`
  (poppler) where installed.
