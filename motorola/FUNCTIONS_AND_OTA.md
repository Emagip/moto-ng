# POCSAG functions, function types and OTA on the Memo Express (Tatoo 21)

Reference notes. Values specific to your pager come from the original codeplug backup
(`codeplugs/ORIGINAL_723IYA37H5_2026-12-01.bin`) and the MEMOEXP screen.
**(inferred)** marks things not yet confirmed by a test on the pager.

---

## 1. What a "function" is in POCSAG

Every POCSAG page starts with an **address codeword**. Besides the address it carries **2 extra bits, the
function bits**. They give four values, numbered in two common ways:

| function bits | number used by most transmit software (PDW, PortaPack, DAPNET) | old letter name | MEMOEXP column |
|---|---|---|---|
| `00` | 0 | A | 1 |
| `01` | 1 | B | 2 |
| `10` | 2 | C | 3 |
| `11` | 3 | D | 4 |

The MEMOEXP column order matches the order the four codewords are stored in the codeplug, so 1 = `00` … 4 = `11`. **(inferred:** confirm with one test page.)

Key points:
- **The sender chooses the function**, page by page. The pager does not choose it.
- The function does **not** change the address. One RIC (your `0653027`) effectively gives you
  **4 "sub-addresses"**: 0653027 with function 0, 1, 2 and 3.
- The pager's **function type** setting (below) tells it how to treat a page that arrives on each function.
- With 2 codes (A and B) the pager can react to up to 2 × 4 = 8 address/function combinations.

Historically operators used the functions to mean different things on the same pager.
For example, function 0 = "call your office" (tone or numeric), function 3 = text message,
another function = a different beep for "urgent". On a numeric-only service the functions often just selected
one of 4 different alert tones.

## 2. Function types (what the pager does with each function)

MEMOEXP field **Function Type (XTNAM)**. There's one letter per function, for code A and for code B.

| letter | meaning | stored value (2 bits) |
|---|---|---|
| **X** | Not active. Pages on this function are **ignored**. | 0 |
| **T** | **Tone only.** The pager alerts but gets no message content. Typically it records/shows that a page arrived on that function. | 1 **(inferred)** |
| **N** | **Numeric.** Message decoded as POCSAG numeric (4-bit BCD: `0-9`, space, `-`, `U`, `[`, `]`, `*`), 5 characters per codeword. | 2 |
| **A** | **Alphanumeric.** Message decoded as 7-bit ASCII text, 20 bits per codeword. Required for text and for OTA. | 3 |
| **M** | **Maildrop.** Code B only, and only one function at a time (see §4). | unknown encoding |

**Your pager, as configured by France Télécom:**

```
            fn1 fn2 fn3 fn4
Code A      N   A   A   A        RIC 0653027
Code B      X   X   X   X        (no code B)
```

So a page to 0653027 on **function 0** (MEMOEXP column 1) is shown as **digits**. On **functions 1, 2 or 3** it's shown as **text**.

Things to watch when sending test pages:
- **Encoding must match the function type.** Text sent on a function set to N comes out as garbage digits.
  Digits sent as alpha on an A function display fine, as text.
- Any function set to **X** is completely silent.
- The pager accepts several types at once. Any mix such as `NAAA`, `TNAA` or `AAAA` is valid, because each
  function has its own 2-bit slot (byte 0x62 for code A, 0x63 for code B).

## 3. Related per-function and per-code options

- **Priority Functions (Y/N), one per function.** A priority function **always alerts audibly**, even if the
  user has put the pager in silent or vibrate mode. The only exception is when the pager is set to "Completely Silent".
  Yours: all `N`.
- **Code Type, Individual or Group, per code.**
  - *Individual:* the RIC belongs to this pager alone.
  - *Group:* a RIC shared by many pagers (one transmission reaches all of them, e.g. a team or "all staff" call).
  - Functionally the pager decodes it the same way. The setting affects how it's presented and stored.
  - Yours: Individual.
- **MEMOEXP rule:** codes A and B must be in the **same frame** (RIC mod 8 equal). The pager only wakes its receiver
  during one frame of each batch to save battery.

## 4. Maildrop (M, code B only)

A **maildrop** is an *information-service* mailbox rather than a personal message.
- Each new message on that function **overwrites** the previous one instead of piling up as a new message.
  Typical uses were news headlines, stock quotes, weather and sports scores.
- The **Alert On Maildrop** option decides whether an update makes the pager beep. Often it didn't, because updates
  were frequent and not urgent.
- If maildrop is set on one code-B function, MEMOEXP forces the other code-B functions to X.

## 5. OTA (Over-The-Air programming)

**What it is.** With **OTA Enabled = Yes**, the pager accepts special **programming pages sent over the radio**
instead of only through the programming contacts. MEMOEXP's help text says:

> "When this option is set to Yes, the pager will be capable of receiving Over-the-Air (OTA) programming pages
> on an Alphanumeric function only. An Alphanumeric function must be selected in order to activate this option."

**What it was for.** Paging operators had hundreds of thousands of pagers in customers' pockets. OTA let them
change a pager's configuration remotely, without the customer bringing it in. Typical uses:
- changing or adding a code (e.g. moving a customer to a new RIC, or adding a group code),
- switching options on or off,
- enabling or disabling a subscription service.

Motorola sold separate software to build these OTA pages. The archived hackersrussia.ru list has an entry
"Programming Motorola over the air" (`advsrota.zip`, R04.00.00). The page format is not documented in this project.

**Details from MEMOEXP:**
- OTA pages must arrive on a function whose type is **A (alphanumeric)**. If no function is A, MEMOEXP refuses
  OTA = Yes (error −89).
- Some Memo Express versions are **always OTA-enabled** whenever an alpha function exists (error −90 text).
  Yours has a real OTA bit, at byte 0x02 bit 2.
- **Your pager: OTA = No** (checked from the backup). France Télécom didn't use it, or switched it off.

**Recommendation: keep OTA off.** POCSAG is unencrypted and unauthenticated. Anyone who knows your RIC and the
OTA page format, and has a transmitter on your frequency, could reconfigure the pager over the air. That's
harmless for a hobby pager, but there's nothing to gain from enabling it. You already have direct programming
through the contacts.

## 6. Quick reference: your pager's paging-related settings (original backup)

| Setting | Value |
|---|---|
| Frequency | 466.1750 MHz (crystal-controlled; real centre ~466.165 MHz as measured) |
| Coding format | POCSAG 1200 |
| Code A | RIC 0653027 (address 81628, frame 3), Individual |
| Code B | none |
| Function types A | N A A A (fn 0 numeric, fn 1–3 text) |
| Priority functions | none |
| OTA | off |
| Password required | no |

Use `.venv/bin/python motorola/tools/codeplug.py show <file>` to print these for any backup or MEMOEXP archive.
