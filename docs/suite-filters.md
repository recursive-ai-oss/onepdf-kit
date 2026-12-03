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
| `ccitt-g4/`, `ccitt-g3-1d/`, `ccitt-g3-mixed/`, `ccitt-options/` | CCITTFax: every 2-D mode (pass, horizontal, V0, VR1-3, VL1-3), every white and black terminating, make-up and extended make-up code, `/K` below, at and above 0, `/Columns` 8 to 2624 and the default 1728, `/Rows`, `/BlackIs1`, `/EncodedByteAlign`, `/EndOfLine`, `/EndOfBlock`, `/DamagedRowsBeforeError`, data without EOFB or RTC, the uncompressed-mode extension |
| `parms/abbreviated-*`, `parms/dp-*`, `parms/external-*` | each abbreviated name (AHx, A85, LZW, Fl, RL, CCF, DCT) alone, in an array, in a chain and mixed with full names; `/DP` in a stream dictionary ignored (it is an inline-image key) and `/DecodeParms` winning over it; an external file's `/FFilter` and `/FDecodeParms` changing nothing in a stream that is read as empty |
| `crypt/` | the `Identity` Crypt filter alone and in a chain on an unencrypted file |
| `image/` | DCT, JPX and JBIG2 data is left undecoded and named by `undecoded_filter`, alone and after Flate, LZW, ASCIIHex |

Feature rows: `filters.flate`, `filters.lzw`, `filters.asciihex`, `filters.ascii85`, `filters.runlength`,
`filters.predictor.png`, `filters.predictor.tiff`, `filters.parms`, `filters.chain`, `filters.image`, `cos.stream.read`.

CCITT pictures are decoded by pdfium (a page showing the image at one pixel per sample) and by libtiff (Pillow 11.3.0's
copy, in a TIFF wrapper, where libtiff has the mode) and must equal the generator's picture exactly; `build.py --witness`
reports 0 differ. Damaged and extension cases judge only the rows before the damage (`decoded_prefix`).

Where qpdf disagrees: it does not skip NUL and form feed between ASCIIHex digits, keeps decoding RunLength after the 128
end marker, and applies only the first `/DecodeParms` entry of an array whose first entry is an empty dictionary.
ISO 32000-2 7.2.3 and 7.4.5 decide those cases; they are marked unwitnessed in the generator.

## Not covered

- Pictures whose width is not a multiple of 8 (the value of the padding bits is not specified).
- What a decoder returns after damage beyond the rows before it, and `/DamagedRowsBeforeError` with damaged data beyond that prefix.
- Damaged filter data (a missing or wrong Adler-32, truncation keeping what decoded, bad ASCII85 characters, damaged CCITT rows under `/DamagedRowsBeforeError`): `repair.filters`. The CCITT cases with a damaged row that already stand here are extra evidence for the options row.
- Decompression limits: `safety`. Encrypted data and the named-handler Crypt filter: `decrypt`.
- Abbreviated names and `/DP` in the inline images of a content stream: `interpret`.
- Real image data in DCT, JPX, JBIG2 (placeholder bytes only).
