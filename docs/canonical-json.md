# Canonical JSON: the object dump

`dump` is the operation every adapter implements first. It opens the PDF the request carries and reports what the
library reads, in one form, so a generated file's truth, a qpdf reading and a library's answer are all compared by the
same code (`tools/onepdf_kit/canon.py`).

## Request

`input`: the file. `args`:

| Arg | Meaning |
|---|---|
| `probe` | `[first, last]`: the object numbers to look up, inclusive. The adapter reports every one that exists |
| `revisions` | `true`: also report every revision, with the objects as of that revision |
| `open.strict`, `open.password` | the library's strict mode and password, where the case needs them |

## Answer

```json
{"status": "ok", "version": "1.7", "encrypted": false,
 "trailer": {"Size": 6, "Root": {"ref": [1, 0]}},
 "objects": [{"number": 1, "generation": 0, "offset": 15, "container": -1, "value": {"dict": {"Type": {"name": "Catalog"}}}}],
 "revisions": [{"index": 0, "xref_offset": 292, "xref_stream": false, "end_offset": 482, "page_count": 1,
                "trailer": {}, "objects": []}]}
```

- `version`: the header version (`1.7`), `null` when there is none. `trailer`: the newest trailer's entries as a
  dictionary body (`Size`, `Root`, `Info`, `ID`, `Prev`, `XRefStm` are the ones judged).
- `objects`: one entry per existing, non-null object in the probe range, by number. `generation` is the one in the
  object's header; `offset` is the byte offset of the `n g obj` header (-1 when compressed); `container` is the object
  stream's number (-1 when not compressed). A free, missing or null object is left out.
- `revisions`: oldest first, one per cross-reference section the library counts. `end_offset` is the offset past the
  revision's last `%%EOF` (docs/tolerance.md).

## Values

| PDF | JSON |
|---|---|
| null | `null` (a dictionary entry with a null value is left out) |
| boolean | `true`, `false` |
| integer | a JSON integer |
| real | `{"real": 1.5}` |
| string | `{"string": "<lower-case hex of the bytes>"}`; bytes after escape and hexadecimal decoding, never text |
| name | `{"name": "A#20B"}`: the name's bytes with every byte outside 0x21-0x7E, every delimiter and `#` written `#XX` (upper-case hex); a library that holds a string gives the bytes of its UTF-8 |
| array | a JSON array |
| dictionary | `{"dict": {"Key": value}}`, keys written as names (same escaping), unordered |
| reference | `{"ref": [number, generation]}` |
| stream | `{"stream": {"dict": {...}, "raw": {"length", "sha256"}, "decoded": {"length", "sha256"} or {"error": "limit"\|"format"}, "filters": ["FlateDecode"], "undecoded_filter": "DCTDecode"}}` |

`raw` is the stored bytes (still filtered, after decryption). `decoded` is what the library's decoding of the stream
yields, stopping before an image codec it does not decode (`undecoded_filter` names that filter; `filters` lists the
filter names in the order the file applies them, abbreviations expanded). An adapter may add `data` (base64) to a
`decoded` or `raw` entry of 4096 bytes or fewer to make a failure readable; the judge reads it only for a hint.

## Not covered by the object dump

Page content, fonts, encryption internals, and anything a later suite defines (display lists: onepdf-csharp
`docs/display-list-format.md`; extraction: `docs/extraction-json.md`; both are the kit's comparison formats for the
`interpret` and `extract` suites).
