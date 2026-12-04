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

### veraPDF and AES-256

veraPDF 1.28.2 rejects about 2 % of valid AES-256 (revision 6, empty user password) files as "encrypted PDF with unknown or wrong password" and writes no
validation report. The outputs are random on every save, so the same case passes on one run and meets a rejected file on the next. When the witness gives
that answer for a file whose `/Encrypt` dictionary names revision 6, the runner asks the adapter for the output again, up to two more times (three
attempts in all). A case that passed after a retry is listed in the results file under `witness_retries` (`id`, `attempts`, `outcome`); a case rejected on
every attempt fails with `witness failure (veraPDF wrong password): ... (on all 3 attempts)`. A case is never skipped for this. Other witness failures
are not retried.

## Runs on a leased Linux node

Full sweeps run on a leased machine. `tools/node/run-go.sh` and `tools/node/run-csharp.sh` build one adapter and run `bin/kit run --adapter ...`
with the arguments they are given, from the job's workspace root, with every path relative to it: caches under `.cache`, results under
`out-node` (`KIT_OUT` overrides). They write nothing outside the workspace.

- **Go.** Go and the library's modules come from the node's toolchain and the public module proxy (the library requires only
  `recursiveai.org/go/onefont`, so no other checkout is needed). The adapter's `build.sh` writes the `go.work` joining the adapter, the
  library and its `fonts` module, with a `replace` line for the fonts module's `onepdf v0.0.0` requirement (without it the workspace
  fails with `unrecognized import path`).
- **C#.** .NET 10 at `~/dotnet10`; the NuGet cache is `.cache/nuget`; `RecursiveAI.OnePdf*` come from nuget.org at the exact version in
  `adapters/onepdf-csharp/Versions.props`, restored locked to `packages.lock.json`.
- **Witness tools.** `KIT_TOOLS=1` runs `tools/fetch-tools.sh` first (qpdf, veraPDF, pypdfium2; a Java runtime must be on the PATH for
  veraPDF). Without it the suites that read output through qpdf fail with `witness: qpdf is not installed`.

The library and the kit sit in two node workspaces, which a node names after the synced path and keeps side by side. Sync the library's
checkout first, then run from the kit's workspace; the script finds the sibling workspace by name (or `ONEPDF_GO`, a path relative to the
workspace):

```
node_job sync   path=<onepdf-go checkout>        # workspace recursive-ai-oss__onepdf__go__onepdf-go
node_job run    path=<kit checkout>   cmd='KIT_TOOLS=1 tools/node/run-go.sh --suite syntax --suite layout'
node_job run    path=<kit checkout>   cmd='KIT_TOOLS=1 tools/node/run-csharp.sh --suite syntax --suite layout'
node_job pull   paths=[out-node/results/onepdf-go.md, ...]      # no dest: it lands at the same relative place
```

A run of the `interpret` shading cases on the C# adapter peaks near 2.4 GiB in the adapter process (`dotnet`) and 1.4 GiB in the runner
(`python3`), so a limit under about 4 GiB kills the run; the runner's share is the display-list answers it holds while judging.
