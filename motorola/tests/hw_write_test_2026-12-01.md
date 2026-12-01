# Hardware write test: 2026-12-01 20:33

Pager 723IYA37H5 (type 10, variant E1). tatoo_prog 0.1.0. Each case: program ORIGINAL+change, in-session read-back compare, then a separate new-session read must equal the image. Total 5.9 min.

| # | change | result | bytes changed | time (s) | detail |
|---|---|---|---|---|---|
| 1 | power-up text '  HW TEST' | PASS | 6 | 16.0 |  |
| 2 | inventory # 'HWTEST0001' | PASS | 10 | 16.0 |  |
| 3 | RIC A 1234567 (frame 7) | PASS | 12 | 16.0 |  |
| 4 | RIC A 0653024 (frame 0 special case) | PASS | 3 | 16.0 |  |
| 5 | RIC A 0653027 + RIC B 0653035, functions B AAAA | PASS | 11 | 16.0 |  |
| 6 | functions A AAAA | PASS | 1 | 16.0 |  |
| 7 | functions A XNNA | PASS | 1 | 16.0 |  |
| 8 | flag alarm on->off | PASS | 1 | 16.0 |  |
| 9 | flag alert_on_maildrop off->on | PASS | 1 | 16.0 |  |
| 10 | flag auto_on_off on->off | PASS | 1 | 16.0 |  |
| 11 | flag beep_on_bad_data on->off | PASS | 1 | 16.0 |  |
| 12 | flag completely_silent off->on | PASS | 2 | 16.0 |  |
| 13 | flag hearing_impaired off->on | PASS | 1 | 16.0 |  |
| 14 | flag international_date on->off | PASS | 1 | 16.0 |  |
| 15 | flag message_formatting off->on | PASS | 1 | 16.0 |  |
| 16 | flag ota off->on | PASS | 1 | 16.0 |  |
| 17 | flag prc_charset off->on | PASS | 1 | 16.0 |  |
| 18 | flag reminder_alert on->off | PASS | 1 | 16.0 |  |
| 19 | flag scrolling_display on->off | PASS | 1 | 16.0 |  |
| 20 | flag swap_read_select off->on | PASS | 1 | 16.0 |  |
| 21 | flag time_stamping on->off | PASS | 1 | 16.0 |  |

**Restore to ORIGINAL:** PASS (pager identical to ORIGINAL)
