#!/usr/bin/env python3
"""Make the signature suite's test PKI and its signed base documents with openssl (a black-box witness).

    python3 tools/gen/sign_make.py [--pki] [--fixtures]

The output is committed (suites/sign/pki and tools/gen/data/sign) and the case generator only reads it, because keys,
ECDSA nonces and RSASSA-PSS salts are random: running this again makes a different but equally valid set, so it is
a recipe, not part of `build.py --check`. Every key here is a throwaway that protects nothing; PKCS#12 files use
the password `kit`.

Layout of the PKI: `root` signs `inter`, which signs the leaf certificates; `root2` is a second root nobody trusts.
Leaf certificates are valid 2020-01-01 to 2090-01-01 unless their name says otherwise.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
PKI = KIT / "suites" / "sign" / "pki"
PW = "kit"
FROM, TO = "20200101000000Z", "20900101000000Z"
CA_FROM = "20150101000000Z"

# name -> (key, key usage, extended key usage, notBefore, notAfter)
LEAVES = {
    "rsa": ("rsa:2048", "digitalSignature,nonRepudiation", "emailProtection", FROM, TO),
    "ec256": ("ec:prime256v1", "digitalSignature,nonRepudiation", "emailProtection", FROM, TO),
    "ec384": ("ec:secp384r1", "digitalSignature,nonRepudiation", "emailProtection", FROM, TO),
    "ec521": ("ec:secp521r1", "digitalSignature,nonRepudiation", "emailProtection", FROM, TO),
    "rsa1024": ("rsa:1024", "digitalSignature", "emailProtection", FROM, TO),
    "ku-nonrep": ("rsa:2048", "nonRepudiation", "emailProtection", FROM, TO),
    "ku-keyenc": ("rsa:2048", "keyEncipherment", "emailProtection", FROM, TO),
    "ku-none": ("rsa:2048", "", "", FROM, TO),
    "eku-tls": ("rsa:2048", "digitalSignature", "serverAuth", FROM, TO),
    "eku-codesign": ("rsa:2048", "digitalSignature", "codeSigning", FROM, TO),
    "eku-any": ("rsa:2048", "digitalSignature", "anyExtendedKeyUsage", FROM, TO),
    "eku-adobe": ("rsa:2048", "digitalSignature", "1.2.840.113583.1.1.5", FROM, TO),
    "eku-docsign": ("rsa:2048", "digitalSignature", "1.3.6.1.4.1.311.10.3.12", FROM, TO),
    "expired": ("rsa:2048", "digitalSignature", "emailProtection", "20190101000000Z", "20200101000000Z"),
    "notyet": ("rsa:2048", "digitalSignature", "emailProtection", "20900101000000Z", "20910101000000Z"),
    "revoked": ("rsa:2048", "digitalSignature", "emailProtection", FROM, TO),
    "tsa": ("rsa:2048", "digitalSignature", "critical,timeStamping", FROM, TO),
    "tsa-old": ("rsa:2048", "digitalSignature", "critical,timeStamping", "20180101000000Z", TO),
    "tsa-bad": ("rsa:2048", "digitalSignature", "serverAuth", FROM, TO),
}


def run(*a, cwd=None, inp=None):
    r = subprocess.run([str(x) for x in a], cwd=cwd, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"{' '.join(map(str, a))}: {r.stderr.decode()[-600:]}")
    return r.stdout


class CA:
    def __init__(self, work: Path, name: str, subject: str, issuer: "CA | None", key="rsa:2048"):
        self.dir = work / name
        self.dir.mkdir()
        self.name = name
        (self.dir / "index.txt").write_text("")
        (self.dir / "serial").write_text("1000\n")
        (self.dir / "crlnumber").write_text("01\n")
        self.cnf = self.dir / "ca.cnf"
        self.cnf.write_text(f"""[ca]
default_ca = c
[c]
dir = {self.dir}
database = {self.dir}/index.txt
new_certs_dir = {self.dir}
serial = {self.dir}/serial
crlnumber = {self.dir}/crlnumber
default_md = sha256
policy = p
unique_subject = no
copy_extensions = none
[p]
commonName = supplied
[req]
distinguished_name = dn
prompt = no
[dn]
CN = x
""")
        self.key = self.dir / "key.pem"
        self.cert = self.dir / "cert.pem"
        gen_key(self.key, key)
        ext = self.dir / "ext.cnf"
        ext.write_text("[x]\nbasicConstraints = critical,CA:true\nkeyUsage = critical,keyCertSign,cRLSign\n"
                       "subjectKeyIdentifier = hash\nauthorityKeyIdentifier = keyid\n")
        csr = self.dir / "c.csr"
        run("openssl", "req", "-new", "-key", self.key, "-subj", f"/CN={subject}", "-out", csr)
        if issuer is None:
            run("openssl", "ca", "-batch", "-config", self.cnf, "-selfsign", "-keyfile", self.key, "-in", csr, "-out", self.cert,
                "-startdate", CA_FROM, "-enddate", "20950101000000Z", "-extfile", ext, "-extensions", "x", "-notext")
        else:
            run("openssl", "ca", "-batch", "-config", issuer.cnf, "-cert", issuer.cert, "-keyfile", issuer.key, "-in", csr,
                "-out", self.cert, "-startdate", CA_FROM, "-enddate", "20950101000000Z", "-extfile", ext, "-extensions", "x", "-notext")

    def issue(self, name: str, subject: str, key: Path, ku: str, eku: str, start: str, end: str, out: Path) -> None:
        ext = ["[x]", "basicConstraints = CA:false", "subjectKeyIdentifier = hash", "authorityKeyIdentifier = keyid"]
        if ku:
            ext.append(f"keyUsage = critical,{ku}")
        if eku:
            ext.append(f"extendedKeyUsage = {eku}")
        extf = self.dir / f"{name}.ext"
        extf.write_text("\n".join(ext) + "\n")
        csr = self.dir / f"{name}.csr"
        run("openssl", "req", "-new", "-key", key, "-subj", f"/CN={subject}", "-out", csr)
        run("openssl", "ca", "-batch", "-config", self.cnf, "-cert", self.cert, "-keyfile", self.key, "-in", csr, "-out", out,
            "-startdate", start, "-enddate", end, "-extfile", extf, "-extensions", "x", "-notext")


def gen_key(path: Path, spec: str) -> None:
    kind, arg = spec.split(":")
    if kind == "rsa":
        run("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", f"rsa_keygen_bits:{arg}", "-out", path)
    else:
        run("openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", f"ec_paramgen_curve:{arg}", "-out", path)


def pki() -> None:
    if PKI.exists():
        shutil.rmtree(PKI)
    PKI.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        work = Path(t)
        root = CA(work, "root", "Kit Test Root", None, "rsa:3072")
        inter = CA(work, "inter", "Kit Test Intermediate", root)
        root2 = CA(work, "root2", "Kit Other Root", None)
        shutil.copy(root.cert, PKI / "root.pem")
        shutil.copy(inter.cert, PKI / "inter.pem")
        shutil.copy(root2.cert, PKI / "root2.pem")
        for name, (key, ku, eku, a, b) in LEAVES.items():
            k = work / f"{name}.key"
            gen_key(k, key)
            c = work / f"{name}.pem"
            inter.issue(name, f"Kit Signer {name}", k, ku, eku, a, b, c)
            shutil.copy(c, PKI / f"{name}.pem")
            export_p12(k, c, [inter.cert, root.cert], PKI / f"{name}.p12")
        # A leaf under the untrusted root, and a self-signed leaf.
        k = work / "r2.key"
        gen_key(k, "rsa:2048")
        root2.issue("r2", "Kit Signer under other root", k, "digitalSignature", "emailProtection", FROM, TO, work / "r2.pem")
        shutil.copy(work / "r2.pem", PKI / "rsa-r2.pem")
        export_p12(k, work / "r2.pem", [root2.cert], PKI / "rsa-r2.p12")
        k = work / "tsa-r2.key"
        gen_key(k, "rsa:2048")
        root2.issue("tsa-r2", "Kit TSA under other root", k, "digitalSignature", "critical,timeStamping", FROM, TO, work / "tsa-r2.pem")
        shutil.copy(work / "tsa-r2.pem", PKI / "tsa-r2.pem")
        export_p12(k, work / "tsa-r2.pem", [root2.cert], PKI / "tsa-r2.p12")
        k = work / "self.key"
        gen_key(k, "rsa:2048")
        run("openssl", "req", "-x509", "-new", "-key", k, "-subj", "/CN=Kit Self Signed", "-not_before", FROM, "-not_after", TO, "-out", work / "self.pem",
            "-addext", "keyUsage=critical,digitalSignature", "-addext", "extendedKeyUsage=emailProtection")
        shutil.copy(work / "self.pem", PKI / "self.pem")
        export_p12(k, work / "self.pem", [], PKI / "self.p12")
        # A copy of the rsa leaf whose issuer signature has one bit flipped (the chain cannot validate).
        k = work / "rsa.key"          # rsa.key was written above; embed the damaged certificate with the same key
        der = bytearray(run("openssl", "x509", "-in", PKI / "rsa.pem", "-outform", "DER"))
        der[-5] ^= 0x01
        (work / "bad.der").write_bytes(bytes(der))
        run("openssl", "x509", "-inform", "DER", "-in", work / "bad.der", "-out", work / "bad.pem")
        shutil.copy(work / "bad.pem", PKI / "rsa-badsig.pem")
        export_p12(k, work / "bad.pem", [inter.cert, root.cert], PKI / "rsa-badsig.p12")
        # Revocation: the intermediate revokes the `revoked` leaf; a CRL and OCSP responses witness it.
        run("openssl", "ca", "-config", inter.cnf, "-cert", inter.cert, "-keyfile", inter.key, "-revoke", PKI / "revoked.pem",
            "-crl_reason", "keyCompromise", "-crl_compromise", "20230101000000Z")
        run("openssl", "ca", "-config", inter.cnf, "-cert", inter.cert, "-keyfile", inter.key, "-gencrl", "-crldays", "36500",
            "-out", work / "inter.crl.pem")
        run("openssl", "crl", "-in", work / "inter.crl.pem", "-outform", "DER", "-out", PKI / "inter.crl")
        ok = work / "ocsp.key"
        gen_key(ok, "rsa:2048")
        inter.issue("ocsp", "Kit OCSP responder", ok, "digitalSignature", "OCSPSigning", FROM, TO, work / "ocsp.pem")
        for who in ("rsa", "revoked"):
            req = work / f"{who}.req"
            run("openssl", "ocsp", "-issuer", inter.cert, "-cert", PKI / f"{who}.pem", "-reqout", req)
            run("openssl", "ocsp", "-index", inter.dir / "index.txt", "-CA", inter.cert, "-rsigner", work / "ocsp.pem",
                "-rkey", ok, "-reqin", req, "-respout", PKI / f"ocsp-{who}.der", "-ndays", "36500")
    (PKI / "README.md").write_text(
        "Throwaway test PKI for the `sign` suite, made by tools/gen/sign_make.py with openssl. CC0. Every key protects "
        "nothing; PKCS#12 files use the password `kit`.\n\n"
        "- `root.pem` signs `inter.pem`, which signs every leaf; `root2.pem` is a second root nobody trusts.\n"
        "- Leaves (`<name>.pem` and `<name>.p12` with key and chain): rsa, ec256, ec384, ec521, rsa1024 (weak key), "
        "ku-nonrep, ku-keyenc, ku-none, eku-tls, eku-codesign, eku-any, eku-adobe, eku-docsign, expired, notyet, "
        "revoked, tsa, tsa-old (valid before 2020), tsa-bad, rsa-r2 and tsa-r2 (under root2), self (self-signed), rsa-badsig (issuer signature damaged).\n"
        "- `inter.crl` lists `revoked.pem`; `ocsp-rsa.der` answers good and `ocsp-revoked.der` answers revoked.\n")


def export_p12(key: Path, cert: Path, chain: list[Path], out: Path) -> None:
    args = ["openssl", "pkcs12", "-export", "-inkey", key, "-in", cert, "-passout", f"pass:{PW}", "-out", out]
    if chain:
        bundle = out.with_suffix(".chain.tmp")
        bundle.write_bytes(b"".join(Path(c).read_bytes() for c in chain))
        args += ["-certfile", bundle]
    run(*args)
    if chain:
        bundle.unlink()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    which = sys.argv[1:] or ["--pki", "--fixtures"]
    if "--pki" in which:
        pki()
    if "--fixtures" in which:
        from gen import sign_fixtures  # noqa: E402
        sign_fixtures.make()
