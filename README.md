# moto-ng

Programming tools and reverse-engineering notes for the **Motorola Memo Express** POCSAG pager, sold in
France as the France Télécom **Tatoo 21**.

`tatoo_prog` is a native Python replacement for Motorola's 1996 DOS *Pager Programming Software* (MEMOEXP).
It reads, edits, writes and restores the pager's 256-byte codeplug over a plain 3.3 V USB-serial adapter,
with no DOSBox and no Motorola interface box. It has been tested on real hardware.

## Status (v0.1.0)

| | |
|---|---|
| Read codeplug | ✅ verified on hardware; TX byte-identical to MEMOEXP |
| Write / restore | ✅ verified on hardware (power-up text change + restore, read-back verified) |
| Editable fields | RIC A/B, function types (X/N/A), power-up text, inventory #, 14 option flags |
| Not supported (refused) | password-protected pagers, coding formats other than POCSAG 1200, T/M function types, frequency (crystal-controlled) |

## Quick start

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# read and back up (pager OFF with battery, on the contacts)
.venv/bin/python motorola/tools/tatoo_prog.py read --port /dev/ttyUSB0

# preview a change, then apply it (backup -> diff -> type WRITE -> program -> read-back verify)
.venv/bin/python motorola/tools/tatoo_prog.py write --powerup "   HELLO" --dry-run
.venv/bin/python motorola/tools/tatoo_prog.py write --powerup "   HELLO"

# put a saved image back
.venv/bin/python motorola/tools/tatoo_prog.py restore motorola/codeplugs/reads/<serial>_<time>_before-write.bin

# decode any image or MEMOEXP archive
.venv/bin/python motorola/tools/codeplug.py show <file>
```

**Requirement: a copy of `MEMOEXP.EXE` R02.00.00.** The pager is programmed through two small 68HC05 routines
that the PC uploads to it. `tatoo_prog` takes them from MEMOEXP.EXE, checking them by hash, rather than
shipping them itself. Default path: `motorola/memoexp/MEMOEXP.EXE`; use `--exe` to point elsewhere.

**Hardware:**
- A USB-UART adapter set to **3.3 V** (never 5 V).
- Adapter TX → pager data-in through a Schottky diode, cathode towards TX.
- Pager data-out → adapter RX.
- GND → GND.
- The link runs at **2400 8N1**.

Wiring details and the original Motorola interface are covered in [RESEARCH.md](RESEARCH.md).

## Documentation

- [RESEARCH.md](RESEARCH.md): identification, frequency and crystal drift, interface hardware, feasibility, sources.
- [motorola/PROTOCOL_NOTES.md](motorola/PROTOCOL_NOTES.md): the serial protocol, reverse-engineered from MEMOEXP.EXE and confirmed on the wire.
- [motorola/CODEPLUG_MAP.md](motorola/CODEPLUG_MAP.md): the 256-byte codeplug layout, including RIC encoding and frame tables.
- [motorola/FUNCTIONS_AND_OTA.md](motorola/FUNCTIONS_AND_OTA.md): POCSAG functions, function types, maildrop and OTA explained.
- [motorola/tools/README.md](motorola/tools/README.md): every tool and test.

## Safety

- Every write takes a backup first, shows the decoded changes, requires typing `WRITE`, and verifies by reading the whole codeplug back.
- The tool refuses pagers that have a password set. Wrong passwords can permanently disable a Motorola pager.
- It only edits fields that have been confirmed. Everything else is left byte-for-byte as it is.
- The receive frequency is set by a crystal. Software can't change it, and MEMOEXP's "Crystal Drift Adjust" field only trims the clock.
- 466 MHz is a licensed paging allocation in France. Keep any test transmissions minimal, shielded or into a dummy load.

## Tests

```sh
.venv/bin/python -I motorola/tools/test_tatoo_prog.py   # capture replay + simulated-pager write scenarios
.venv/bin/python -I motorola/tools/test_serial_tap.py
```

## License

The original code and documentation are under the [MIT License](LICENSE). See [NOTICE](NOTICE) for what is not covered.

Third-party material is kept in this repository for reference and is **not** covered by that license. It remains the property of its owners:
- `nec671/`: NEC
- `motorola/memoexp/`, `motorola/dosbox_c/MEMOEXP/`: Motorola
- `motorola/advsrota/`, `motorola/downloads/`: Motorola and various web sources, listed in `motorola/downloads/SHA256SUMS` and RESEARCH.md

This project has no affiliation with Motorola, NEC, France Télécom or Tatoo.
