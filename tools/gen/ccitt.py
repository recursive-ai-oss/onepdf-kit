"""A CCITT Group 3 and Group 4 encoder for the filter cases (ITU-T T.4 and T.6; the parameters are those of the
CCITTFaxDecode filter, ISO 32000-2 7.4.6). Rows are lists of 0 and 1, 1 for a black pixel."""

from __future__ import annotations

# Run-length codes (T.4 tables 2 and 3). Terminating codes 0..63, then make-up codes for 64..1728.
WHITE_TERM = ("00110101 000111 0111 1000 1011 1100 1110 1111 10011 10100 00111 01000 001000 000011 110100 110101 "
              "101010 101011 0100111 0001100 0001000 0010111 0000011 0000100 0101000 0101011 0010011 0100100 0011000 "
              "00000010 00000011 00011010 00011011 00010010 00010011 00010100 00010101 00010110 00010111 00101000 "
              "00101001 00101010 00101011 00101100 00101101 00000100 00000101 00001010 00001011 01010010 01010011 "
              "01010100 01010101 00100100 00100101 01011000 01011001 01011010 01011011 01001010 01001011 00110010 "
              "00110011 00110100").split()
WHITE_MAKEUP = ("11011 10010 010111 0110111 00110110 00110111 01100100 01100101 01101000 01100111 011001100 011001101 "
                "011010010 011010011 011010100 011010101 011010110 011010111 011011000 011011001 011011010 011011011 "
                "010011000 010011001 010011010 011000 010011011").split()
BLACK_TERM = ("0000110111 010 11 10 011 0011 0010 00011 000101 000100 0000100 0000101 0000111 00000100 00000111 "
              "000011000 0000010111 0000011000 0000001000 00001100111 00001101000 00001101100 00000110111 00000101000 "
              "00000010111 00000011000 000011001010 000011001011 000011001100 000011001101 000001101000 000001101001 "
              "000001101010 000001101011 000011010010 000011010011 000011010100 000011010101 000011010110 "
              "000011010111 000001101100 000001101101 000011011010 000011011011 000001010100 000001010101 "
              "000001010110 000001010111 000001100100 000001100101 000001010010 000001010011 000000100100 "
              "000000110111 000000111000 000000100111 000000101000 000001011000 000001011001 000000101011 "
              "000000101100 000001011010 000001100110 000001100111").split()
BLACK_MAKEUP = ("0000001111 000011001000 000011001001 000001011011 000000110011 000000110100 000000110101 "
                "0000001101100 0000001101101 0000001001010 0000001001011 0000001001100 0000001001101 0000001110010 "
                "0000001110011 0000001110100 0000001110101 0000001110110 0000001110111 0000001010010 0000001010011 "
                "0000001010100 0000001010101 0000001011010 0000001011011 0000001100100 0000001100101").split()
EXT_MAKEUP = ("00000001000 00000001100 00000001101 000000010010 000000010011 000000010100 000000010101 000000010110 "
              "000000010111 000000011100 000000011101 000000011110 000000011111").split()  # 1792, 1856, ... 2560

EOL = "000000000001"
MODES: dict = {}   # mode name -> times the 2-D coder chose it (coverage of the cases)

PASS, HORIZ = "0001", "001"
VERT = {0: "1", 1: "011", 2: "000011", 3: "0000011", -1: "010", -2: "000010", -3: "0000010"}


def run_code(colour: int, n: int) -> str:
    """The code words for a run of `n` pixels (colour 0 white, 1 black)."""
    term, makeup = (BLACK_TERM, BLACK_MAKEUP) if colour else (WHITE_TERM, WHITE_MAKEUP)
    out = ""
    while n >= 2560:
        out += EXT_MAKEUP[-1]
        n -= 2560
    if n >= 1792:
        out += EXT_MAKEUP[(n - 1792) // 64]
        n %= 64
    elif n >= 64:
        out += makeup[n // 64 - 1]
        n %= 64
    return out + term[n]


def code_1d(row: list[int]) -> str:
    out, x, colour, n = "", 0, 0, len(row)
    while x < n:
        y = x
        while y < n and row[y] == colour:
            y += 1
        out += run_code(colour, y - x)
        x, colour = y, 1 - colour
    return out


def code_2d(row: list[int], ref: list[int]) -> str:
    """One row against the reference row (T.6 clause 2.2): pass, horizontal and vertical modes."""
    n = len(row)
    out, a0, colour = "", -1, 0

    def changing(line, x):  # a changing element: its colour differs from the pixel before it (white before the line)
        return line[x] != (line[x - 1] if x else 0)
    while a0 < n:
        a1 = next((x for x in range(max(a0, 0) + (1 if a0 >= 0 else 0), n) if row[x] != colour), n)
        if a0 < 0 and row[0] != colour:
            a1 = 0
        b1 = next((x for x in range(a0 + 1, n) if changing(ref, x) and ref[x] != colour), n)
        b2 = next((x for x in range(b1 + 1, n) if ref[x] != ref[b1]), n) if b1 < n else n
        if b2 < a1:
            out += PASS
            MODES["pass"] = MODES.get("pass", 0) + 1
            a0 = b2
        elif abs(a1 - b1) <= 3:
            out += VERT[a1 - b1]
            MODES[f"v{a1 - b1:+d}"] = MODES.get(f"v{a1 - b1:+d}", 0) + 1
            a0, colour = a1, 1 - colour
        else:
            a2 = next((x for x in range(a1 + 1, n) if row[x] != row[a1]), n) if a1 < n else n
            MODES["horizontal"] = MODES.get("horizontal", 0) + 1
            out += HORIZ + run_code(colour, a1 - max(a0, 0)) + run_code(1 - colour, a2 - a1)
            a0 = a2
    return out


def _bytes(bits: str) -> bytes:
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


def encode(rows: list[list[int]], *, k: int = 0, eol: bool = False, byte_align: bool = False, eob: bool = True) -> bytes:
    """The CCITTFaxDecode data for `rows`.

    `k` < 0 is Group 4 (T.6); 0 is Group 3 one-dimensional; > 0 is mixed Group 3: a one-dimensional row, then up to
    k - 1 two-dimensional rows. `eol` puts an end-of-line code before every row (always so for k > 0, where the tag
    bit follows it); `byte_align` pads each row (with its end-of-line code, if any) to start on a byte boundary: for
    k = 0 with EOLs the zeros go before the EOL, so that it ends on a byte boundary (T.4 fill bits). `eob` writes the
    end-of-block marker: six EOLs (with tag bits for k > 0), or the two EOLs of T.6."""
    n = len(rows[0]) if rows else 0
    out = ""
    ref = [0] * n
    for i, row in enumerate(rows):
        if k < 0:
            if byte_align:
                out += "0" * (-len(out) % 8)
            out += code_2d(row, ref)
        else:
            tag_1d = k == 0 or i % k == 0
            if k > 0 or eol:
                if byte_align and k == 0:
                    out += "0" * (-(len(out) + len(EOL)) % 8)
                elif byte_align:
                    out += "0" * (-len(out) % 8)
                out += EOL
                if k > 0:
                    out += "1" if tag_1d else "0"
            elif byte_align:
                out += "0" * (-len(out) % 8)
            out += code_1d(row) if tag_1d else code_2d(row, ref)
        ref = row
    if eob:
        if k < 0:
            if byte_align:
                out += "0" * (-len(out) % 8)
            out += EOL * 2
        else:
            for _ in range(6):
                if byte_align and k == 0:
                    out += "0" * (-(len(out) + len(EOL)) % 8)
                out += EOL + ("1" if k > 0 else "")
    return _bytes(out)
