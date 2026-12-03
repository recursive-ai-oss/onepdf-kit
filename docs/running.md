# Running the kit

Python 3.10 or newer, standard library only. Witness tools (qpdf for structure, pypdfium2 for the second opinion) are
installed user-locally by `tools/fetch-tools.sh` into `$KIT_CACHE` (default `out/cache`); only the generator's
`--witness` mode needs them, never a run.

```
bin/kit test                                         the kit's own tests (fake adapter: every status, a timeout, an exit, garbage)
bin/kit check [--suite s]                            every case loads and its request builds
bin/kit run --adapter onepdf-csharp [--suite s]... [--filter text]...
bin/kit deviations --adapter A [--from-results FILE --category library-bug|intended --reason TEXT | --reason-from-detail]
bin/kit parity --adapter A --against B [--a-file F] [--b-file F]
bin/kit features [args]                              runs tools/features/features.py with the same arguments
python3 tools/gen/build.py [--suite s] [--write|--check]
$KIT_CACHE/venv/bin/python tools/gen/build.py --witness      qpdf, pdfium and libtiff read every generated file (needs fetch-tools.sh)
python3 tools/record/syntax_seeds.py --source <testdata dir> [--write|--check]   the seed cases
```

- `--suite` and `--filter` repeat. A filter keeps the cases whose id contains the text; with a filter the run is
  partial and stale deviation entries for cases it did not run are not reported.
- `KIT_OUT` says where results go (default `out/`); never point it into the repository's tracked files.
- The C# adapter builds with `adapters/onepdf-csharp/build.sh` (run by `bin/kit run`). It needs the .NET 10 SDK.
  `KIT_DOTNET_ARTIFACTS` says where build output goes (default `out/artifacts`); `DOTNET` names the executable.
  After changing the version in `Versions.props`, rebuild once with `KIT_UPDATE_LOCK=1` to rewrite
  `packages.lock.json`; every other restore is locked to it.
- An adapter whose `requires_env` variables are unset is skipped: `SKIPPED, not available: ...`, exit 0.
- A case with `isolate: true` is served by a fresh adapter process.
- Deviations: `deviations.json` is written only by `bin/kit deviations`; a kit test fails when a file is not canonical.
  Two branches that both add entries merge as the union followed by `bin/kit deviations --adapter A`.

Heavy runs (full sweeps of every suite) belong on a leased machine; a single suite on the C# adapter takes under a
minute.

The `write` and `pages` suites read every saved file with qpdf (installed by `tools/fetch-tools.sh`), with `openssl` for
signatures and with `pdftotext` when it is on the PATH; a missing qpdf fails those cases with a message that says so.

The `pdfa` and `convert` suites validate every saved file with veraPDF (pinned release, installed by `tools/fetch-tools.sh`, needs a Java
runtime on the PATH; `VERAPDF` may name another launcher). Results are cached under `$KIT_CACHE/verapdf-results`, so a rerun on the same bytes
does not start the validator; a cold run of both suites starts it about 450 times.
