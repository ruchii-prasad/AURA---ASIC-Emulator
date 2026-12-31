# Implementation status

As of 31 December 2026. The RTL is unchanged since tag `rtl-freeze-candidate`. The official flow passes, and part of the design is measured on an FPGA at 27 MHz.

## Evidence levels

| Level | Meaning | State |
|---|---|---|
| Simulated | Passed in RTL simulation | **Done**, 53 tests and 35 later ones |
| Proved | Holds for all inputs, for any number of clocks | **Done** for the overlay, thread isolation and queue handshakes. Not for the SRAM, the pad map or SPI decoding |
| Synthesised | Mapped to IHP cells | **Done** |
| Gate level | Simulated after synthesis, no wire delays | **Done**, 6 tests |
| Trial layout | Placed and routed locally | **Done**, not sign-off |
| FPGA built | Bitstream exists and meets timing in the tools | **Done** |
| FPGA measured | Seen on a real board | **Partly**: tests without wires pass at 27 MHz ([results](../evidence/fpga_board_2026-12-31/README.md)). 54 MHz is not reliable on this board |
| Signed off | Passed the official Tiny Tapeout flow | **Done**, run #2, with the IR-drop report off |
| Silicon | Measured on a chip | **Not started** |

## By component

| Component | RTL | Simulated | Proved | FPGA measured | Signed off |
|---|---|---|---|---|---|
| Thread ring and pipeline | Yes | Yes | Isolation and turn order | Yes | Flow passed |
| Decode and execute | Yes | Yes | No | Partly | Flow passed |
| Instruction memory | Yes | Yes | No | Yes, as FPGA block RAM | Flow passed |
| Timing overlay | Yes | Yes | **Yes** | Yes, delays 0 to 63 | Flow passed |
| Single-edge mode | Yes | Yes | **Yes** | Yes | Flow passed |
| Per-draw random | Yes | Yes | Delay stays inside the window | No | Flow passed |
| Edge-gap measurement | Yes | Yes | No | Yes, against simulation | Flow passed |
| GPIO map | Yes | Yes | No | Partly | Flow passed |
| Host SPI port | Yes | Yes | No | Yes | Flow passed |
| Queues | Yes | Yes | **Yes** | Yes | Flow passed |

## Known issues

| # | Issue | Effect |
|---|---|---|
| 1 | The "byte dropped" flag can be set although the byte was accepted | Only if a host sends to a full queue in one exact clock. The supplied tools never send to a full queue. A proved one-line repair exists and is not in this RTL |
| 2 | `WDL` may wait up to 0.55 ms too long after a stall of more than 32,767 clocks | Work-around in [ISA.md](ISA.md) |
| 3 | An edge gap over 65,535 clocks reads short | Use the gap only for shorter times |
| 4 | Connecting a pad that is low creates a falling-edge event | `CLR` first, or do a core reset |
| 5 | `rtl/aura_host.v` uses `ld2` above its declaration | Icarus 13 refuses the file. Icarus 12, Verilator and Yosys accept it. Tiny Tapeout's `test` job uses Icarus 12; its `gl_test` job uses 13, but simulates the netlist, not this file |
| 6 | 186 nets had antenna violations in the layout rehearsal | No repair step was run there. The official flow has one |

## Official build log

| Run | Commit | Result |
|---|---|---|
| gds #1, 25 December 2026 | `8c98a1d` | `test` and `docs` passed. `gds` stopped with PSM-0069 on VPWR. The same error appears here with OpenROAD 26.4.post6, for this SRAM and for the 256x16 SRAM of Tiny Tapeout's example. The stripes cross Metal4 obstruction bands in the LEF, and the GDS has no metal there. With only those bands removed from the LEF, OpenROAD reports both supply nets of this run's own layout as fully connected. The IR-drop report is therefore switched off in `src/config.json`. LVS stays on |
| gds #2, 25 December 2026 | `ba27265` | `gds`, `precheck`, `gl_test` and `viewer` passed, with the IR-drop report switched off |

Reached in run #1 before the stop, from its logs: setup slack +4.17 ns (slow corner) and hold slack +0.089 ns (fast corner) at 16.6 ns, no violation in the three corners. 0 routing errors, 0 antenna violations, 1,593 hold buffers. One maximum-load warning: `A_DOUT[1]` of the SRAM drives 0.077 pF with a limit of 0.064 pF. The flow does not fail on it. Run #1 did not reach LVS, GDS, precheck or the gate-level test. Run #2 did.

## Open work

1. Capture one moved edge with a logic analyser, on the 3.375 MHz build.
2. Run the FPGA steps that need wires, see [FPGA_GUIDE.md](FPGA_GUIDE.md).
3. Decide on the drop-flag repair. The official flow is green, so nothing blocks this.
4. Measure real devices: EEPROM and SPI flash.
5. Add one directed test per instruction, and a proof for the pin map.
6. Freeze the RTL once steps 1 to 3 are closed. See [FREEZE.md](FREEZE.md).
