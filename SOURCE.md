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
- `suites/interpret/fonts/kit-tt-*.ttf` (the cmap variants): `tools/gen/interpret_fonts_make2.py`, the same glyphs and the same fontTools 4.55.3
  as above, each file differing only in its cmap subtables. CC0.
- `suites/interpret/seed/realworld/`: 22 PDFs copied unmodified from the C# project's `testdata/realworld/pdf/` by
  `tools/record/interpret_seeds.py` (`--check` reports 0 differ). US federal works (17 U.S.C. 105) and CC BY 4.0 files; each file's source URL,
  licence, SHA-256 and attribution are in `suites/interpret/seed/realworld/SOURCE.md`. `suites/interpret/seed/vendored/` holds cases only: they
  name the files vendored for the syntax suite. The cases state invariants, not an expected display list.
- Witness for the default colour space cases (`own:interpret/color/default-*`): Ghostscript 10.06.0 (`gs -sDEVICE=ppmraw`), which renders
  `0.5 g` as 188 with `/DefaultGray [/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 1 >>]` in the page resources and as 127 without it; the
  expectation itself is ISO 32000-2 8.6.5.6.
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

- `suites/safety/own/` (except `limits/`): written by `tools/gen/safety_*.py` (CC0). The files are hostile on purpose and carry
  no expected content: each case judges survival (`docs/suite-safety.md`). Every byte is chosen by the generator or is a
  seeded mutation of a file it built (the seed and the byte positions are in each case's `provenance.attack`).
  Data the generator reads, all checked in:
  - `tools/gen/data/tiny-*.jpg`: four 16 by 16 JPEG pictures (RGB, grey, progressive, CMYK) written by Pillow 11.3.0 from a
    synthetic gradient for this kit; CC0. The malformed JPEG cases cut and patch their bytes.
  - `suites/interpret/fonts/*`: the test fonts above, cut, flipped and patched.
  - `suites/decrypt/own/*/empty-user-password/input.pdf`: four encrypted files of this kit, cut and flipped.
- `suites/safety/own/limits/` (CC0): written by `tools/gen/limits_cases.py`; each file is built to trip one bound that the case sets, so its
  contents are known by construction and no other engine is consulted. The draw-call, glyph and filter-chain bounds and the Type 4
  shading flag (library 1.26.0) are described in the library's public `docs/repair.md` (Limits) and its CHANGELOG. The filter-chain
  inputs are chains of RunLength stages whose plain data the generator decodes again with the rule of ISO 32000-2 7.4.5 before writing
  the case; the shading pages use ISO 32000-2 8.7.4.5.3 (axial) and 8.7.4.5.4 (radial) shadings with a Type 4 function (7.10.5).
- `suites/safety/seed/repros/`: 28 cases written by `tools/record/safety_repros.py` (`--check` reports 0 differ) from the C#
  project's `testdata/repros/`: Recursive AI's own minimised reproductions of crashes and hangs, released here under CC0. A PDF
  is copied byte for byte; the content stream and the two font programs among them are wrapped in the smallest page that uses
  them (the case says which). `page-tree-w9-damaged.pdf` is the IRS Form W-9 (a US government work, https://www.irs.gov/pub/irs-pdf/fw9.pdf,
  17 U.S.C. 105) with 4,096 bytes overwritten, as the C# manifest records. No expectation comes from a library.

## Witness tools (`tools/fetch-tools.sh`)

| Tool | Version | Source | Used for |
|---|---|---|---|
| qpdf | 12.4.2 release zip (`qpdf --version` prints 12.3.2) | https://github.com/qpdf/qpdf/releases/tag/v12.4.2, SHA-256 `db367d897829f22c4198ce1094143c9d467bd6ee7dfabc44ba6f02056b24f8b1` | `--json=2 --json-stream-data=inline` with `--decode-level=none` and `all`: objects, stored and decoded stream bytes |
| pypdfium2 | 5.9.0 (PyPI) | https://pypi.org/project/pypdfium2/5.9.0/ | standing second witness: opens every generated file and compares the page count; renders every CCITT picture |
| fontTools | 4.55.3 (PyPI) | https://pypi.org/project/fonttools/4.55.3/ | builds the interpretation suite's test fonts (`tools/gen/interpret_fonts_make.py`); a build tool, not a witness |
| Pillow (libtiff 4.7.0) | 11.3.0 (PyPI) | https://pypi.org/project/pillow/11.3.0/ | decodes the CCITT data in a TIFF wrapper where libtiff has the mode |
| ZXing-C++ (`zxing-cpp`) | 3.2.1 (PyPI wheel, linux x86-64 SHA-256 `5ce08166ac0ef921e2815ebe0b72bb6ecfb29c7ee1d8f8d31add9e05ec347027`) | https://pypi.org/project/zxing-cpp/3.2.1/, https://github.com/zxing-cpp/zxing-cpp (Apache-2.0, licence text in the wheel) | the `layout` barcode cases: reads every QR Code, Code 128, EAN, UPC-A and Code 39 symbol off a pdfium render of the page (`tools/onepdf_kit/barcodewitness.py`); run as a black box through its Python API |
| veraPDF | 1.28.2 greenfield installer (needs Java 17 or newer) | https://software.verapdf.org/releases/1.28/verapdf-greenfield-1.28.2-installer.zip, SHA-256 `d1693a5f0bf0997180f6d97e8a5568b0cf39e27eee338d439c8adb58435c1e89` | the `fonts` suite: which clauses of ISO 14289-1 (`--flavour ua1`) a file fails, chiefly 7.21.4.1 (fonts embedded) and 7.21.5 (advance widths agree with `/Widths`); run as a black box |

qpdf is run as a black box only. Where qpdf and the generator disagree and the standard decides, the case is marked
unwitnessed in the generator and named in its suite page.

## Library under test

`adapters/onepdf-csharp`: `RecursiveAI.OnePdf`, `.Fonts`, `.Hyphenation`, `.Layout`, `.Layout.Core` 1.26.1 from nuget.org.

## write and pages suites

- `suites/write/own/` and `suites/pages/own/`: written by `tools/gen/write_cases*.py` and `pages_cases*.py`. Inputs are built byte by byte
  (`tools/gen/write_docs.py`; encrypted ones by `tools/gen/pdfcrypt.py`, our own RC4 and AES); expectations come from the clauses each
  case cites. CC0.
- `tools/gen/data/signer-cert.pem`, `test-only-signer-key.not-a-secret.der.hex`: a self-signed test certificate (`CN=onepdf-kit test
  signer`) and its throwaway RSA key, generated once with `openssl req -x509` and used only to sign the test input of
  `own:write/signed/*` (`openssl cms -sign -noattr`, OpenSSL 3.6.2). CC0. **A test fixture, not a secret:** the key protects nothing.
  It is kept as hex of its PKCS#8 DER under a comment that says so, never as PEM or base64, so secret scanners do not mistake it for a
  real key; `tools/gen/write_signed.py` turns it into a PEM key in a temporary directory when it signs. The key bytes are unchanged, so
  every committed signed input is byte-identical.
- `suites/pages/own/import-oc/`: written by `tools/gen/pages_cases4.py` (CC0). Each source is a small file built byte by byte whose pages
  draw with optional-content groups (marked content, a membership dictionary, a form XObject, an annotation); expectations come from
  construction and ISO 32000-2 8.11.3 and 8.11.4, judged by qpdf's reading of the output.
- Witnesses at run time: qpdf (`--check`, `--json=2`, `--show-xref`; pin above), `openssl cms -verify` for signatures, `pdftotext`
  (poppler) where installed.

## forms and annotate suites

Every input is written by `tools/gen/forms_*.py` and `tools/gen/annotate_*.py` (CC0). The one signed input,
`tools/gen/data/signed-base.pdf`, was made by `tools/record/annotate_signed.py` with `openssl cms -sign` and a throwaway key
that was not kept. Expectations come from the clauses named in each case's `refs`; witnesses: qpdf (`--check`, `--json`),
pdftotext (poppler 26.01), pypdfium2 5.9.0, openssl.

- `suites/create/own/` and `suites/fonts/own/`: written by `tools/gen/create_cases*.py` and `tools/gen/fonts_cases.py` (CC0). Each drawing case
  carries a reference document's display list (`expected.txt`) recorded by the recorder of `tools/record` from the operators the script
  asks for; text expectations come from the Adobe Core 14 AFMs' published advances (Courier 600; Helvetica H 722, e 556, l 222, o 556,
  A 667; Times-Roman A 722) and the Core 14 ascender/descender figures; image samples from the pixel functions of `tools/gen/images_make.py`,
  which Pillow 11.3.0 decodes to the same pixels (the check done when the PNGs were written).
- `tools/gen/data/fonts/`: fonts built by `tools/gen/fonts_make.py` (fontTools 4.55.3, build tool and inspector, not a library under test);
  every glyph is a rectangle, so ids, advances and names are known by construction. CC0.
  - `fonts/own/file/rights-restricted-preview-mix` (fsType 0x0006): the expectation (PreviewAndPrint, embedding allowed) is from the
    OpenType OS/2 table specification, `fsType`, https://learn.microsoft.com/en-us/typography/opentype/spec/os2 (read 2026-12-04, page
    last updated 2024-05-31): Restricted License embedding takes effect only when bit 1 is the only one of bits 0 to 3 set, and for
    OS/2 versions 0 to 2 the least restrictive set bit takes precedence, which applications may assume for any mix.
- `tools/gen/data/images/`: PNGs written by the encoder in `tools/gen/images_make.py` and JPEGs written by Pillow 11.3.0 from pixel arrays
  defined there. CC0.

## sign suite

- `suites/sign/pki/`: a throwaway PKI made by `tools/gen/sign_make.py` with openssl 3.6.2 (`req`, `ca`, `pkcs12`, `ocsp`): a root, an intermediate,
  a second root nobody trusts, and leaf certificates for each key type, key usage and extended key usage the cases need, an expired one, a
  not-yet-valid one, a revoked one (with a CRL and OCSP answers), time-stamp authorities, a self-signed one and one whose issuer signature is
  damaged. PKCS#12 files use the password `kit`. CC0; every key protects nothing. Keys, ECDSA nonces and RSASSA-PSS salts are random, so the
  recipe makes a different but equally valid set each time; the committed files are the data.
- `tools/gen/data/sign/*.pdf`: signed base documents made by `tools/gen/sign_fixtures.py` (openssl `cms -sign`, `ts -reply`, with
  `tools/gen/fake_time.c` fixing the clock so signing and time-stamp times are chosen). CC0. The case generator derives every other input
  from them by byte edits and unsigned incremental updates, so `build.py --check` stays deterministic.
- `suites/sign/own/`: written by `tools/gen/sign_cases.py` and `sign_cases_write.py`; expectations come from the clauses each case cites and
  from openssl (`cms -verify`, `ts -verify`, `ts -query -text`, `pkcs7 -print_certs`) and qpdf 12.3.2 run over the library's outputs.
  The library under test is asked only for its report or its bytes.
- `suites/pdfa/own/` and `suites/convert/own/`: written by `tools/gen/pdfa_*.py` and `tools/gen/convert_cases.py` (CC0). Every input byte is chosen by
  the generator (`pdfa_common.py`: the documents, a small RGB ICC profile written from ICC.1:2001-12, a CFF font with one glyph, JPEG 2000 box
  structures from ISO/IEC 15444-1 Annex I; `pdfa_defects.py`: one defect per function, each with the clause it breaks). The expectation is what the clause
  in `refs` requires, witnessed by veraPDF 1.28.2 on the output (and, for a refusal, on the input) and by qpdf 12.4.2. The test font is
  `tools/gen/data/fonts/kit-text.ttf` (CC0). `signed-base.pdf` (CC0, `tools/gen/data/`) is the signed input of one conversion case.
- `suites/pdfa/seed/verapdf/` (30 files) and `suites/convert/seed/verapdf/` (the same 30 files): the veraPDF corpus files for PDF/A-2a, 2b, 2u and 3b,
  https://github.com/veraPDF/veraPDF-corpus at commit bb75f4f0073d9350dfd058c0162a367e6fadf25e, CC BY 4.0, unmodified, attribution: veraPDF Consortium,
  https://creativecommons.org/licenses/by/4.0/. Each file's upstream URL and SHA-256 are in the source project's `testdata/MANIFEST.csv`; the SHA-256 of
  each copy is in its `case.json`. `tools/record/pdfa_seeds.py --check` reports 0 differ; the expectation is veraPDF's verdict, not a library's.
- **veraPDF 1.28.2** (greenfield, https://software.verapdf.org/rel/1.28/verapdf-greenfield-1.28.2-installer.zip, SHA-256
  `d1693a5f0bf0997180f6d97e8a5568b0cf39e27eee338d439c8adb58435c1e89`), installed by `tools/fetch-tools.sh` (needs a Java runtime) and read through
  `tools/onepdf_kit/verapdf.py`. GPL-3.0-or-later or MPL-2.0; run as a black box, never linked or vendored.
  **Behaviour of 1.28.2:** it rejects about 2 % of valid AES-256 (revision 6, empty user password) files with "encrypted PDF with unknown or wrong password" and no
  validation report. qpdf 12.4.2 accepts 400 of 400 such outputs, and so do the libraries, so the verdict is the tool's fault, not the file's. The runner asks the
  adapter for the output again up to twice and records it (`docs/running.md`, *veraPDF and AES-256*); a case that is still refused fails with that reason.
- `suites/pdfua/own/`, `suites/tagging/own/` and `suites/structure/own/`: written by `tools/gen/pdfua_cases*.py`, `tagging_cases*.py` and `structure_cases*.py`
  (CC0) with the document writer `tagging_pdf.py` (a monospaced CC0 TrueType font from `extract_ttf.py`). Every input byte is chosen by the generator; each
  broken input breaks one named clause of ISO 14289-1 or -2, witnessed on the input by veraPDF 1.28.2 where it has a rule. Expected trees are read from the
  saved bytes with qpdf 12.4.2 and compared by the content each marked-content reference shows; the unchanged-page check uses the kit's own display-list recorder.
  Encrypted inputs of `pdfua` are the same generated documents encrypted by `tools/gen/tag_encrypt.py` (RC4-128 and AES-256, the standard security handler
  written from ISO 32000-2 7.6; qpdf reads each back). `tools/gen/data/structure/signed-marked-content.pdf` (CC0, SHA-256
  `c00b7203ab84b02ba56a11fd36e1a523395b84fd7c7ec52c28b85fced8c28fe1`) is a one-page document signed once with the `sign` suite's test key by
  `tools/gen/structure_signed.py` (openssl 3.6.2; a recipe, not part of `build.py --check`); the `tagging` suite also reads the `sign` suite's
  `rsa-sha256` fixture.


## layout suite: dynamic content, images, SVG and barcodes

- `suites/layout/own/dyn` and `suites/layout/own/media` (generated by `tools/gen/layout_dyn.py`, `layout_dyn2.py`, `layout_media.py` and
  `layout_barcode.py`; CC0). Every document and every expected position, text, count and sample is written by the generator from the
  documented layout arithmetic and the test fonts' metrics (`tools/record/layout_fonts.py`); no expectation is a library's answer.
  Witnesses: the kit's own PDF reader, cross-checked against pdftotext 26.01.0 (`-bbox`) and pdfium (pypdfium2 5.9.0); qpdf 12.4.2 for
  shared objects, outlines and link destinations; veraPDF 1.28.2 for the alternate-text rows.
- Pictures: `tools/gen/data/media/photo-rgb-16x8.jpg` and `photo-gray-8x8.jpg`, written by `tools/record/media_images.py` with Pillow 11.3.0
  from pixel functions of the coordinates (CC0; `--check` reports 0 differ). PNGs are written by the generator's own encoder
  (`tools/gen/layout_media.py`, every colour type and row filter, with and without Adam7) and judged by the samples it wrote. The created-image
  cases place a picture made through the library's document-writing API; the expected samples are the ones the generator supplied.
- Barcodes: the expected modules come from the standards, never from a library: ISO/IEC 18004:2015 (QR Code: segment modes and capacity
  Tables 7 and 9, error-correction blocks, masks and penalty scoring 7.8.3, ECI 7.4.2), ISO/IEC 15417:2007 (Code 128, and GS1-128 with FNC1 per
  GS1 General Specifications 5.4), ISO/IEC 15420:2009 (EAN-13, EAN-8, UPC-A: check digit, left parity patterns, guard bars; the first and last
  digit bars of a UPC-A symbol extend to the guards, GS1 General Specifications 5.2.3.4), ISO/IEC 16388:2007 (Code 39 and the modulo-43 check).
  Each drawn symbol is also decoded by ZXing-C++ 3.2.1 from a pdfium render, and the decoded text must equal the generator's value.
- The SVG limit cases are generated documents sized just under and just over each bound; the bounds are the ones the library's public
  documentation names (`docs/layout-svg.md`, Limits), and the `SvgLimits` XML documentation for the root-tag window.


## hyphenation suite

- `tools/gen/data/hyphenation/`: the pattern files (`hyph-<language>.pat.txt`) and exception files (`hyph-<language>.hyp.txt`) of the hyph-utf8
  collection, https://github.com/hyphenation/tex-hyphen at commit `5684c0f51c0b81133db2efbe60a408b4155a3ff5`, copied unmodified for the 26
  languages the library bundles (nb and nn share the patterns of the Norwegian file, which is why there is one pattern file for the three;
  `hyph-no.hyp.txt` is the word list of the `\hyphenation` block of `hyph-no.tex`). SHA-256 of every file in `SHA256SUMS`; `fetch.sh` recreates
  them from the pinned commit and checks the sums. Each file is under its own permissive licence, recorded in `NOTICES.txt` (the leading comment
  of each source file, verbatim; some offer MIT beside LPPL or GPL alternatives we do not rely on): MIT for British English, German (1996, 1901, Swiss 1901), French, Spanish, Italian, Dutch, Polish, Danish,
  Slovak, Slovenian, Lithuanian, Estonian, Ukrainian, Greek (monotonic), Latin, Welsh and Irish; "copying and distribution permitted in any
  medium provided the notice is preserved" for American English and the Norwegian files; BSD 3-clause for Portuguese; the author's BSD-style terms
  for Bulgarian; the Unlicense for Galician. The licence of a language is read from its file's header, never from the library under test.
  The Swedish, Finnish, Icelandic, Catalan, Croatian, Russian, Turkish, Esperanto, Czech, Hungarian, Latvian and Romanian files are not used: their
  terms are not permissive enough.
- `suites/hyphenation/own/`: written by `tools/gen/hyph_cases.py` and `tools/gen/hyph_layout.py` (CC0). Expected break points are computed by
  `tools/gen/hyph_ref.py`, a small implementation of Liang's algorithm (F. M. Liang, "Word Hy-phen-a-tion by Com-put-er", Stanford 1983, and the
  pattern rules of The TeXbook, appendix H), applied to the files above; the default minimums are those the files' headers state. No library's
  answer is used. The words of each language are ordinary vocabulary chosen in the generator plus the exception words of the pattern files.
