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
- `suites/interpret/fonts/`: the test fonts made by `tools/gen/interpret_fonts_make.py` (fontTools 4.55.3 builds the TrueType and
  OpenType files, the Type 1 program is written by the script itself). Every glyph is a rectangle or triangle listed in
  `tools/gen/interpret_font_data.py`, so each outline is known by construction; the `kit-tricky-*` fonts hold one composite
  glyph whose second component is moved by the composite's own instructions (names chosen to trigger or not trigger the
  library's recognition of such fonts). CC0.
- The Type 1 and CFF font programs of the interpretation suite are not files: `tools/gen/interpret_fonts2.py` writes them byte by
  byte (Adobe Type 1 Font Format, Technical Notes 5176 and 5177) inside each case's PDF, with a reference charstring interpreter
  that computes the expected outlines from the same token lists. CC0.
- `suites/interpret/fonts/core14-widths.json`: the advance widths of the 14 standard fonts, reduced by `tools/gen/interpret_core14.py`
  from the Adobe Core 14 AFM files (Core14_AFMs.zip as mirrored at https://github.com/tecnickcom/tc-font-core14-afms, a data mirror
  of Adobe's download; the AFM files themselves are not copied here). Derived data under Adobe's notice: "This file and the 14
  PostScript(R) AFM files it accompanies may be used, copied, and distributed for any purpose and without charge, with or without
  modification, provided that all copyright notices are retained; that the AFM files are not distributed without this file; that
  all modifications to this file or any of the AFM files are prominently noted in the modified file(s); and that this paragraph is
  not modified. Adobe Systems has no responsibility or obligation to support the use of the AFM files." The widths are a
  modification (converted to JSON, widths only). Copyright (c) 1985 to 1997 Adobe Systems
  Incorporated, All Rights Reserved (each AFM header lists its years); Helvetica is a trademark of Linotype-Hell AG and/or its subsidiaries; Times is a trademark of
  Linotype-Hell AG; ITC Zapf Dingbats is a registered trademark of International Typeface Corporation.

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
