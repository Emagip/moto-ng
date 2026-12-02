#!/usr/bin/env python3
"""Simulated TAP/IXO paging terminal, to capture the OTA payloads that Motorola ADVSROTA sends.

ADVSROTA (ADVISOR Over-the-Air) does not generate radio: it dials a paging terminal and submits each
programming page as an alphanumeric message over TAP/IXO (Telocator Alphanumeric Protocol, automatic mode).
This stands in for that terminal so ADVSROTA completes the "send" and we capture the exact message bytes
(the OTA programming payload) with no modem, phone line or transmitter.

    DOSBox-X: serial1 = nullmodem server:127.0.0.1 port:5555 transparent:1   (ADVSROTA on COM1)
    .venv/bin/python motorola/tools/tap_terminal_sim.py --log motorola/captures/raw/ota_capture.log

What it does (TAP automatic mode, terminal side):
  - on connect, prompts with CR and "ID=" until the device selects automatic mode with <ESC>PG1<CR>
  - accepts message blocks  <STX> field1 <CR> field2 <CR> <ETX> cccc <CR>, verifies the TAP checksum,
    replies <ACK><CR> (0x06) and logs the decoded fields (field2 = the OTA payload)
  - a bad checksum is logged and still ACKed, so a capture never stalls on our side
  - <EOT><CR> ends the session; the raw byte log (serial_tap format) is kept too

It also answers a few Hayes modem commands (AT.. -> OK, ATD.. -> CONNECT) in case ADVSROTA is left in a
dial mode, but "Direct" connection mode in ADVSROTA needs none of that.
"""
from __future__ import annotations

import argparse
import socket
import sys
import time

STX, ETX, EOT, ACK, NAK, ESC, CR, LF = 0x02, 0x03, 0x04, 0x06, 0x15, 0x1B, 0x0D, 0x0A


def tap_checksum(body: bytes) -> bytes:
    """Standard TAP checksum of `body` (the bytes from STX through ETX inclusive):
    12-bit sum of 7-bit ASCII values, as three chars, each (nibble)+0x30, most significant first."""
    s = sum(b & 0x7F for b in body) & 0xFFF
    return bytes((0x30 + ((s >> sh) & 0xF)) for sh in (8, 4, 0))


def decode_blocks(stream: bytes):
    """Yield (field1, field2, checksum_ok) for each STX..ETX..ccc..CR block in a device->terminal stream."""
    i = 0
    while True:
        a = stream.find(bytes([STX]), i)
        if a < 0:
            return
        e = stream.find(bytes([ETX]), a)
        if e < 0 or e + 4 > len(stream):
            return
        body = stream[a:e + 1]            # STX..ETX inclusive
        rx = stream[e + 1:e + 4]
        ok = rx == tap_checksum(body)
        inner = stream[a + 1:e]           # between STX and ETX
        parts = inner.split(bytes([CR]))
        f1 = parts[0] if parts else b""
        f2 = parts[1] if len(parts) > 1 else b""
        yield f1, f2, ok
        i = e + 4


class Log:
    def __init__(self, path):
        self.t0 = time.monotonic()
        self.f = open(path, "a", buffering=1) if path else None

    def raw(self, d, data):
        if not data:
            return
        line = f"{time.monotonic() - self.t0:10.4f} {d} " + " ".join(f"{b:02X}" for b in data)
        print(line, flush=True)
        if self.f:
            self.f.write(line + "\n")

    def note(self, msg):
        print(f"           -- {msg}", flush=True)
        if self.f:
            self.f.write(f"# {msg}\n")


def run(args):
    log = Log(args.log)
    srv = socket.create_server((args.host, args.port))
    print(f"TAP terminal simulator listening on {args.host}:{args.port}; start ADVSROTA in DOSBox-X",
          file=sys.stderr)
    conn, peer = srv.accept()
    conn.settimeout(0.2)
    print(f"device connected from {peer}", file=sys.stderr)

    rx = bytearray()          # everything received, for block scanning
    state = "greet"
    last_prompt = 0.0
    blocks = 0
    consumed_to = 0
    logon_lines_from = 0      # index in rx from which to look for a logon line
    seen_pg1 = False

    def prompt():
        conn.sendall(b"\rID=\r")
        log.note("sent prompt: CR 'ID=' CR")

    try:
        while True:
            now = time.monotonic()
            # Prompt with ID= until a block arrives. TAP: the device wants the ID= logon prompt both
            # before it sends <ESC>PG1<CR> AND again afterwards, before it will send message blocks.
            interval = 1.5 if not seen_pg1 else 4.0
            if state != "done" and blocks == 0 and now - last_prompt > interval:
                prompt()
                last_prompt = now
            try:
                chunk = conn.recv(1024)
            except socket.timeout:
                continue
            if not chunk:
                log.note("device disconnected")
                break
            log.raw("<PG", chunk)
            rx += chunk

            # Hayes modem politeness (only if device is dialing)
            if b"AT" in chunk.upper() and not seen_pg1:
                if b"ATD" in chunk.upper():
                    conn.sendall(b"\r\nCONNECT\r\n"); log.note("modem: CONNECT")
                else:
                    conn.sendall(b"\r\nOK\r\n"); log.note("modem: OK")

            # automatic-mode selection: device sent <ESC>PG1<CR>
            if not seen_pg1 and bytes([ESC]) in rx and b"PG1" in rx:
                seen_pg1 = True
                last_prompt = 0.0  # prompt ID= again right away so the logon can proceed
                p = rx.find(b"PG1"); logon_lines_from = p + 4
                log.note("device selected automatic mode (<ESC>PG1<CR>); will re-send ID= for logon")

            # After PG1, the device sends a logon line (often empty or a system password) ending in CR,
            # before any STX block. Acknowledge each such pre-block line with a go-ahead CR.
            if seen_pg1 and blocks == 0 and bytes([STX]) not in rx[logon_lines_from:]:
                nl = rx.find(bytes([CR]), logon_lines_from)
                if nl >= 0:
                    line = bytes(rx[logon_lines_from:nl])
                    logon_lines_from = nl + 1
                    conn.sendall(b"\r")  # go-ahead after logon line
                    log.note(f"logon line {line!r}; sent go-ahead CR")

            # end of session
            if EOT in chunk:
                conn.sendall(b"\r")
                log.note(f"received <EOT>: session end after {blocks} block(s)")
                state = "done"

            # scan for complete blocks and ACK them
            while True:
                a = rx.find(bytes([STX]), consumed_to)
                if a < 0:
                    break
                e = rx.find(bytes([ETX]), a)
                if e < 0 or e + 4 > len(rx):
                    break
                body = bytes(rx[a:e + 1]); got = bytes(rx[e + 1:e + 4])
                ok = got == tap_checksum(body)
                inner = bytes(rx[a + 1:e]).split(bytes([CR]))
                f1 = inner[0].decode("latin1") if inner else ""
                f2 = inner[1].decode("latin1") if len(inner) > 1 else ""
                blocks += 1
                log.note(f"BLOCK {blocks}: pagerID={f1!r} checksum={'OK' if ok else 'BAD'}")
                log.note(f"  payload[{len(f2)}]={f2!r}")
                conn.sendall(bytes([ACK, CR]))
                log.note("  replied <ACK><CR>")
                consumed_to = e + 4
    except KeyboardInterrupt:
        pass
    finally:
        conn.close(); srv.close()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--log", help="append capture (raw bytes + decoded notes) to this file")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
