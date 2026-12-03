# Suite `decrypt`

Plaintext documents encrypted by the kit's own standard security handler (`tools/gen/crypto.py`, written from ISO 32000-2 7.6:
Algorithms 1 to 6, 2.A, 2.B, 8 to 10, 13; MD5 and SHA-2 from the standard library, RC4 and AES here). The expectation is the
plaintext document. Every file is also read by qpdf 12.3.2 with the case's password (`build.py --witness`): the same objects,
the same revision and `/P`, and the same permission words. Operation `inspect` reports objects (stored bytes after decryption),
`encryption` (version, revision, key bits, cipher, `EncryptMetadata`, raw `/P`, `/Perms` validity), `access` and `permissions`.

| Group (`own:decrypt/...`) | Judges |
|---|---|
| `<kind>/` for rc4-40, rc4-128, v4-rc4, aes-128, aes-256-r5, aes-256-r6 | user, owner, equal, empty and wrong passwords; no password; compressed objects with a cross-reference stream; a direct `/Encrypt`; a non-zero generation |
| `rc4-128/key-length-N` | key lengths 40 to 128 in steps of 8 |
| `permissions/` | no flag, every flag, each single flag (R3 and R6); unsigned `/P`; owner access with no flags |
| `metadata/` | `EncryptMetadata` true and false for V4 and V5; an explicit Identity filter |
| `crypt-filters/` | `/StmF` or `/StrF` Identity, `/EFF`, per-stream `/Crypt` filters (Identity, named, default name, chained with Flate) |
| `password-encoding/` | Latin-1, UTF-8 (including outside the BMP), first 32 bytes before R5, first 127 bytes from R5, a cut inside a character |
| `revisions/` | an incremental update encrypted with the same key |
| `perms/` | `/Perms` garbage or disagreeing with `/P`: opens, reported invalid |
| `damaged/` | short or missing `/O`, `/U`, `/OE`, `/UE`; unknown filter, version and revision |
| `try-open/` | `TryOpen` with right, wrong and missing passwords and an unknown handler |

A library whose stored-bytes view of an AES stream is still ciphertext fails every AES case on `raw`: the kit's `raw` is the
stored bytes after decryption (docs/canonical-json.md).

## Not covered

- Unicode normalisation of R6 passwords (no clause in the specs the kit holds); the public-key handler.
- `KeyLengthBits` when a mixed Identity setup is used (not judged); a missing `/ID` (qpdf refuses too: undefined).
- `/Encrypt` that is not a dictionary, a missing `/CF` or `/StmF` target, a missing `/V` or `/P`: the standard requires them, no result is defined.
- Signature `/Contents` and encryption on write (`write`, `sign`).
- qpdf does not apply `/EFF` or the default Identity of a bare `/Crypt` filter: those objects are excluded from its comparison and judged by the standard.
