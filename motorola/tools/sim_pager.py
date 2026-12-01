"""Simulated Memo Express for testing tatoo_prog without hardware.

It behaves like the pager's boot ROM plus MEMOEXP's two RAM routines, as reverse-engineered:
  AA -> BB + ident; upload frame #1 -> 42; upload frame #2 -> 49; then a command loop:
  5A -> 256 bytes + sum8; A7 -> [128 + sum8 -> 55] x2 (EEPROM 00-7F then 80-FF), bad sum -> 93 and
  back to ROM; C1 -> idle.
Faults: nak_half (1 or 2), corrupt_write_byte (index stored with a flipped bit), stop_after_half
(pager goes silent), password (status 3E), wrong upload checksum detection.
"""
from __future__ import annotations

import memoexp_proto as proto


class SimPager:
    def __init__(self, eeprom: bytes, routines: tuple[bytes, bytes], serial="723IYA37H5", password=False,
                 nak_half=None, corrupt_write_byte=None, stop_after_half=None, variant=b"E1",
                 turnaround=None, clock=None):
        self.eeprom = bytearray(eeprom)
        self.r1, self.r2 = routines
        self.serial = serial
        self.password = password
        self.nak_half = nak_half
        self.corrupt_write_byte = corrupt_write_byte
        self.stop_after_half = stop_after_half
        self.variant = variant
        self.state = "idle"
        self.buf = bytearray()
        self.rx = bytearray()   # bytes waiting for the PC to read
        self.log = []           # (event) list
        self.writes = 0
        self.half = 0
        self.dead = False
        # Line turnaround: a byte arriving less than `turnaround` s (per `clock`) after the pager's last
        # reply, at the start of a codeplug half, is lost, as observed on real hardware.
        self.turnaround = turnaround
        self.clock = clock
        self.t_reply = None
        self.dropped = 0

    # pyserial-like interface
    def write(self, data):
        for b in data:
            self._byte(b)
        return len(data)

    def read(self, n):
        out = bytes(self.rx[:n])
        del self.rx[:n]
        return out

    def flush(self):
        pass

    def reset_input_buffer(self):
        self.rx.clear()

    def close(self):
        pass

    def _reply(self, data: bytes):
        if not self.dead:
            self.rx += data
            if self.clock:
                self.t_reply = self.clock()

    def _upload(self, b, expect_payload, ok_reply, next_state):
        self.buf.append(b)
        if len(self.buf) >= 4:
            n = (self.buf[0] << 8) | self.buf[1]
            if len(self.buf) == 4 + n:
                payload, s = bytes(self.buf[4:-1]), self.buf[-1]
                self.buf.clear()
                if proto.sum8(payload) != s or not expect_payload(payload):
                    self._reply(bytes([proto.ROUTINE_BAD_CHECKSUM]))
                    self.state = "rom"
                else:
                    self._reply(bytes([ok_reply]))
                    self.state = next_state

    def _byte(self, b):
        st = self.state
        if b == proto.END and st in ("idle", "rom", "cmd", "pwd"):
            self.state, self.half = "idle", 0
            self.log.append("end")
            return
        if st == "idle":
            if b == proto.WAKE:
                status = proto.STATUS_PASSWORD_REQUIRED if self.password else proto.STATUS_NO_PASSWORD
                self._reply(bytes([0xBB, 0x0A]) + self.variant + b" " * 10 + self.serial[::-1].encode() + bytes([status]))
                self.state = "up1" if not self.password else "pwd"
                self.log.append("wake")
        elif st == "pwd":
            self.log.append(f"pwd-byte {b:02X}")  # tool must never get here
        elif st == "up1":
            self._upload(b, lambda p: p[:-10] == self.r1, proto.ROUTINE1_OK, "up2")
        elif st == "up2":
            self._upload(b, lambda p: p == self.r2, 0x49, "cmd")
        elif st == "cmd":
            if b == proto.READ_CODEPLUG:
                self.log.append("read")
                self._reply(bytes(self.eeprom) + bytes([proto.sum8(self.eeprom)]))
            elif b == proto.PROGRAM_CODEPLUG:
                self.log.append("program")
                self.state, self.half, self.buf = "wh", 1, bytearray()
            else:
                self.state = "rom"
        elif st == "wh":
            if (self.turnaround and not self.buf and self.t_reply is not None
                    and self.clock() - self.t_reply < self.turnaround):
                self.dropped += 1
                return
            self.buf.append(b)
            if len(self.buf) == 129:
                data, s = self.buf[:128], self.buf[128]
                self.buf = bytearray()
                h = self.half
                if proto.sum8(data) != s or self.nak_half == h:
                    self._reply(bytes([proto.HALF_NAK]))
                    self.state = "rom"
                    return
                base = 0 if h == 1 else 128
                for i, v in enumerate(data):
                    if self.corrupt_write_byte == base + i:
                        v ^= 0x10
                    self.eeprom[base + i] = v
                self.writes += 1
                self.log.append(f"half{h}")
                if self.stop_after_half == h:
                    self.dead = True
                    return
                self._reply(bytes([proto.HALF_ACK]))
                if h == 1:
                    self.half = 2
                else:
                    self.state, self.half = "cmd", 0
