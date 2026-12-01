#!/usr/bin/env python3
"""Feature tests for tatoo_prog: MEMOEXP compatibility (offline) and real-pager write tests.

    .venv/bin/python -I motorola/tools/hwtest.py compat
    .venv/bin/python -I motorola/tools/hwtest.py hw --port /dev/ttyUSB0 --yes --report motorola/tests/...md

compat: for every single-option MEMOEXP archive, apply the same change with codeplug_edit to MEMOEXP's
        ORIGINAL archive and require byte-identical output. This proves our encoding equals MEMOEXP's.
hw:     for every editable field, program ORIGINAL+change, check the in-session read-back, then read
        again in a NEW session (persistence). Always restores ORIGINAL at the end, even on failure.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import codeplug as cpd  # noqa: E402
import codeplug_edit as ced  # noqa: E402
import memoexp_proto as proto  # noqa: E402
import tatoo_prog  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ARCH = os.path.join(REPO, "motorola", "dosbox_c", "MEMOEXP", "ARCHIVE.DIR")
ORIGINAL_BIN = os.path.join(REPO, "motorola", "codeplugs", "ORIGINAL_723IYA37H5_2026-12-01.bin")


def edit(img: bytes, fn) -> bytes:
    b = bytearray(img)
    fn(b)
    ced.validate(b)
    return bytes(b)


def flag(name, value):
    return lambda b: ced.set_flag(b, name, value)


def rics(a, b=None):
    return lambda b_: ced.set_rics(b_, a, b)


def chain(*fns):
    def f(b):
        for x in fns:
            x(b)
    return f


# archive name -> (edit, note). Leftovers: files saved after 19:36 also carry the REMALERT/ALARM changes.
LEFT = (flag("reminder_alert", False), flag("alarm", False))
COMPAT = {
    "ALARM": (flag("reminder_alert", False), "file name says ALARM; MEMOEXP table: reminder alert (0x02 b4)"),
    "REMALERT": (flag("alarm", False), "file name says REMALERT; MEMOEXP table: alarm (0x88 b5)"),
    "AONOFF": (flag("auto_on_off", False), ""),
    "INTLDATE": (flag("international_date", False), ""),
    "MSGFORM": (flag("message_formatting", True), ""),
    "OTA": (flag("ota", True), ""),
    "PRCSET": (flag("prc_charset", True), ""),
    "SCRLDISP": (flag("scrolling_display", False), ""),
    "SWREADSE.L": (flag("swap_read_select", True), ""),
    "TIMESTMP": (flag("time_stamping", False), ""),
    "BEEPBAD": (chain(flag("beep_on_bad_data", False), *LEFT), "+ leftover alarm/reminder changes"),
    "COMPSIL": (flag("completely_silent", True), "MEMOEXP forces dependent alerts off; so do we"),
    "HEARIMP": (chain(flag("hearing_impaired", True), *LEFT), "+ leftover alarm/reminder changes"),
    "POWERUPA": (lambda b: ced.set_powerup(b, "A"), ""),
    "A1234567": (rics(1234567), ""),
    "AALL1": (rics(1111111), ""),
    "AMAXVAL": (rics(2097143), ""),
    "CODECHAN": (rics(123456), "RIC decoded as 0123456"),
    **{f"A065302{i}": (rics(653020 + i), f"frame {(653020 + i) & 7}") for i in range(8)},
}
UNSUPPORTED = {
    "CTYPEA": "code type individual/group (0x01 b7): not editable yet",
    "ALLENGHT": "alert length (0x03 b2..1): choice encoding not mapped",
    "SEQL1": "sequential lockout (0x05): choice encoding not mapped",
    "OUTR7": "out of range (0x06): choice encoding not mapped",
    "512": "coding format change: frame tables only for 1200",
    "2400": "coding format change: frame tables only for 1200",
}


def cmd_compat(_a) -> int:
    orig = cpd.load(os.path.join(ARCH, "ORIGINAL"))
    ok = True
    rows = []
    for name, (fn, note) in sorted(COMPAT.items()):
        target = cpd.load(os.path.join(ARCH, name))
        ours = bytearray(edit(orig, fn))
        # MEMOEXP archives store an empty code B as "None\0"; our editor writes the pager form (FF).
        if ours[0x58:0x62] == ced.EMPTY_CODE and target[0x58:0x5D] == b"None\x00":
            ours[0x58:0x62] = target[0x58:0x62]
        diff = [i for i in range(256) if ours[i] != target[i]]
        res = "IDENTICAL" if not diff else "DIFF " + ", ".join(f"0x{i:02X}:{ours[i]:02X}/{target[i]:02X}" for i in diff)
        ok &= not diff
        rows.append((name, res, note))
        print(f"{name:11s} {res:12s} {note}")
    for name, why in sorted(UNSUPPORTED.items()):
        print(f"{name:11s} {'UNSUPPORTED':12s} {why}")
    print(f"\ncompat: {sum(r[1] == 'IDENTICAL' for r in rows)}/{len(rows)} identical to MEMOEXP" + ("" if ok else "  FAIL"))
    return 0 if ok else 1


def hw_cases(orig: bytes):
    cases = [
        ("power-up text '  HW TEST'", lambda b: ced.set_powerup(b, "  HW TEST")),
        ("inventory # 'HWTEST0001'", lambda b: ced.set_inventory(b, "HWTEST0001")),
        ("RIC A 1234567 (frame 7)", rics(1234567)),
        ("RIC A 0653024 (frame 0 special case)", rics(653024)),
        ("RIC A 0653027 + RIC B 0653035, functions B AAAA", chain(rics(653027, 653035),
                                                                  lambda b: ced.set_functions(b, "B", "AAAA"))),
        ("functions A AAAA", lambda b: ced.set_functions(b, "A", "AAAA")),
        ("functions A XNNA", lambda b: ced.set_functions(b, "A", "XNNA")),
    ]
    for name, (off, bit) in sorted(ced.FLAGS.items()):
        cur = (orig[off] >> bit) & 1
        cases.append((f"flag {name} {'on->off' if cur else 'off->on'}", flag(name, not cur)))
    return cases


def cmd_hw(a) -> int:
    orig = open(ORIGINAL_BIN, "rb").read()
    r1, r2 = proto.load_routines(tatoo_prog.DEFAULT_EXE)
    port = tatoo_prog.open_port(a.port)
    log = tatoo_prog.TrafficLog(a.log) if a.log else None
    link = proto.Link(port, log=log)
    results = []
    t_start = time.monotonic()
    try:
        ident, cur = proto.read_codeplug(link, r1, r2)
        if cur != orig:
            print("pager is not in the ORIGINAL state; refusing to start (restore first)")
            return 1
        cases = hw_cases(orig)
        if not a.yes and input(f"Run {len(cases)} write tests + restore on pager {ident.serial}? Type WRITE: ") != "WRITE":
            return 1
        for n, (name, fn) in enumerate(cases, 1):
            img = edit(orig, fn)
            changed = [i for i in range(256) if img[i] != orig[i]]
            t0 = time.monotonic()
            status, detail = "PASS", ""
            try:
                time.sleep(0.5)
                proto.write_codeplug(link, r1, r2, img, ident.serial)   # includes in-session read-back compare
                time.sleep(0.5)
                _, again = proto.read_codeplug(link, r1, r2)            # fresh session: persisted?
                if again != img:
                    status, detail = "FAIL", "new-session read differs at " + ", ".join(
                        f"0x{i:02X}" for i in range(256) if again[i] != img[i])
            except proto.ProtocolError as e:
                status, detail = "FAIL", str(e)
            dt_s = time.monotonic() - t0
            results.append((n, name, status, len(changed), f"{dt_s:.1f}", detail))
            print(f"[{n:2d}/{len(cases)}] {status} {name}  ({len(changed)} bytes, {dt_s:.1f} s) {detail}", flush=True)
            if status == "FAIL" and not a.keep_going:
                break
    finally:
        # always restore
        rest = "FAIL"
        for attempt in range(3):
            try:
                time.sleep(1.0)
                proto.write_codeplug(link, r1, r2, orig, "723IYA37H5")
                time.sleep(0.5)
                _, final = proto.read_codeplug(link, r1, r2)
                rest = "PASS (pager identical to ORIGINAL)" if final == orig else "FAIL (final read differs)"
                break
            except proto.ProtocolError as e:
                rest = f"FAIL attempt {attempt + 1}: {e}"
                print(f"restore: {rest}", flush=True)
        print(f"restore ORIGINAL: {rest}", flush=True)
        port.close()
    total = time.monotonic() - t_start
    if a.report:
        os.makedirs(os.path.dirname(a.report), exist_ok=True)
        with open(a.report, "w") as f:
            f.write(f"# Hardware write test: {dt.datetime.now():%Y-%m-%d %H:%M}\n\n")
            f.write(f"Pager {ident.serial} (type {ident.pager_type}, variant {ident.variant}). tatoo_prog "
                    f"{tatoo_prog.__version__}. Each case: program ORIGINAL+change, in-session read-back compare, "
                    "then a separate new-session read must equal the image. Total "
                    f"{total / 60:.1f} min.\n\n| # | change | result | bytes changed | time (s) | detail |\n|---|---|---|---|---|---|\n")
            for r in results:
                f.write("| " + " | ".join(str(x) for x in r) + " |\n")
            f.write(f"\n**Restore to ORIGINAL:** {rest}\n")
        print(f"report: {a.report}")
    passed = sum(r[2] == "PASS" for r in results)
    print(f"\nhw: {passed}/{len(results)} passed; restore: {rest}")
    return 0 if passed == len(results) and rest.startswith("PASS") else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("compat")
    h = sub.add_parser("hw")
    h.add_argument("--port", default="/dev/ttyUSB0")
    h.add_argument("--log")
    h.add_argument("--report")
    h.add_argument("--yes", action="store_true")
    h.add_argument("--keep-going", action="store_true", help="continue after a failed case")
    a = ap.parse_args(argv)
    return cmd_compat(a) if a.cmd == "compat" else cmd_hw(a)


if __name__ == "__main__":
    sys.exit(main())
