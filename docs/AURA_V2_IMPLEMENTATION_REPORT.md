# AURA V2: implementation report

Branch `aura-v2`, 1 January 2027. The frozen design on `main` is untouched. **V2 is simulated, proved in parts and laid out locally. It has not been through the official Tiny Tapeout flow or onto a board.**

## Summary

| Question | Answer |
|---|---|
| 1. Original performance | 60 MHz constraint. Shortest period 8.45 to 8.71 ns in trial layout. 24 to 28 clocks per bit |
| 2. Bottlenecks | One pin action per four clocks; SRAM path; host port and queues; 60 MHz board clock; overlay sum |
| 3. Optimizations | Pipeline rebalanced; one shift engine per thread; constants from program memory |
| 4. New operating frequency | **Still 60 MHz.** Internal margin improved: shortest period 7.25 to 7.30 ns in trial layout, slow corner, estimated wires |
| 5. Throughput | SPI 2 clocks per bit instead of 28: 30 instead of 2.14 Mbit/s while the queue lasts. 240 instead of 23 bytes in 6,000 clocks. Sustained rate is still 7.5 Mbit/s, set by the host port |
| 6. Area | +21.8% standard cells. 21% of the tile in trial layout, 29% in the rehearsal |
| 7. Newly possible signals | See below |
| 8. Remaining limits | See below |

## Newly possible, all in simulation

| Signal | Clocks per symbol at 60 MHz | Checked by | Limit |
|---|---|---|---|
| **10BASE-T Ethernet, sending** | 3 per half bit | Own receiver plus CRC-32 from zlib. sigrok has no decoder | One minimum-size frame per program, 151 words. Up to 20 of its 64 bytes came from the host while it ran; 22 failed. No link pulses, no receiving |
| **USB full speed, sending** | 5 | sigrok | Tokens, handshakes and short data. About 9 bytes per packet from the host at full rate. No receiving, so not a USB device or host |
| **FlexRay at its 10 Mbit/s** | 6 | sigrok | Sending. 2.5 Mbit/s was the limit before |
| **S/PDIF, 48 kHz stereo** | 10, at 61.44 MHz | sigrok | Continuous. Needs a 61.44 MHz clock, slightly above the 16.6 ns constraint |
| **SPI at 30 MHz**, modes 0 to 3, four at once | 1 per half bit | sigrok and device model | Answer within 1 clock at the pad. See the acceleration report |

Each has a deliberately broken version that the check must reject, except SPI.

## Changes, in order

| Step | Files | Check |
|---|---|---|
| A. SRAM output register in the idle stage, deadline sums one stage earlier | `aura_core.v`, `aura_exec.v` | Proved equal to the frozen core |
| B, C. Shift engine, `XFER`, `XRD`, `LDO`, parameter `XE` | `aura_xfer.v`, core, exec, overlay input, top | Model, decoders, proofs |
| Golden model, programs, tests, planted bugs | `tb/`, `host/protocols3.py`, `scripts/mutate_xfer.py` | |
| Tiny Tapeout sources regenerated | `src/`, `info.yaml`, `test/` | `make check-src` |

Go back with `XE=0`, or stay on `main`.

## Verification of V2

| Check | Result |
|---|---|
| Earlier main regression | 53 of 53, same as the frozen RTL |
| Added protocols | 24 of 24 |
| Later tests | 35 of 35 |
| New engine tests | 12 of 12 |
| Random programs against the golden model | 1.6 million clocks, 83,865 engine bytes, no difference |
| Bugs planted in old parts, in new parts | 18 of 18, 17 of 17 caught |
| Gate level, no wire delays | 8 tests, including four SPI ports at 30 MHz |
| Lint | No warning from Verilator 5.054 with the project's options |
| Proved | Pipeline equals the frozen core; overlay contract with arbitrary engine writes; queue limits; isolation of threads with one engine each |

**Faults found on the way.** The random test found that the engine rewrote its data pin in the middle of a clocked bit and could erase a delayed write; fixed. The overlay contract had to be restated, because a pin can now also be written by an engine.

Not proved: the engine's own bit timing. It is tested only.

## FPGA build, Tang Nano 9K, 27 MHz

| | Frozen | V2 |
|---|---|---|
| Logic cells (LUT4) | 3,620 | 4,094 of 8,640 |
| Flip-flops | 1,497 | 1,831 |
| Limit reported by the tool | 66.3 MHz | **58.8 MHz** |

V2 is slower here. The tool's limit also moves by several MHz between runs, and this board failed at 54 MHz before, so use 27 MHz.

## Remaining limits

1. **Host port and queues.** The best next step is deeper send queues, or an SRAM buffer.
2. **Receiving without a supplied clock** is still software, as in the frozen design. Ethernet and full-speed USB reception need a receiver that follows the edges, and a faster way to the host.
3. **Pads.** 30 MHz at IHP pads is an assumption. The competition page calls its 66 MHz an estimate.
4. **Clock.** 60 MHz on the board.
5. **Overlay** does not delay engine edges.

## Before this can replace the frozen design

1. Push the branch, so that the official `gds`, `precheck` and `gl_test` jobs run. Read setup, hold and antenna results there.
2. Load the 27 MHz build and repeat the board tests, then SPI loopback with `spi_fast`.
3. Decide by about 11 January. The deadline is 18 January, and `FREEZE.md` forbids new instructions after the freeze. If anything is open then, submit `main`.
