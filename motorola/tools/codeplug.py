#!/usr/bin/env python3
"""Decode a Motorola Memo Express (Tatoo 21) 256-byte codeplug.

Accepts a raw .bin (as read from the pager) or a MEMOEXP archive file (512 ASCII hex chars).
Field map: ../CODEPLUG_MAP.md.

    .venv/bin/python motorola/tools/codeplug.py show motorola/codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin
    .venv/bin/python motorola/tools/codeplug.py diff A B
    .venv/bin/python motorola/tools/codeplug.py ric 0653027        # show the 10-byte code-field encoding
"""
from __future__ import annotations

import sys

SIZE = 256

# ---------------------------------------------------------------- POCSAG helpers
_G = 0b11101101001  # BCH(31,21) generator: x^10+x^9+x^8+x^6+x^5+x^3+1


def pocsag_codeword(data21: int) -> int:
    """32-bit POCSAG codeword from 21 data bits (flag + 20 bits), with BCH parity + even parity."""
    r = data21 << 10
    for i in range(30, 9, -1):
        if (r >> i) & 1:
            r ^= _G << (i - 10)
    cw = ((data21 << 10) | r) << 1
    return cw | (bin(cw).count("1") & 1)


def address_codeword(ric: int, function: int) -> int:
    return pocsag_codeword(((ric >> 3) << 2) | (function & 3))


def _rev8(b: int) -> int:
    return int(f"{b:08b}"[::-1], 2)


def encode_code_field(ric: int) -> bytes:
    """10-byte PAGER CODE field: the 4 address codewords (functions 0..3), each byte bit-reversed.
    Layout: cw[31:24], cw[23:16] (shared), then byte 2 of fn0..3, then byte 3 of fn0..3.
    Verified against MEMOEXP archives for RICs 1234567, 1111111, 2097143 and the pager's own code."""
    if not 0 <= ric <= 2097151:
        raise ValueError("RIC out of 21-bit range")
    cws = [address_codeword(ric, fn).to_bytes(4, "big") for fn in range(4)]
    return bytes([_rev8(cws[0][0]), _rev8(cws[0][1])] + [_rev8(c[2]) for c in cws] + [_rev8(c[3]) for c in cws])


def decode_code_field(f: bytes):
    """Return (address18, ok) or (None, reason). The frame (RIC & 7) is NOT stored here."""
    if f == b"\xff" * 10:
        return None, "empty (FF)"
    if f[:5] == b"None\x00":
        return None, "empty ('None', archive form)"
    cws = [int.from_bytes(bytes(_rev8(x) for x in (f[0], f[1], f[2 + i], f[6 + i])), "big") for i in range(4)]
    addrs = {(c >> 13) & 0x3FFFF for c in cws}
    ok = len(addrs) == 1 and all(pocsag_codeword(c >> 11) == c and ((c >> 11) & 3) == i for i, c in enumerate(cws))
    return (addrs.pop() if len(addrs) == 1 else None), ok


# ---------------------------------------------------------------- field helpers
def bits(cp: bytes, off: int, top: int, length: int) -> int:
    """MEMOEXP-style field: `length` bits starting at bit `top` (7=MSB) of byte `off`, spanning bytes."""
    val, byte, bit = 0, off, top
    for _ in range(length):
        val = (val << 1) | ((cp[byte] >> bit) & 1)
        bit -= 1
        if bit < 0:
            byte, bit = byte + 1, 7
    return val


def bcd_frequency(b: bytes) -> str:
    d = b.hex()  # e.g. '46617500' -> 466.17500 (leading '4' digit is the hundreds; UHF)
    return f"{d[0:3]}.{d[3:8]} MHz (raw {d.upper()}; hundreds digit assumption unverified for non-UHF)"


CODING_FORMAT = {1: "POCSAG 512", 2: "POCSAG 1200", 4: "POCSAG 2400"}  # confirmed by archive diffs
# Function type, 2 bits per function. N=2, A=3 confirmed (MEMOEXP shows "NAAA" for 0x62=BF); X=0 seen on code B.
# T=1 is inferred. Code B also offers M (maildrop), whose encoding is unknown.
FUNCTION_TYPE = {0: "X", 1: "T?", 2: "N", 3: "A"}

# Frame-position bytes (0x66, 0x67, 0x4D bit 3) by frame = RIC & 7, for POCSAG 1200 only.
# Taken from MEMOEXP archives A0653020..A0653027. Other baud rates use different values (not yet tabulated).
FRAME_BYTES = {
    2: {0: (0x02, 0xE3, 1), 1: (0x1B, 0xC3, 0), 2: (0x3B, 0xA3, 0), 3: (0x5B, 0x83, 0),
        4: (0x7B, 0x63, 0), 5: (0x9B, 0x43, 0), 6: (0xBB, 0x23, 0), 7: (0xDB, 0x03, 0)},
}


def frame_of(cp: bytes):
    """Return the frame number implied by 0x66/0x67/0x4D bit3, or None if unknown for this coding format."""
    table = FRAME_BYTES.get(bits(cp, 0x4D, 6, 3), {})
    key = (cp[0x66], cp[0x67], (cp[0x4D] >> 3) & 1)
    for f, v in table.items():
        if v == key:
            return f
    return None

FLAGS = [  # (label, byte, bit) -- confirmed by one-option archive diffs unless noted
    ("Code A type (1=group?)", 0x01, 7),
    ("Code B type", 0x01, 6),
    ("Message formatting", 0x01, 4),
    ("Time stamping", 0x01, 2),
    ("Pager password required", 0x02, 7),
    ("PRC character set", 0x02, 6),
    ("Beep on bad data", 0x02, 5),
    ("Reminder alert (MEMOEXP label)", 0x02, 4),
    ("Completely silent", 0x02, 3),
    ("OTA enabled", 0x02, 2),
    ("Swap read/select buttons", 0x02, 1),
    ("DISABLE PAGER", 0x03, 7),
    ("Auto on/off", 0x88, 6),
    ("Alarm (MEMOEXP label)", 0x88, 5),
    ("Alert on maildrop", 0x88, 4),
    ("Scrolling display", 0x89, 7),
    ("Hearing impaired (vibrate)", 0x89, 5),
    ("International date", 0x89, 4),
]


def load(path: str) -> bytes:
    data = open(path, "rb").read()
    txt = data.strip()
    if len(txt) == 2 * SIZE and all(c in b"0123456789ABCDEFabcdef" for c in txt):
        return bytes.fromhex(txt.decode())
    if len(data) != SIZE:
        raise ValueError(f"{path}: expected 256-byte binary or 512-char hex archive, got {len(data)} bytes")
    return data


def show(cp: bytes) -> None:
    txt = lambda b: b.decode("latin1")
    print(f"Serial number      : {txt(cp[0x2F:0x39])!r}")
    print(f"Inventory ctrl no. : {txt(cp[0x39:0x43])!r}")
    print(f"Power-up screen    : {txt(cp[0x71:0x7D])!r}")
    print(f"Frequency          : {bcd_frequency(cp[0x43:0x47])}")
    cf = bits(cp, 0x4D, 6, 3)
    print(f"Coding format      : {CODING_FORMAT.get(cf, f'unknown ({cf})')}")
    for name, off in (("Code A", 0x4E), ("Code B", 0x58)):
        addr, ok = decode_code_field(cp[off:off + 10])
        frame = frame_of(cp)
        if addr is None:
            print(f"{name}             : {ok}")
        elif frame is None:
            print(f"{name}             : address {addr} -> RIC {addr * 8:07d}..{addr * 8 + 7:07d} "
                  f"(frame unknown for this coding format){'' if ok else '  !! BCH check FAILED'}")
        else:
            print(f"{name}             : RIC {addr * 8 + frame:07d} (address {addr}, frame {frame})"
                  f"{'' if ok else '  !! BCH check FAILED'}")
    ft = lambda off: "".join(FUNCTION_TYPE[bits(cp, off, 7 - 2 * i, 2)][0] for i in range(4))
    print(f"Function types A/B : {ft(0x62)} / {ft(0x63)}  (fn1..fn4; raw 0x62={cp[0x62]:02X} 0x63={cp[0x63]:02X})")
    print(f"Priority A/B       : {[bits(cp, 4, i, 1) for i in range(4)]} / {[bits(cp, 4, 4 + i, 1) for i in range(4)]}")
    print(f"Alert length       : {bits(cp, 0x03, 2, 2)}   Sequential lockout: 0x{cp[0x05]:02X}   Out of range: 0x{cp[0x06]:02X}")
    print(f"Frame/timing bytes : 0x64-0x6E = {cp[0x64:0x6F].hex(' ').upper()}")
    for label, off, bit in FLAGS:
        print(f"  {label:32s}: {'yes' if (cp[off] >> bit) & 1 else 'no'}")
    print(f"Additive checksum  : 0x{sum(cp) & 0xFF:02X} (as sent after a 5A read)")


def diff(a: bytes, b: bytes) -> None:
    for i in range(SIZE):
        if a[i] != b[i]:
            print(f"0x{i:02X}: {a[i]:02X} -> {b[i]:02X}  (xor {a[i] ^ b[i]:02X})")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "show":
        show(load(argv[1]))
    elif len(argv) == 3 and argv[0] == "diff":
        diff(load(argv[1]), load(argv[2]))
    elif len(argv) == 2 and argv[0] == "ric":
        ric = int(argv[1], 10)
        print(f"RIC {ric:07d} (address {ric >> 3}, frame {ric & 7}) -> code field {encode_code_field(ric).hex(' ').upper()}")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
