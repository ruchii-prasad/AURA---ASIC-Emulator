# AURA V2: performance audit of the frozen design

Commit `b3280f9`, 1 January 2027, before any change. Kind of evidence is given for every number.

| Mark | Meaning |
|---|---|
| **SIM** | RTL simulation |
| **SYN** | Mapped to IHP cells, no wires |
| **LAY** | Trial layout with OpenROAD (March 2022 build, the one used for the earlier evidence). Placed, clock tree built, globally routed, wires **estimated**. Not sign-off |
| **OFF** | Official Tiny Tapeout flow, from the log of run #1 quoted in `implementation_status.md`. Not rerun here |

## Results

| Item | Value | Evidence |
|---|---|---|
| Clock the design is signed off for | 60.2 MHz (16.6 ns) | OFF |
| Setup slack at 16.6 ns, slow corner | +4.17 ns | OFF |
| Hold slack, fast corner | +0.089 ns | OFF |
| Shortest period, slow corner (1.08 V, 125 °C) | 8.45 to 8.71 ns, 115 to 118 MHz | LAY, constraints 7, 8 and 9 ns |
| Setup slack at 16.667 ns | +7.12 ns | LAY |
| Critical path in all four layouts | SRAM clock-to-output, then event selection, into `eh` | LAY |
| SRAM clock-to-output | 6.31 ns slow, 3.77 ns typical, 2.32 ns fast | IHP data sheet |
| Instructions per clock, whole core | 1.00 while running | SIM |
| Instructions per clock, one thread | 0.25, fixed | SIM |
| Slots that do work, rather than wait | 82% four SPI, 39% four WS2812, 2.5% four UART at 115,200 | SIM, `tb/test_perf.py` |
| Fastest SPI controller | 28 clocks per bit, 2.14 Mbit/s at 60 MHz | SIM, existing test |
| Fastest line signal | 24 clocks per symbol, 2.5 M symbols/s | Existing `line` program |
| Pad-to-pad reaction while waiting | 14 clocks, 233 ns | SIM, existing test |
| Edge placement | Any clock, 16.7 ns steps | SIM and proof |
| Host port | 1 byte per 64 clocks (SCK = clk/8), 7.5 Mbit/s for all threads together | SIM |
| Standard cells | 123,916 µm², 1,345 flip-flops, 4,393 logic cells | SYN. Equals the stored evidence exactly |
| Area with SRAM and buffers | 208,444 µm², 17% of the core area | LAY |
| Global routing | No overflow stop; SRAM output is carried by a chain of repeaters | LAY |

My rerun gives the same area and the same +0.29 ns at 9 ns as the stored logs, so old and new numbers can be compared.

## Five most significant bottlenecks

1. **One pin action per four clocks.** A bit needs several instructions, so a thread manages 24 to 28 clocks per bit. This, not the clock, kept Ethernet and full-speed USB out.
2. **The SRAM path.** 6.3 of about 8.5 ns is spent inside the memory. The same stage then also picks an event with the fresh instruction.
3. **The host port and 4-byte queues.** 7.5 Mbit/s for everything. Hidden before, because the threads were slower.
4. **The platform.** The competition page says the demo board's clock is 60 MHz and estimates about 66 MHz at the pads. A faster core cannot make the pins faster.
5. **The overlay's landing-time sum.** Tag, profile choice, profile and a four-term addition in one clock. It becomes the critical path as soon as the SRAM path is fixed.

## Not measured

- Wire delays from extraction, real congestion maps, and silicon.
- The FPGA at 54 MHz fails on the board for a reason the earlier work did not find. Nothing here explains it.
- I count 26 different protocols with a program and a test in this repository (6 in the README table plus the 20 added ones), not 36.
