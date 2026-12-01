# Tatoo 21 pager: identification, programming and feasibility of new software

*Research compiled 2026-12-01. The wire protocol details are in
[`motorola/PROTOCOL_NOTES.md`](motorola/PROTOCOL_NOTES.md).*

## 1. What the pager is

| Label item | Value |
|---|---|
| Model | **TATOO 21** (France Télécom / Alphapage paging network, "Utilisation France sans licence PTT") |
| Real hardware | **Motorola Memo Express** (POCSAG, 3 buttons, 2-line LCD) |
| Serial | 723IYA37H5 (Motorola 10-character format) |
| Frequency | 466.1750 MHz (French 466 MHz POCSAG paging channel) |
| ARP (subscriber number) | 7106530272 |
| Warranty end | 03/1999 |

Sources that identify the Tatoo 21 as a Memo Express: labcellar.com, and f4huy.fr with its comments.
French operators also sold NEC- and Philips-made Tatoos, which is how NEC software ends up in Tatoo circles.

**The `nec671/` folder is the wrong software.** It holds the *NEC Universal Code Programmer 6.71*.
Its own manual (`NECUCP1.WRI`) lists only NEC PA/PN-xPY pagers, and it needs NEC's EZ2870 interface box.
It cannot talk to a Motorola pager, whatever the emulator. That is why it didn't work in DOSBox.

The correct program is **Motorola Pager Programming Software (PPS) "MEMOEXP", R02.00.00**.
It is now in [`motorola/memoexp/`](motorola/memoexp/), recovered from a Wayback copy of hackersrussia.ru.
Its help file is `motorola/memoexp/HELP.DIR/Help.txt`.

## 2. What can be programmed (MEMOEXP fields)

- **Pager codes A and B:** the POCSAG RICs, 7 digits, in the same frame. Valid ranges are
  8–2007663, 2007672–2045055 and 2045064–2097143. Each can be individual or group call.
- **Function types per code** (4 functions, i.e. POCSAG function bits): X off, T tone, N numeric,
  A alphanumeric, M maildrop.
- **Coding format:** POCSAG 512, 1200 or 2400 bps.
- **Frequency, receiver type, dual conversion, customer-request data inversion.**
- **Display and alert options:** language/prompt set, character set, power-up text, alert length,
  reminder alert, completely silent, hearing-impaired (vibrate), time stamping, scrolling display,
  international date, alarm, auto on/off, out-of-range time, sequential lockout, beep on bad data,
  priority functions, OTA enable, and swap read/select buttons.
- **Pager password**, and whether reading or programming requires it.
- **Crystal Drift Adjust, −29…+29.** ⚠ This trims the **real-time clock (timer) crystal**, i.e. the seconds
  per day of the watch. It does **not** touch the RF frequency. The French forum post that calls it
  "drift crystal" is misleading on this point.

### Will the "Frequency" field fix the 10 kHz offset? **No.**
- The software has validation rules only for *synthesized* VHF, 280 MHz and 900 MHz receivers.
  The UHF Memo Express (and the Tatoo) is **crystal-controlled**.
- On the Tatoo, receive frequency = LO crystal × 8 + 45 MHz IF (f4huy). For 466.175 MHz that
  gives about 52.647 MHz.
- The frequency field records the channel; it doesn't retune the receiver. It may also select
  injection side or data polarity, which is unconfirmed.

## 3. The frequency drift (466.175 → ~466.165 MHz)

10 kHz at 466 MHz is **21 ppm**. Before touching the pager, rule out the HackRF:

1. **Check the HackRF itself.** A HackRF One without a TCXO is specified at about ±20 ppm, which is ±9.3 kHz at
   466 MHz. That is almost exactly the error observed. Many PortaPack H2/H4 units add a 0.5 ppm TCXO, but
   not all do.
   - Calibrate against a known carrier: an LTE/GSM base station (`LTE-Cell-Scanner`, `kalibrate-hackrf`),
     a GPS-disciplined source, or a calibrated radio.
   - Then re-measure the pager's best-response frequency.
2. **If the pager really is off**, the crystal has aged over about 27 years. The fix is in hardware:
   - **Retrim:** a trimmer sits next to the first-LO crystal (f4inj on f4huy.fr). Each 1 kHz of LO correction
     moves the receive frequency by 8 kHz, so turn it very gently. f4inj notes the trimmers are
     "très sensibles". Tune for best sensitivity while sending test pages at a fixed low level.
   - **Replace** the LO crystal with one cut for (466.175 − 45) / 8 = 52.646875 MHz.
     - Others have moved Tatoos to 438.216 MHz (49.152 MHz crystal) and to 439.9875 MHz
       (40 MHz IF and 50 MHz LO crystals, plus a retrim) for the DAPNET amateur network.
     - Moving that far also means retuning the narrow RF input filter, which needs a generator or
       spectrum analyser.
3. **Or simply transmit on the frequency the pager actually receives** (466.165 MHz) for your tests.

> Legal note: 466 MHz is a licensed paging allocation in France. Transmitting there is not covered by an
> amateur licence. Keep tests to the minimum power into a dummy load or inside a shielded box. For real use,
> retune to the amateur 439.9875 MHz POCSAG (DAPNET) channel.

## 4. Hardware interface

### What the original kit used
Motorola's **Universal Programming Interface/Adapter (UPI/UPA)** plus a model-specific "programming nest".
The schematic (`motorola/downloads/gbppr/upa.gif`, Motorola drawing 63081011B71-A) shows:

| Part | Function |
|---|---|
| 78L05 | 5 V logic supply from a 12 V adapter |
| MAX232 | RS-232 ↔ TTL for the PC (DB-25 pin 2 TxD, 3 RxD, 7 GND; 4–5 and 6–8–20 looped, so no handshake is needed) |
| LM339 | Comparators. The **data to the pager** is driven *open-collector* (the pager supplies its own pull-up). The **data from the pager** is sliced at roughly 1 V, because pager logic is low-voltage. One section lights an activity/presence LED |
| MC33063 | Generates **1.5 V** on nest pin 4, which powers the pager in place of the AA cell |

Nest connector J003: **1 = data to pager, 2 = data from pager, 3 = GND, 4 = +1.5 V**.

### Modern replacement (cheap)
- **USB-UART adapter set to 3.3 V** (FT232RL, CP2102 or CH340 with a 3.3 V jumper). **Never use 5 V.**
- **PC TX → pager "data in"** through a small Schottky diode (BAT85/BAT43, *cathode toward the adapter*).
  This copies the UPA's open-collector drive: the adapter can only pull the line low, and the pager's
  pull-up sets the high level.
- **Pager "data out" → PC RX**, directly. If the adapter doesn't read it, the pager's high level is too low
  for 3.3 V CMOS; add an LM393/LM339 comparator or a 1.8 V-capable adapter.
- **GND → GND.** Keep the AA cell in, or supply 1.5 V from a bench supply on the battery contacts.
- Pogo pins or a 3D-printed nest help, but holding wires on the contacts works (goshante does that for the Advisor).

### Which contacts? (to verify on your unit)
The Memo Express pinout has not been published. Your front photo shows **gold contacts in the slots at
the lower right**, which is where Motorola puts the hard-contact port on this family. To identify them,
with the pager **off** and the battery in:
1. **GND:** continuity to the battery − contact.
2. **Data out:** a pin that idles high (about 1.5–3 V) relative to GND.
3. **Data in:** the remaining pin; it may also float or idle high through the pull-up.
4. If there are 4 contacts, the extra one is probably +1.5 V supply (UPA pin 4) or a charge or test pin.
   **Don't drive it.**

For comparison, published Motorola pinouts (gbppr `mot-pinouts.txt`, goshante):
- Advisor: 1 = to pager, 2 = from pager, 3 = GND (left end).
- Bravo Plus: 1 = GND, 2 = out, 3 = in.
- Pro Encore / Bravo FLX: one bidirectional data pin.

## 5. Running the original software

`motorola/dosbox-x-memoexp.conf` is ready. Run it from the repo root with
`dosbox-x -conf motorola/dosbox-x-memoexp.conf`.

1. First run: `a:` then `MEMOEXP -INSTALL` (install to C:). Afterwards: `cd \MEMOEXP`, `MEMOEXP`, F9 → COM1.
2. Put the pager **off** and connected. Press **F3 READ** only. A "DATA COMMUNICATIONS ERROR" means swap
   TX/RX, check GND, or check the levels.
3. **Save the original configuration (F6) before changing anything.**

Why DOSBox may still fail:
- MEMOEXP uses the Greenleaf CommLib driver, which programs the 8250 UART directly and depends on timing.
  The French users report "no virtual machine, needs a real Windows XP PC".
- DOSBox-X `directserial` is the best emulator option. If it fails, use real hardware: FreeDOS or Win9x/XP
  on an old PC with a real COM port, plus a MAX232-to-3.3 V level shifter. A USB-UART also works on XP.

**Serial settings are 2400 8N1**, taken from the code. Older notes on the web say 9600 for other Motorola models.

## 6. Risks

- **Password lockout.**
  - What happens: if the operator set a pager password and "password required", MEMOEXP asks for it. Too many
    wrong entries (about 8 according to period notes) leave the pager "DISABLED".
  - What to do: never guess. Read first; if a password is requested and you don't know it, stop.
- **Backups.** Always read and archive the original 256-byte codeplug before any write.
- **Interrupted writes.** The write happens in two 128-byte halves with 3.7 s EEPROM waits. Pulling the
  pager mid-write gives error −243 and an unprogrammed pager.
- **Untrusted downloads.** The binaries came from 1990s warez-style archives. Run them only inside DOSBox-X or a
  throwaway machine. One old package (Ultra Express FLEX) is known to have carried a virus.

## 7. Feasibility of new software: **yes, very feasible**

Static analysis of MEMOEXP.EXE (details in `motorola/PROTOCOL_NOTES.md`) recovered most of the protocol:
- **Serial:** 2400 8N1, with optional echo (single-wire) handling.
- **Wake and identify:** `AA` wakes the pager. It answers with type, variant (`FX`/`E1`/`E2`), inventory
  number, serial and password status.
- **Loader:** the PC uploads two small 68HC05 RAM routines (header `00 LL 00 A1`, payload, 8-bit additive
  checksum; reply `42` = OK, `86` = checksum error).
- **Commands:**
  - `5A` = read the **256-byte codeplug** plus its sum.
  - `A7` = write it as two 128-byte halves, each plus its sum, ACK `55` / NAK `93`.
  - `C1` = end.

**Still missing:**
1. **The codeplug field map:** which bytes hold RIC A/B, baud, functions and options.
   - *Safest approach, no writes to the pager:* read once, then in MEMOEXP change one field at a time and
     save each variant to an **archive file**, then diff the files.
   - Static tracing of the UI code that accesses the buffer at `DS:9CA1` can confirm it.
2. **A live capture** to confirm the ID-block bytes and the echo mode on this hardware, using
   `motorola/tools/serial_tap.py` with DOSBox-X in nullmodem mode.

**Language: Python 3 + pyserial (recommended).**
- Byte-level work, checksums and hexdumps are trivial, and it runs on Linux, Windows and macOS.
- It's easy to grow from a CLI into a TUI (Textual) or a small GUI.
- The two RAM routines can be extracted from the user's own MEMOEXP.EXE at runtime (offsets are known).
  That avoids redistributing Motorola code.
- **Alternative:** a **browser app in TypeScript with the Web Serial API**. It needs no install and works in
  Chrome/Edge with any USB-UART. It would make a nice public tool once the protocol is fully confirmed.
- **Rust or Go:** only if a single static binary matters. There's no performance need.
- **C on a microcontroller (Arduino/ESP32):** a stand-alone field programmer with a nest. It's a possible later step.

**Proposed roadmap**
1. Build the 3.3 V interface, identify the contacts, and do a MEMOEXP F3 READ (via DOSBox-X or real DOS) with `serial_tap.py` capturing.
2. Write `tatoo-prog read --backup`: a Python re-implementation of the read path, checked against the capture.
3. Map the codeplug with archive diffs and decode the fields (`tatoo-prog show`).
4. Add `tatoo-prog write` with mandatory backup, read-back verify, and refusal on unknown variant or password state.
5. Optionally build a Web Serial front-end.

## 8. Sources

Pager identification and Tatoo hacks
- f4huy.fr, *Retro engineering on a pager, Tatoo Hack* (with comments by F4INJ on MEMOEXP, crystals and IF): https://www.f4huy.fr/2013/04/24/pocsag-pager-hack/
- labcellar.com, Tatoo tag (Tatoo 21 = Motorola Memo Express): https://blog.labcellar.com/tag/tatoo/
- Journal du Lapin, *Les bipeurs Tatoo fonctionnent encore en 2025*: https://www.journaldulapin.com/2025/07/03/tatoo-france-telecom/
- Wikipedia FR, Tatoo: https://fr.wikipedia.org/wiki/Tatoo
- F4INJ page (now offline, TLS mismatch): https://f4inj.monsite-orange.fr/page-5e94356515d9d.html

Software and interfaces
- hackersrussia.ru pager section (Wayback 2022): http://web.archive.org/web/20220524155748/http://www.hackersrussia.ru/Pagers/pagers_eng.php
- MEMOEXP R02.00.00 archive: http://web.archive.org/web/20061115153219/http://hackersrussia.ru:80/Pagers/memoexp.zip
- gbppr.net, *Pager Programming, Monitoring, and Applications* (UPA schematic, Poor Man's UPA, pinouts, software index, passwords): http://www.gbppr.net/pager/
- Blackcrawl pager page (textfiles.com mirror): http://cd.textfiles.com/blackcrawling/BLACKC~1/CELL/PAGER/PAGER~1.HTM
- Batlabs, *The Universal Programming Interface* (Motorola manual 6881010B39): https://www.batlabs.com/pagerrib.html
- dk5ras, *Some hints for pager reprogramming and modifications*: https://dk5ras.dyndns.org/www/bos-pages/pagers.htm
- goshante, *motorola-advisor-linguist* (Advisor: 2400 baud, GND/TX/RX, DOSBox): https://github.com/goshante/motorola-advisor-linguist
- Alan C. Assis, Motorola Advisor EEPROM notes: https://acassis.wordpress.com/category/pager/
- Gough Lui, *Tech Flashback: Motorola Advisor*: https://goughlui.com/2016/01/15/tech-flashback-motorola-advisor-pocsag-5121200bps-pager/
- Batboard, *Advisor elite* (crystal vs. software frequency): https://batboard.batlabs.com/viewtopic.php?t=3844
- Memo Express user guide: https://americanmessaging.net/wp-content/uploads/2019/10/Memo_Express_User_Guide.pdf

Everything fetched is mirrored in `motorola/downloads/` with SHA-256 sums.
