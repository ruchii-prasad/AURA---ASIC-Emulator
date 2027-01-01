# AURA V2: research

What published work says, and what it changed here. Only sources that were opened for this study are listed. IEEE Xplore and the ACM Digital Library were not searched directly; those papers were read through author or university copies, some as abstracts only.

| Topic | Source | What it says | Effect on AURA |
|---|---|---|---|
| Hardware threads | Zimmer, Broman, Shaver, Lee, *FlexPRET*, RTAS 2014 [1] (abstract) | Hardware isolation of tasks is desirable, but often wastes hardware | AURA's strict turns are the isolated extreme. Kept |
| Timed I/O in software | Zimmer, PhD thesis, UCB/EECS-2015-181 [2] (abstract) | Threads with known latency can replace I/O peripherals | Supports the programmable core. The engine only takes over the repeated bit |
| Programmable I/O | RP2040 PIO register description [3] | Automatic pull and push, side-set for a clock pin, and an input synchroniser that may have to be bypassed for fast SPI | The same three needs: back-to-back bytes, clock with data, known input delay. AURA keeps the synchroniser and samples later instead |
| Shift units beside a processor | TI, *PRU Subsystem Features Comparison*, SPRAC90G [4] | PRUs offer 28-bit shift-in and shift-out modes next to direct pin access | Precedent for a small shifter per engine, not a full controller |
| Register placement | Leiserson, Saxe, *Retiming Synchronous Circuitry*, 1986 [5] | Moving registers can reach the shortest clock period without changing behaviour | Basis of the pipeline change: a register moved into an empty stage |
| Memory and clock | Gautschi et al., *Near-threshold RISC-V core*, 2016 [6] | The critical path of a 4-stage core is mainly the memory interface; a prefetch buffer reduces contention | Same finding here. AURA has no contention, so no prefetch buffer |
| Shared and banked instruction memory | Chen et al., *Scalable Hierarchical Instruction Cache* [7] | Shared single-port banks give a long interconnect path; multi-port ones cost area | No banking, no cache |
| Clock domain crossing | Kumar et al., 2024 [8] | RTL simulation cannot show metastability; merging separately synchronised signals is a typical error | One clock kept. The engine reads through the existing two-flop synchroniser |
| Layout flow | Ajayi et al., *OpenROAD* [9] | Its estimators are not sign-off; extra margin is needed | All layout numbers here are called estimates |
| Ethernet line signal | UNH-IOL notes on the 10BASE-T MAU [10] | High-to-low is 0, low-to-high is 1. The start of idle is positive. Link pulses every 16 ms ± 8 ms | Manchester polarity and end of frame of format 3 |
| 10BASE-T jitter | UNH-IOL MAU test suite 5.1 [11] | Transmitter jitter limits of ±11 ns with and ±20 ns without the cable model | The engine adds none in simulation. Clock source and driver must still be measured |
| Target and limits | Jane Street competition page [12] | 8x4 tiles, 60 MHz board clock, about 66 MHz at pads (estimate), low-speed USB and 10 Mbit Ethernet as stretch goals, flexibility as main criterion | Bits per clock matter more than clock rate |
| Pad limits | Tiny Tapeout GPIO page [13] | 33 MHz out, 66 MHz in, up to 20 ns round trip. Measured on or rated for SKY130, **not** IHP | 30 MHz SPI sits near these numbers and is unproven on IHP pads |

## Answers in short

- **Timing engines and edge scheduling:** AURA already has one, the overlay. A second scheduler would duplicate it.
- **High-speed serial links** need analogue receivers and clock recovery. Out of scope for these pads.
- **Cell sizing, buffering, clock tree:** done by the flow. What the RTL can do is shorten the path that needs the buffers.

## Sources

1. https://ptolemy.berkeley.edu/projects/chess/pubs/1048.html, DOI 10.1109/RTAS.2014.6925994
2. https://www2.eecs.berkeley.edu/Pubs/TechRpts/2015/EECS-2015-181.html
3. https://docs.tockos.org/src/rp2040/pio.rs.html
4. https://ti.com/lit/sprac90
5. https://dspace.mit.edu/handle/1721.1/149118
6. https://arxiv.org/pdf/1608.08376
7. https://arxiv.org/pdf/2309.01299
8. https://arxiv.org/pdf/2406.06533
9. https://vlsicad.ucsd.edu/Publications/Conferences/370/c370.pdf
10. https://www.iol.unh.edu/sites/default/files/knowledgebase/ethernet/10basetmau.pdf
11. https://www.iol.unh.edu/sites/default/files/testsuites/ethernet/CL14_MAU/MAU_Test_Suite_v5.1.pdf
12. https://blog.janestreet.com/protocol-emulator-asic-competition/
13. https://tinytapeout.com/specs/gpio
