# MEMOEXP compatibility test: 2026-12-01

For every single-option MEMOEXP archive, `hwtest.py compat` applies the same change with `codeplug_edit` to MEMOEXP's ORIGINAL archive and compares all 256 bytes.

```
A0653020    IDENTICAL    frame 4
A0653021    IDENTICAL    frame 5
A0653022    IDENTICAL    frame 6
A0653023    IDENTICAL    frame 7
A0653024    IDENTICAL    frame 0
A0653025    IDENTICAL    frame 1
A0653026    IDENTICAL    frame 2
A0653027    IDENTICAL    frame 3
A1234567    IDENTICAL    
AALL1       IDENTICAL    
ALARM       IDENTICAL    file name says ALARM; MEMOEXP table: reminder alert (0x02 b4)
AMAXVAL     IDENTICAL    
AONOFF      IDENTICAL    
BEEPBAD     IDENTICAL    + leftover alarm/reminder changes
CODECHAN    IDENTICAL    RIC decoded as 0123456
COMPSIL     IDENTICAL    MEMOEXP forces dependent alerts off; so do we
HEARIMP     IDENTICAL    + leftover alarm/reminder changes
INTLDATE    IDENTICAL    
MSGFORM     IDENTICAL    
OTA         IDENTICAL    
POWERUPA    IDENTICAL    
PRCSET      IDENTICAL    
REMALERT    IDENTICAL    file name says REMALERT; MEMOEXP table: alarm (0x88 b5)
SCRLDISP    IDENTICAL    
SWREADSE.L  IDENTICAL    
TIMESTMP    IDENTICAL    
2400        UNSUPPORTED  coding format change: frame tables only for 1200
512         UNSUPPORTED  coding format change: frame tables only for 1200
ALLENGHT    UNSUPPORTED  alert length (0x03 b2..1): choice encoding not mapped
CTYPEA      UNSUPPORTED  code type individual/group (0x01 b7): not editable yet
OUTR7       UNSUPPORTED  out of range (0x06): choice encoding not mapped
SEQL1       UNSUPPORTED  sequential lockout (0x05): choice encoding not mapped

compat: 26/26 identical to MEMOEXP
```
