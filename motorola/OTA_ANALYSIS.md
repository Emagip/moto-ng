# Over-the-air (OTA) programming: how it works, and is it feasible for the Tatoo?

Research 2026-12-02. Question: can we reprogram the pager by **transmitting a page** (e.g. from the
HackRF/PortaPack) instead of wiring to the contacts?

## Short answer

**OTA is real, but for this pager it is *not* an easier path than the wire, and it cannot replace the wire for the first change.**
Three hard facts:

1. **OTA is OFF on your pager and can only be turned on through the contacts.** The Memo Express only accepts
   OTA pages when its "OTA enabled" bit is set (MEMOEXP help: *"When this option is set to Yes, the pager will be
   capable of receiving Over-the-Air programming pages on an Alphanumeric function only"*). Your codeplug has it
   **off** (byte 0x02 bit 2). Turning it on is a hard-contact write — the very thing OTA was meant to avoid. So you
   need the wire once to bootstrap OTA. After that, further changes *could* be wireless.
2. **The OTA payload carries an encrypted "security field" the pager checks before it writes anything.** Without
   reproducing it, the pager ignores the page. This is the main reverse-engineering barrier (details below).
3. **No Memo Express OTA software exists in hand.** The only OTA tool found is Motorola's **ADVSROTA** = *"ADVISOR
   Over-the-Air"*, which is Advisor-family only (the Memo Express appears nowhere in it). Its page format is a good
   reference but is not guaranteed identical to the Memo Express.

Meanwhile the wire tool (`tatoo_prog`) already reads and writes every mapped field and passed 21/21 on hardware.
**Recommendation: keep using the wire.** OTA is worth pursuing only as a research project for *wireless
reconfiguration after* a one-time wired bootstrap, and only in a shielded/controlled RF setup (see Safety).

## What OTA actually is

OTA programming is a **specially formatted alphanumeric POCSAG page** sent to one of the pager's own addresses.
The pager's firmware recognises it as programming data instead of displaying it, checks a security field, and
writes the changes into its codeplug EEPROM. No preamble trick or special modulation — it is an ordinary POCSAG
alpha message whose *content* is a programming command.

### The transport in the original setup (and why the PortaPack short-cuts it)

ADVSROTA itself never produces radio. It **dials a paging terminal** over a Hayes modem (AT commands, `CONNECT`/
`NO CARRIER` strings, phone number of the "alphanumeric page entry port") and submits the OTA payload as a text
message (TAP/IXO). The *paging terminal* then encodes and transmits the POCSAG.

```
ADVSROTA (PC) --modem/TAP--> paging terminal --POCSAG RF--> pager
```

A **PortaPack replaces the terminal and the transmitter entirely**: if you know the payload bytes and the target
address, you transmit the POCSAG alpha page directly. That part is easy and well-trodden (PDW/multimon can encode
POCSAG; the PortaPack has a POCSAG TX app). The hard part is *what bytes to send*.

## The OTA message format (from US Patent 5,247,519 + ADVSROTA)

Motorola patent **US 5,247,519 "Selective call receiver programming system"** (filed 1990-06-20, Snowden/Johnson/
Holmes/Stair, Motorola; now expired) documents the generic format. ADVSROTA's help and strings confirm the same
shape. **This is the architecture, not a byte-exact Memo Express spec.**

A programming page, after the normal POCSAG preamble/sync/address, carries two parts:

**1. Security field** (patent fig. 404 / fig. 8) — *required*, checked before any write:
- password field + OTA protocol revision + model field + control field,
- **encrypted** ("using conventional techniques"),
- the pager confirms it against its stored password/model before programming.

**2. Programming field** (patent fig. 5):
- `command code` + `data separator(s)` + `data block(s)` + `end-of-data marker` + `checksum`.
- Two command styles:
  - **Bulk** (fig. 6): start address, end address, data words — overwrite a byte range (like our full-codeplug write).
  - **Selective/masked** (fig. 7): start/end address, **data word + mask word** — change only some bits of a byte:
    the pager does `byte = (byte AND mask) OR data`. This is exactly the per-bit option model in our
    [CODEPLUG_MAP.md](CODEPLUG_MAP.md).
- Character encoding (fig. 11): each byte is sent as two nibbles mapped to 7-bit ASCII. Unmasked data has bits
  5,6,7 = 010/110; masked data has 5,6,7 = 001/111. Field length is bounded only by the operator's max message length,
  so large changes span **multiple pages** sent in order with an interpage delay (ADVSROTA `INTPGDLY`: each page must
  be received, applied and the pager reset before the next).

ADVSROTA strings that line up with this: `INVALID CHECKSUM`, `Total Number of Pages to Send: N`, `Multiple Pages in
One Page`, `Model Number and Coding Format`, `New Pager Password`, *"Don't change OTA address' function ... OTA will
not work"* (the OTA address must stay **alphanumeric**).

### What is still unknown (the blockers)
- **The security-field encryption** and the exact contents of its model/revision/control fields for the Memo Express.
  The patent says "conventional techniques" and gives no algorithm. Our pager's password is blank, which *may*
  simplify it, but this is unverified.
- **The exact command-code bytes, separators and checksum polynomial** for the Memo Express (ADVSROTA has Advisor's).
- **Which address/function is the designated OTA address** on the Memo Express.

## Could we get these? Two routes

- **(a) Capture, like we did for the wire.** Run an OTA tool against a **simulated paging terminal** (a small Python
  TAP/IXO server that logs the submitted message), so it emits the exact payload with no radio. Problem: we only have
  *Advisor* OTA software, so this yields the Advisor format, which may differ from the Memo Express. It would still be
  very informative (checksum, command codes, nibble table).
- **(b) Live RF capture.** Put the pager in OTA-enabled mode (wired, once), send candidate pages from the PortaPack at
  minimal power in a shielded box, and see what it accepts — slow and needs the format mostly known already.

## Honest feasibility verdict

| | wire (`tatoo_prog`, done) | OTA (this analysis) |
|---|---|---|
| Works today | ✅ 21/21 on hardware | ❌ not yet; format unknown for Memo Express |
| Needs contacts | yes, every time | **yes, once, to enable OTA** — then wireless |
| RE remaining | none | security-field encryption, command codes, checksum, OTA address |
| Software available | MEMOEXP (have it) | only Advisor OTA (wrong model) |
| Risk | low | transmitting on the live 466 MHz network is illegal and could hit real pagers |

OTA does **not** save you the soldering/contact step, because you must enable it through the contacts first. Given
the working wire tool, OTA is a *research extension*, not a shortcut.

## Safety / controlled testing (if you pursue it)

Transmitting OTA programming pages is **not** like receiving. Rules:
- **Never transmit OTA pages on 466.175 MHz on the live French Tatoo network.** It is licensed paging spectrum, it is
  illegal for you to transmit there, and a programming page could reach or disrupt other subscribers' pagers.
- Test only in an **RF-shielded enclosure** (or into a dummy load / Faraday box) at **minimum power**, or after
  retuning the pager to the amateur **439.9875 MHz** DAPNET channel and transmitting only under your amateur licence.
- Target **only your own capcode** (0653027) and keep the pager you are testing physically next to the HackRF so the
  signal needn't leave the box.
- Keep the original codeplug backup to hand; recover over the wire with `tatoo_prog restore` if a bad page corrupts
  anything.

## If you want to go further
I can build the **TAP paging-terminal simulator** and capture ADVSROTA's exact OTA payloads (route a). That reveals
the Advisor command codes, nibble table and checksum concretely, which is the groundwork for testing whether the Memo
Express accepts an adapted page. Say the word and I'll add it under `motorola/tools/`.

## Sources
- US Patent 5,247,519, *Selective call receiver programming system* — https://patents.google.com/patent/US5247519A/en
- Motorola ADVSROTA R04.00.00 (ADVISOR Over-the-Air), archived — `motorola/advsrota/`, help files within.
- MEMOEXP help (OTA enable rules) — `motorola/memoexp/HELP.DIR/Help.txt`.
- POCSAG alpha message format — see RESEARCH.md sources.
