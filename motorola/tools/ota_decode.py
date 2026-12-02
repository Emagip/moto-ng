#!/usr/bin/env python3
"""Exploratory decoder for captured ADVSROTA OTA payloads (from tap_terminal_sim.py logs).

Pulls every captured BLOCK payload, prints it as text and hex, and offers a first interpretation
based on US 5,247,519 (the OTA programming-field structure). The Memo Express byte-exact format is
unconfirmed, so treat the breakdown as a hypothesis to refine once real payloads are in hand.

    .venv/bin/python motorola/tools/ota_decode.py motorola/captures/raw/ota_capture.log
"""
from __future__ import annotations

import re
import sys


def payloads_from_log(path: str):
    """Return the list of payload strings the simulator decoded (its '  payload[N]=...' notes)."""
    out = []
    for line in open(path):
        m = re.search(r"payload\[\d+\]=(.+)$", line.strip())
        if m:
            out.append(eval(m.group(1), {"__builtins__": {}}))  # the repr we wrote, safe chars only
    return out


def nibbles_low(s: str) -> bytes:
    """Patent FIG. 11 idea: each char carries a 4-bit value in its low nibble; pair them into bytes."""
    vals = [ord(c) & 0x0F for c in s]
    if len(vals) % 2:
        vals.append(0)
    return bytes((vals[i] << 4) | vals[i + 1] for i in range(0, len(vals), 2))


def classify(s: str):
    """Per the patent: unmasked data has bits 5,6,7 = 010/110; masked = 001/111."""
    kinds = []
    for c in s:
        hi = (ord(c) >> 5) & 7
        kinds.append({0b010: "u", 0b110: "u", 0b001: "m", 0b111: "m"}.get(hi, "?"))
    return "".join(kinds)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__)
        return 2
    pls = payloads_from_log(args[0])
    if not pls:
        print("no BLOCK payloads found in", args[0])
        return 1
    print(f"{len(pls)} payload block(s)\n")
    for i, s in enumerate(pls, 1):
        b = s.encode("latin1")
        print(f"=== block {i}: {len(s)} chars")
        print("  text :", repr(s))
        print("  hex  :", b.hex(" "))
        print("  class:", classify(s), "  (u=unmasked m=masked ?=other, per US5247519 fig.11)")
        print("  low-nibble bytes:", nibbles_low(s).hex(" "))
    print("\nNote: structure per US5247519 is security-field + programming-field(command, data blocks,"
          "\nend marker, checksum). Mapping these onto real bytes needs captured data; this is a starting point.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
