# AURA engineering specification

| Item | Value |
|---|---|
| Purpose | Emulate serial protocols in firmware, and shift chosen output edges without changing that firmware |
| Process | IHP CMOS5L 130 nm through Tiny Tapeout, 8x4 tiles |
| Target clock | 60 MHz (16.7 ns per clock) |
| Threads | 4, one instruction each per four clocks |
| Program memory | One 512 x 16 single-port IHP SRAM |
| Pads | 20 mapped (8 bidirectional, 7 output, 5 input) and 4 for the host port |
| Queues | 4 bytes each way per thread |
| Overlay | 7 tags, 3 profiles, base 0-63 clocks, window 0, 1, 3, 7, 15 or 31 clocks, 4,096 seeds |
| Extension | Built in (`EXT=1`): single-edge mode and random-per-draw. `EXT=0` is Version 7 |
| Edge-gap measurement | Included, one instruction bit |

## Modules

    tt_um_aura            pins, reset, wiring
      aura_host           SPI port, status, run control
      aura_gpio           20-pad map, first input flop, output flops
      aura_fifo  x8       4-byte queue
      aura_core           four-thread ring, events, input history
        pinsync           second input flop, edge detector
        imem              SRAM macro, or a model of it
        aura_exec         instruction decode and execute, no storage
        aura_overlay      tag choice, profiles, random generator, exact and delayed slots, conflict flag

Fixed latencies, in clocks: pad to pad reaction when a thread is already waiting = core reaction 13 plus 1 for the output flop.

See `ISA.md` for the instruction set and host frames, `VERIFICATION.md` for evidence and `ROLLBACK.md` for fallbacks.

## Protocol results at 60 MHz (simulation, own models)

| Protocol | Result |
|---|---|
| UART | 9,600 to 921,600 and 3 M baud, rate error at most 0.16% |
| SPI controller | modes 0-3, 28 clocks per bit (2.14 MHz) |
| SPI peripheral | mode 0, 60 clocks per bit and slower (1 MHz) |
| I2C controller | 100.0 kHz, and 361 kHz for the 400 kHz setting (low 1,467 ns, high 1,300 ns) |
| I2C peripheral | writes, repeated-start reads, wrong address |
| WS2812, 1-Wire | bit timing; reset, presence, byte write |

## Accepted limits

- No 10BASE-T: a thread acts once every 4 clocks. USB low speed is not demonstrated.
- UART bit periods of 8 to 11 clocks do not work.
- WEV waits for one event, and there is no compare instruction.
- Smallest delay step is one clock. Random delays belong in one thread at a time.
- Host SCK at most 6 MHz with real pads (clk/8 passes in simulation without pad delay).
- The program is lost when the design is deselected.

Freeze rules and open blockers: `FREEZE.md`.
