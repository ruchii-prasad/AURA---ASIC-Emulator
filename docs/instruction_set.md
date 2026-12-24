# Programming guide

This page shows how to think about an AURA program. The [ISA reference](ISA.md) lists every field.

## Two ways to wait

Protocol code is mostly waiting, so AURA has two precise ways to do it:

- **`WDL n`** adds *n* to the deadline T and waits until then. Deadlines add up without drift, however long the instructions in between take.
- **`WEV e`** waits for an edge or a flag, and sets T to the moment it happened. Everything after it is timed from the real edge.

`PULL` also sets T, to the moment a byte arrives.

## The 13 instructions

| Group | Instructions |
|---|---|
| Pins | `SETP` set pins or enables, `OUT` shift a bit out, `IN` shift a bit in |
| Time | `WDL` wait for a deadline, `WEV` wait for an event, `CLR` forget an event |
| Flow | `LDX` load the counter, `DJNZ` count down and loop, `JMP`, `JPIN` jump on a pin level |
| Data | `PULL` byte from the host, `PUSH` byte to the host |
| Threads | `RAISE` set a shared flag |

`SETP` and `OUT` carry the three-bit tag for the [timing overlay](timing_overlay.md).

## Worked example: UART transmit

115,200 baud at 60 MHz is 521 clocks per bit. `uart_tx(0, 521)` produces:

| Address | Word | Instruction | Meaning |
|---|---|---|---|
| 0 | `9000` | `PULL` | Wait for a byte. T = now |
| 1 | `0010` | `SETP` pin 0 = 0 | Start bit |
| 2 | `5008` | `LDX` 8 | Eight data bits |
| 3 | `3209` | `WDL` 521 | One bit period |
| 4 | `1000` | `OUT` pin 0 | Next data bit, least significant first |
| 5 | `6003` | `DJNZ` 3 | Repeat for all bits |
| 6 | `3209` | `WDL` 521 | Last data bit lasts a full period |
| 7 | `0011` | `SETP` pin 0 = 1 | Stop bit |
| 8 | `3209` | `WDL` 521 | One bit period |
| 9 | `7000` | `JMP` 0 | Next byte |

`DJNZ` costs a slot, but it does not shift the next edge: the deadline was set from the previous deadline, not from the current time.

## Using the assembler

The assembler is a set of Python functions. `prog(base, items)` places the words and resolves labels, which are plain strings.

```python
import sys; sys.path.insert(0, "host")
from aura_asm import *

blink = prog(0, [setp(1, 0),
                 's', setp(1, 1), wait(6000), setp(1, 0), wait(6000), jmp('s')])
```

- `wdl(n)` takes at most 4095. `wait(n)` splits longer waits into several words.
- To tag a write, add `tag=`: `out(1, 1, tag=DATA)`.

## Program sizes

| Program | Words | Program | Words |
|---|---|---|---|
| `uart_tx`, `uart_rx` | 10 each | `i2c_read` | 95 |
| `ws2812` | 11 | `i2c_write` | 69 |
| `spi_target` | 14 | `i2c_target` | 65 |
| `spi_mode`, `spi_frame`, one byte | 17 each | `onewire` | 36 |

All fit in the 128 words between two thread start addresses.
