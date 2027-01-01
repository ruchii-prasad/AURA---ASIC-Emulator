# Evidence for AURA V2, 1 January 2027

| File | Content |
|---|---|
| `layout_all.txt`, `path_*_9ns.txt` | Trial layouts and worst paths. chip_ext = frozen, chip_a, chip_b, chip_c = options A, B, C |
| `rehearsal_c.txt`, `route_c.txt` | Tiny Tapeout rehearsal and detailed routing of option C |
| `regression.txt`, `regression_frozen.txt` | All earlier tests on V2 and on the frozen RTL. In the V2 log `lint` failed because of a wrong environment variable (rerun clean), and `prove-chip` failed because the overlay contract did not yet allow for engine writes. `proofs.txt` and `isolation.txt` are the runs after the contract was extended; the RTL did not change |
| `gates.txt` | Gate-level simulation of the synthesised netlist, no wire delays |
| `result_xfer*.json` | Engine tests, core and whole chip |
| `result_perf*.json` | Slot use |
| `queue_probe.txt` | Area of deeper queues |
| `fpga_report.json` | nextpnr report, 27 MHz build of V2. Not loaded on a board |
