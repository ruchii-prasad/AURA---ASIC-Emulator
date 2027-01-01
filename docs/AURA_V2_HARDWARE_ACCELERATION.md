# AURA V2: shift engine

One small engine per thread repeats the bit. The program still decides format, speed, bit order, content and start time. Reference: [ISA.md](ISA.md#v2-shift-engine). Source: `rtl/aura_xfer.v`.

| Candidate | Decision | Reason |
|---|---|---|
| Serialiser and deserialiser | **Adopted** | 28 clocks per bit become 2 |
| Autonomous clock | **Adopted**, inside the same engine | Needs only the half-bit counter |
| Second wire and Manchester code | **Adopted**, two formats | A few gates; opens USB and Ethernet |
| One waiting byte | **Adopted** | Bytes join without a gap for any bit length |
| Bit timing counter | **Adopted**, 1 to 16 clocks | Slower signals already work in software |
| Edge detectors | Exist already | |
| Edge scheduler | Exists already: the overlay | |
| CRC engine | Rejected | 5,719 µm² for one thread (synthesis, 32-bit, any polynomial). The host computes checksums already |
| Complete USB, Ethernet or SPI controllers | Rejected | They would serve one protocol each |

## Cost of one engine per thread

25,398 µm² of standard cells and 298 flip-flops over option A. For comparison, one shared engine costs 8,049 µm² and 84 flip-flops.

## What it does to the instruction set

Two free opcodes are used: 13 (`XFER`, `XRD`) and 14 (`LDO`). Older programs do not use them. All other instructions are unchanged.

## Limits

- The timing overlay does not reach engine edges. Measuring margin at the highest speeds is therefore not possible with tags; `WDL` can still move the start of a byte.
- The engine cannot stretch a bit or react inside a byte. Clock stretching, arbitration and acknowledge bits stay in software.
- At 2 clocks per SPI bit a device's answer may reach the pad at most 1 whole clock after the falling clock edge, in general 2h - 1 clocks for a half bit of h clocks (simulated, no pad delay). Pad and board delays come out of the same budget. Start real boards at h = 2, 15 MHz.
