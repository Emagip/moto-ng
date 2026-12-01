#!/usr/bin/env python3
"""tatoo-prog: native programmer for the Motorola Memo Express / France Télécom Tatoo 21 pager.

READ-ONLY for now. It reads the 256-byte codeplug, verifies the checksum, saves it and decodes it.

    .venv/bin/python motorola/tools/tatoo_prog.py read --port /dev/ttyUSB0
    .venv/bin/python motorola/tools/tatoo_prog.py read --compare motorola/codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin

Hardware: 3.3 V USB-UART, TX -> pager data-in (via Schottky diode, cathode to TX), pager data-out -> RX, GND.
Pager OFF with battery in, sitting on the contacts, exactly as for MEMOEXP.
Needs your MEMOEXP.EXE R02.00.00 (two small routines are uploaded to the pager from it).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import codeplug  # noqa: E402
import memoexp_proto as proto  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_EXE = os.path.join(REPO, "motorola", "memoexp", "MEMOEXP.EXE")
DEFAULT_OUT = os.path.join(REPO, "motorola", "codeplugs", "reads")


def open_port(name: str):
    try:
        import serial  # pyserial
    except ImportError:
        serial = None
    if serial is None or not hasattr(serial, "Serial"):
        sys.exit("error: pyserial required. Use the project venv: .venv/bin/pip install -r requirements.txt")
    p = serial.Serial(name, baudrate=proto.BAUD, bytesize=8, parity="N", stopbits=1, timeout=0.1)
    p.reset_input_buffer()
    return p


class TrafficLog:
    """Writes the same format as serial_tap.py, so parse_capture.py can read it."""

    def __init__(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.f = open(path, "a", buffering=1)
        self.t0 = time.monotonic()

    def __call__(self, d, data):
        self.f.write(f"{time.monotonic() - self.t0:10.4f} {d} {' '.join(f'{b:02X}' for b in data)}\n")


def cmd_read(a, port=None) -> int:
    r1, r2 = proto.load_routines(a.exe)
    own_port = port is None
    port = port or open_port(a.port)
    log = TrafficLog(a.log) if a.log else None
    link = proto.Link(port, log=log)
    say = (lambda m: print(f"  {m}", file=sys.stderr)) if not a.quiet else None
    print(f"Reading pager on {a.port} at {proto.BAUD} 8N1 ...", file=sys.stderr)
    try:
        ident, cp = proto.read_codeplug(link, r1, r2, progress=say)
    except proto.ProtocolError as e:
        print(f"READ FAILED: {e}", file=sys.stderr)
        return 1
    finally:
        if own_port:
            port.close()

    os.makedirs(a.out, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(a.out, f"{ident.serial.strip() or 'unknown'}_{stamp}.bin")
    with open(path, "wb") as f:
        f.write(cp)
    print(f"Read OK (checksum 0x{proto.sum8(cp):02X}), saved {path}\n")
    codeplug.show(cp)

    if a.compare:
        ref = codeplug.load(a.compare)
        if ref == cp:
            print(f"\nIdentical to {a.compare}")
        else:
            print(f"\nDIFFERS from {a.compare}:")
            codeplug.diff(ref, cp)
            return 3
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="read the codeplug from the pager (read-only)")
    r.add_argument("--port", default="/dev/ttyUSB0")
    r.add_argument("--exe", default=DEFAULT_EXE, help="path to MEMOEXP.EXE R02.00.00")
    r.add_argument("--out", default=DEFAULT_OUT, help="directory for the .bin file")
    r.add_argument("--log", help="also log raw serial traffic (serial_tap format)")
    r.add_argument("--compare", help="compare with a reference .bin or MEMOEXP archive")
    r.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "read":
        return cmd_read(a)
    return 2


if __name__ == "__main__":
    sys.exit(main())
