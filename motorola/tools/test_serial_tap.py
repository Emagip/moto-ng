#!/usr/bin/env python3
"""Loop-mode self-test for serial_tap.py (no hardware, no pyserial needed).

Run from the repo root:  python -I motorola/tools/test_serial_tap.py
"""
import os
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 55555


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        log = os.path.join(td, "cap.log")
        p = subprocess.Popen(
            [sys.executable, "-I", os.path.join(HERE, "serial_tap.py"), "--port", str(PORT), "--log", log],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                try:
                    s = socket.create_connection(("127.0.0.1", PORT), timeout=1)
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                print("FAIL: could not connect"); return 1
            s.sendall(bytes([0xAA, 0x5A, 0xC1]))
            got = b""
            deadline = time.time() + 3
            while len(got) < 3 and time.time() < deadline:
                got += s.recv(16)
            s.close()
            time.sleep(0.3)
        finally:
            p.terminate(); p.wait(timeout=5)
        text = open(log).read()
        ok = got == bytes([0xAA, 0x5A, 0xC1]) and "PC>  AA 5A C1" in text and "<PG AA 5A C1" in text
        print(text, end="")
        print("PASS" if ok else f"FAIL: echoed={got!r}")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
