# Changelog

## v0.1.0 — 2026-12-01 — first release

First working native programmer for the Motorola Memo Express / Tatoo 21, tested on real hardware.

### tatoo_prog
- **`read`:** wake, identify, upload the RAM routines, read the 256-byte codeplug, verify its checksum, save and decode.
  On hardware its transmit stream is byte-identical to MEMOEXP's.
- **`write`:**
  - backs up first, applies the edits and enforces MEMOEXP's validation rules,
  - shows the decoded and byte-level changes, then asks for confirmation (`WRITE`),
  - programs both 128-byte halves (ack `55`), then reads everything back and compares.
  - `--dry-run` stops before programming.
- **`restore`:** writes a raw backup from the same pager back to it. The serial number is checked, and MEMOEXP archives are rejected.
- **`edit`:** applies the same edits to a file offline.
- **Editable fields:** RIC for codes A and B (all 4 POCSAG address codewords plus frame bytes, POCSAG 1200), function types X/N/A,
  power-up text, inventory number, and 14 confirmed option flags.
- **Refused:** password-protected pagers, DISABLE/password bits, non-1200 coding formats, T/M function types, and unmapped fields.

### Reverse engineering
- Serial protocol of MEMOEXP R02.00.00 (2400 8N1, two 68HC05 RAM routines, `5A` read, `A7` write) and its full error-code table.
- Codeplug map: around 40 fields from MEMOEXP's own descriptor table, confirmed by single-option archive diffs.
- RIC storage solved: four bit-reversed POCSAG address codewords, plus a frame-position table.

### Tools
- `codeplug.py` (show/diff/ric), `parse_capture.py`, `serial_tap.py`, DOSBox-X config, `sim_pager.py`, and the tests.

### Fixes found on hardware
- A pause is now made before each codeplug half (MEMOEXP waits 50 ms). Without it, the pager lost the first byte of half 2.
