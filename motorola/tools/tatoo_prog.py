#!/usr/bin/env python3
"""tatoo-prog: native programmer for the Motorola Memo Express / France Télécom Tatoo 21 pager.

    read     read the 256-byte codeplug, verify, save, decode
    edit     apply edits to a codeplug FILE (offline preview, no pager needed)
    write    read pager -> backup -> apply edits -> show changes -> confirm -> program -> read back & verify
    restore  write a saved .bin back to the pager (same backup/confirm/verify steps)

    .venv/bin/python motorola/tools/tatoo_prog.py read
    .venv/bin/python motorola/tools/tatoo_prog.py write --powerup "  HELLO" --dry-run
    .venv/bin/python motorola/tools/tatoo_prog.py write --ric 0653027 --functions-a NAAA --set ota=off
    .venv/bin/python motorola/tools/tatoo_prog.py restore motorola/codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin

Edits (write/edit): --ric N, --ric-b N|none, --functions-a XXXX, --functions-b XXXX, --powerup TEXT,
--inventory TEXT, --set NAME=on|off (repeatable; see codeplug_edit.FLAGS).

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

__version__ = "0.1.0"

import codeplug  # noqa: E402
import codeplug_edit as ced  # noqa: E402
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


def summary(cp: bytes) -> dict:
    out = {}
    for w in ("A", "B"):
        try:
            r = ced.get_ric(cp, w)
            out[f"Code {w}"] = "none" if r is None else f"{r:07d}"
        except ced.EditError as e:
            out[f"Code {w}"] = f"? ({e})"
        out[f"Functions {w}"] = "".join(codeplug.FUNCTION_TYPE[codeplug.bits(cp, ced.FUNC_OFFSET[w], 7 - 2 * i, 2)][0]
                                         for i in range(4))
    out["Power-up"] = repr(cp[0x71:0x7D].decode("latin1"))
    out["Inventory #"] = repr(cp[0x39:0x43].decode("latin1"))
    for name, (off, bit) in sorted(ced.FLAGS.items()):
        out[name] = "on" if (cp[off] >> bit) & 1 else "off"
    return out


def show_changes(old: bytes, new: bytes) -> None:
    a, b = summary(old), summary(new)
    changed = [k for k in a if a[k] != b[k]]
    print("Changes:")
    for k in changed:
        print(f"  {k:22s} {a[k]}  ->  {b[k]}")
    if not changed:
        print("  (no decoded field changes)")
    diff = [i for i in range(256) if old[i] != new[i]]
    print(f"Bytes changed ({len(diff)}): " + ", ".join(f"0x{i:02X}:{old[i]:02X}>{new[i]:02X}" for i in diff))


def apply_edits(cp: bytes, a) -> tuple[bytes, list]:
    img = bytearray(cp)
    if a.ric is not None or a.ric_b is not None:
        ric_a = int(a.ric, 10) if a.ric is not None else ced.get_ric(img, "A")
        if a.ric_b is None:
            ric_b = ced.get_ric(img, "B")
        else:
            ric_b = None if a.ric_b.lower() == "none" else int(a.ric_b, 10)
        ced.set_rics(img, ric_a, ric_b)
        if ric_b is None and a.functions_b is None:
            img[ced.FUNC_OFFSET["B"]] = 0  # no code B -> functions XXXX
    if a.functions_a:
        ced.set_functions(img, "A", a.functions_a, a.allow_unconfirmed)
    if a.functions_b:
        ced.set_functions(img, "B", a.functions_b, a.allow_unconfirmed)
    if a.powerup is not None:
        ced.set_powerup(img, a.powerup)
    if a.inventory is not None:
        ced.set_inventory(img, a.inventory)
    for item in a.set or []:
        if "=" not in item:
            raise ced.EditError(f"--set expects NAME=on|off, got {item!r}")
        name, val = item.split("=", 1)
        if val.lower() not in ("on", "off", "yes", "no", "1", "0"):
            raise ced.EditError(f"--set {name}: value must be on/off")
        ced.set_flag(img, name.strip().lower(), val.lower() in ("on", "yes", "1"))
    warnings = ced.validate(img)
    return bytes(img), warnings


def cmd_edit(a) -> int:
    cp = codeplug.load(a.infile)
    try:
        new, warnings = apply_edits(cp, a)
    except ced.EditError as e:
        print(f"EDIT REFUSED: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}")
    show_changes(cp, new)
    with open(a.out, "wb") as f:
        f.write(new)
    print(f"saved {a.out}")
    return 0


def _confirm(a) -> bool:
    if a.yes:
        return True
    try:
        return input("Type WRITE to program the pager: ").strip() == "WRITE"
    except EOFError:
        return False


def cmd_write(a, port=None, image_from_file=None) -> int:
    r1, r2 = proto.load_routines(a.exe)
    own_port = port is None
    port = port or open_port(a.port)
    log = TrafficLog(a.log) if a.log else None
    link = proto.Link(port, log=log)
    say = (lambda m: print(f"  {m}", file=sys.stderr)) if not a.quiet else None
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        # 1. read + backup
        print("Step 1/3: reading current codeplug (backup)", file=sys.stderr)
        try:
            ident, current = proto.read_codeplug(link, r1, r2, progress=say)
        except proto.ProtocolError as e:
            print(f"READ FAILED, nothing written: {e}", file=sys.stderr)
            return 1
        os.makedirs(a.out, exist_ok=True)
        backup = os.path.join(a.out, f"{ident.serial.strip()}_{stamp}_before-write.bin")
        with open(backup, "wb") as f:
            f.write(current)
        print(f"Backup saved: {backup}")

        # 2. build new image
        try:
            if image_from_file is not None:
                if os.path.getsize(image_from_file) != proto.CODEPLUG_SIZE:
                    raise ced.EditError("restore needs a raw 256-byte .bin read from a pager (MEMOEXP archive "
                                        "files differ from the pager image, e.g. empty code B stored as 'None')")
                new = codeplug.load(image_from_file)
                img_serial = new[0x2F:0x39].decode("latin1")
                if img_serial != ident.serial and not a.any_serial:
                    raise ced.EditError(f"file is from pager {img_serial!r}, this pager is {ident.serial!r} "
                                        "(use --any-serial to force)")
                if new[proto.CODEPLUG_VERSION_OFFSET] != proto.CODEPLUG_VERSION:
                    raise ced.EditError("file byte 0x2E is not 0x06; not a Memo Express codeplug image?")
                warnings = ced.validate(bytearray(new))
            else:
                new, warnings = apply_edits(current, a)
        except (ced.EditError, ValueError) as e:
            print(f"EDIT REFUSED, nothing written: {e}", file=sys.stderr)
            return 1
        for w in warnings:
            print(f"WARNING: {w}")
        show_changes(current, new)
        if new == current:
            print("Pager already has this configuration. Nothing to write.")
            return 0
        if a.dry_run:
            print("Dry run: nothing written.")
            return 0
        if not _confirm(a):
            print("Not confirmed. Nothing written.")
            return 1

        # 3. program + verify
        print("Step 2/3: programming", file=sys.stderr)
        time.sleep(0.5)
        try:
            back = proto.write_codeplug(link, r1, r2, new, ident.serial, progress=say)
        except proto.WriteError as e:
            print(f"\nWRITE FAILED: {e}", file=sys.stderr)
            print("The pager's EEPROM may be partly written. To put back the previous state:\n"
                  f"  .venv/bin/python motorola/tools/tatoo_prog.py restore {backup}", file=sys.stderr)
            return 4
        except proto.ProtocolError as e:
            print(f"WRITE NOT STARTED, nothing written: {e}", file=sys.stderr)
            return 1
        print("Step 3/3: verified, read-back is identical to the new image", file=sys.stderr)
        after = os.path.join(a.out, f"{ident.serial.strip()}_{stamp}_after-write.bin")
        with open(after, "wb") as f:
            f.write(back)
        print(f"WRITE OK. New codeplug saved: {after}")
        return 0
    finally:
        if own_port:
            port.close()


def _add_common(p):
    p.add_argument("--port", default="/dev/ttyUSB0")
    p.add_argument("--exe", default=DEFAULT_EXE, help="path to MEMOEXP.EXE R02.00.00")
    p.add_argument("--out", default=DEFAULT_OUT, help="directory for .bin files")
    p.add_argument("--log", help="also log raw serial traffic (serial_tap format)")
    p.add_argument("-q", "--quiet", action="store_true")


def _add_edits(p):
    p.add_argument("--ric", help="code A RIC (7 digits)")
    p.add_argument("--ric-b", help="code B RIC, or 'none'")
    p.add_argument("--functions-a", help="4 letters from X/N/A, e.g. NAAA")
    p.add_argument("--functions-b", help="4 letters from X/N/A")
    p.add_argument("--powerup", help="power-up screen text, max 12 chars")
    p.add_argument("--inventory", help="inventory control number, max 10 chars")
    p.add_argument("--set", action="append", metavar="NAME=on|off", help="option flag (repeatable)")
    p.add_argument("--allow-unconfirmed", action="store_true", help="allow function type T (inferred encoding)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"tatoo_prog {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="read the codeplug from the pager (read-only)")
    _add_common(r)
    r.add_argument("--compare", help="compare with a reference .bin or MEMOEXP archive")
    e = sub.add_parser("edit", help="apply edits to a codeplug file offline")
    e.add_argument("infile")
    e.add_argument("--out", required=True, help="output .bin")
    _add_edits(e)
    w = sub.add_parser("write", help="edit the pager's codeplug (backup, confirm, program, verify)")
    _add_common(w)
    _add_edits(w)
    w.add_argument("--dry-run", action="store_true", help="read + show changes only")
    w.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    rs = sub.add_parser("restore", help="write a saved .bin back to the pager")
    rs.add_argument("file")
    _add_common(rs)
    rs.add_argument("--dry-run", action="store_true")
    rs.add_argument("--yes", action="store_true")
    rs.add_argument("--any-serial", action="store_true", help="allow an image from a different pager")
    a = ap.parse_args(argv)
    if a.cmd == "read":
        return cmd_read(a)
    if a.cmd == "edit":
        return cmd_edit(a)
    if a.cmd == "write":
        return cmd_write(a)
    if a.cmd == "restore":
        return cmd_write(a, image_from_file=a.file)
    return 2


if __name__ == "__main__":
    sys.exit(main())
