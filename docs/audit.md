# Repository audit

Review of the whole repository before publication, 24 December 2026, starting from commit `6d53f23` (`rtl-freeze-candidate`). Each check was rerun where the tools allowed it.

**Result:** the design does what its documents say, at the evidence levels they claim. The problems were in scripts and documents. No RTL file was changed.

## What was found

| Area | Files | State |
|---|---|---|
| RTL | 9 modules in `rtl/`, plus a timescale file | Complete |
| Instruction memory | `rtl/imem.v` | IHP SRAM macro or model |
| Execution engine, four threads | `rtl/aura_core.v`, `rtl/aura_exec.v` | Complete |
| Timing overlay | `rtl/aura_overlay.v` | Complete, proved |
| GPIO, host SPI, queues | `rtl/aura_gpio.v`, `aura_host.v`, `aura_fifo.v` | Complete, simulated only |
| Simulation | 8 test groups in `tb/`, reference model | 52 tests |
| Formal | `formal/` | Overlay only |
| FPGA | `fpga/` | Builds, never run |
| ASIC | `tinytapeout/`, `scripts/layout*`, `scripts/make_submission.py` | Trial layout only |
| Synthesis and area reports | `evidence/` | Reproducible |
| Optimization study | None | Report exists, sources missing |

## Fixed

| # | Finding | Fix |
|---|---|---|
| 1 | Two of the seven "must fail" proofs ran on an unchanged circuit. Their patterns still used the loop variable `k`, renamed in the freeze commit | Patterns repaired. The script now stops if a bug is not applied. Both bugs are caught |
| 2 | `requirements.txt` could not be installed: nextpnr needs Apicula 0.32, but 0.36 was pinned | Pinned 0.32. The rebuilt bitstream is identical to the saved one |
| 3 | Four hashes in `SOURCES.md` belonged to earlier RTL | Updated |
| 4 | Scripts contained paths from one particular machine | Removed |
| 5 | The build guide's `VERILATOR_BIN` advice breaks Verilator itself when the variable is exported | Runner and guide corrected |
| 6 | A 2.6 MB generated file, `route.guide`, was tracked | Removed and ignored |
| 7 | The saved test log lacked six protocol tests | New log with all 52 |
| 8 | No licence at the top level, no citation file, no contribution guide, no evidence index | Added |

## Open

See [known issues](implementation_status.md#known-issues). They need an RTL, test or host software change, which this review did not make.

## Missing from the repository

Project documents describe later work that is not here: a branch `execution`, with two-byte EEPROM addresses, an experiment script and 53 tests instead of 52, and a branch `research`, with the R1 to R6 sources and logs.

## Structure

The source folders were not split into subfolders. The test runner, synthesis, proofs, FPGA build and submission builder all refer to them by path, and nine modules are easy to survey in one folder. `docs/VERIFICATION.md` keeps its capital letters, because a second file `verification.md` would collide with it on macOS and Windows.
