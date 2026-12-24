# Evidence

Saved output of the project's own scripts. Nothing here was measured on hardware.

| Path | Contents | Kind |
|---|---|---|
| `rerun_2026-12-24/` | Latest rerun of tests, proofs, equivalence, planted bugs, synthesis, gate level and FPGA build | All below |
| `result_*.json` | Numbers recorded by each test group | Simulated |
| `result_long_*.json` | 8 million clocks each against the reference model | Simulated |
| `gates_*.txt` | Tests on the synthesised netlist, no wire delays | Gate level |
| `mutate.txt` | Planted bugs | Simulated |
| `area_all.txt`, `ext_area.txt`, `*.area` | Cell area, typical corner | Synthesised |
| `probes.txt` | Size of rejected features | Synthesised |
| `layout_all.txt`, `layout/` | Trial layouts at 16.667 ns and 9 ns. First slack is setup, second is hold | Trial layout, not sign-off |
| `freeze/rehearsal*.txt` | Rehearsal with the submission floorplan | Trial layout, not sign-off |
| `fpga/` | Two Tang Nano 9K bitstreams and the timing report | FPGA build, not run |
| `freeze/repro_*.txt`, `freeze/fr_*.txt` | First reproduction at the freeze candidate | As named |

Two saved proof logs, `proofs.txt` and `freeze/repro_prove.txt`, list seven rejected versions. At the freeze commit the script no longer planted two of them. It has been repaired, and `rerun_2026-12-24/prove.txt` is the log to rely on.

`freeze/repro_test.txt` lacks the six protocol program tests. `rerun_2026-12-24/test.txt` has all 52.
