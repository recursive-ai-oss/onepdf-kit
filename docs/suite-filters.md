# Suite `filters`

Stream decoding (ISO 32000-2 7.4). Every case is one stream, in a small PDF, whose plain bytes the generator holds and
whose stored form it made with its own encoder written from the clause (`tools/gen/enc.py`; `lzw_decode` there checks
the LZW encoder against itself in the generator's tests). qpdf 12.3.2 reads the stored and decoded bytes as the
witness; the cases it disagrees with are named below. Operation `dump` with `probe: [5, 5]`: the stream object's
dictionary, stored digest, decoded digest, filter names and undecoded filter (docs/canonical-json.md).

| Group (`own:filters/...`) | Judges |
|---|---|
| `flate/` | stored, fixed and dynamic blocks, five strategies and windows, flushes, empty, one byte, 100 KB |
| `lzw/` | code widths 9 to 12 at `/EarlyChange` 0 and 1 around each width change, table reset, empty, runs, noise, default early change |
| `asciihex/`, `ascii85/`, `runlength/` | case, white space, wrapped lines, odd digit count, empty, `z`, groups of 1 to 4 bytes, the largest group, data after the end marker, 128-byte literal and repeat runs |
| `predictor-png/` | predictors 10 to 15; every row filter type (the `15` cases cycle None, Sub, Up, Average, Paeth per row); 1 to 4 colours at 1, 2, 4, 8, 16 bits; widths 1, 2, 7, 16, 100; Flate and LZW carriers |
| `predictor-tiff/` | predictor 2 at 1 to 4 colours and 1, 2, 4, 8, 16 bits |
| `parms/`, `chain/` | `/DecodeParms` as dictionary, array aligned with the filters, null entries, indirect; filter arrays of one to three filters; no filter; empty array |
| `crypt/` | the `Identity` Crypt filter alone and in a chain on an unencrypted file |
| `image/` | DCT, JPX and JBIG2 data is left undecoded and named by `undecoded_filter`, alone and after Flate, LZW, ASCIIHex |

Feature rows: `filters.flate`, `filters.lzw`, `filters.asciihex`, `filters.ascii85`, `filters.runlength`,
`filters.predictor.png`, `filters.predictor.tiff`, `filters.parms`, `filters.chain`, `filters.image`, `cos.stream.read`.

Where the witness disagrees: qpdf does not skip NUL and form feed between ASCIIHex digits, keeps decoding RunLength after
the 128 end marker, and applies only the first `/DecodeParms` entry of an array whose first entry is an empty
dictionary. ISO 32000-2 7.2.3 and 7.4.5 decide those three cases; they are marked as unwitnessed in the generator.

## Not covered

- CCITTFax (`/K`, `/Columns`, `/Rows`, `/BlackIs1`, `/EncodedByteAlign`, `/EndOfLine`, `/EndOfBlock`,
  `/DamagedRowsBeforeError`): the encoder is in `tools/gen/ccitt.py` and the cases are not written yet, so
  `filters.ccitt.*` stay unmapped. A pdfium render is the planned second witness.
- Damaged filter data (a missing or wrong Adler-32, truncation keeping what decoded, bad ASCII85 characters): `repair`.
- Decompression limits (`MaxDecodedStreamBytes`, expansion ratio): `safety`.
- Filters with encrypted data and the named-handler Crypt filter, metadata streams left clear: `decrypt`.
- The abbreviated filter names and `/DP` of inline images, `/F` external-file filters, `IsExternal` (`cos.stream.external`).
- Real image data in DCT, JPX, JBIG2 (the cases use placeholder bytes; `interpret` decodes images).
