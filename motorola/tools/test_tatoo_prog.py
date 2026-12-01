#!/usr/bin/env python3
"""Replay test for tatoo_prog read, with no hardware.

A FakePager replays the pager side of the real MEMOEXP capture. The pager's bytes are released
only after the tool has sent exactly the bytes MEMOEXP sent before them. So the test proves the
tool's transmit stream is byte-identical to MEMOEXP's, and that it decodes the reply correctly.

    .venv/bin/python -I motorola/tools/test_tatoo_prog.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import codeplug  # noqa: E402
import memoexp_proto as proto  # noqa: E402
import sim_pager  # noqa: E402
import parse_capture  # noqa: E402
import tatoo_prog  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CAPTURE = os.path.join(REPO, "motorola", "captures", "2026-12-01_read_x2_original.log")
ORIGINAL = os.path.join(REPO, "motorola", "codeplugs", "ORIGINAL_723IYA37H5_2026-12-01.bin")

FAKE_NOW = [0.0]


def _fake_sleep(sec):  # no real delays; advance a fake clock instead
    FAKE_NOW[0] += sec


proto.time.sleep = _fake_sleep


class FakePager:
    def __init__(self, events, corrupt_at=None, strict=True):
        self.strict = strict
        self.diverged = 0
        self.script = []  # list of ('PC', bytes) / ('PG', bytes), merged runs
        for _, who, data in events:
            if self.script and self.script[-1][0] == who:
                self.script[-1] = (who, self.script[-1][1] + data)
            else:
                self.script.append((who, data))
        self.i = 0
        self.expect = b""
        self.rx = bytearray()
        self.sent = bytearray()
        self.corrupt_at = corrupt_at
        self._advance()

    def _advance(self):
        while self.i < len(self.script) and not self.expect:
            who, data = self.script[self.i]
            self.i += 1
            if who == "PG":
                self.rx += data
            else:
                self.expect = data

    def write(self, data):
        for b in data:
            self.sent.append(b)
            if self.diverged:
                continue
            if not self.expect or b != self.expect[0]:
                if self.strict:
                    want = f"0x{self.expect[0]:02X}" if self.expect else "nothing"
                    raise AssertionError(f"byte #{len(self.sent)}: tool sent 0x{b:02X}, MEMOEXP sent {want}")
                self.diverged = len(self.sent)  # lenient: stop following the script, just record
                continue
            self.expect = self.expect[1:]
            self._advance()
        if self.corrupt_at is not None and len(self.rx) > self.corrupt_at:
            self.rx[self.corrupt_at] ^= 0x01
            self.corrupt_at = None
        return len(data)

    def read(self, n):
        out = bytes(self.rx[:n])
        del self.rx[:n]
        return out

    def flush(self):
        pass

    def close(self):
        pass


def session_events():
    return parse_capture.sessions(parse_capture.load(CAPTURE))[0]


def run_read(port, extra=()):
    with tempfile.TemporaryDirectory() as td:
        args = types.SimpleNamespace(exe=tatoo_prog.DEFAULT_EXE, port="FAKE", log=None, out=td,
                                     compare=ORIGINAL, quiet=True)
        for k, v in extra:
            setattr(args, k, v)
        rc = tatoo_prog.cmd_read(args, port=port)
        files = os.listdir(td)
        data = open(os.path.join(td, files[0]), "rb").read() if files else None
        return rc, files, data


def main() -> int:
    ok = True

    # 1. Normal read: byte-identical TX, decoded codeplug equals the committed backup
    fake = FakePager(session_events())
    rc, files, data = run_read(fake)
    exact = fake.i == len(fake.script) and not fake.expect
    print(f"[1] replay read: rc={rc} saved={files} all MEMOEXP bytes sent={exact} sent={len(fake.sent)} B")
    ok &= rc == 0 and data == open(ORIGINAL, "rb").read() and exact and files[0].startswith("723IYA37H5_")

    # 2. A corrupted codeplug byte must be rejected (checksum), nothing saved
    ev = session_events()
    pg_before_cp = 1 + 25 + 2  # wake reply + ident + 2 routine results
    fake = FakePager(ev, corrupt_at=pg_before_cp + 100)
    rc, files, _ = run_read(fake)
    print(f"[2] corrupted byte: rc={rc} saved={files}")
    ok &= rc == 1 and not files

    # 3. Password-protected pager: must stop before uploading anything
    ev = session_events()
    t, who, d = ev[25]  # status byte event (C1)
    assert d == b"\xC1", d
    ev[25] = (t, who, b"\x3E")
    fake = FakePager(ev, strict=False)
    rc, files, _ = run_read(fake)
    sent_after_ident = bytes(fake.sent[fake.diverged - 1:]) if fake.diverged else b""
    print(f"[3] password set: rc={rc} saved={files} sent after ident={sent_after_ident.hex(' ')}")
    ok &= rc == 1 and not files and sent_after_ident == b"\xC1"  # only the END byte, no uploads

    ok &= write_tests()
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


# ------------------------------------------------------------------ write path, against SimPager
ROUTINES = proto.load_routines(tatoo_prog.DEFAULT_EXE)
ORIG = open(ORIGINAL, "rb").read()


def wargs(td, **kw):
    base = dict(exe=tatoo_prog.DEFAULT_EXE, port="SIM", log=None, out=td, quiet=True, dry_run=False, yes=True,
                ric=None, ric_b=None, functions_a=None, functions_b=None, powerup=None, inventory=None, set=None,
                allow_unconfirmed=False, any_serial=False)
    base.update(kw)
    return types.SimpleNamespace(**base)


def run_write(sim, image_file=None, **kw):
    import contextlib, io
    with tempfile.TemporaryDirectory() as td:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = tatoo_prog.cmd_write(wargs(td, **kw), port=sim, image_from_file=image_file)
        return rc, sorted(os.listdir(td)), out.getvalue()


def check(label, cond, detail=""):
    print(f"[W] {label}: {'ok' if cond else 'FAILED'} {detail}")
    return cond


def write_tests() -> bool:
    ok = True
    # read via simulator == eeprom
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    ident, cp = proto.read_codeplug(proto.Link(sim), *ROUTINES)
    ok &= check("sim read", cp == ORIG and ident.serial == "723IYA37H5")

    # power-up text change
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    rc, files, out = run_write(sim, powerup="  HELLO")
    ok &= check("write power-up", rc == 0 and sim.eeprom[0x71:0x7D] == b"  HELLO     " and sim.writes == 2
                and any("before-write" in f for f in files) and any("after-write" in f for f in files),
                f"rc={rc} files={files}")
    changed = [i for i in range(256) if sim.eeprom[i] != ORIG[i]]
    ok &= check("  only power-up bytes changed", all(0x71 <= i < 0x7D for i in changed), str([hex(i) for i in changed]))

    # RIC change, frame bytes follow; decoder agrees
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    rc, _, out = run_write(sim, ric="1234567", functions_a="AAAA")
    ok &= check("write RIC 1234567 + AAAA", rc == 0 and tatoo_prog.ced.get_ric(sim.eeprom, "A") == 1234567
                and sim.eeprom[0x62] == 0xFF and sim.eeprom[0x66:0x68] == b"\xDB\x03", f"rc={rc}")

    # restore original afterwards
    rc, _, _ = run_write(sim, image_file=ORIGINAL)
    ok &= check("restore original", rc == 0 and bytes(sim.eeprom) == ORIG, f"rc={rc}")

    # dry run and refused confirmation write nothing
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    rc, _, _ = run_write(sim, powerup="X", dry_run=True)
    ok &= check("dry run writes nothing", rc == 0 and sim.writes == 0 and "program" not in sim.log)
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    tatoo_prog.input = lambda prompt="": "no"
    rc, _, _ = run_write(sim, powerup="X", yes=False)
    del tatoo_prog.input
    ok &= check("unconfirmed writes nothing", rc == 1 and sim.writes == 0 and "program" not in sim.log)

    # no-op edit
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    rc, _, out = run_write(sim, powerup="     TATOO")
    ok &= check("no-op detected", rc == 0 and sim.writes == 0 and "Nothing to write" in out)

    # invalid edits refused before programming
    for kw, why in ((dict(ric_b="0653036"), "frame mismatch"), (dict(ric="2007665"), "sync-word RIC"),
                    (dict(powerup="0653027"), "code in power-up"), (dict(set=["disable_pager=on"]), "unsupported flag"),
                    (dict(set=["ota=on"], functions_a="NNNN"), "OTA without alpha")):
        sim = sim_pager.SimPager(ORIG, ROUTINES)
        rc, _, out = run_write(sim, **kw)
        ok &= check(f"refused: {why}", rc == 1 and sim.writes == 0 and "program" not in sim.log, out.strip().splitlines()[-1][:90])

    # password pager: nothing beyond ident
    sim = sim_pager.SimPager(ORIG, ROUTINES, password=True)
    rc, _, _ = run_write(sim, powerup="X")
    ok &= check("password pager untouched", rc == 1 and sim.writes == 0 and not any("pwd" in e for e in sim.log))

    # restore from a different pager / from an archive refused
    with tempfile.TemporaryDirectory() as td:
        other = bytearray(ORIG); other[0x2F:0x39] = b"000AAA0000"
        pth = os.path.join(td, "other.bin"); open(pth, "wb").write(other)
        sim = sim_pager.SimPager(ORIG, ROUTINES)
        rc, _, _ = run_write(sim, image_file=pth)
        ok &= check("restore other-pager image refused", rc == 1 and sim.writes == 0)
    arch = os.path.join(REPO, "motorola/dosbox_c/MEMOEXP/ARCHIVE.DIR/ORIGINAL")
    sim = sim_pager.SimPager(ORIG, ROUTINES)
    rc, _, _ = run_write(sim, image_file=arch)
    ok &= check("restore from MEMOEXP archive refused", rc == 1 and sim.writes == 0)

    # faults during programming
    sim = sim_pager.SimPager(ORIG, ROUTINES, nak_half=1)
    rc, _, out = run_write(sim, powerup="X")
    ok &= check("NAK on half 1 -> error + restore hint", rc == 4 and "restore" in out and sim.writes == 0)
    sim = sim_pager.SimPager(ORIG, ROUTINES, corrupt_write_byte=0x75)
    rc, _, out = run_write(sim, powerup="X")
    ok &= check("corrupted EEPROM byte caught by read-back", rc == 4 and "0x75" in out)
    sim = sim_pager.SimPager(ORIG, ROUTINES, stop_after_half=1)
    rc, _, out = run_write(sim, powerup="X")
    ok &= check("pager silent after half 1 -> error + restore hint", rc == 4 and "restore" in out)
    # Regression for the 2026-12-01 hardware failure: pager loses a byte sent right after its ack.
    clock = lambda: FAKE_NOW[0]
    sim = sim_pager.SimPager(ORIG, ROUTINES, turnaround=0.03, clock=clock)
    rc, _, _ = run_write(sim, powerup="  HELLO")
    ok &= check("turnaround: write with HALF_GAP succeeds", rc == 0 and sim.dropped == 0 and sim.writes == 2,
                f"rc={rc} dropped={sim.dropped}")
    saved, proto.HALF_GAP = proto.HALF_GAP, 0.0
    sim = sim_pager.SimPager(ORIG, ROUTINES, turnaround=0.03, clock=clock)
    rc, _, out = run_write(sim, powerup="  HELLO")
    proto.HALF_GAP = saved
    ok &= check("turnaround: without gap reproduces hardware failure", rc == 4 and sim.writes == 1 and sim.dropped >= 1,
                f"rc={rc} writes={sim.writes} dropped={sim.dropped}")
    return ok


if __name__ == "__main__":
    sys.exit(main())
