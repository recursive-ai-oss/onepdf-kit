# Result format

`bin/kit run` writes `$KIT_OUT/results/<adapter>.json` (default `out/results/`), a Markdown report beside it and the
adapter's standard error in `<adapter>.stderr.log`. The JSON is `onepdf-kit-results/1`:

```json
{
  "format": "onepdf-kit-results/1",
  "adapter": {"name": "onepdf-csharp", "version": "1.26.1", "language": "csharp", "capabilities": ["dump", "dump:revisions"]},
  "suites": ["filters", "syntax"],
  "started": "2026-12-03T12:00:00Z",
  "seconds": 41.0,
  "counts": {"syntax": {"pass": 106, "deviation": 1}},
  "features": {"xref.stream": {"pass": 33}},
  "cases": [{"id": "...", "suite": "syntax", "op": "dump", "status": "deviation", "category": "library-bug", "reason": "...", "detail": "..."}],
  "unsupported": [{"suite": "syntax", "op": "dump", "reason": "...", "count": 2, "cases": ["..."]}]
}
```

- Statuses of a case: `pass`; `fail` (a difference no deviation explains, or a crash); `deviation` (a failure or a
  declined case the adapter's `deviations.json` records); `unsupported` (the adapter lacks the operation or a
  capability the case `requires`, or declined it, and nothing records it); `stale` (a deviation entry whose case
  passes, or that names no case in a full run).
- `cases` lists every case that is not a pass. A passing case appears only in the counts. `features` counts
  statuses per `feature:<row>` tag, which `bin/kit features --results FILE` reads.
- `witness_retries` lists the cases that were run again because veraPDF refused an AES-256 output as a wrong password (`id`, `attempts`,
  `outcome`); see `running.md`.
- A run exits non-zero when any case is `fail` or `stale`, or any case is `unsupported` without a deviation:
  declining a case is a result the adapter's list must own, like a failure.
- `bin/kit parity --adapter A --against B` lists the cases B passes that A does not, minus A's recorded
  deviations, and exits non-zero when any remains.
- A request that times out, whose process exits, or whose answer is not one JSON object with the request's `id` and a
  `status`, is a `crash` of that case only; the adapter process is replaced for the next request.

## Error categories

An answer of status `error` carries a category the judge compares: `format` (the data is not a PDF, or damage could
not be repaired), `limit` (a bound was exceeded before the work), `password` (a password is needed or wrong),
`encryption` (an unsupported or damaged security handler), `other` (any other refusal the library reports with its
own error type). An exception that is not the library's own error type is a `crash`, never an `error`.
