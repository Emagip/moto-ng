# Codeplug backups

`ORIGINAL_723IYA37H5_2026-12-01.bin`: the raw 256-byte EEPROM codeplug of the Tatoo 21
(Motorola Memo Express, serial 723IYA37H5, variant E1, type 0x0A), exactly as the pager sent it
after the `5A` read command. Two independent reads were identical and both checksums were valid
(additive sum 0xB6). Source capture: `../captures/2026-12-01_read_x2_original.log`.

**Never modify this file.** It's the reference for restoring the pager to factory/operator state.
