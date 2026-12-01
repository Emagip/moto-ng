# Motorola Memo Express (Tatoo 21): programming protocol notes

Source: static analysis of `motorola/memoexp/MEMOEXP.EXE`, Motorola PPS R02.00.00
(SHA-256 `2bc72810…3c940`, see `downloads/SHA256SUMS`).

Addresses are written `SEG:OFF` in the relocated load image (load segment 0). DGROUP is
`0x342C`, so a data offset `DS:xxxx` is at file offset `0x5600 + 0x342C0 + xxxx`.

Status tags:
- **[C] Confirmed in code:** read directly from the disassembly.
- **[H] Hypothesis:** an inference that still needs a live capture.

## 1. Toolchain and serial driver
- **[C]** Built with Borland C++ (1991). The serial layer is the Greenleaf CommLib
  interrupt-driven 8250/16450 driver in segment `2081`, which programs the UART directly.
  Plain DOSBox serial emulation is a likely failure point, so DOSBox-X `directserial` or real DOS is preferred.
- **[C]** The protocol module is segment `1811`, and its main transaction function is `1811:01C8`.
  The parameter `di` selects the mode: `0` = read, `1` = program.
- **[C]** The error display/dispatch function is `1393:000F`. Its code→message table is at
  `1393:0E1D` (98 codes, with handler pointers at +0xC4). The full mapping is in section 6.

## 2. Line settings
- **[C]** `1811:0207`: the port is opened with baud `0x0960` = **2400**, parity `'N'`, **8** data bits and **1** stop bit.
  - This differs from the "9600" in Ron Whitney's generic *Poor Man's UPA* note.
  - The Advisor package (goshante) also uses 2400.
- **[C]** Byte-receive timeout is `0x7D0` = 2000 ms (`1811:0CC9`).
- **[C]** The PC inserts a 50 ms pause (`0x32`) before most command bytes.
- **[C]** After each 128-byte write half it waits 3700 ms (`0xE74`) for the EEPROM to finish.

## 3. Echo handling (single-wire vs split lines)
- **[C]** `1811:0289..02CF`: the PC sends `0xAA` and waits for one byte, up to 7 tries.
  - If the first byte received is `0xAA` itself, the flag `DS:7F23` = 1 ("echo mode": the line
    loops TX back into RX). From then on **every byte the PC sends is read back and discarded**
    before the real reply is read.
  - Otherwise there is no echo.
- A new tool must support both modes. Detect the mode the same way: send `AA`, and if `AA` comes back, read one more byte.

## 4. Transaction sequence (read and program)
Notation: `PC→` is a byte sent by the PC and `←P` is a byte from the pager. Echoes are omitted.

1. **Wake/handshake.** `PC→ AA`, then `←P r` (any byte; skip it if it's the echo).
2. **Identification block [C]** (`1811:0312..03E9`):
   | bytes | stored at | meaning |
   |---|---|---|
   | 1 | `DS:A353` | pager type. Accepted range 2..11 (`1811:124C`) |
   | 2 | `DS:A34E` | variant string, compared with `"FX"`, `"E1"`, `"E2"` (`1811:1284`). **[H]** FX = US, E1 = Europe 1 (French/German), E2 = Europe 2 |
   | 10 | `DS:A336` | Inventory Control Number (ASCII) |
   | 10 | far `[DS:1009]` | Serial number (ASCII). **[H]** It should equal the label value `723IYA37H5` |
   | 1 | local | status: `0x3E` = pager requires a password, `0xC1` = no password; any other value is error −220 |
   - If the type or variant is unknown, the PC sends `C1` (abort) and reports error −195 "incompatible SW version or pager type".
3. **Password (only if the status was `0x3E`).** The user enters the pager's 10-character password and the PC sends it.
   Then `←P 1 byte`, which `1811:0A59` checks. The software allows a limited number of tries;
   help text and gbppr.net say about 8 wrong entries disable the pager. **Never guess.**
   If the password is unknown, stop.
4. **Upload RAM routine #1 [C]** (`1811:057F..0749`):
   - `PC→ 00 97 00 A1`. Built by `sprintf("%c%c%c%c", 0x00, 0x97, 0x00, 0xA1)`.
     **[H]** This is a 16-bit length (0x0097 = 151 = payload + checksum) followed by a 16-bit load address
     (0x00A1 in MCU RAM).
   - `PC→` 140 bytes from `DS:7E97` (68HC05 machine code), then 10 bytes (the password field), then
     1 byte = 8-bit sum of those 150 bytes (`1811:1267` is a plain additive checksum).
   - `←P` result: `0x42` ('B') = OK, `0x86` = checksum error (−234), `0x07` = pager disabled/corrupted (−210),
     any other value = error −233.
5. **Upload RAM routine #2 [C]** (`1811:0751..084C`):
   - `PC→ 00 C8 00 A1`, then 199 bytes from `DS:7DD0`, then 1 byte sum.
   - `←P` result: `0x86` = S19 checksum failed (−235); anything else continues. **[H]** The routine replies `0x49` ('I') when ready.
   - The disassembled routine (6805) waits for a command byte: `0x5A` = read, `0xA7` = write; anything else exits.
6. **Program (mode 1 only) [C]** (`1811:0857..08BA`, `1811:0D2B`):
   - `PC→ A7`.
   - `PC→` codeplug bytes `0x00..0x7F`, then the 1-byte sum of those 128 bytes, then a 3.7 s wait.
     `←P` reply: `0x55` = ACK, `0x93` = CP checksum error (−240), other = ack error (−239), none = −238.
   - `PC→` bytes `0x80..0xFF`, then the sum, then 3.7 s. Same ACK rules.
   - **[C]** The routine writes the received half to EEPROM after verifying the sum.
7. **Read (both modes) [C]** (`1811:08BD..0946`):
   - `PC→ 5A`, then `←P` **256 bytes** of codeplug, then `←P` 1 byte = 8-bit sum of the 256 bytes.
   - Read mode: the sum is checked (`1811:115A`, error −229) and the bytes are copied to the codeplug buffer `DS:9CA1`.
   - Program mode: the read-back sum must equal sum(half1) + sum(half2), and every byte must match (`1811:1216`).
     Otherwise −229 or −230 "pager was not properly programmed".
8. **End [C].** `PC→ C1`, and the port is closed.

**Codeplug size: 256 bytes.** **[C]** The buffer is `DS:9CA1`, read and written as exactly 0x100 bytes.

## 4b. Confirmed by live capture (2026-12-01, `captures/2026-12-01_read_x2_original.log`)
These come from two F3 READs of the user's Tatoo 21, made through DOSBox-X nullmodem and `serial_tap.py` with a 3.3 V USB-UART.
The two codeplugs were identical, and both checksums were OK.
- **Echo:** none. The interface has split TX and RX.
- **Wake reply to `AA`:** `BB`. The ID block follows immediately and arrives about 1.2 s after `AA`.
- **Type:** `0x0A` (10). **Variant:** `"E1"` (Europe 1, French). **ICN:** 10 spaces.
- **Serial:** sent **reversed** (`"5H73AYI327"` = label `723IYA37H5`).
- **Status:** `C1`, so no password is set.
- **RAM routine #1 result:** `42` ('B'). The password field was sent as 10 × `00`.
- **RAM routine #2 result:** `49` ('I').
- **Codeplug read timing:** after `5A`, the first byte arrives +11 ms and byte 257 arrives +1.077 s. That's simply wire speed (257 × 10 bits at 2400 baud = 1.07 s).
  The 2 s total timeout therefore leaves only about 0.9 s of margin. The earlier −223 with `directserial` was most likely byte loss or latency in that path. **Use the nullmodem + tap path.**
- **Session:** `AA` → ID → upload #1 → `42` → upload #2 → `49` → `5A` → 256 + 1 → `C1`. Total about 4 s.

First look at the codeplug. Everything below is **[H]** until confirmed by field diffs.
| offset | content |
|---|---|
| 0x2E | `06`, then 0x2F–0x38 = `723IYA37H5`: the serial, stored forwards |
| 0x39–0x42 | 10 spaces: Inventory Control Number |
| 0x1F–0x2D | `&)PHAA31P8A3OB6`: unknown, possibly a factory or model code |
| 0x71–0x7C | `"     TATOO  "`: probably the custom power-up screen text |
| 0x96–0xFF | all `00`: unused |

## 5. Next reverse-engineering steps
- [ ] Map codeplug offsets to fields (RIC A/B, baud, function types, options, power-up text, crystal drift):
  - **Statically:** trace the UI field handlers that read and write `DS:9CA1+n`.
  - **Dynamically:** read the pager, change one field in MEMOEXP, write to a *file archive* (F6) only,
    and diff the archive files. This needs no pager writes.
- [x] Confirm the ID-block and echo behaviour with a live capture (`tools/serial_tap.py`): done, see 4b.
- [ ] Find out how the pager enters this mode. The UPA notes say "pager is off and properly seated", and the
  wake byte `AA` is sent while the pager is off. **[H]** Its boot ROM listens on the programming contacts at power-up or while off.

## 5b. Which step failed: the "Communication Error" codes **[C]**
Each read in `1811:01C8` passes its own error code to the read routine `1811:0CC1`.
That routine calls the block-read `1C96:000A` with a **total** timeout of 2000 ms for the
whole block: the deadline is computed once at entry (`1C96:001F..002D`), not per byte.

| code | step that timed out |
|---|---|
| −190 | port open / no answer to `AA` after 7 tries |
| −193 | ID: pager type byte |
| −194 | ID: 2-byte variant |
| −196 | ID: 10-byte inventory number |
| −197 | ID: 10-byte serial |
| −198 | ID: status byte |
| −199 | echo of password bytes |
| −222 | password reply byte |
| −211 / −212 | echo of RAM routine #1 header / payload |
| −200 | RAM routine #1 result byte |
| −224 | echo of RAM routine #2 header / payload |
| −225 | echo of `A7` (program) |
| −226 | echo of `5A` (read) |
| **−223** | **the 256-byte codeplug block after `5A`** |
| −228 | codeplug checksum byte |
| −227 | echo of `C1` (end) |

So **−223 means all the earlier steps succeeded**: the wake, the ID block, both RAM uploads and the `5A` command.
Only the 256-byte reply failed to arrive in full within 2 s.
- At 2400 baud, 256 bytes take about 1.07 s on the wire, plus the pager's EEPROM read time per byte.
- The margin is small, so byte loss or latency in an emulated or USB UART is a likely cause.

## 6. Error codes (from `1393:0E1D`)
| code | message |
|---|---|
| −190 | DATA COMMUNICATIONS ERROR — check connection between PC & Univ Prog, pager off and properly seated |
| −191…−228 | Communication Error (timeouts at specific protocol steps; the code identifies the step) |
| −195 | incompatible SW version or pager type |
| −210/−211/−212 | The pager is disabled or corrupted |
| −229/−230 | The pager was not properly programmed |
| −231 | An unprogrammed pager was detected (defaults loaded) |
| −234 | Security Checksum has failed |
| −235 | S19 Checksum has failed |
| −236/−237 | first/second half of the codeplug has not been received |
| −238/−239 | Codeplug Acknowledge not received / error |
| −240 | CP Checksum error |
| −243 | pager removed from the programming nest during programming |
| −94 | This version of the Memo EXPRESS does not support UHF frequencies |
| −95 | Zif Receiver can only accept VHF frequencies |
| −92 | Crystal Drift value out of range |
| −1…−9 | RIC/code validation (7 digits, ranges 8–2007663, 2007672–2045055, 2045064–2097143, A & B in same frame) |
| −50…−73 | Frequency validation (bandsplit, synthesized VHF/280/900 rules) |

## 7. Write path details (static analysis, 2026-12-01)
- **Where the routines run.** The RAM routines execute at **$0100**: the self-check sums `$0100+x` and compares with `$0196` / `$01C7`.
  The `00 A1` in the upload header is therefore **not** the load address. **[H]** It's a ROM loader parameter.
- **Disassembly caveat.** Capstone 5's M680X backend **swaps BSET/BCLR** for the 6805: `1A b4` is BSET 5 but shows as "bclr 5".
  Read 6805 listings with that in mind.
- **Program command `A7` (routine #2 at $015C):**
  - BSET 5,$B4 marks the first half. It receives 128 bytes into RAM $0300–$037F and sums them.
  - It then receives the sum byte.
    - If the sum is wrong, it sends `93` and jumps to ROM ($4000). The session must be restarted.
    - If the sum is right, it writes the half to EEPROM through ROM calls $4011/$4017: first half → 0x00–0x7F, second half → 0x80–0xFF.
      Then it sends `55`.
  - After the first half it goes straight on to receive the second half; there's no second `A7`.
  - After the second half it returns to the command loop ($0125), so a `5A` read-back can follow in the same session. That's what MEMOEXP does.
- **Before programming, MEMOEXP forces byte 0x2E = 0x06** (descriptor `DS:0FCE`, set at `1811:057F`). That's the codeplug format/version byte.
  `tatoo_prog` refuses any image where it isn't 0x06.
- **Implementation.** `tools/memoexp_proto.py::write_codeplug`.
  - Tested against `tools/sim_pager.py`, a protocol-level simulator of the above, with fault injection:
    NAK, corrupted EEPROM byte, and the pager going silent mid-write.
  - The write path has **not yet** been compared with a real MEMOEXP program capture.
- **Pause before half 2 (hardware finding, 2026-12-01).** MEMOEXP waits **50 ms after the `55` ack before sending half 2** (`1811:0E70`).
  - The first native write sent half 2 immediately. Half 1 was programmed and acknowledged, but half 2 was never acknowledged
    (`captures/2026-12-01_native_write1_half2-no-ack.log`). The first byte was lost while the pager turned the line around.
  - No harm was done: without a complete half plus a matching checksum, routine #2 writes nothing.
  - Fixed with `HALF_GAP` = 100 ms before each half. `sim_pager.py` now models the turnaround, and a regression test reproduces the failure when the gap is removed.
