# Margin Map measurements on real hardware

Tang Nano 9K at 27 MHz with the V2 bitstream, an AT24C256 module at 3.3 V (the chip's marking has not been read yet), 1 January 2027.

| Folder | What it is |
|---|---|
| `at24c256_no1_10k` | Full run with the module's own 10 kOhm pull-ups. The map was made without the logic analyser. The recordings were made afterwards with the analyser connected |
| `first_run_with_search_mistake` | Earlier run. Edge 3 is shown as never failing, which is wrong: the search then tried the longest delay first. Kept so that the mistake can be checked |
| `pullup_*` | The same module with extra 10 kOhm resistors, analyser connected during the whole run. See below |

## Extra pull-up resistors

`scl2_sda1` means two extra 10 kOhm resistors on SCL and one on SDA, beside the module's own.

| Folder | SCL rises earlier by, ns (analyser) | SDA rises earlier by, ns (analyser) | Rising limit, clocks | Falling limit, clocks |
|---|---|---|---|---|
| `pullup_1_none` | -1 | 0 | 12 | 17 |
| `pullup_2_scl1` | 30 | 3 | 12 | 16 |
| `pullup_3_scl2` | 46 | 5 | 11 | 15 |
| `pullup_3_scl2_repeat` | 45 | 3 | 11 (one edge 12) | 16 |
| `pullup_4_scl3` | 52 | 5 | 11 | 15 |
| `pullup_5_scl2_sda1` | 42 | 34 | **12** | 16 |

Both times are relative to `at24c256_no1_10k`, at the analyser's own switching level. SCL: change of the setup time of falling edges. SDA: the same minus the change for rising edges.

**The notes inside three runs are wrong.** They name the circuit that was planned, not the one that was built:

| Folder | Note in the files | Really on the board |
|---|---|---|
| `pullup_3_scl2_wires_came_off`, `pullup_3_scl2_repeat` | RUN 4: two on SCL, one on SDA | two on SCL |
| `pullup_4_scl3` | RUN 5: two on SCL, one on SDA | three on SCL |
| `pullup_5_scl2_sda1` | RUN 6: one on SDA only | two on SCL, one on SDA |

Each time the measurements did not fit the note. The board was then looked at again and the real circuit was found. The files are unchanged. The real circuits are as reported by the person at the bench after the results were known; there is no photo of each.

In `pullup_3_scl2_wires_came_off` two wires came loose. The software tried three resets, stopped and kept its data.

**Predictions made before measuring:** one resistor on SCL: wrong, the effect was overestimated (rising 9 to 10 and falling 14 to 15 predicted, 12 and 16 measured). Two on SCL: right (11; 15 or 16). Two on SCL and one on SDA: right (12; 15 or 16), measured in the run with the wrong note.
