# AURA V2: timing

**No higher operating frequency is claimed.** The design stays constrained to 16.6 ns.

## Official Tiny Tapeout flow, 1 January 2027

Run [53113066421](https://github.com/ruchii-prasad/AURA---ASIC-Emulator/actions/runs/53113066421): `gds`, `precheck`, `gl_test` and `viewer` passed. It ran on commit `b88b6a3`, which was later re-authored as `eccac76` with identical files. The IR-drop report is off, as for the frozen design.

| After routing, extracted wires | Frozen (run 53026374898) | V2 |
|---|---|---|
| Highest frequency, slow corner | 80.4 MHz | **116.4 MHz** |
| Setup slack at 16.6 ns, from that frequency | 4.17 ns | 8.01 ns |
| Setup, hold, slew and load violations | none in the slow, typical and fast corners | none |
| Layout against schematic, antennas | passed | passed |
| Hold buffers | 1,593 | 2,014 |
| Gate-level tests on the final netlist | 6 | 7, including four SPI ports at 30 MHz |

The constraint is still 16.6 ns. The higher limit is margin, not an operating frequency that was tested.

The trial layouts below use estimated wires and an older OpenROAD. They were made first, to compare the options.

## Trial layout, slow corner (1.08 V, 125 °C), 0.25 ns clock uncertainty

Setup slack and hold slack in ns. Raw table: `evidence/v2/layout_all.txt`.

| Period | Frozen | A | B | C |
|---|---|---|---|---|
| 16.667 | +7.12 / -0.03 | +9.45 / -0.01 | +9.53 / -0.04 | +9.39 / -0.02 |
| 9 | +0.29 / -0.04 | +1.77 / -0.02 | +1.71 / -0.01 | +1.75 / -0.03 |
| 8 | -0.69 / -0.02 | | | |
| 7 | -1.45 / -0.02 | -0.29 / -0.02 | -0.23 / -0.02 | -0.30 / -0.03 |
| 6 | | -1.25 / -0.02 | | |

These short layouts leave hold slightly negative, as the earlier ones did. The rehearsal below repairs it.

## Rehearsal of the Tiny Tapeout layout, option C, 16.6 ns

| Check | Frozen (stored evidence) | C |
|---|---|---|
| Setup slack | +7.29 ns | +9.24 ns |
| Hold slack | +0.07 ns | +0.04 ns |
| Hold buffers | 4,132 | 5,028 |
| Design-rule errors after detailed routing | 0 | 0 |
| Nets with antenna violations, no repair step run | 186 | 276 |
| Global routing overflow | not recorded | 0, 7.7% of tracks used |
| Core area used | 24% | 29% |

## Critical paths

| | Start | End | Comment |
|---|---|---|---|
| Frozen | SRAM | `eh`, event selection | 6.3 ns inside the SRAM |
| A, B, C | `ir`, instruction register | `ovl.st`, landing time of a delayed write | Tag, profile choice, profile, four-term sum |

In A, B and C the worst SRAM path is at most 0.5 ns better than the critical path. The memory is therefore close to being the limit again, at about 7 ns.

## At the pins

| | Value |
|---|---|
| Edge step at 60 MHz | 16.7 ns, unchanged |
| Jitter added by the engine | None in simulation: every edge on its clock |
| Setup and hold at the pads | Inputs still pass two flip-flops. Their delay is fixed in clocks and the engine allows for it |
| Output delay, pad delay, board | Not modelled |

## Ways to finer timing

| Option | Verdict |
|---|---|
| Faster clock | The board gives 60 MHz. Would need an on-chip clock multiplier, which is not available here |
| Clock dividers, clock enables | The engine's counter and `WDL` already do this without a second clock |
| Independent timing engine | The overlay is one |
| Both clock edges for outputs | 8.3 ns steps. Not tried: needs negative-edge output flip-flops and a careful look at pad skew |
