# Suite `safety`

Hostile input with a time and memory bound. Two kinds of case live here:

- `own:safety/limits/...`: one small file per documented bound of `PdfLimits`, at the limit and past it, judged by content
  (`docs/suite-limits.md`, operation `inspect`).
- the survival cases of this page (operation `survive`): a file built or damaged to stress one path of the read pipeline,
  with no expected content. A library passes when, within the case's bounds, it opens the file and reads everything the
  public API offers without trouble, or refuses it with an error category the case allows.

## The operation

`survive` takes the file as `input` and `args` (`password`, `max_pages` default 100). The adapter runs the whole read path
the library offers and answers with counts only:

1. open the file (a refusal is the answer `error`);
2. document-level views: information dictionary, metadata packet, outline, page labels, named destinations, embedded file
   listing (including the name tree walk), JavaScript listing, optional content groups, viewer preferences, structure tree;
3. for each of the first `max_pages` pages: boxes, rotation, label, annotations and links; text extraction with default
   options; interpretation into a recording device (display list) with default options;
4. form fields (full name, value, values, default value) and the signature report (`VerifySignatures` with default options).

```json
{"status": "ok", "pages": 3, "pages_run": 3, "text_chars": 120, "display_items": 40, "annotations": 2,
 "form_fields": 1, "signatures": 0, "nodes": 6, "max_page_ms": 12.5, "errors": {"limit": 1}}
```

`errors` counts the steps that failed with one of the library's own error types, by category (`format`, `limit`, `password`,
`encryption`, `other`); the walk goes on after a failed step so one bad page does not hide the next. Any exception outside
the library's own types ends the request as a `crash` (a defect in the library). Walks over data the library may return as a
graph (outline, structure tree, name trees) use an explicit stack and a node cap in the adapter, so a cyclic answer cannot
run the adapter away. `max_page_ms` is the longest time any one page took (steps 3), measured by the adapter; every other bound
is measured by the kit.

## The judgement

```json
{"operation": {"type": "survive", "input": {"file": "input.pdf"}, "args": {"password": "x"},
               "limits": {"time_ms": 30000, "memory_mb": 1024}},
 "expect": {"survive": {"errors": ["format", "limit"], "page_errors": ["format", "limit"], "ok": true, "pages_min": 3, "page_ms": 10000}}}
```

A case passes when all of these hold:

| Check | Bound |
|---|---|
| time | the request takes at most `limits.time_ms` (default 30,000) by the kit's clock |
| memory | the adapter process's peak resident set is at most `limits.memory_mb` (default 1,024: the family's 1 GiB per file) |
| page time | `max_page_ms` is at most `expect.survive.page_ms` (default 10,000: no page over 10 s) |
| shape | every count is a non-negative integer, `pages_run <= pages`, `errors` is an object of known categories |
| refusal | an `error` answer has a category in `errors` (default `format`, `limit`) |
| step failures | every key of `errors` is in `page_errors` (default: the same list as `errors`) |
| `ok` | `true`: the file must open (a refusal fails); `false`: only a refusal is acceptable; absent: either |
| `pages_min` | at least that many pages are found (controls: an undamaged file must show all its pages) |

A `crash`, a hang, an exit of the adapter, an unparseable answer, an `unsupported` answer (unless the adapter's deviations list
records it), more time or memory than the bounds, or a category the case does not allow fails the case. Allowed categories
follow the library's documentation (malformed input is `format`, a bound is `limit`, a password or encryption problem on an
encrypted file is `password` or `encryption`), never what a library answers.

## How the kit runs it

- Every case is `isolate: true` in effect: the operation's `execute` starts a **fresh adapter process** for each request, so
  one case's memory is never charged to the next and a library that corrupts process-wide state cannot hide it.
- The kit measures the wall time around the request. The hard stop is `time_ms` plus five seconds, or the manifest's
  `timeout_seconds` when that is shorter; the process is killed there.
- On Linux the kit samples the adapter's resident set from `/proc/<pid>/statm` every 10 ms, reads the kernel's high-water mark
  (`VmHWM`) at the end, fails the case above `memory_mb`, and kills the process group above 1.5 times `memory_mb` so that a
  bloating library cannot take the host with it (the case then fails, and its true peak is at least that). Where `/proc` does
  not exist (macOS, Windows) memory is not measured and only the time bounds apply.
- Every isolated request is recorded in the results file under `measurements` (id, seconds, peak MiB, answer, `max_page_ms`),
  and the Markdown report lists how the answers split and the ten slowest and heaviest cases.
- Local runs: a case can use up to 1.5 GiB before it is stopped, so run the group on a machine with that to spare. A full
  sweep is about 970 requests and takes a few minutes when split into groups (`--filter safety/<group>/` once per group,
  one `KIT_OUT` each).

## Cases (`own:safety/<group>/...`)

Files are small by construction (none over 1 MiB): bombs are Flate or run-length data that expands on read, repeated
structure is compressed in an object stream, and the mutated files are committed as data. `provenance.attack` of each case
says what it does, including the seed and the byte positions of every mutation.

| Group | What |
|---|---|
| `cycles/` | a reference cycle or fan-out in every place a document can refer to itself: page tree (self kid, two-node loop, `/Parent` loop with inheritance, one page listed 20,000 times, 2^23 leaves from 24 objects, `/Count` 2^31-1 and negative), indirect objects that are references to themselves, annotations (`/Parent`, `/Popup`, `/Dest`, appearance form that draws itself), form fields (parent and kids loop, 2000 levels each listing the next twice), outlines (self `/First`, `/Next`, `/Prev`, sibling and parent-child rings, 300 deep), name trees and old-style destinations, embedded file specifications, page-label trees, structure tree (self kid, role-map loops, parent-tree loop, 2000 doubling levels, MCIDs out of range), forms drawing each other and doubling 30 levels, tiling patterns (self paint, step 0, step 1e-9, 10^9 cell), Type 3 glyphs that show their own font or draw a form that shows it, soft masks that paint under themselves, images that are their own mask, composite fonts that are their own descendant, CMaps that use themselves, colour spaces and functions that contain themselves, optional content loops, `/Prev` chains (self, ring of two, 3000 long), object streams (inside themselves, inside each other, `/Extends` rings, 2^31 members, indices past the members) |
| `depth/` | nesting that must not follow input depth: arrays, dictionaries and strings 120,000 deep in a catalog entry, in the catalog itself, and never closed; `q`, `Q`, `BMC`, `BDC`, `EMC`, `BT`, `BX` and inline array and dictionary operands in the millions; ten million operators; two million fills; one path of a million segments; inline images without an end; page tree, outline, structure tree, name tree, array and reference chains 40,000 deep; 3000 forms deep; an 80,000-run `/W` array and 20,000 CMap sections |
| `counts/` | declared sizes that exceed the data: `/Size`, cross-reference subsections, `startxref`, `/Length` at 2^63 and 2^32 and negative and self-referential, extreme page boxes and `/Rotate`, font character ranges, `/Differences`, images 2^31 square and 1e5 square at 16 bits CMYK, Indexed `hival` 2^31, ICC profiles with 2^31 components and 4 billion tags, 15,000 objects (also with a damaged cross-reference), a dictionary of 30,000 keys and one with a repeated key 150,000 times, a 250,000-number array, 300,000 string escapes, bad hexadecimal and name escapes |
| `numbers/` | extreme and invalid numbers in content: 1e38 coordinates, 400-digit numbers, `--`, matrices that overflow or are singular, dash arrays of 1e-9 on a 1e9 line and of 100,000 entries, 1e30 line widths and flatness, a million clips, font size 1e9, render mode 99, `TJ` adjustments of 1e30, colour components of 1e30, a radial shading with 1e30 radii |
| `quadratic/` | input that makes a naive implementation quadratic: 300,000 glyphs at one point, 60,000 scattered words, 200,000 one-letter lines, a five-million-character run, one word drawn 100,000 times, mixed directions, 30,000 full-page highlights, 40,000 fields with one name, 300,000 draws of one form, 200,000 draws of a megapixel image |
| `bombs/` | decompression bombs per filter and per place a stream is read (content, image, XMP, ToUnicode and font file, embedded file, object stream, cross-reference stream), layered Flate (3 and 41 layers), a Flate array of 60,000 names, 20,000 ASCIIHex filters with parameter dictionaries, LZW (12 MiB, inside Flate, Flate inside LZW), run-length (43 MiB in 700 KB, 1 GiB under Flate, counts past the data), ASCII85 `z` runs and groups past 2^32, ASCIIHex with non-digits |
| `filters/` | predictor parameters: `/Columns` 2^31-1 and 2^30 with 8 components at 16 bits, `/Columns` 0, negative parameters, 5 and 32 bits per component, `/Predictor` 99, wrong parameter types, one-byte rows over 300 MiB, every row tag |
| `images/` | malformed images per codec: JPEG (the controls; cuts; frame 65,535 square; height 0; 255 components; sampling 0; 50,000 zero-length segments; 100,000 extra scans; restart markers; Huffman and quantisation tables; arithmetic, lossless and 12-bit frames; dictionary dimensions that disagree), JPEG 2000 (2^32-1 images, one-pixel tiles over 3.6 billion tiles, 16,384 components, empty boxes, 40,000 boxes, boxes nested 3000 deep, extended length 2^64-1), JBIG2 (pages 2^32-1, regions and symbol counts of 2^32-1, segments that refer to themselves, 100,000 segments, referred-to counts of 2^29, globals that are the stream, random bytes), CCITT (2^31 and 10^6 columns and rows, `/K` positive and 2^31-1, all-zero and all-one data, uncompressed-mode floods, wrong types), inline images (100,000 square, a Flate bomb, 20,000 repeated keys) |
| `functions/` | sampled functions with 2^32 samples, eight inputs of 1000, 3 and negative bits per sample, short data, inverted domains; exponential functions with `/N` 1e30, negative bases and 100,000-component vectors; stitching functions with 5000 sub-functions, unsorted bounds, none, 5000 deep; calculator functions with division by zero, `roll` and `copy` and `index` with counts of 10^9, 3 million `dup`, 200,000 open braces, `if` without operands, shifts by 2^31, no braces, 10 million operations |
| `shadings/` | axial and radial geometry at zero length, 1e30, negative radii; function-based shadings with a singular and a tiny matrix; mesh types 4-7 over random data, 32-bit coordinates over 1e30, edge flags without a previous triangle, a 250,000-vertex fan, odd and zero bit sizes, `/VerticesPerRow` 2^31-1, 1 and 0, 20,000 degenerate patches, `/Decode` of zeros and too short; shading patterns with extreme matrices and their own shading |
| `fonts/` | the committed TrueType, OpenType-CFF, bare CFF and Type 1 test fonts unchanged, cut at four fractions, one byte short, with eight bits flipped (ten seeds) and with 16 bytes set to 0xFF (three seeds); TrueType with 65,535 tables, every table's length 2^32-1 and offset past the end, `maxp` counts of 65,535, `unitsPerEm` 0, composite glyphs that use themselves or have 60,000 components, 32,767 contours, `cmap` formats 2, 4, 6, 12, 13 with counts and offsets that lie, `name`, `post` and `OS/2` damage, a CIDToGIDMap of 0xFFFF; CFF built here with every header, INDEX, DICT and charstring field lying (subroutines that call themselves, chains 200 deep, doubling 40 deep, 60,000 numbers on the stack, `roll`, `index`, `put`, `get`, `blend`, `hintmask`, `seac`-style `endchar`, flex); Type 1 built here (subroutine loops and chains, `div` by zero, `callothersubr` with huge counts, flex never finished, `seac` loops, `lenIV` -1 and 10^6, `/Subrs` and `/CharStrings` counts of 2^31-1, `RD` lengths 2^31-1 and -5, an eexec section cut or undecryptable, 20,000 encoding lines, a 300,000-character name, procedures 100,000 deep, PFB segments of length 2^32-1); character-code maps (18 shapes, each as a Type 0 `/Encoding` and as a `/ToUnicode`: four-byte code spaces over the whole range, 1000 full-range `cidrange`s, array destinations of 70,000, lone surrogates, 100,000 code space ranges, counts of 2^31-1, binary data) |
| `truncated/`, `flipped/` | a three-page file with text, an image, a form field, a link, an outline, page labels, a pattern, a shading, an embedded TrueType font with a `/ToUnicode` map, metadata and a structure tree, once with a cross-reference table and once with object streams and a cross-reference stream: the whole file (controls: all three pages found), cut at 44 offsets, with 12 bits flipped (30 seeds each), 8 zero blocks, 6 deleted blocks, 4 duplicated blocks, structure keywords in the page type, 300 KB of junk in front, a second copy behind, every offset wrong |
| `encrypted/`, `encrypt/` | RC4-40, RC4-128, AES-128 and AES-256 files of the `decrypt` suite (empty user password) cut at seven offsets and with eight bits flipped (ten seeds, half of them near the encryption dictionary); encryption dictionaries with short and 2000-byte `/O` `/U` `/OE` `/UE` `/Perms`, `/Length` 2^31-1, -128, 7 and 1000, revisions 99, crypt filters with unknown methods and lengths 2^31-1, filters never defined, loops, `/P` as a string and 1e30, an unknown handler with 1000 recipients, `/EncryptMetadata` 99, an encryption dictionary that is a stream, array, missing object or the catalog, no `/ID`, a 400 KB `/ID`, a password for an unencrypted file, a 900,000-character password, a password of noncharacters |
| `signatures/` | `/Contents` empty, zero-filled, random, a valid-shaped SignedData and cuts of it; DER lengths of 2^32-1 and eight length bytes, 100,000 nested indefinite-length and 50,000 nested definite-length sequences, a SET of 150,000 integers, 20,000 signer infos, an object identifier of 5000 continuation bytes and one never ended, a 4000-byte INTEGER, digest algorithms with 3 KB parameters, 500 KB of encapsulated content, certificates with 5000 extensions, 4000 garbage entries, an issuer of 4000 relative names, a timestamp attribute holding 200 SignedData, 20,000 signed attributes; `/ByteRange` odd, negative, past the end, 2^63, overlapping, out of order, empty, 100,000 numbers, wrong types, 1e30; signature dictionaries that refer to themselves, DocMDP level 99, an unknown sub-filter, the legacy sub-filter over garbage, 300 fields sharing one value, a seed value dictionary of nonsense |
| `seed:safety/repros/` | the 28 minimised files that once crashed or hung the C# reader (`SOURCE.md`) |

## Seeds, recording and checking

`python3 tools/gen/build.py --suite safety --write` writes every `own` case (`--check` rebuilds in memory and reports 0 differ);
`python3 tools/record/safety_repros.py --source <onepdf-csharp testdata> --write` writes the `seed` cases. Both are
deterministic: every mutation uses a seeded generator and the case records the seed.

## Corpus sweeps

`tools/fetch-corpus.sh` fetches archives of GovDocs1 and of the SafeDocs PDF corpus into the cache for sweeps with a gate run.
Those files are never committed. A sweep wants the same bounds as this suite (a page over 10 s and a file over 1 GiB are
failures); the survival operation takes the bytes like any other case.

## Not covered

- Files over 1 MiB: a decompression bomb past the default 256 MiB limit and beyond is built small, but a case whose point is a
  large *file* (a 100 MB cross-reference table, a million-page document with real content) is not in the repository. The
  sweeps over real corpora take that role.
- Memory beyond the kit's sampling: on macOS and Windows the kit does not measure memory, so only the time bounds hold.
- Total allocation (as opposed to peak resident memory) is not measured.
- Concurrency: the cases read one document on one thread. Parallel reads of one document are a property of the library
  that no case here judges.
- Cases for write paths (saving a hostile document, merging, redacting, converting): they belong to the suites of those
  operations, which run their own hostile inputs.
- The signature report is read with default options: no trust anchors, no revocation data, no timestamp policy; a hostile
  certificate chain is judged only as far as the default options reach.
- Exact error categories: a case accepts any category in its allowed list; whether one malformed file is `format` or `limit`
  is not judged.
