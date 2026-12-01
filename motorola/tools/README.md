# Tools

All tools run with the project venv: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

| tool | what it does |
|---|---|
| `tatoo_prog.py read` | **Native reader** (no DOSBox). Reads the 256-byte codeplug at 2400 8N1, verifies the checksum, saves `codeplugs/reads/<serial>_<time>.bin` and decodes it. `--compare FILE` diffs against a backup; `--log FILE` records the raw traffic. **Read-only:** it never sends the program command. It stops if the pager has a password. |
| `codeplug.py show/diff/ric` | Decode a raw .bin or MEMOEXP archive; diff two; show a RIC's code-field encoding. |
| `memoexp_proto.py` | Protocol library used by `tatoo_prog.py`. It needs your `MEMOEXP.EXE` R02.00.00: two small 68HC05 RAM routines are taken from it (hash-checked) and uploaded to the pager, exactly as MEMOEXP does. |
| `serial_tap.py` | TCP↔serial bridge with logging, for capturing MEMOEXP inside DOSBox-X. |
| `parse_capture.py` | Decode a capture log: sessions, ID block, codeplug and checksum. |
| `test_tatoo_prog.py` | Replays the real MEMOEXP capture through a fake pager. It checks byte-identical TX, checksum rejection and the password stop. |
| `test_serial_tap.py` | Loop-mode self-test for the tap. |

First real-hardware read (verified 2026-12-01: identical codeplug, TX byte-identical to MEMOEXP, 3.6 s; see `../captures/2026-12-01_native_read1.log`):

```sh
.venv/bin/python motorola/tools/tatoo_prog.py read --port /dev/ttyUSB0 \
    --compare motorola/codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin \
    --log motorola/captures/raw/native_read1.log
```
