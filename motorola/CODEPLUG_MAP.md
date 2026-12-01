# Memo Express (Tatoo 21) codeplug map (256 bytes)

Bits are numbered 7 = MSB … 0 = LSB, and `off/bit/len` means "starting at bit `bit` of byte `off`, `len` bits".

Sources:
- **[T]** MEMOEXP's own field-descriptor table. The codec at `175E:0004` calls `193E:024A` with
  0x29-byte descriptors (`+0` byte offset, `+2` top bit, `+4` bit length, `+0xA` far ptr to label,
  `+0xC` far ptr to value storage, `+0x16` default, `+0x1E` choice count, `+0x28` flags).
  Unused variants point at offset `0x3E7` (999).
- **[D]** Confirmed by diffing archive files (`dosbox_c/MEMOEXP/ARCHIVE.DIR/`).
- **[V]** The value seen in the user's pager (`codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin`).

## Archive file format (`ARCHIVE.DIR\<name>`)
The archive is 512 ASCII characters: the 256 codeplug bytes as uppercase hex, with no header and no checksum.

It differs from a raw pager read in two ways:
- **Empty Code B** is stored as `"None\0"` (0x58–0x5C) instead of `FF`.
- **0x6C bits 3–2** are `01` in the archive but `00` in the pager. That's descriptor `24F3`, an unlabelled field
  MEMOEXP recomputes. **[H]** It's derived from frequency or receiver settings.

## Fields
| off | bit/len | field | notes / value in your pager |
|---|---|---|---|
| 0x00 | 7/8 | ? (internal) | `2B` |
| 0x01 | 7/1 | CODE TYPE (code A individual/group) **[T]** | |
| 0x01 | 6/1 | CODE TYPE (code B) **[T]** | |
| 0x01 | 5/1 | ? (choice) | |
| 0x01 | 4/1 | MESSAGE FORMATTING **[T]** | |
| 0x01 | 3/1 | ? | |
| 0x01 | 2/1 | TIME STAMPING **[T]** | |
| 0x01 | 1/2 | ? | |
| 0x02 | 7 | PAGER PASSWORD REQUIRED **[T]** | 0 in your pager (byte 0x02 = `30`) |
| 0x02 | 6 | PEOPLES REPUBLIC of CHINA **[T]** | |
| 0x02 | 5 | BEEP ON BAD DATA **[T]** | |
| 0x02 | 4 | REMINDER ALERT ENABLE **[T]** | |
| 0x02 | 3 | COMPLETELY SILENT **[T]** | |
| 0x02 | 2 | OTA ENABLED **[T]** | |
| 0x02 | 1 | SWAP READ/SELECT BUTTONS **[T]** | |
| 0x02 | 0 | ? | |
| 0x03 | 7 | DISABLE PAGER **[T]** | ⚠ never set |
| 0x03 | 6/2, 4, 3, 0 | ? | |
| 0x03 | 2/2 | ALERT LENGTH (3 choices) **[T]** | |
| 0x04 | 0..3 | PRIORITY FUNCTIONS, code A fn1..fn4 **[T]** | |
| 0x04 | 4..7 | PRIORITY FUNCTIONS, code B fn1..fn4 **[T]** | |
| 0x05 | 7/8 | SEQUENTIAL LOCKOUT (4 choices) **[T]** | |
| 0x06 | 7/8 | OUT OF RANGE (10 choices) **[T]** | |
| 0x07 | 7/8 | ? | |
| 0x09 | 7/8 | ? | `3A` |
| 0x1E | 24 bits | hidden text, default `")&)"` **[T]** | `")&)"` |
| 0x21 | 16 bits | hidden text, default `"PH"` **[T]** | `"PH"` |
| 0x23 | 7/8 | ? | `41` |
| 0x24 | 80 bits | PAGER PASSWORD (10 chars) **[T]** | ⚠ the region 0x24–0x2D holds `"AA31P8A3OB"`. **[H]** That's not necessarily a plaintext password, since status says no password is required |
| 0x2E | 7/8 | ? | `06` |
| 0x2F | 80 bits | Serial number (read-only) **[T][V]** | `723IYA37H5` |
| 0x39 | 80 bits | INVENTORY CONTROL NUMBER **[T][V]** | 10 spaces |
| 0x43 | 32 bits | FREQUENCY, **packed BCD** with the leading "4" implied for UHF **[T][V]** | `46 61 75 00` = 466.17500 MHz. **[H]** The hundreds digit comes from the bandsplit |
| 0x47–0x4C | bytes | ? (internal) | `00 10 10 0B 09 01` |
| 0x4D | 7/1 | ? | |
| 0x4D | 6/3 | CODING FORMAT, one-hot: **1 = 512, 2 = 1200, 4 = 2400** **[T][D]** | 2 = **POCSAG 1200** |
| 0x4D | 3/1 | ? Changes when Code A changes **[D]** | 0 → 1 in CODECHAN |
| 0x4D | 2/1, 1/1, 0/1 | ? | |
| 0x4E | 80 bits | **PAGER CODE A**: the 4 POCSAG address codewords, one per function (see below) **[T][D]** | `E4 DB C1 B1 09 79 4F 84 21 EA` = address 81628, i.e. **RIC 0653027** (frame 3). That's the middle of the ARP `7106530272` |
| 0x58 | 80 bits | **PAGER CODE B**, encoded; `FF…` = none **[T][V]** | empty |
| 0x62 | 7/2, 5/2, 3/2, 1/2 | FUNCTION TYPES code A, fn1..fn4: **0 = X, 2 = N, 3 = A**, 1 = T (inferred) **[T][V]** | `BF` = **NAAA** (matches MEMOEXP screen) |
| 0x63 | 7/2 … 1/2 | FUNCTION TYPES code B, fn1..fn4 (X/T/N/A/M; M encoding unknown) **[T][V]** | `00` = XXXX |
| 0x64, 0x65 | 7/8 each | Derived from coding format **[D]** | `0A 06` (512: `05 08`, 2400: `0D 05`) |
| 0x66, 0x67 (+ 0x4D bit 3) | bytes | **Frame position**, from frame = RIC & 7 and coding format. See the frame table below **[D]** | `5B 83` = frame 3 |
| 0x68–0x6B, 0x6E | bytes | Derived from coding format **[D]** | `0C EA 31 07`, 0x6E=`4B` |
| 0x6C | 6/1 (choice), 5, 4, 3/2 (derived), 1, 0 | ? | `81` |
| 0x6D | 7/8 | ? (6 choices) **[T]** | `00` |
| 0x71 | 12 chars | CUSTOM POWER UP SCREEN **[D][V]** | `"     TATOO  "` |
| 0x7D–0x87 | | ? | |
| 0x88 | 7 | ? | |
| 0x88 | 6 | AUTO ON/OFF **[T]** | |
| 0x88 | 5 | ALARM **[T]** | |
| 0x88 | 4 | ALERT ON MAILDROP **[T]** | |
| 0x88 | 2/3 | ? | |
| 0x89 | 7 | SCROLLING DISPLAY **[T]** | |
| 0x89 | 6 | ? | |
| 0x89 | 5 | HEARING IMPAIRED OPERATION **[T]** | |
| 0x89 | 4 | INTERNATIONAL DATE **[T]** | |
| 0x89 | 3/4 | ? | |
| 0x8B, 0x8C, 0x8D | 7/8 each | ? | |
| 0x8E | 7/8 | RECEIVER TYPE **[T]** | `07` |
| 0x96–0xFF | | unused (`00`) **[V]** | |

## Pager code encoding (solved)
For RIC `r`, let address = `r >> 3` and frame = `r & 7`. For each function `f` = 0..3, build the standard POCSAG address
codeword `cw_f` = flag 0, the 18 address bits, the 2 function bits, BCH(31,21) parity and even parity.
**Every stored byte is bit-reversed** (LSB first), and the field layout is:

    [ rev(cw0[31:24]), rev(cw0[23:16]),            # identical for all 4 functions
      rev(cw0[15:8]), rev(cw1[15:8]), rev(cw2[15:8]), rev(cw3[15:8]),
      rev(cw0[7:0]),  rev(cw1[7:0]),  rev(cw2[7:0]),  rev(cw3[7:0]) ]

- The frame is **not** stored in the code field. It is implied by bytes 0x66–0x67 (and 0x4D bit 3?).
- Empty code = `FF × 10`. MEMOEXP archives write `"None\0"` instead.
- Implemented and self-checked in `tools/codeplug.py`, which reproduces RICs 1234567, 1111111, 2097143 and the pager's 0653027 exactly.

## Frame table (POCSAG 1200), from archives A0653020…A0653027
| frame | 0x66 | 0x67 | 0x4D bit 3 |
|---|---|---|---|
| 0 | 02 | E3 | 1 |
| 1 | 1B | C3 | 0 |
| 2 | 3B | A3 | 0 |
| 3 | 5B | 83 | 0 |
| 4 | 7B | 63 | 0 |
| 5 | 9B | 43 | 0 |
| 6 | BB | 23 | 0 |
| 7 | DB | 03 | 0 |

- Frames 1–7: 0x66 = 0x1B + 0x20·(f−1) and 0x67 = 0xE3 − 0x20·f. Frame 0 is a special case.
- At frame 3, 512 baud gives `64 8C` and 2400 gives `53 7B`. Both need their own 8-frame tables before a tool may write those speeds.
- Codes A and B must share a frame (MEMOEXP rule −8), so one set of frame bytes serves both.

The MEMOEXP "Frequency Options Menu" screenshot is in `screenshots/`. It shows Code A 0653027, None; functions NAAA / XXXX; POCSAG 1200;
Dual Conversion receiver; 466.1750; power-up "TATOO".

## Single-option archive diffs (2026-12-01)
These confirm the descriptor table:
- MSGFORM 0x01 bit 4; TIMESTMP 0x01 bit 2; CTYPEA 0x01 bit 7
- PRCSET 0x02 bit 6; OTA 0x02 bit 2; SWREADSE.L 0x02 bit 1
- COMPSIL 0x02 bit 3 (forces 0x02 bit 4 and 0x88 bit 5 off)
- AONOFF 0x88 bit 6; SCRLDISP 0x89 bit 7; INTLDATE 0x89 bit 4; HEARIMP 0x89 bit 5
- ALLENGHT 0x03 bits 2–1: 01 → 10
- SEQL1 0x05: 00 → 1E; OUTR7 0x06: E9 → E5

⚠ **Label swap.** The user's file *ALARM* toggled 0x02 bit 4, which MEMOEXP's table calls REMINDER ALERT ENABLE. *REMALERT*
toggled 0x88 bit 5, which the table calls ALARM. COMPSIL's forced-off fields match the table, so the file names are probably
swapped. Files saved after 19:36 also carry those two changes as leftovers.

## Open questions
- **Frame tables for 512 and 2400 baud** (only 1200 is tabulated).
- **Function type T = 1** needs confirming, and **M (maildrop)** encoding on code B is unknown.
- **Choice encodings** for 0x05, 0x06 and 0x03.
- **Labels for the `?` fields.** Use one-field-at-a-time archive diffs.
