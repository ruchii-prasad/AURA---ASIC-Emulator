# AURA instruction set and host interface

Status: matches `rtl/` on this commit. The 13 instructions are the same as in the first AURA core. Only bits that were unused before carry the tags.

## Machine

- Four threads share one pipeline in strict turn. Each thread runs one instruction every four clocks.
- Thread k starts at address 128k. All threads share 512 words. Each thread owns thread pins 0-3.
- Per thread: PC, deadline T (16 bits), counter X (8), output shifter OSR (8), input shifter ISR (8), 12 event flags.

## Instructions (16 bits, opcode in the top four)

| Op | Name | Fields | Action |
|---|---|---|---|
| 0 | SETP | **[11:9] tag**, [8] enable register, [7:4] mask, [3:0] value | Write pins, or pin enables if bit 8 is set |
| 1 | OUT | **[6:4] tag**, [3] open drain, [2] MSB first, [1:0] pin | Shift one bit out. Open drain: a 0 bit drives, a 1 bit releases |
| 2 | IN | [2] MSB first, [1:0] pin | Shift one bit in |
| 3 | WDL | [11:0] clocks | T = T + clocks, wait until T |
| 4 | WEV | **[4] gap**, [3:0] event | Wait for the event, set T to its time. Gap = 1: ISR = event time minus old T, at most 255 |
| 5 | LDX | [7:0] | X = value |
| 6 | DJNZ | [8:0] address | X = X - 1, jump if not zero |
| 7 | JMP | [8:0] address | Jump |
| 8 | JPIN | [11] level, [10:9] pin, [8:0] address | Jump if the pin has that level |
| 9 | PULL | | Wait for a byte, OSR = byte, T = now |
| 10 | PUSH | | Hand ISR to the host, wait if its queue is full |
| 11 | RAISE | [1:0] flag | Raise a flag seen by all threads |
| 12 | CLR | [3:0] event | Forget an event |

Events 0-3: rising edge on own pin 0-3. 4-7: falling edge. 8-11: flags 0-3. Opcode 15 does nothing. Opcodes 13 and 14 exist only in V2, see [below](#v2-shift-engine).

## V2 shift engine

Only on branch `aura-v2`. The frozen chip treats both opcodes as "do nothing", so every older program runs unchanged.

| Op | Name | Fields | Action |
|---|---|---|---|
| 13 | XFER | [11] = 0, [10:9] format, [8] MSB first, [7] variant, [6:4] bits - 1, [3:0] clocks - 1 | Hand OSR to this thread's engine. Waits only if one byte is already waiting behind the running one. OSR, T and X keep their values |
| 13 | XRD | [11] = 1, [8] MSB first | Wait for the byte received during an XFER, ISR = byte |
| 14 | LDO | [7:0] | OSR = value. Sends constants without the host |

| Format | Pin 1 | Pin 0 | One bit takes | Variant = 1 |
|---|---|---|---|---|
| 0 plain | data | untouched | `clocks` | no effect |
| 1 pair | data | inverted data | `clocks` | pin 0 = same data, so a 0 pulls both wires low |
| 2 clocked | data | clock, from the level it had | 2 x `clocks` | SPI clock phase 1 |
| 3 Manchester | 0 = high-low, 1 = low-high | inverted | 2 x `clocks` | the opposite code |

- **Start.** The first bit appears one clock later than a `SETP` in the same slot would, and keeps the phase set by `WDL` or `WEV`.
- **No gaps.** If the next `XFER` runs before the byte ends, it follows without a gap, in any format and bit length.
- **Input** is thread pin 2. Each bit is sampled as the pad was just before the engine's next edge leaves the chip.
- **Collect in time.** An uncollected byte is replaced by the next one.
- **Overlay.** Tags do not delay engine edges. If a `SETP` or a delayed write hits the same pin in the same clock, the engine wins.

## Timing contract

1. A pin write after `WDL` lands on the exact clock of T plus a fixed offset. Untagged writes keep this clock whatever the overlay does.
2. A tagged write whose profile is not 0 lands later by base + r clocks. r is between 0 and the window size. The delay is 0 to 94 clocks.
3. A delayed write never changes T, so later writes keep their clocks.
4. If a new write of the same thread is also delayed, or touches a pin that is still waiting, the waiting write lands at once and the conflict flag is set. No write is lost, and the order on a pin never changes.
5. Reset puts every pin at its reset level at once and cancels waiting writes.

Rules 1, 2, 4 and 5 are proved in `formal/`. Rule 3 follows from the structure: no core state reads an overlay signal.

## Overlay table

| Address | base (6 bits) | mask (6 bits) |
|---|---|---|
| 0 | seed bits 11-6 | seed bits 5-0. Ignored while running, unless per-draw mode is on |
| 1, 2, 3 | profile delay, 0-63 clocks | bits 2-0: window code 0-5 = 0, 1, 3, 7, 15, 31 clocks |
| 4 | profile for tags 1-3, two bits each | profile for tags 4-6 |
| 5 | bits 1-0: profile for tag 7 | |
| 6 | clear the conflict flag | |
| 7 | edge number N, bits 5-0 | bits 1-0: N bits 7-6. Bit 4: per-draw random. Bit 5: single-edge mode. **Extension only** |

Tag 0 is never delayed. Profile 0 means not delayed.

**Single-edge mode.** Of the writes that use profile 1, only number N after this table write is delayed. Counting starts at 0. Profiles 2 and 3 are not affected.

**Per-draw random.** Random delay k after a seed depends only on the seed and k. Use random delays in one thread at a time, because all threads share the generator.

## Host frames (SPI mode 0, MSB first, SCK at most clk/8)

| First byte | Then | Action |
|---|---|---|
| 0x00 | bit 0 run, bit 1 core reset | Control. Core reset clears the table, not the program or the pin map |
| 0x10 | address high, low, then words | Load program. Ignored while running |
| 0x20 + address | base, mask | Overlay table. May be written while running |
| 0x30 | pad, then one entry per byte | Pin map: [3:0] thread pin, [4] connect, [5] always drive (uio) |
| 0x40 + thread | bytes | Send. A byte sent to a full queue is dropped and flagged |
| 0x50 + thread | clock out count, then bytes | Receive |
| 0x60 + thread | clock out 4 bytes | Status: {waiting, full}, {send level, receive level}, {dropped, conflict, run}, 0xA1 |

Pads: 0-7 uio, 8-14 uo0-uo6, 15-18 ui0-ui3, 19 ui7. Fixed: ui4 CSn, ui5 SCK, ui6 MOSI, uo7 MISO.

Start order: control 2, control 0, program, pin map, table, seed, control 1.

## Known corner cases (added after verification, 25 December 2026)

1. **T starts at 0.** Set it with `PULL`, `WEV`, or `RAISE` and `WEV` on an own flag before the first `WDL`.
2. **A deadline more than 32,767 clocks old** looks like one in the future. `WDL` then waits up to 32,768 clocks. The same cure applies after a long stall in `PUSH`.
3. **A gap over 65,535 clocks** is reported modulo 65,536.
4. **Connecting a pad that is low** makes a falling-edge event. `CLR` it, or do a core reset afterwards.
5. **An event older than 4 clocks** sets T to the time of service. Matching edges less than 4 clocks apart may count as one.
6. **The drop flag** can be set although the byte was accepted. Check the queue level before sending.
7. **Stopping is not pausing.** T keeps running. Use a core reset between experiments.
8. **Core reset keeps the pad map.** Pads left from an earlier program stay connected.
9. **Use SCK at 6 MHz or less.** clk/8 leaves less than one clock for pads and cable.
