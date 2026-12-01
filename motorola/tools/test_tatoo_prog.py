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

import memoexp_proto as proto  # noqa: E402
import parse_capture  # noqa: E402
import tatoo_prog  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CAPTURE = os.path.join(REPO, "motorola", "captures", "2026-12-01_read_x2_original.log")
ORIGINAL = os.path.join(REPO, "motorola", "codeplugs", "ORIGINAL_723IYA37H5_2026-12-01.bin")

proto.time.sleep = lambda s: None  # no real delays in the test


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

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
