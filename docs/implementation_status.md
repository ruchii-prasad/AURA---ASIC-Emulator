# Implementation status

As of 25 December 2026, tag `rtl-freeze-candidate`. The RTL is complete and simulated. Hardware evidence is still missing.

## Evidence levels

| Level | Meaning | State |
|---|---|---|
| Simulated | Passed in RTL simulation | **Done**, 53 tests and 35 later ones |
| Proved | Holds for all inputs, for any number of clocks | **Done** for the overlay, thread isolation and queue handshakes. Not for the SRAM, the pad map or SPI decoding |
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
| Thread ring and pipeline | Yes | Yes | Isolation and turn order | No | No |
| Decode and execute | Yes | Yes | No | No | No |
| Instruction memory | Yes | Yes | No | No | No |
| Timing overlay | Yes | Yes | **Yes** | No | No |
| Single-edge mode | Yes | Yes | **Yes** | No | No |
| Per-draw random | Yes | Yes | Delay stays inside the window | No | No |
| Edge-gap measurement | Yes | Yes | No | No | No |
| GPIO map | Yes | Yes | No | No | No |
| Host SPI port | Yes | Yes | No | No | No |
| Queues | Yes | Yes | **Yes** | No | No |

## Known issues

| # | Issue | Effect |
|---|---|---|
| 1 | The "byte dropped" flag can be set although the byte was accepted | Only if a host sends to a full queue in one exact clock. The supplied tools never send to a full queue. A proved one-line repair exists and is not in this RTL |
| 2 | `WDL` may wait up to 0.55 ms too long after a stall of more than 32,767 clocks | Work-around in [ISA.md](ISA.md) |
| 3 | An edge gap over 65,535 clocks reads short | Use the gap only for shorter times |
| 4 | Connecting a pad that is low creates a falling-edge event | `CLR` first, or do a core reset |
| 5 | `rtl/aura_host.v` uses `ld2` above its declaration | Icarus 13 refuses the file. Icarus 12, Verilator and Yosys accept it. Tiny Tapeout's `test` job uses Icarus 12; its `gl_test` job uses 13, but simulates the netlist, not this file |
| 6 | 186 nets had antenna violations in the layout rehearsal | No repair step was run there. The official flow has one |

## Open work

1. Run the official flow: layout, precheck, gate-level test.
2. Run the FPGA steps in [FPGA_GUIDE.md](FPGA_GUIDE.md).
3. Decide on the drop-flag repair after the official flow is green.
4. Measure real devices: EEPROM and SPI flash.
5. Add one directed test per instruction, and a proof for the pin map.
6. Freeze the RTL once steps 1 and 2 pass. See [FREEZE.md](FREEZE.md).
