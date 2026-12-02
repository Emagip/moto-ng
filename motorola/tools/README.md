# Tools

All tools run with the project venv: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

| tool | what it does |
|---|---|
| `tatoo_prog.py write` / `restore` / `edit` | **Programming.** `write` does: read pager → save `*_before-write.bin` → apply edits (`--ric`, `--ric-b`, `--functions-a/b`, `--powerup`, `--inventory`, `--set NAME=on/off`) → MEMOEXP validation rules → show decoded + byte diff → type `WRITE` to confirm → program both halves → read back and compare → save `*_after-write.bin`. `--dry-run` stops before programming. `restore FILE` writes a raw .bin read from this pager (serial-checked). `edit IN --out OUT` previews edits offline. |
| `tatoo_prog.py read` | **Native reader** (no DOSBox). Reads the 256-byte codeplug at 2400 8N1, verifies the checksum, saves `codeplugs/reads/<serial>_<time>.bin` and decodes it. `--compare FILE` diffs against a backup; `--log FILE` records the raw traffic. **Read-only:** it never sends the program command. It stops if the pager has a password. |
| `codeplug.py show/diff/ric` | Decode a raw .bin or MEMOEXP archive; diff two; show a RIC's code-field encoding. |
| `memoexp_proto.py` | Protocol library used by `tatoo_prog.py`. It needs your `MEMOEXP.EXE` R02.00.00: two small 68HC05 RAM routines are taken from it (hash-checked) and uploaded to the pager, exactly as MEMOEXP does. |
| `serial_tap.py` | TCP↔serial bridge with logging, for capturing MEMOEXP inside DOSBox-X. |
| `parse_capture.py` | Decode a capture log: sessions, ID block, codeplug and checksum. |
| `hwtest.py compat` / `hw` | `compat`: offline byte-for-byte comparison of our edits with MEMOEXP's single-option archives. `hw`: real-pager campaign (edit, write, in-session read-back, new-session read, always restore). Reports in `../tests/`. |
| `tap_terminal_sim.py` | Simulated TAP/IXO paging terminal. Captures the OTA payloads ADVSROTA sends (no modem/radio). See `../dosbox-x-advsrota.conf` and `../OTA_ANALYSIS.md`. |
| `ota_decode.py` | Exploratory decoder for captured OTA payloads (US5247519-based). |
| `test_tap_sim.py` | Self-test: a synthetic TAP client exercises the simulator. |
| `sim_pager.py` | Protocol-level simulated pager (EEPROM + RAM-routine state machine, fault injection), used by the tests. |
| `test_tatoo_prog.py` | Replays the real MEMOEXP capture through a fake pager. It checks byte-identical TX, checksum rejection and the password stop. It also runs 18 write/restore scenarios against `sim_pager.py`: edits, refusals, dry run, confirmation and write faults. |
| `test_serial_tap.py` | Loop-mode self-test for the tap. |

First real-hardware read (verified 2026-12-01: identical codeplug, TX byte-identical to MEMOEXP, 3.6 s; see `../captures/2026-12-01_native_read1.log`):

```sh
.venv/bin/python motorola/tools/tatoo_prog.py read --port /dev/ttyUSB0 \
    --compare motorola/codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin \
    --log motorola/captures/raw/native_read1.log
```
