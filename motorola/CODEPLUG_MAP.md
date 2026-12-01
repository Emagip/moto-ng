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
| 0x4D | 6/3 | CODING FORMAT (POCSAG 512/1200/2400) **[T]** | value 2. **[H]** That means POCSAG 2400 if the order is 512, 1200, 2400 |
| 0x4D | 3/1 | ? Changes when Code A changes **[D]** | 0 → 1 in CODECHAN |
| 0x4D | 2/1, 1/1, 0/1 | ? | |
| 0x4E | 80 bits | **PAGER CODE A**, encoded (not ASCII or BCD) **[T][D]** | `E4 DB C1 B1 09 79 4F 84 21 EA` |
| 0x58 | 80 bits | **PAGER CODE B**, encoded; `FF…` = none **[T][V]** | empty |
| 0x62 | 7/2, 5/2, 3/2, 1/2 | FUNCTION TYPES code A, fn1..fn4 (X/T/N/A) **[T]** | `BF` |
| 0x63 | 7/2 … 1/2 | FUNCTION TYPES code B, fn1..fn4 (X/T/N/A/M) **[T]** | `00` |
| 0x65 | 7/8 | ? (derived) **[T]** | `06` |
| 0x66, 0x67 | 7/8 each | ? Derived from Code A **[D]** | `5B 83` → `02 E3` in CODECHAN |
| 0x69, 0x6A, 0x6B | 7/8 each | ? (derived) **[T]** | `EA 31 07` |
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

## Open questions
- **Pager code encoding.** A 7-digit RIC becomes 10 bytes, plus derived bytes at 0x4D bit 3 and 0x66–0x67.
  Next: get the displayed before/after values of Code A from MEMOEXP and trace the encoder in `193E:024A`.
- **Coding format value order** (which number means 512, 1200 or 2400).
- **Labels for the `?` fields.** Use one-field-at-a-time archive diffs.
