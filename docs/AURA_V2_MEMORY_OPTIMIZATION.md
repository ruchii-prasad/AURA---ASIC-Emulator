# AURA V2: memory

**Is memory limiting throughput?** No. It limited the clock. The ring needs exactly one word per clock and the single-port SRAM delivers exactly that.

| Idea | Finding | Decision |
|---|---|---|
| Registered SRAM output | SRAM setup slack at 9 ns rises from +0.29 to +1.94 ns (layout, estimated wires) | Adopted |
| Two banks | One word per clock is used; a second has no reader without a second execute stage | Rejected |
| Prefetch buffer, cache | No misses and no contention to hide | Rejected |
| Separate instruction and data paths | Data never touches the SRAM already | Nothing to do |
| Arbitration | The host writes only while the threads are stopped | Nothing to do |
| Constants in the program | `LDO` puts a byte from the program into OSR, so fixed parts of a frame need no host traffic | Adopted |
| Deeper queues | See below | **Best next step**, not built |

## Queues are the new limit

The engine can empty a queue faster than the host port can fill it. Measured on the whole chip, host port at its fastest, bytes sent without a gap before the queue runs dry (the test stops at 40):

| Clocks per bit | 2 | 3 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|
| Rate at 60 MHz | 30 Mbit/s | 20 | 12 | 10 | 8.6 | 7.5 |
| Bytes | 5 | 6 | 9 | 13 | 26 | 40 or more |

Area of one queue after synthesis: 3,084 µm² for 4 bytes, 5,997 µm² for 8, 11,538 µm² for 16. Four 16-byte send queues would add about 33,800 µm², or 22% more standard cells than V2 has, for bursts of roughly four times the length. A second SRAM macro as buffer is the other route.
