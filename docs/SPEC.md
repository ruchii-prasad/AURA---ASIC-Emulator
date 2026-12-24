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
| Overlay | 7 tags, 3 profiles, base 0-63 clocks, window 0-31 clocks, 4,096 seeds |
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
