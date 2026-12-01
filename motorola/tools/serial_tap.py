#!/usr/bin/env python3
"""Serial tap: bridge DOSBox-X's nullmodem COM port (TCP) to a real serial port and log all traffic.

    DOSBox-X  serial1=nullmodem server:127.0.0.1 port:5555 transparent:1
        |
        v  TCP 127.0.0.1:5555  (this script listens)
    serial_tap.py  --log captures/raw/read1.log
        |
        v  /dev/ttyUSB0  2400 8N1  (3.3 V USB-UART -> pager contacts)

Every chunk is logged with a timestamp and direction:
    PC>  bytes sent by MEMOEXP toward the pager
    <PG  bytes received from the pager

Without --serial, runs in "loop" mode (no hardware): bytes from the PC are echoed back,
which is enough to test the plumbing.

Requires: pyserial. Use the project venv (the PyPI package "serial" is NOT pyserial):
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python motorola/tools/serial_tap.py --serial /dev/ttyUSB0 --log motorola/captures/raw/read1.log
"""
from __future__ import annotations

import argparse
import os
import selectors
import socket
import sys
import time


def hexdump(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


class Logger:
    def __init__(self, path: str | None):
        self.t0 = time.monotonic()
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.f = open(path, "a", buffering=1) if path else None
        self.last_dir = None

    def log(self, direction: str, data: bytes) -> None:
        t = time.monotonic() - self.t0
        line = f"{t:10.4f} {direction} {hexdump(data)}"
        print(line, flush=True)
        if self.f:
            self.f.write(line + "\n")


def open_serial(port: str, baud: int):
    try:
        import serial  # pyserial
    except ImportError:
        serial = None
    if serial is None or not hasattr(serial, "Serial"):
        where = getattr(serial, "__file__", "not installed")
        sys.exit(
            f"error: pyserial is required (the 'serial' module found is: {where}).\n"
            "The unrelated PyPI package 'serial' uses the same import name.\n"
            "Use the project venv:  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt\n"
            "then run:              .venv/bin/python motorola/tools/serial_tap.py ..."
        )
    return serial.Serial(port, baudrate=baud, bytesize=8, parity="N", stopbits=1, timeout=0)


def run(args) -> int:
    logger = Logger(args.log)
    # Open the real port first so wrong device / permissions / missing pyserial fail immediately.
    ser = open_serial(args.serial, args.baud) if args.serial else None
    srv = socket.create_server((args.host, args.port))
    print(f"listening on {args.host}:{args.port}; start DOSBox-X now", file=sys.stderr)
    conn, peer = srv.accept()
    conn.setblocking(False)
    print(f"DOSBox-X connected from {peer}", file=sys.stderr)
    sel = selectors.DefaultSelector()
    sel.register(conn, selectors.EVENT_READ, "tcp")
    if ser is not None:
        sel.register(ser.fileno(), selectors.EVENT_READ, "ser")

    try:
        while True:
            for key, _ in sel.select(timeout=1.0):
                if key.data == "tcp":
                    data = conn.recv(4096)
                    if not data:
                        print("DOSBox-X disconnected", file=sys.stderr)
                        return 0
                    logger.log("PC> ", data)
                    if ser is not None:
                        ser.write(data)
                    else:  # loop mode: behave like an echoing line
                        conn.sendall(data)
                        logger.log("<PG", data)
                else:
                    data = ser.read(4096)
                    if data:
                        logger.log("<PG", data)
                        conn.sendall(data)
    except KeyboardInterrupt:
        return 0
    finally:
        conn.close()
        srv.close()
        if ser is not None:
            ser.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--serial", help="real serial device, e.g. /dev/ttyUSB0 (omit for loop mode)")
    ap.add_argument("--baud", type=int, default=2400, help="default 2400 (MEMOEXP setting)")
    ap.add_argument("--log", help="append capture to this file")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
