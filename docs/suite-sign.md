# Suite `sign`

Verifying signatures, listing them, reading the signed bytes, and creating signatures: `Sign`, document time-stamps and two-phase
signing. Two operations: `sig_read` (list or verify an input) and `sig_write` (a script of signing steps). Behaviour comes from ISO 32000-2
12.8 (byte-range signatures, DocMDP, FieldMDP, document time-stamps), RFC 5652 (CMS), RFC 3161, RFC 5280, ETSI EN 319 142-1 (PAdES
baseline) and the library's documented rules for what it reports.

## Inputs

Every input is ours. `suites/sign/pki/` is a throwaway PKI (see its README and SOURCE.md); `tools/gen/data/sign/` holds signed base
documents made once by openssl with a fixed clock (`tools/gen/sign_make.py`, a recipe: keys and nonces are random, so it is not part of
`build.py --check`). Case inputs are those documents, edited by bytes (a `/ByteRange` rewritten in place, a flipped bit) or extended with
a plain incremental update, so a case knows what its input holds. Certificates reach the adapter as named inputs: any string in `args`
that names a file of the PKI (`rsa` for `rsa.pem` and `rsa.p12`) is attached to the request.

## `sig_read`

`args.mode` is `list` or `verify`. `args.verify`: `anchors`, `extra` (certificate names), `system_store`, `require_key_usage` (default true),
`analyze` (default true), `time_policy` (`auto`, `now`), `validation_time` (ISO, UTC), `revocation` (`default` and `good`/`revoked`/`unknown`
certificate names, answered by the adapter's callback; the library parses no CRL or OCSP data), `via` (`report` or `signature`: the
result of `VerifySignatures` or of `PdfSignature.Verify`).

Answer, `list`: `signatures` (file order) with `field_name`, `name`, `reason`, `location`, `contact`, `sub_filter`, `filter`, `kind`
(`signature`, `document_timestamp`), `signing_time`, `byte_range`, `contents` {length, sha256 of the raw `/Contents` bytes}, `certification_level`,
`field_lock` {action, fields, permission}, `covered_revision`, `has_later_revisions`, `signed_data` {length, sha256} of the bytes `OpenSignedData`
returns (null when the range is unusable); `field_signatures` (each signature field and what `GetSignature` gives); `open_read` {length, sha256}.

Answer, `verify`: `all_valid`, `has_signatures`, `summary`, and per signature, the canonical signature report:

| Key | Meaning |
|---|---|
| `field_name`, `kind` | the signature |
| `byte_range` | `valid`, `missing`, `malformed`, `does_not_start_at_zero`, `overlap_or_gap`, `outside_file`, `contents_mismatch`, `does_not_cover_revision` |
| `integrity`, `signature_check`, `key_usage` | `valid`, `invalid`, `not_checked` |
| `chain` | `trusted`, `untrusted_root`, `expired`, `not_yet_valid`, `incomplete`, `revoked`, `invalid`, `not_checked` |
| `revocation` | `not_checked`, `good`, `revoked`, `unknown` |
| `is_valid`, `uses_weak_algorithm` | the combined verdict, the weak-algorithm flag |
| `coverage` | `whole_document`, `earlier_revision_allowed_changes`, `earlier_revision_disallowed_changes`, `unknown` |
| `covered_revision`, `has_later_revisions`, `docmdp` | revision index, anything after it, the certification level in force or null |
| `digest_algorithm`, `signature_algorithm` | names as the library spells them (cases compare substrings) |
| `validation_time`, `validation_time_source`, `claimed_signing_time` | `explicit`, `timestamp`, `signing_time`, `now` |
| `signer`, `chain_elements` [{subject, problems}], `warnings`, `changes` [{object, category, allowed, description}] | |
| `timestamp` | null or {`imprint`, `signature`, `chain`, `is_valid`, `time`, `signer`, `warnings`, `chain_elements`} |

An expectation states only the keys it checks (`docs/case-format.md`); a string starting with `!` means "anything but". Extra keys:
`<list>_contains` (words in a list of strings, case-insensitive), `disallowed_any`, `categories_include`, `no_changes`, and under
`witness`: `openssl_cms` (per signature, `openssl cms -verify -noverify` over the covered bytes), `openssl_trust` (the same with the test root
as `-CAfile`). `signed_data` lists, per signature, which `/ByteRange` of the file its signed bytes are (the kit hashes the ranges itself).

## `sig_write`

`args.steps`, each `{do, ...}` run on the previous output (or on the input with `from`):

| `do` | Meaning |
|---|---|
| `sign` | `credential`: `p12` (certificate and key) with `chain`, or `cert` (no key), or `external` {`who`, `mode`: `ok`, `p1363`, `wrong`, `garbage`, `throws`}. `options`: `field_name`, `reason`, `location`, `contact`, `signer_name`, `signing_time`, `page_index`, `rect`, `format` (`pades`, `pkcs7`), `sub_filter`, `hash`, `rsa_padding`, `certify`, `allow_breaking`, `lock`, `contents_reserve`, `appearance` {`lines`, `font_size`, `border`, `image`}. `tsa` {`mode`}: the adapter plays the authority by running `openssl ts -reply` over the request the library built (`ok`, `bare`, `rejected`, `garbage`, `no_nonce`, `wrong_imprint`). `twice`: call `Sign` again on the same document |
| `dts` | `AddDocumentTimestamp`; `options`: `field_name`, `hash`, `contents_reserve`, `page_index`; `tsa` |
| `placeholder` | `AddSignaturePlaceholder` with `options` and `reserve`; the answer reports the hole |
| `fill` | fill the hole of an earlier placeholder: `target` (step), `file` (output index), `cms`: `{openssl: p12 name, hash, cades}` (the adapter builds a detached CMS over the file without the hole) or `{size}` (junk of that size), `via` (`placeholder` or `hole`), `start_delta`/`end_delta` (wrong offsets) |

The answer has `steps` (reports: `result`, `timestamp_requests`, `sign_requests`, the hole), `failures` {step, kind, required_bytes} for refusals
(`no_private_key`, `unsupported_algorithm`, `signer_failed`, `timestamp_rejected`, `contents_too_small`, `bad_field`, `certification_not_first`,
`document_used`, `bad_hole`, `no_page`, `certification_forbids_changes`, `argument`), and `outputs`.

The kit judges each output itself: `qpdf --check`; the earlier bytes an exact prefix; the signature dictionary read from qpdf's reading
(`/SubFilter`, `/Filter`, `/Type`, `/Name`, `/Reason`, `/Location`, `/ContactInfo`, `/M`, `/Reference` and catalog `/Perms`, the field's `/Lock`,
`/Rect`, page and appearance stream); `/ByteRange` cutting out exactly the `/Contents` string and ending at the end of the file; the CMS taken
apart with a small DER reader and `openssl cms -cmsout -print` (algorithms, attributes, embedded certificates, `messageDigest` equal to
the hash of the signed bytes) and verified by `openssl cms -verify` with and without the test root; a signature time-stamp attribute and
a document time-stamp verified by `openssl ts -verify`; the request the library made to the authority parsed by `openssl ts -query -text`
(imprint, nonce, certificate request); the hash the library handed an external signer compared with the digest of the DER signed
attributes in the output; the placeholder's hole (shape, zeros, `/ByteRange`, `SignedLength`, `Digest`, `ComputeDigest`); a fill changing
only the bytes inside the hole; and the library's own verifier run over its output (`readback`).

## Not covered

- CRL and OCSP data are never parsed by the library (it takes a callback), so the kit tests the callback's answers; `inter.crl` and the
  OCSP answers in the PKI are the witnesses that the revoked certificate is revoked, not inputs to a library.
- A CAdES signing-certificate attribute that names another certificate (no tool makes a validly signed CMS with a wrong attribute) and the
  chain elements of a time-stamp result are not judged.
- The system trust store holding a trusted root: the test root is not installed anywhere, so `UseSystemTrustStore` is judged only as
  "off by default" and "on does not trust the test root".
- Ed25519, Ed448 and post-quantum keys (not supported by `Sign`), RSA keys other than 1024 and 2048 bits, and `Save`-style path overloads
  (`sign.sign.path`, `sign.twophase.path` are api-shape-only).
- Long-term validation data, several signers in one CMS and signature policies (the library does not write them).
- A callback that throws: the library lets the exception through, which is not a signing refusal, so no case asserts it.
- Appearance text is judged from the appearance stream's content, not by rendering it.

## Deviations

Four cases fail on `onepdf-csharp` 1.25.2 and are recorded as library bugs in `adapters/onepdf-csharp/deviations.json`: the signer
certificate of a verification is unusable, an indirect `/ByteRange` is `Missing` instead of `Malformed`, a time-stamp from an untrusted
authority counts as valid, and a wrong hole offset raises `ArgumentException` instead of `BadHole`.
