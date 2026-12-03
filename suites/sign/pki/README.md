Throwaway test PKI for the `sign` suite, made by tools/gen/sign_make.py with openssl. CC0. Every key protects nothing; PKCS#12 files use the password `kit`.

- `root.pem` signs `inter.pem`, which signs every leaf; `root2.pem` is a second root nobody trusts.
- Leaves (`<name>.pem` and `<name>.p12` with key and chain): rsa, ec256, ec384, ec521, rsa1024 (weak key), ku-nonrep, ku-keyenc, ku-none, eku-tls, eku-codesign, eku-any, eku-adobe, eku-docsign, expired, notyet, revoked, tsa, tsa-old (valid before 2020), tsa-bad, rsa-r2 and tsa-r2 (under root2), self (self-signed), rsa-badsig (issuer signature damaged).
- `inter.crl` lists `revoked.pem`; `ocsp-rsa.der` answers good and `ocsp-revoked.der` answers revoked.
