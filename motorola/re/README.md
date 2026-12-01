# Reverse-engineering helpers for MEMOEXP.EXE

Requires: `pip install capstone` (tested with 5.0.7).

```sh
python -I motorola/re/build_listing.py motorola/re/build     # relocated image + full 8086 listing
python -I motorola/re/xref.py motorola/re/build/image.bin motorola/re/build/memoexp.lst "DATA COMMUNICATIONS ERROR"
python -I motorola/re/errtab.py motorola/re/build              # error code -> message table
```

`build/` is git-ignored (regenerable). Findings go in `../PROTOCOL_NOTES.md`.
