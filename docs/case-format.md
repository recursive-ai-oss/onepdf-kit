# Case format

A suite is a directory under `suites/`. A case is a directory anywhere below it holding `case.json` and
the files it names.

```json
{
 "id": "own:syntax/xref-stream/w-1-2-1",
 "suite": "syntax",
 "origin": "own",
 "refs": ["ISO 32000-2 7.5.8 (cross-reference streams)"],
 "tags": ["feature:xref.stream"],
 "requires": ["dump"],
 "provenance": {"generator": "tools/gen", "witness": "qpdf 12.3.2 ..."},
 "operation": {"type": "dump", "input": {"file": "input.pdf"}, "args": {"probe": [1, 9]}},
 "expect": {"status": "ok", "...": "see the suite's page"}
}
```

- `id` is stable and path-shaped: `<source>:<path>`, such as `own:syntax/xref-stream/w-1-2-1`
  or `verapdf:ISO 32000-1/6-2-3-2-t01-fail-b`. Ids are unique across the
  repository, and a feature-map row can cite them with `*` (docs/coverage.md).
- `suite` is the directory under `suites/` the case lives in.
- `origin`: `spec` (written from a clause of a standard), `reference` (recorded from a pinned reference
  tool), `collection` (a vendored public conformance collection, its expectations from the standard or a
  reference), `bug` (a regression found in a library), `fuzz` (from a fuzz corpus), `own` (generated or
  authored here).
- `refs` names the source of the expectation: a specification clause, a file, a reference tool. Required.
- `provenance` says how the expectation was made: the reference tool and its version, the generator, the
  collection and its release, `source` (where a vendored input came from, with its licence). Required.
- `tags`: `feature:<row id>` for every row of `docs/coverage.md` whose case patterns match the id. The
  recorders write them from the map; `bin/kit features` fails when tags and patterns disagree.
- `requires`: capabilities beyond the operation's name (`dump:revisions`). A case the adapter does not declare is
  `unsupported`, not failed.
- `isolate` (optional, default false): when true the runner serves this case from a fresh adapter process, which
  it closes afterwards, so what earlier requests did to process-wide state (a codec registry, a cache) cannot
  change the answer. Use it for a case whose result depends on that state; the other cases keep sharing one
  process. Adapters need do nothing: the request is the same.
- `operation` and `expect` are defined by the suite (docs/suite-*.md).

## Files

Inputs and expected outputs are files the runner reads in binary. No editor, formatter, optimiser or
re-encoder touches them, and no colour conversion happens on the path except the one a case asks for. No
file is over 1 MB: a big input (huge dimensions, a decompression bomb, thousands of frames) is generated
deterministically from a small recipe the case carries.

A file reference is one of:

- `{"file": "name"}`: relative to the case directory. `..` is allowed, so a case can use a file beside its
  siblings, but never a path out of the kit.
- `{"path": "suites/syntax/seed/some-file/input.pdf"}`: relative to the kit's root, for a vendored file
  shared by several cases.

## How input travels

The case names files; the runner reads them and sends **base64 inside the request line** (docs/adapter-protocol.md).
Adapters never receive a path. A case with several inputs names them under `operation.inputs`
(`{"second": {"file": "b.pdf"}}`) and the request carries `inputs: {"second": "<base64>"}`; the primary one stays in `input`.

## Where cases live

A case directory sits under `suites/<suite>/<origin>/...`. `own` cases are written by `tools/gen/build.py`, which is
the only thing that edits them (`build.py --check` reports 0 differ when the committed files are what the generator
makes). `seed` cases lift a vendored file under `suites/<suite>/seed/` and say in `provenance.source` where it came
from; their licence is in `SOURCE.md`. A case never generates anything at run time.

## Tolerances and bounds

Tolerances live in docs/tolerance.md, once per suite. A case may state a tighter bound of its own in its
`expect`; it never states a looser one.
