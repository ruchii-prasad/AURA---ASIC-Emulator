# AURA V2: three architectures

All three were built from one source (`XE` = 0, 1 or 4), then synthesised and laid out with the same scripts.

| | Frozen | A: rebalanced | B: one shared engine | C: one engine per thread |
|---|---|---|---|---|
| Shortest period, slow corner, estimated wires | 8.45 to 8.71 ns | 7.22 to 7.29 | 7.14 to 7.29 | 7.25 to 7.30 |
| As frequency | 115 to 118 MHz | 137 to 139 | 137 to 140 | 137 to 138 |
| Usable clock on the demo board | 60 MHz | 60 | 60 | 60 |
| Instructions per clock | 1.00 | 1.00 | 1.00 | 1.00 |
| Fastest SPI bit, one thread | 28 clocks | 28 | 2 | 2 |
| Fast signals at the same time | 0 | 0 | 1 | 4 |
| SPI bytes moved in 6,000 clocks, one thread, queue kept full | 23 | 23 | not measured | 240 |
| Sustained through the host port, all threads | 7.5 Mbit/s | 7.5 | 7.5 | 7.5 |
| Pad-to-pad reaction | 14 clocks | 14 | 14 | 14 |
| Standard cells | 123,916 µm² | +1.3% | +7.8% | +21.8% |
| Area with SRAM and buffers, 16.667 ns | 208,444 µm² | 212,325 | 228,691 | 248,729 |
| Share of the core area | 17% | 18% | 19% | 21% |
| Power estimate at 60 MHz, without SRAM | 5.5 mW | 5.6 | 6.0 | 6.7 |
| Program memory | 512 words | 512 | 512 | 512 |
| Threads isolated | Proved | Proved (equal to frozen) | **No** | Proved |
| Extra verification | | One equivalence proof | Ownership rules, deadlock, sharing | Engine model, isolation proof extended |

Power: typical corner, every net switching in 10% of the clocks, no wires, clock tree not included. Good for comparing columns, not for a data sheet.

## Choice: C

- **Area is not scarce.** C leaves about 70% of the tile free even in the rehearsal with all hold buffers (29% used).
- **B breaks the best property of AURA.** With a shared engine one thread can delay another, and a thread that sends but never collects its received byte blocks the rest. `formal/prove_iso.sh` is set up to show this.
- **A alone adds no protocol.** It is the foundation of B and C and can be used without them (`XE=0`).

More execute stages were not built. Each would need its own instruction memory port, and the slots are not what limits fast signals any more: with engines, four SPI ports at 15 MHz leave 52% of all slots waiting.
