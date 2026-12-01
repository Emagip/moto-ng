"""Wire protocol for programming the Motorola Memo Express (Tatoo 21), as used by Motorola PPS MEMOEXP R02.00.00.

See ../PROTOCOL_NOTES.md. Every byte this module sends in a read session was checked against a real
MEMOEXP capture (test_tatoo_prog.py replays it).

This module only implements READ. It never sends the program command (0xA7).
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

BAUD = 2400  # 8N1, confirmed in MEMOEXP.EXE (1811:0207) and on the wire

# Command / reply bytes
WAKE = 0xAA
READ_CODEPLUG = 0x5A
END = 0xC1
STATUS_NO_PASSWORD = 0xC1
STATUS_PASSWORD_REQUIRED = 0x3E
ROUTINE1_OK = 0x42          # 'B'
ROUTINE_BAD_CHECKSUM = 0x86
ROUTINE1_DISABLED = 0x07    # "pager disabled or corrupted"

KNOWN_VARIANTS = (b"FX", b"E1", b"E2")
CODEPLUG_SIZE = 256

# The two RAM routines MEMOEXP uploads to the pager's 68HC05. They are read from the user's own
# MEMOEXP.EXE R02.00.00 (not redistributed here) and verified by hash.
_DS_FILE_OFFSET = 0x5600 + 0x342C0
_ROUTINES = {
    1: (_DS_FILE_OFFSET + 0x7E97, 0x8C, "9b25147116ed024a4369494167a26dd0529e89c0f3924d220bde62f20df57536"),
    2: (_DS_FILE_OFFSET + 0x7DD0, 0xC7, "2fa88244ea1b6e3764b755fe63ee4c3540c5c4b7130e0101016c824609c3c182"),
}
LOAD_ADDRESS = 0x00A1


class ProtocolError(Exception):
    pass


def load_routines(memoexp_exe_path: str) -> tuple[bytes, bytes]:
    data = open(memoexp_exe_path, "rb").read()
    out = []
    for n in (1, 2):
        off, size, digest = _ROUTINES[n]
        blob = data[off:off + size]
        if hashlib.sha256(blob).hexdigest() != digest:
            raise ProtocolError(f"{memoexp_exe_path}: RAM routine #{n} not found / wrong version "
                                "(need MEMOEXP.EXE R02.00.00)")
        out.append(blob)
    return out[0], out[1]


def sum8(data: bytes) -> int:
    return sum(data) & 0xFF


def upload_frame(payload: bytes) -> bytes:
    """Header [len16][addr16] + payload + 8-bit additive checksum; len counts payload + checksum byte."""
    n = len(payload) + 1
    return bytes([n >> 8, n & 0xFF, LOAD_ADDRESS >> 8, LOAD_ADDRESS & 0xFF]) + payload + bytes([sum8(payload)])


@dataclass
class PagerIdent:
    pager_type: int
    variant: str
    inventory: str
    serial: str          # as printed on the label (the pager sends it reversed)
    status: int

    @property
    def password_required(self) -> bool:
        return self.status == STATUS_PASSWORD_REQUIRED


class Link:
    """Byte-level link over a pyserial-like port, with optional echo cancellation and traffic log."""

    def __init__(self, port, log=None, verbose=False):
        self.port = port
        self.echo = False
        self.log = log          # callable(direction, bytes) or None
        self.verbose = verbose

    def _log(self, d, data):
        if self.log and data:
            self.log(d, data)

    def send(self, data: bytes, what: str = "") -> None:
        self.port.write(data)
        if hasattr(self.port, "flush"):
            self.port.flush()
        self._log("PC> ", data)
        if self.echo:
            back = self.recv(len(data), f"echo of {what}")
            if back != data:
                raise ProtocolError(f"echo mismatch for {what}: sent {data.hex()} got {back.hex()}")

    def recv(self, n: int, what: str, timeout: float = 2.5) -> bytes:
        """Read exactly n bytes; `timeout` is the allowed idle gap between bytes (s)."""
        buf = bytearray()
        last = time.monotonic()
        while len(buf) < n:
            chunk = self.port.read(n - len(buf))
            if chunk:
                buf += chunk
                self._log("<PG", chunk)
                last = time.monotonic()
            elif time.monotonic() - last > timeout:
                raise ProtocolError(f"timeout waiting for {what}: got {len(buf)}/{n} bytes")
        return bytes(buf)


def wake(link: Link, tries: int = 7) -> int:
    """Send 0xAA until the pager answers (MEMOEXP: up to 7 tries, 2 s each). Detects echo mode."""
    for _ in range(tries):
        link.port.write(bytes([WAKE]))
        link._log("PC> ", bytes([WAKE]))
        try:
            b = link.recv(1, "wake reply", timeout=2.0)[0]
        except ProtocolError:
            continue
        if b == WAKE:  # our own byte came back: single-wire/echo interface
            link.echo = True
            b = link.recv(1, "wake reply (after echo)")[0]
        return b
    raise ProtocolError("no answer to wake byte 0xAA. Check wiring (TX/RX/GND), that the pager is OFF "
                        "with a battery, and that it is seated on the contacts")


def read_ident(link: Link) -> PagerIdent:
    t = link.recv(1, "pager type")[0]
    var = link.recv(2, "variant")
    icn = link.recv(10, "inventory number")
    ser = link.recv(10, "serial number")
    st = link.recv(1, "status")[0]
    if not 2 <= t <= 11:
        raise ProtocolError(f"unsupported pager type {t}")
    if var not in KNOWN_VARIANTS:
        raise ProtocolError(f"unknown pager variant {var!r}")
    if st not in (STATUS_NO_PASSWORD, STATUS_PASSWORD_REQUIRED):
        raise ProtocolError(f"unexpected status byte 0x{st:02X}")
    return PagerIdent(t, var.decode("latin1"), icn.decode("latin1"), ser.decode("latin1")[::-1], st)


def end_session(link: Link) -> None:
    time.sleep(0.05)
    try:
        link.send(bytes([END]), "end")
    except ProtocolError:
        pass


def read_codeplug(link: Link, routine1: bytes, routine2: bytes, progress=None) -> tuple[PagerIdent, bytes]:
    """Full read session. Returns (ident, 256-byte codeplug). Sends END on any failure after wake."""
    reply = wake(link)
    if progress:
        progress(f"pager answered wake with 0x{reply:02X}")
    try:
        ident = read_ident(link)
        if progress:
            progress(f"pager: type {ident.pager_type}, variant {ident.variant}, serial {ident.serial}")
        if ident.password_required:
            raise ProtocolError("pager has a password set. Password entry is not implemented in this "
                                "read-only tool, and wrong passwords can disable the pager. Stopping")

        # RAM routine #1 (with the 10-byte password field; MEMOEXP sends zeros when none is required)
        time.sleep(0.05)
        link.send(upload_frame(routine1 + bytes(10)), "RAM routine #1")
        r = link.recv(1, "RAM routine #1 result")[0]
        if r == ROUTINE_BAD_CHECKSUM:
            raise ProtocolError("pager reported a checksum error on RAM routine #1")
        if r == ROUTINE1_DISABLED:
            raise ProtocolError("pager reports it is DISABLED/corrupted. Stopping")
        if r != ROUTINE1_OK:
            raise ProtocolError(f"unexpected RAM routine #1 result 0x{r:02X}")

        # RAM routine #2 (codeplug read/write handler)
        time.sleep(0.05)
        link.send(upload_frame(routine2), "RAM routine #2")
        r = link.recv(1, "RAM routine #2 result")[0]
        if r == ROUTINE_BAD_CHECKSUM:
            raise ProtocolError("pager reported a checksum error on RAM routine #2")
        if progress:
            progress(f"RAM routines accepted (0x{ROUTINE1_OK:02X}, 0x{r:02X}); reading codeplug")

        time.sleep(0.05)
        link.send(bytes([READ_CODEPLUG]), "read command")
        cp = link.recv(CODEPLUG_SIZE, "codeplug data")
        s = link.recv(1, "codeplug checksum")[0]
        if s != sum8(cp):
            raise ProtocolError(f"codeplug checksum mismatch: pager sent 0x{s:02X}, computed 0x{sum8(cp):02X}")
        return ident, cp
    finally:
        end_session(link)
