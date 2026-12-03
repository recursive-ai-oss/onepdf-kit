"""The standard security handler, written for building encrypted inputs (ISO 32000-2 7.6).

RC4 (revisions 2 and 3), AES-128 (revision 4) and AES-256 (revision 6), with fixed salts and initialisation vectors so a
generated file is the same every time. Only the encrypting direction that a generator needs is here; a case's truth
about the plain document comes from the generator, not from running this code backwards.
"""

from __future__ import annotations

import hashlib
import struct

PAD = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")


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


# -- AES (FIPS 197), encryption only ----------------------------------------------------------------------------

def _make_sbox():
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ (q << 1 | q >> 7) & 0xFF ^ (q << 2 | q >> 6) & 0xFF ^ (q << 3 | q >> 5) & 0xFF ^ (q << 4 | q >> 4) & 0xFF
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


SBOX = _make_sbox()


def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _expand(key: bytes):
    nk = len(key) // 4
    rounds = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    rcon = 1
    for i in range(nk, 4 * (rounds + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = [SBOX[t[1]] ^ rcon, SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
            rcon = _xt(rcon)
        elif nk > 6 and i % nk == 4:
            t = [SBOX[x] for x in t]
        w.append([a ^ b for a, b in zip(w[i - nk], t)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(rounds + 1)]


def _block(rk, blk: bytes) -> bytes:
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, len(rk)):
        s = [SBOX[x] for x in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]       # ShiftRows
        if r < len(rk) - 1:
            m = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                m += [_xt(a[0]) ^ _xt(a[1]) ^ a[1] ^ a[2] ^ a[3], a[0] ^ _xt(a[1]) ^ _xt(a[2]) ^ a[2] ^ a[3],
                      a[0] ^ a[1] ^ _xt(a[2]) ^ _xt(a[3]) ^ a[3], _xt(a[0]) ^ a[0] ^ a[1] ^ a[2] ^ _xt(a[3])]
            s = m
        s = [a ^ b for a, b in zip(s, rk[r])]
    return bytes(s)


def aes_cbc(key: bytes, iv: bytes, data: bytes, pad: bool = True) -> bytes:
    """AES-CBC; with `pad` the data gets PKCS#5 padding (7.6.3), otherwise it is already a multiple of 16."""
    if pad:
        n = 16 - len(data) % 16
        data += bytes([n]) * n
    rk = _expand(key)
    out, prev = bytearray(), iv
    for i in range(0, len(data), 16):
        prev = _block(rk, bytes(a ^ b for a, b in zip(data[i:i + 16], prev)))
        out += prev
    return bytes(out)


def aes_ecb(key: bytes, data: bytes) -> bytes:
    rk = _expand(key)
    return b"".join(_block(rk, data[i:i + 16]) for i in range(0, len(data), 16))


# -- the handler --------------------------------------------------------------------------------------------------

def _pw(p: bytes) -> bytes:
    return (p + PAD)[:32]


def _hash_r6(password: bytes, salt: bytes, udata: bytes = b"") -> bytes:
    """ISO 32000-2 7.6.4.3.4 (algorithm 2.B)."""
    k = hashlib.sha256(password + salt + udata).digest()
    i = 0
    while True:
        k1 = (password + k + udata) * 64
        e = aes_cbc(k[:16], k[16:32], k1, pad=False)
        mod = sum(e[:16]) % 3
        k = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[mod](e).digest()
        i += 1
        if i >= 64 and e[-1] <= i - 32:
            return k[:32]


class Crypt:
    """One encryption setup: the dictionary to write, and encrypting of strings and streams by object number."""

    def __init__(self, revision: int, user: bytes = b"", owner: bytes = b"owner", perms: int = -4, file_id: bytes = b"0123456789abcdef",
                 encrypt_metadata: bool = True):
        self.r, self.p, self.id, self.em = revision, perms, file_id, encrypt_metadata
        self.user, self.owner = user, owner
        self.v, self.bits = {2: (1, 40), 3: (2, 128), 4: (4, 128), 6: (5, 256)}[revision]
        self.dict = self._build()

    def _build(self) -> dict:
        r, p = self.r, self.p
        if r == 6:
            vs, ks, iv = b"VALSALT1", b"KEYSALT1", bytes(16)
            fek = hashlib.sha256(b"fixed file encryption key " + self.id).digest()
            self.key = fek
            u = _hash_r6(self.user, vs) + vs + ks
            ue = aes_cbc(_hash_r6(self.user, ks), iv, fek, pad=False)
            ov, ok = b"OWNSALT1", b"OWNKEY01"
            u48 = _hash_r6(self.user, vs) + vs + ks
            o = _hash_r6(self.owner, ov, u48) + ov + ok
            oe = aes_cbc(_hash_r6(self.owner, ok, u48), iv, fek, pad=False)
            perms = struct.pack("<I", p & 0xFFFFFFFF) + b"\xff\xff\xff\xff" + (b"T" if self.em else b"F") + b"adb" + b"\x00\x00\x00\x00"
            d = {"Filter": {"name": "Standard"}, "V": 5, "R": 6, "Length": 256, "P": p,
                 "O": {"string": o.hex()}, "U": {"string": u48.hex()}, "OE": {"string": oe.hex()}, "UE": {"string": ue.hex()},
                 "Perms": {"string": aes_ecb(fek, perms).hex()},
                 "CF": {"dict": {"StdCF": {"dict": {"CFM": {"name": "AESV3"}, "AuthEvent": {"name": "DocOpen"}, "Length": 32}}}},
                 "StmF": {"name": "StdCF"}, "StrF": {"name": "StdCF"}}
            if not self.em:
                d["EncryptMetadata"] = False
            return d
        n = self.bits // 8
        # Algorithm 3: the owner entry
        h = hashlib.md5(_pw(self.owner)).digest()
        if r >= 3:
            for _ in range(50):
                h = hashlib.md5(h).digest()
        okey = h[:n]
        o = rc4(okey, _pw(self.user))
        if r >= 3:
            for i in range(1, 20):
                o = rc4(bytes(b ^ i for b in okey), o)
        # Algorithm 2: the file key
        m = hashlib.md5(_pw(self.user) + o + struct.pack("<i", p) + self.id)
        if r >= 4 and not self.em:
            m.update(b"\xff\xff\xff\xff")
        k = m.digest()
        if r >= 3:
            for _ in range(50):
                k = hashlib.md5(k[:n]).digest()
        self.key = k[:n]
        if r == 2:
            u = rc4(self.key, PAD)
        else:
            x = rc4(self.key, hashlib.md5(PAD + self.id).digest())
            for i in range(1, 20):
                x = rc4(bytes(b ^ i for b in self.key), x)
            u = x + bytes(16)
        d = {"Filter": {"name": "Standard"}, "V": self.v, "R": r, "Length": self.bits, "P": p,
             "O": {"string": o.hex()}, "U": {"string": u.hex()}}
        if r == 4:
            d["CF"] = {"dict": {"StdCF": {"dict": {"CFM": {"name": "AESV2"}, "AuthEvent": {"name": "DocOpen"}, "Length": 16}}}}
            d["StmF"] = d["StrF"] = {"name": "StdCF"}
            if not self.em:
                d["EncryptMetadata"] = False
        return d

    def object_key(self, num: int, gen: int) -> bytes:
        if self.r == 6:
            return self.key
        k = self.key + struct.pack("<I", num)[:3] + struct.pack("<I", gen)[:2]
        if self.r == 4:
            k += b"sAlT"
        return hashlib.md5(k).digest()[:min(len(self.key) + 5, 16)]

    def encrypt(self, num: int, gen: int, data: bytes) -> bytes:
        key = self.object_key(num, gen)
        if self.r >= 4:
            iv = hashlib.md5(b"iv" + struct.pack("<II", num, gen) + data[:16]).digest()
            return iv + aes_cbc(key, iv, data)
        return rc4(key, data)
