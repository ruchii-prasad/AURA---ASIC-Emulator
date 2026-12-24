# RTL freeze

Tag `rtl-freeze-candidate` marks the design. It becomes the freeze when blockers 1 to 3 are closed.

## Blockers

| # | Blocker | Closed when | Who |
|---|---|---|---|
| 1 | Official Tiny Tapeout flow never run | `gds`, `precheck` and `gl_test` jobs are green for the submission repository | Author, needs a GitHub repository |
| 2 | Nothing has run on an FPGA | Steps 1 to 5 of `FPGA_GUIDE.md` pass | Author, needs the board |
| 3 | Final top module name and author fields | `make submission TOP=tt_um_<name>_aura` run, `info.yaml` filled in | Author |

Before submission, not before freeze: gate-level tests on the routed netlist with real delays, sweeps on two real parts, write-up with AI-use section.

## After the freeze

1. Change RTL only for a failed official check, a wrong FPGA result or a timing miss.
2. Every change reruns `make test prove equiv mutate gates submission`.
3. No new instruction, mode, table field or pin function.
4. Programs, host software and documents may still change.
5. If the extension is at fault, use `EXT=0` (see `ROLLBACK.md`).

## Layout rehearsal (not sign-off)

`ROUTE=1 scripts/layout_tt.sh chip_ext 0.35` uses the submission's SRAM position, stripe pitch and clock, then routes every wire.

| Check | Result |
|---|---|
| Slowest-corner setup slack at 16.6 ns | +7.29 ns (estimated wires) |
| Worst hold slack after 4,132 hold buffers | +0.07 ns (estimated wires) |
| Design-rule errors after detailed routing | 0 |
| Antenna errors | 186 nets, no repair step was run. The official flow repairs these |
| Area with buffers | 24% of the core area, SRAM included |
| Placement density 60% | hold buffers did not fit and wires grew about fourfold, so the submission uses 35% |

Not covered: SRAM power hook-up step, extracted wires, KLayout rules, layout against schematic. The router was also allowed to use TopMetal1 (464 segments), which the official tile may reserve.
