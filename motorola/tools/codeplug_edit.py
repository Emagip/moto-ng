"""Safe edits of a Memo Express codeplug. Only fields mapped and confirmed in ../CODEPLUG_MAP.md.

Every setter works on a bytearray and enforces the same rules MEMOEXP does (error codes in comments).
Anything not confirmed raises EditError instead of guessing.
"""
from __future__ import annotations

import codeplug as cpd

FUNCTION_LETTERS = {"X": 0, "N": 2, "A": 3}
UNCONFIRMED_FUNCTION_LETTERS = {"T": 1}  # inferred, not yet seen in an archive

# name -> (byte, bit). MEMOEXP's own labels (descriptor table). Confirmed by single-option archive diffs.
FLAGS = {
    "message_formatting": (0x01, 4),
    "time_stamping": (0x01, 2),
    "prc_charset": (0x02, 6),
    "beep_on_bad_data": (0x02, 5),
    "reminder_alert": (0x02, 4),     # note: user's archive named "ALARM" toggled this bit
    "completely_silent": (0x02, 3),
    "ota": (0x02, 2),
    "swap_read_select": (0x02, 1),
    "auto_on_off": (0x88, 6),
    "alarm": (0x88, 5),              # note: user's archive named "REMALERT" toggled this bit
    "alert_on_maildrop": (0x88, 4),
    "scrolling_display": (0x89, 7),
    "hearing_impaired": (0x89, 5),
    "international_date": (0x89, 4),
}
# Deliberately NOT editable: password required (0x02 b7), DISABLE PAGER (0x03 b7), serial, frequency,
# coding format, receiver type, code type, maildrop, choice fields with unknown encodings.

CODE_OFFSET = {"A": 0x4E, "B": 0x58}
FUNC_OFFSET = {"A": 0x62, "B": 0x63}
POWERUP_OFFSET, POWERUP_LEN = 0x71, 12
INVENTORY_OFFSET, INVENTORY_LEN = 0x39, 10
EMPTY_CODE = b"\xff" * 10


class EditError(ValueError):
    pass


def _bit(cp, off, bit):
    return (cp[off] >> bit) & 1


def _setbit(cp, off, bit, v):
    cp[off] = (cp[off] | (1 << bit)) if v else (cp[off] & ~(1 << bit) & 0xFF)


def coding_format(cp) -> int:
    return cpd.bits(cp, 0x4D, 6, 3)


def get_ric(cp, which: str):
    addr, ok = cpd.decode_code_field(bytes(cp[CODE_OFFSET[which]:CODE_OFFSET[which] + 10]))
    if addr is None:
        return None
    frame = cpd.frame_of(bytes(cp))
    if frame is None or not ok:
        raise EditError(f"cannot decode current code {which} (frame unknown or BCH error)")
    return addr * 8 + frame


def validate_ric(ric: int) -> None:
    if ric < 8:
        raise EditError("RIC 0..7 is invalid (MEMOEXP -3)")
    if 2007664 <= ric <= 2007671:
        raise EditError("RICs 2007664..2007671 are invalid: they collide with the POCSAG sync word (MEMOEXP -4)")
    if 2045056 <= ric <= 2045063:
        raise EditError("RICs 2045056..2045063 are invalid: they collide with the idle codeword (MEMOEXP -5)")
    if ric > 2097143:
        raise EditError("RIC must be <= 2097143 (MEMOEXP -6)")


def _apply_frame(cp, frame: int) -> None:
    table = cpd.FRAME_BYTES.get(coding_format(cp))
    if table is None:
        raise EditError("frame bytes are only mapped for POCSAG 1200; this pager uses "
                        f"{cpd.CODING_FORMAT.get(coding_format(cp), '?')}")
    b66, b67, bit3 = table[frame]
    cp[0x66], cp[0x67] = b66, b67
    _setbit(cp, 0x4D, 3, bit3)


def set_rics(cp, ric_a: int, ric_b) -> None:
    """Set code A (required) and code B (int or None). Both must be in the same frame (MEMOEXP -8)."""
    validate_ric(ric_a)
    if ric_b is not None:
        validate_ric(ric_b)
        if ric_b == ric_a:
            raise EditError("codes A and B are identical (MEMOEXP -9)")
        if ric_b & 7 != ric_a & 7:
            raise EditError(f"codes A and B must be in the same frame (RIC mod 8): {ric_a & 7} vs {ric_b & 7} "
                            "(MEMOEXP -8)")
    _apply_frame(cp, ric_a & 7)
    cp[0x4E:0x58] = cpd.encode_code_field(ric_a)
    cp[0x58:0x62] = cpd.encode_code_field(ric_b) if ric_b is not None else EMPTY_CODE


def set_functions(cp, which: str, letters: str, allow_unconfirmed=False) -> None:
    letters = letters.upper()
    if len(letters) != 4:
        raise EditError("function types need 4 letters, e.g. NAAA")
    table = dict(FUNCTION_LETTERS)
    if allow_unconfirmed:
        table.update(UNCONFIRMED_FUNCTION_LETTERS)
    v = 0
    for ch in letters:
        if ch not in table:
            extra = " (T is inferred only: add --allow-unconfirmed)" if ch == "T" else ""
            raise EditError(f"function type {ch!r} not supported{extra}; use X, N or A")
        v = (v << 2) | table[ch]
    cp[FUNC_OFFSET[which]] = v


def _digits(s: str) -> str:
    return "".join(c for c in s if c.isdigit())


def set_powerup(cp, text: str) -> None:
    if not text or not text.strip():
        raise EditError("power-up screen cannot be blank (use '------------' for the normal power-up)")
    if len(text) > POWERUP_LEN:
        raise EditError(f"power-up screen is max {POWERUP_LEN} characters")
    if not all(32 <= ord(c) < 127 for c in text):
        raise EditError("power-up screen: printable ASCII only")
    cp[POWERUP_OFFSET:POWERUP_OFFSET + POWERUP_LEN] = text.ljust(POWERUP_LEN).encode("ascii")


def set_inventory(cp, text: str) -> None:
    if len(text) > INVENTORY_LEN or not all(32 <= ord(c) < 127 for c in text):
        raise EditError(f"inventory number: up to {INVENTORY_LEN} printable ASCII characters")
    cp[INVENTORY_OFFSET:INVENTORY_OFFSET + INVENTORY_LEN] = text.ljust(INVENTORY_LEN).encode("ascii")


def set_flag(cp, name: str, value: bool) -> None:
    if name not in FLAGS:
        raise EditError(f"unknown/unsupported option {name!r}. Supported: {', '.join(sorted(FLAGS))}")
    off, bit = FLAGS[name]
    _setbit(cp, off, bit, value)
    if name == "completely_silent" and value:
        # MEMOEXP forces these off (help text + COMPSIL archive)
        for n in ("reminder_alert", "alarm", "alert_on_maildrop", "hearing_impaired"):
            _setbit(cp, *FLAGS[n], 0)


def validate(cp) -> list[str]:
    """Cross-field checks after all edits. Returns warnings; raises EditError for hard violations."""
    warnings = []
    ric_a, ric_b = get_ric(cp, "A"), get_ric(cp, "B")
    if ric_a is None:
        raise EditError("code A must exist (MEMOEXP -2)")
    pu = bytes(cp[POWERUP_OFFSET:POWERUP_OFFSET + POWERUP_LEN]).decode("latin1")
    for r in (ric_a, ric_b):
        if r is not None:
            code = f"{r:07d}"
            if code in _digits(pu) or code[::-1] in _digits(pu):
                raise EditError("power-up screen cannot contain a pager code, forwards or backwards (MEMOEXP -40..-43)")
    fa = [cpd.bits(cp, 0x62, 7 - 2 * i, 2) for i in range(4)]
    fb = [cpd.bits(cp, 0x63, 7 - 2 * i, 2) for i in range(4)]
    if ric_b is None and any(fb):
        raise EditError("code B has active functions but no code B")
    has_alpha = 3 in fa + (fb if ric_b is not None else [])
    has_numeric = 2 in fa + (fb if ric_b is not None else [])
    if _bit(cp, *FLAGS["ota"]) and not has_alpha:
        raise EditError("OTA needs an alphanumeric function (MEMOEXP -89)")
    if _bit(cp, *FLAGS["message_formatting"]) and _bit(cp, *FLAGS["prc_charset"]):
        raise EditError("message formatting and PRC character set cannot both be on")
    if (_bit(cp, *FLAGS["message_formatting"]) or _bit(cp, *FLAGS["prc_charset"])) and not has_numeric:
        raise EditError("message formatting / PRC need a numeric function")
    if _bit(cp, 0x02, 7):
        raise EditError("image has 'password required' set; refusing")
    if _bit(cp, 0x03, 7):
        raise EditError("image has DISABLE PAGER set; refusing")
    if _bit(cp, *FLAGS["ota"]):
        warnings.append("OTA is ON: anyone transmitting on your RIC with the OTA format could reprogram the pager")
    return warnings
