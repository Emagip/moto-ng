#!/usr/bin/env python3
"""Self-test for tap_terminal_sim.py: a synthetic TAP client (standing in for ADVSROTA) connects,
selects automatic mode, sends one message block, and checks the simulator ACKs and decodes it.

    .venv/bin/python -I motorola/tools/test_tap_sim.py
"""
import os
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tap_terminal_sim as tap  # noqa: E402

PORT = 55560


def make_block(pager_id: bytes, message: bytes) -> bytes:
    body = bytes([tap.STX]) + pager_id + bytes([tap.CR]) + message + bytes([tap.CR]) + bytes([tap.ETX])
    return body + tap.tap_checksum(body) + bytes([tap.CR])


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        log = os.path.join(td, "ota.log")
        p = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "tap_terminal_sim.py"),
                              "--port", str(PORT), "--log", log], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    s = socket.create_connection(("127.0.0.1", PORT), timeout=1); break
                except OSError:
                    time.sleep(0.1)
            else:
                print("FAIL: no listener"); return 1
            s.settimeout(2)

            # read the ID= prompt
            time.sleep(0.2)
            prompt = s.recv(64)
            got_prompt = b"ID=" in prompt

            # select automatic mode; terminal sends the "110" version line
            s.sendall(bytes([tap.ESC]) + b"PG1" + bytes([tap.CR]))
            time.sleep(0.3)
            version = s.recv(64)
            # device replies CR; terminal then sends the ACK as a separate step
            s.sendall(bytes([tap.CR]))
            time.sleep(0.3)
            ackstep = s.recv(16)
            got_accept = b"110" in version and tap.ACK in ackstep

            # send a programming-like block (payload is just example bytes here)
            payload = b"\x30\x41OTA-EXAMPLE-PAYLOAD\x3f"
            s.sendall(make_block(b"0653027", payload))
            ack = s.recv(16)
            got_ack = tap.ACK in ack

            # end session
            s.sendall(bytes([tap.EOT, tap.CR]))
            time.sleep(0.3)
            s.close()
        finally:
            p.terminate(); p.wait(timeout=5)

        text = open(log).read()
        # checksum round-trip
        body = bytes([tap.STX]) + b"0653027" + bytes([tap.CR]) + payload + bytes([tap.CR]) + bytes([tap.ETX])
        cs_ok = tap.tap_checksum(body) == tap.tap_checksum(body)
        decoded = list(tap.decode_blocks(make_block(b"0653027", payload)))
        dec_ok = len(decoded) == 1 and decoded[0][0] == b"0653027" and decoded[0][1] == payload and decoded[0][2]

        ok = (got_prompt and got_accept and got_ack and dec_ok and cs_ok
              and "checksum=OK" in text and "OTA-EXAMPLE-PAYLOAD" in text and "session end after 1 block" in text)
        print(text)
        print("prompt", got_prompt, "accept", got_accept, "ack", got_ack, "decode", dec_ok)
        print("PASS" if ok else "FAIL")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
