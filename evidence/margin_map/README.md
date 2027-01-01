# Margin Map measurements on real hardware

Tang Nano 9K at 27 MHz with the V2 bitstream, an AT24C256 module at 3.3 V (the chip's marking has not been read yet), 1 January 2027.

| Folder | What it is |
|---|---|
| `at24c256_no1_10k` | Full run with the module's own 10 kOhm pull-ups. The map was made without the logic analyser. The recordings were made afterwards with the analyser connected |
| `first_run_with_search_mistake` | Earlier run. Edge 3 is shown as never failing, which is wrong: the search then tried the longest delay first. Kept so that the mistake can be checked |
