"""The standard security handler (ISO 32000-2 7.6), written from the clauses, for building encrypted test files.

Only what the generator needs: MD5 and SHA-2 from hashlib, RC4 and AES (encryption direction, table driven) here, so
the generator needs nothing outside the standard library. The decrypting direction is the library's job and qpdf's:
every file built from this module is read back by qpdf (`build.py --witness`), which is what proves these routines.
"""

from __future__ import annotations

import hashlib
import struct

PAD = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")


# ---- RC4 (ISO 32000-2 7.6.3.2, the same algorithm as the published ARC4) ----------------------------------------------

def rc4(key: bytes, data: bytes) -> bytes:
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 255
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    i = j = 0
    for b in data:
        i = (i + 1) & 255
        j = (j + s[i]) & 255
        s[i], s[j] = s[j], s[i]
        out.append(b ^ s[(s[i] + s[j]) & 255])
    return bytes(out)


# ---- AES (FIPS 197), encryption only -------------------------------------------------------------------------------------

def _tables():
    # The S-box: the multiplicative inverse in GF(2^8) (modulus 0x11B), then the affine map (FIPS 197 5.1.1).
    def mul(x, y):
        r = 0
        while y:
            if y & 1:
                r ^= x
            x = (x << 1) ^ (0x11B if x & 0x80 else 0)
            y >>= 1
        return r

    inv = [0] * 256
    for x in range(1, 256):
        for y in range(1, 256):
            if mul(x, y) == 1:
                inv[x] = y
                break
    sbox = [0] * 256
    for i in range(256):
        b = inv[i]
        s = b
        for k in range(1, 5):
            s ^= ((b << k) | (b >> (8 - k))) & 0xFF
        sbox[i] = s ^ 0x63
    te = [[0] * 256 for _ in range(4)]
    for i in range(256):
        s = sbox[i]
        s2 = (s << 1) ^ (0x11B if s & 0x80 else 0)
        s3 = s2 ^ s
        w = (s2 << 24) | (s << 16) | (s << 8) | s3
        for k in range(4):
            te[k][i] = ((w >> (8 * k)) | (w << (32 - 8 * k))) & 0xFFFFFFFF
    return sbox, te


_SBOX, _TE = _tables()
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _expand(key: bytes) -> list[int]:
    nk = len(key) // 4
    rounds = nk + 6
    w = list(struct.unpack(f">{nk}I", key))
    for i in range(nk, 4 * (rounds + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 255] << 16) | (_SBOX[(t >> 8) & 255] << 8) | _SBOX[t & 255]
            t ^= _RCON[i // nk - 1] << 24
        elif nk > 6 and i % nk == 4:
            t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 255] << 16) | (_SBOX[(t >> 8) & 255] << 8) | _SBOX[t & 255]
        w.append(w[i - nk] ^ t)
    return w


class AES:
    def __init__(self, key: bytes):
        if len(key) not in (16, 32):
            raise ValueError("AES-128 or AES-256 only")
        self.w = _expand(key)
        self.rounds = len(key) // 4 + 6

    def block(self, data: bytes) -> bytes:
        w, t0, t1, t2, t3, sb = self.w, _TE[0], _TE[1], _TE[2], _TE[3], _SBOX
        a, b, c, d = struct.unpack(">4I", data)
        a ^= w[0]; b ^= w[1]; c ^= w[2]; d ^= w[3]
        k = 4
        for _ in range(self.rounds - 1):
            na = t0[a >> 24] ^ t1[(b >> 16) & 255] ^ t2[(c >> 8) & 255] ^ t3[d & 255] ^ w[k]
            nb = t0[b >> 24] ^ t1[(c >> 16) & 255] ^ t2[(d >> 8) & 255] ^ t3[a & 255] ^ w[k + 1]
            nc = t0[c >> 24] ^ t1[(d >> 16) & 255] ^ t2[(a >> 8) & 255] ^ t3[b & 255] ^ w[k + 2]
            nd = t0[d >> 24] ^ t1[(a >> 16) & 255] ^ t2[(b >> 8) & 255] ^ t3[c & 255] ^ w[k + 3]
            a, b, c, d = na, nb, nc, nd
            k += 4
        oa = ((sb[a >> 24] << 24) | (sb[(b >> 16) & 255] << 16) | (sb[(c >> 8) & 255] << 8) | sb[d & 255]) ^ w[k]
        ob = ((sb[b >> 24] << 24) | (sb[(c >> 16) & 255] << 16) | (sb[(d >> 8) & 255] << 8) | sb[a & 255]) ^ w[k + 1]
        oc = ((sb[c >> 24] << 24) | (sb[(d >> 16) & 255] << 16) | (sb[(a >> 8) & 255] << 8) | sb[b & 255]) ^ w[k + 2]
        od = ((sb[d >> 24] << 24) | (sb[(a >> 16) & 255] << 16) | (sb[(b >> 8) & 255] << 8) | sb[c & 255]) ^ w[k + 3]
        return struct.pack(">4I", oa, ob, oc, od)

    def cbc(self, iv: bytes, data: bytes) -> bytes:
        """CBC without padding; `data` is a whole number of blocks."""
        if len(data) % 16:
            raise ValueError("not a whole number of blocks")
        out = bytearray()
        prev = int.from_bytes(iv, "big")
        for i in range(0, len(data), 16):
            x = prev ^ int.from_bytes(data[i:i + 16], "big")
            prev = int.from_bytes(self.block(x.to_bytes(16, "big")), "big")
            out += prev.to_bytes(16, "big")
        return bytes(out)


def pkcs5(data: bytes) -> bytes:
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def aes_cbc_pad(key: bytes, iv: bytes, data: bytes) -> bytes:
    """What a PDF stores for an AES string or stream: the IV, then the padded data in CBC (7.6.3)."""
    return iv + AES(key).cbc(iv, pkcs5(data))


# ---- passwords and keys --------------------------------------------------------------------------------------------------

def pad_password(pw: bytes) -> bytes:
    """Algorithm 2 step a: the password cut or padded to 32 bytes with the standard string."""
    return (pw + PAD)[:32]


def file_key_legacy(user_pw: bytes, o: bytes, p: int, id0: bytes, r: int, key_bytes: int, encrypt_metadata: bool = True) -> bytes:
    """Algorithm 2 (R2 to R4)."""
    h = hashlib.md5(pad_password(user_pw) + o + struct.pack("<i", p) + id0)
    if r >= 4 and not encrypt_metadata:
        h.update(b"\xff\xff\xff\xff")
    k = h.digest()
    if r >= 3:
        for _ in range(50):
            k = hashlib.md5(k[:key_bytes]).digest()
    return k[:key_bytes]


def o_value_legacy(owner_pw: bytes, user_pw: bytes, r: int, key_bytes: int) -> bytes:
    """Algorithm 3 (R2 to R4): the owner entry. An empty owner password stands for the user password."""
    k = hashlib.md5(pad_password(owner_pw or user_pw)).digest()
    if r >= 3:
        for _ in range(50):
            k = hashlib.md5(k).digest()
    k = k[:key_bytes]
    x = rc4(k, pad_password(user_pw))
    if r >= 3:
        for i in range(1, 20):
            x = rc4(bytes(b ^ i for b in k), x)
    return x


def u_value_legacy(key: bytes, id0: bytes, r: int) -> bytes:
    """Algorithms 4 and 5: the user entry."""
    if r == 2:
        return rc4(key, PAD)
    x = rc4(key, hashlib.md5(PAD + id0).digest())
    for i in range(1, 20):
        x = rc4(bytes(b ^ i for b in key), x)
    return x + bytes(16)       # 16 arbitrary bytes pad it to 32; zeros keep the file reproducible


def hash_2b(password: bytes, salt: bytes, udata: bytes, r: int) -> bytes:
    """Algorithm 2.B (R6); R5 is the plain SHA-256 of Algorithm 2.A's older form."""
    k = hashlib.sha256(password + salt + udata).digest()
    if r == 5:
        return k
    i = 0
    while True:
        k1 = (password + k + udata) * 64
        e = AES(k[:16]).cbc(k[16:32], k1)
        m = sum(e[:16]) % 3
        k = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[m](e).digest()
        i += 1
        if i >= 64 and e[-1] <= i - 32:
            break
    return k[:32]


class Handler:
    """One encryption setup: the Encrypt dictionary's entries and the keys that follow from them."""

    def __init__(self, *, v: int, r: int, key_bits: int, p: int, id0: bytes, user_pw: bytes = b"", owner_pw: bytes = b"owner",
                 encrypt_metadata: bool = True, stm_method: str | None = None, str_method: str | None = None,
                 file_key: bytes | None = None, seed: int = 1):
        self.v, self.r, self.key_bits, self.p, self.id0 = v, r, key_bits, p, id0
        self.user_pw, self.owner_pw, self.encrypt_metadata = user_pw, owner_pw, encrypt_metadata
        # Methods: "RC4" (V2 or CFM V2), "AESV2", "AESV3", "Identity".
        default = "RC4" if v < 4 else ("AESV3" if v == 5 else "AESV2")
        self.stm = stm_method or default
        self.str = str_method or default
        self.entries: dict = {}
        self.o = self.u = self.oe = self.ue = self.perms = b""
        self._counter = seed
        if r >= 5:
            self._aes256(file_key)
        else:
            self._legacy()

    def iv(self) -> bytes:
        """A reproducible initialisation vector; a real writer draws them at random (7.6.3)."""
        self._counter += 1
        return hashlib.md5(b"iv" + struct.pack("<I", self._counter) + self.id0).digest()

    def _legacy(self) -> None:
        kb = self.key_bits // 8
        self.o = o_value_legacy(self.owner_pw, self.user_pw, self.r, kb)
        self.key = file_key_legacy(self.user_pw, self.o, self.p, self.id0, self.r, kb, self.encrypt_metadata)
        self.u = u_value_legacy(self.key, self.id0, self.r)

    def _aes256(self, file_key: bytes | None) -> None:
        self.key = file_key or hashlib.sha256(b"file key" + self.id0).digest()
        vs, ks = hashlib.md5(b"uvs" + self.id0).digest()[:8], hashlib.md5(b"uks" + self.id0).digest()[:8]
        up, op = self.user_pw[:127], self.owner_pw[:127]
        self.u = hash_2b(up, vs, b"", self.r) + vs + ks
        self.ue = AES(hash_2b(up, ks, b"", self.r)).cbc(bytes(16), self.key)
        ovs, oks = hashlib.md5(b"ovs" + self.id0).digest()[:8], hashlib.md5(b"oks" + self.id0).digest()[:8]
        self.o = hash_2b(op, ovs, self.u, self.r) + ovs + oks
        self.oe = AES(hash_2b(op, oks, self.u, self.r)).cbc(bytes(16), self.key)
        perms = struct.pack("<i", self.p) + b"\xff\xff\xff\xff" + (b"T" if self.encrypt_metadata else b"F") + b"adb" + b"\x01\x02\x03\x04"
        self.perms = AES(self.key).block(perms)

    # -- per-object keys (Algorithm 1 and 1.A) ------------------------------------------------------
    def object_key(self, num: int, gen: int, method: str) -> bytes:
        if method in ("AESV3",) or self.v == 5:
            return self.key
        k = self.key + struct.pack("<I", num)[:3] + struct.pack("<I", gen)[:2]
        if method == "AESV2":
            k += b"sAlT"
        return hashlib.md5(k).digest()[:min(len(self.key) + 5, 16)]

    def encrypt(self, data: bytes, num: int, gen: int, method: str) -> bytes:
        if method == "Identity":
            return data
        key = self.object_key(num, gen, method)
        if method == "RC4":
            return rc4(key, data)
        return aes_cbc_pad(key, self.iv(), data)
