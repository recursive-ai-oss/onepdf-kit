# Sources

## Cases

- `suites/syntax/own/` and `suites/filters/own/`: written by `tools/gen/build.py` from the ISO 32000-2 clauses each case
  cites in `refs`. Every byte is chosen by the generator, so each expectation is the construction itself. CC0.
  `python3 tools/gen/build.py --check` regenerates in memory and reports 0 differ.
- No third-party file is vendored yet. Seeds from the C# project's `testdata/` (generated, repros, PDF 2.0 examples,
  veraPDF corpus) come with the suites that need them, each with its upstream URL, licence and SHA-256 here.

## Witness tools (`tools/fetch-tools.sh`)

| Tool | Version | Source | Used for |
|---|---|---|---|
| qpdf | 12.4.2 release zip (`qpdf --version` prints 12.3.2) | https://github.com/qpdf/qpdf/releases/tag/v12.4.2, SHA-256 `db367d897829f22c4198ce1094143c9d467bd6ee7dfabc44ba6f02056b24f8b1` | `--json=2 --json-stream-data=inline` with `--decode-level=none` and `all`: objects, stored and decoded stream bytes |
| pypdfium2 | 5.9.0 (PyPI) | https://pypi.org/project/pypdfium2/5.9.0/ | opens a hybrid-reference file, the second witness where qpdf is stricter than the generator |

qpdf is run as a black box only. Where qpdf and the generator disagree and the standard decides, the case is marked
unwitnessed in the generator and named in its suite page.

## Library under test

`adapters/onepdf-csharp`: `RecursiveAI.OnePdf`, `.Fonts`, `.Hyphenation`, `.Layout`, `.Layout.Core` 1.25.2 from nuget.org.
