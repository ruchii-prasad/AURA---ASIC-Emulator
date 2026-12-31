# First run on a board, 31 December 2026

Sipeed Tang Nano 9K (GW1NR-9C), nothing attached to the header pins. **Measured on an FPGA. Says nothing about the chip's speed.**

AURA times its own edges: it drives `uio4` to `uio7`, reads the same pads back and reports whole clocks. No outside instrument has confirmed these numbers yet.

## 27 MHz, full test without wires: `result_27MHz.json`

Bitstream `evidence/fpga/aura.fs`, SHA-256 `d8dab126...`. 20 repeats of each measurement.

| Test | Result |
|---|---|
| Identity | 161 |
| Delay steps 0 to 63, rising and falling edge | Every one of 2,560 readings equals the simulated value, 15 + delay |
| Single-edge mode, delay 21 | The chosen edge reads 36, the other three 15, for each of the four edges |
| Four UART transmitters at once | 1,600 bytes, 0 wrong groups |
| Core reset in the middle of traffic | 20 of 20 recovered |

Not run: pulse width, UART loopback and SPI loopback. They need jumper wires.

## Three clock speeds: `compare_clocks.json`

The same test programs, 400 delay readings and 80 single-edge readings for each build.

| Build | Tool's limit | Exact delay readings | Exact single-edge readings |
|---|---|---|---|
| 3.375 MHz | 61.3 MHz | 400 | 80 |
| 27 MHz | 55.2 MHz | 400 | 80 |
| 54 MHz, seed 2 | 62.0 MHz | 208, the rest exactly 8 clocks high | 37 |
| 54 MHz, seed 5 | 61.0 MHz | 400 | 79 |
| 54 MHz, seed 6 | 60.2 MHz | 209, the rest scattered | 41 |

The three 54 MHz builds hold the same netlist and differ only in placement and routing, yet each fails in its own way. RTL simulation and simulation of the netlist synthesised for this FPGA are both exact. The likely cause is a path that is slower on this board than the open tools predict. This was not traced to one path.

`result_54MHz.json` is the full test on the seed 2 build: identity, four threads and resets pass, the two delay tests fail.

SHA-256 of the 54 MHz bitstreams, which are not stored: seed 2 `58c41e8f`, seed 5 `6f7104db`, seed 6 `7310b704` (first 8 digits).

## What went wrong on the way

1. No reply at first. The serial link ran at 1,000,000 baud, and an echo test passed because an echo works at any speed. A build that reported its own state showed that data arrived garbled at 500,000 and 1,000,000 baud. 115,200 works.
2. The serial bridge sampled the reply from AURA too late, which could corrupt the last bit of a byte. Found in simulation and fixed in `fpga/uart_spi_bridge.v`. The chip RTL was not involved.
3. The board's USB chip kept old bytes from an earlier design, which the tools read as answers. `Board.drain` now waits for a quiet line.
