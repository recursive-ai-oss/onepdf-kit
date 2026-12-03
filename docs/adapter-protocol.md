# Adapter protocol

An adapter connects one library, in any language, to the kit. It is a small program that speaks JSON Lines on
standard input and output: one JSON object per line, UTF-8, no pretty printing. Standard error is kept in
`out/results/<adapter>.stderr.log` and otherwise ignored. One process serves a run, so start-up cost is paid
once. This is protocol 2.

The kit sends requests and judges answers. The adapter never sees an expectation and never compares
anything, so every library is judged by the same code.

## Manifest

`adapters/<name>/adapter.json`:

```json
{
  "format": "onepdf-kit-adapter/1",
  "name": "onepdf-csharp",
  "language": "csharp",
  "build": ["./build.sh"],
  "command": ["./run.sh"],
  "requires_env": [],
  "timeout_seconds": 60,
  "memory_limit_mb": 4096,
  "deviations": "deviations.json"
}
```

- `build` (optional) runs once in the adapter's directory before the run.
- `command` starts the adapter, in the adapter's directory.
- `timeout_seconds` is the time allowed for one request. An adapter that does not answer in time is killed,
  the request counts as a crash, and a fresh process serves the next one.
- A case that sets `isolate` (docs/case-format.md) is served by a second adapter process the runner starts for it
  alone (hello, one run, bye); the main process never sees the request. The message shapes do not change.
- `memory_limit_mb` (optional, POSIX) caps the adapter's address space. A managed runtime that reserves a
  large address space needs a cgroup limit instead; leave the key out then and set the limit around the run.
- `deviations` names the list of known deviations (see below).
- `requires_env` (optional) lists environment variables that must be set and non-empty, for a library the
  kit cannot fetch itself. When one is missing the adapter is *unavailable*: `bin/kit run` prints
  `SKIPPED, not available: ...` and succeeds.

The library under test is pinned to an exact version or revision (the C# adapter: all five `RecursiveAI.OnePdf*` packages at one version in `Versions.props`, restore locked by `packages.lock.json`; a Go adapter names a checkout through `requires_env`) in the adapter's own project and lock
file. The adapter reports it in its hello. It uses the library's public API only.

## Messages

Kit to adapter:

```json
{"type": "hello", "protocol": 2}
{"type": "run", "id": "own:syntax/header/version-1.7", "op": "dump", "input": "<base64>", "args": {}}
{"type": "bye"}
```

A `run` request has:

| Field | Meaning |
|---|---|
| `id` | the case id, echoed in the response |
| `op` | the operation (`dump` (docs/canonical-json.md), and the operations of later suites) |
| `input` | base64 of the case's primary binary input; `""` when the operation takes none |
| `inputs` | for an operation with more inputs, an object of name to base64 (docs/case-format.md) |
| `args` | the operation's argument object, defined on the suite's page |

Input always travels as base64 inside the line, whatever its size, so an adapter needs no access to the
kit's files. A large input is one long line: read lines whole.

Adapter to kit, first line:

```json
{"type": "hello", "protocol": 2, "name": "onepdf-csharp", "version": "1.25.2", "language": "csharp",
 "capabilities": ["dump", "dump:revisions"]}
```

then one response per `run`, with the same `id`:

| `status` | Fields |
|---|---|
| `ok` | the operation's fields (the suite's page) |
| `error` | `error`: `{"category", "message"}`. The library refused the input. Categories: `format`, `limit`, `password`, `encryption`, `other` (docs/canonical-json.md) |
| `unsupported` | `reason`: a short sentence. The adapter declines this case: the library has no way to take the input or option |
| `crash` | `detail`: a short sentence. The library failed with an exception outside its own error types. A defect in the library; the case fails and the adapter keeps serving |

An adapter answers every request and never exits on its own. It treats any input as hostile: a crash, a hang
or an unparseable line fails that request only.

## Capabilities and `requires`

The hello lists the operations the adapter implements and, for each, the formats or features it takes as
`<op>:<name>` (`dump:revisions`). A case needs its operation and every entry of its `requires`. If
the adapter does not declare them the case is not sent and is reported `unsupported`, which is neither a pass
nor a failure. Declaring a capability is a claim: every case needing it is then judged.

## Writing an adapter

One file per operation, found by the adapter's own registry or reflection, so a new operation is a new file
and no shared file changes: the C# adapter finds every class implementing `IOperation`; a Go adapter keeps a
registry that each `op_<name>.go` fills from `init`. The host (`Program.cs`, `main.go`) only reads lines,
dispatches on `op`, writes the answer and builds the hello from the registered operations.

## Deviations

`deviations.json` lists the cases the library is known to fail:

```json
{"format": "onepdf-kit-deviations/1", "entries": [
 {"case": "own:syntax/number/integers", "suite": "syntax", "category": "library-bug", "reason": "what the library does"}
]}
```

- `category` is `library-bug` (the library differs from the standard or the reference) or `intended` (a
  deliberate choice that the library's public documentation states). No other value exists. `intended` is
  only for behaviour the documentation states, and the reason says where.
- `reason` describes the library: what it does instead.
- The kit writes the file in one canonical layout: entries sorted by suite then case id, one entry per line,
  a comma leading every line but the first, so adding an entry changes no other line. Two branches that each
  add entries merge as the union of their entries followed by `bin/kit deviations --adapter <name>`, which
  rewrites the file. A kit test fails when a file is not canonical.
  `bin/kit deviations --adapter <name> --from-results out/results/<name>.json --category <c> --reason <text>`
  also records every failure of that run (`--reason-from-detail` uses each failure's own detail), and drops
  stale entries.

A failing case with an entry is a `deviation`. An entry whose case passes, is unsupported, or no longer
exists (in a full run) is `stale`, and a stale entry fails the run, so the list stays true.
