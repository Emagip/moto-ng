#!/usr/bin/env python3
"""Decode serial_tap.py captures of MEMOEXP sessions (see ../PROTOCOL_NOTES.md).

Splits a log into sessions (each starts with PC> AA), decodes the ID block,
locates the 256-byte codeplug returned after the 5A read command, checks its
additive checksum and optionally writes each codeplug to a .bin file.

    .venv/bin/python motorola/tools/parse_capture.py motorola/captures/raw/read1.log --out motorola/codeplugs
"""
from __future__ import annotations

import argparse
import os
import sys


def load(path):
    """Return list of (t, dir, bytes) events; dir is 'PC' or 'PG'."""
    ev = []
    for line in open(path):
        parts = line.split()
        if len(parts) < 3:
            continue
        t, d, data = float(parts[0]), parts[1], bytes(int(x, 16) for x in parts[2:])
        ev.append((t, "PC" if d.startswith("PC") else "PG", data))
    return ev


def sessions(ev):
    """Split on each PC> AA that is followed by a pager answer (the wake handshake)."""
    out, cur = [], []
    for e in ev:
        if e[1] == "PC" and e[2][:1] == b"\xAA" and cur and any(x[1] == "PG" for x in cur):
            out.append(cur)
            cur = []
        cur.append(e)
    if cur:
        out.append(cur)
    return out


def stream(sess, who):
    return b"".join(d for _, w, d in sess if w == who)


def decode(sess):
    pc, pg = stream(sess, "PC"), stream(sess, "PG")
    t0, t1 = sess[0][0], sess[-1][0]
    r = {"t0": t0, "dur": t1 - t0, "pc_len": len(pc), "pg_len": len(pg)}
    echo = len(pg) > 0 and pg[0] == 0xAA
    r["echo"] = echo
    p = pg[1:] if echo else pg
    if len(p) < 26:
        r["error"] = f"short ID block ({len(p)} bytes from pager)"
        return r
    r["wake_reply"] = p[0]
    r["type"] = p[1]
    r["variant"] = p[2:4].decode("latin1")
    r["icn"] = p[4:14].decode("latin1")
    r["serial_raw"] = p[14:24].decode("latin1")
    r["status"] = p[24]
    rest = p[25:]
    # Pager replies after the two RAM uploads: result of #1 ('B'), then reply after #2, then data.
    # Find the codeplug: after PC sends 5A, the pager sends 256 bytes + 1 sum byte.
    # Walk events to get the PG bytes received after the (last) PC> 5A.
    idx = None
    for i, (_, w, d) in enumerate(sess):
        if w == "PC" and d == b"\x5A":
            idx = i
    if idx is None:
        r["error"] = "no 5A read command in session"
        r["tail"] = rest
        return r
    after = b"".join(d for _, w, d in sess[idx + 1:] if w == "PG")
    if echo:
        after = after[1:]
    r["after_5a_len"] = len(after)
    if len(after) >= 257:
        cp, s = after[:256], after[256]
        r["codeplug"] = cp
        r["sum_rx"] = s
        r["sum_calc"] = sum(cp) & 0xFF
    r["pre_5a_replies"] = rest[: len(rest) - len(after)] if len(rest) >= len(after) else rest
    return r


def hexdump(b, base=0):
    lines = []
    for i in range(0, len(b), 16):
        chunk = b[i:i + 16]
        hx = " ".join(f"{x:02X}" for x in chunk)
        asc = "".join(chr(x) if 32 <= x < 127 else "." for x in chunk)
        lines.append(f"{base + i:02X}: {hx:<47}  {asc}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--out", help="directory to write codeplug_N.bin files")
    a = ap.parse_args(argv)
    ss = sessions(load(a.log))
    cps = []
    for n, s in enumerate(ss, 1):
        r = decode(s)
        print(f"=== session {n}: start {r['t0']:.1f}s, {r['dur']:.1f}s, PC sent {r['pc_len']} B, pager sent {r['pg_len']} B, echo={r['echo']}")
        if "type" in r:
            print(f"  wake reply   : {r['wake_reply']:02X}")
            print(f"  pager type   : {r['type']} (0x{r['type']:02X})")
            print(f"  variant      : {r['variant']!r}")
            print(f"  ICN          : {r['icn']!r}")
            print(f"  serial (raw) : {r['serial_raw']!r}  reversed: {r['serial_raw'][::-1]!r}")
            st = r["status"]
            print(f"  status       : {st:02X} ({'password required' if st == 0x3E else 'no password' if st == 0xC1 else 'unknown'})")
            if "pre_5a_replies" in r:
                print(f"  replies before 5A: {r['pre_5a_replies'].hex(' ').upper()}")
        if "error" in r:
            print(f"  ! {r['error']}")
        if "after_5a_len" in r:
            print(f"  bytes after 5A: {r['after_5a_len']}")
        if "codeplug" in r:
            ok = r["sum_rx"] == r["sum_calc"]
            print(f"  checksum     : rx {r['sum_rx']:02X} calc {r['sum_calc']:02X} -> {'OK' if ok else 'MISMATCH'}")
            print(hexdump(r["codeplug"]))
            cps.append((n, r["codeplug"], ok))
    if len(cps) > 1:
        same = all(c[1] == cps[0][1] for c in cps)
        print(f"\ncodeplugs identical across sessions: {same}")
    if a.out and cps:
        os.makedirs(a.out, exist_ok=True)
        for n, cp, ok in cps:
            p = os.path.join(a.out, f"codeplug_session{n}{'' if ok else '_BADSUM'}.bin")
            open(p, "wb").write(cp)
            print("wrote", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
