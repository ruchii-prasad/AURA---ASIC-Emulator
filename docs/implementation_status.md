# Implementation status

As of 24 December 2026, tag `rtl-freeze-candidate`. The RTL is complete and simulated. Hardware evidence is still missing.

## Evidence levels

| Level | Meaning | State |
|---|---|---|
| Simulated | Passed in RTL simulation | **Done**, 53 tests |
| Proved | Holds for all inputs, for any number of clocks | **Done** for the overlay module only |
| Synthesised | Mapped to IHP cells | **Done** |
| Gate level | Simulated after synthesis, no wire delays | **Done**, 6 tests |
| Trial layout | Placed and routed locally | **Done**, not sign-off |
| FPGA built | Bitstream exists and meets timing in the tools | **Done** |
| FPGA measured | Seen on a real board | **Not started** |
| Signed off | Passed the official Tiny Tapeout flow | **Not started** |
| Silicon | Measured on a chip | **Not started** |

## By component

| Component | RTL | Simulated | Proved | FPGA measured | Signed off |
|---|---|---|---|---|---|
| Thread ring and pipeline | Yes | Yes | No | No | No |
| Decode and execute | Yes | Yes | No | No | No |
| Instruction memory | Yes | Yes | No | No | No |
| Timing overlay | Yes | Yes | **Yes** | No | No |
| Single-edge mode | Yes | Yes | **Yes** | No | No |
| Per-draw random | Yes | Yes | Delay stays inside the window | No | No |
| Edge-gap measurement | Yes | Yes | No | No | No |
| GPIO map | Yes | Yes | No | No | No |
| Host SPI port | Yes | Yes | No | No | No |
| Queues | Yes | Yes | No | No | No |

## Known issues

| # | Issue | Effect |
|---|---|---|
| 1 | `i2c_read`, `i2c_write` and `board.py` send one memory-address byte | EEPROMs that need two, such as the AT24C256, will not work |
| 2 | `rtl/aura_host.v` uses `ld2` above its declaration | Icarus 13 refuses the file. Icarus 12, Verilator and Yosys accept it |
| 3 | `make lint` exits with an error | Three unused-signal warnings, no functional effect |
| 4 | The FPGA bridge test sends a UART byte but never checks it at the pin | That path is less tested than the name suggests |
| 5 | Opcodes 13 to 15 are left out of the random tests | "Does nothing" is by design, not tested |
| 6 | A comment in `fpga/top_tang9k.v` names pins 33 and 34 for the second serial port | The constraints use 48 and 49, which is what the FPGA guide says |
| 7 | `tt/info.yaml` has no author, and the top module still has its generic name | Must be set before submission |
| 8 | 186 nets had antenna violations in the layout rehearsal | No repair step was run there. The official flow has one |

## Open work

1. Run the official flow: layout, precheck, gate-level test.
2. Run the FPGA steps in [FPGA_GUIDE.md](FPGA_GUIDE.md).
3. Add the later `execution` and `research` work, which is not in this repository yet.
4. Measure real devices: EEPROM and SPI flash.
5. Add one directed test per instruction, and proofs for the queue and the pin map.
6. Freeze the RTL once steps 1 and 2 pass. See [FREEZE.md](FREEZE.md).
