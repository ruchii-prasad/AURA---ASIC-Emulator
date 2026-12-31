# Ten added protocols

The RTL has not changed since 25 December 2026. These ten were written on 1 January 2027 and are programs only. The frozen design held no circuit, program or test for any of them.

**All results are simulations.** [`tb/test_protocols.py`](../tb/test_protocols.py) runs each on the core. [`tb/test_protocols_chip.py`](../tb/test_protocols_chip.py) runs all ten on the whole chip through its pins, up to four at a time. The signals are read by sigrok's decoders, which this project did not write. The device models (JTAG port, Ethernet PHY, DHT22, second CAN and LIN node) are this project's own. None has met a real device yet.

| # | Protocol | Family | Thread pins | What AURA does | What the computer does | State |
|---|---|---|---|---|---|---|
| 1 | PS/2 | Keyboard | CLK, DATA | Clock and data | Parity | Tested |
| 2 | CAN 2.0A | Car network | TX, bus | Bit timing, samples the bus, returns the acknowledge bit | CRC, stuff bits | Tested |
| 3 | NEC infrared | Remote control | LED, unit value | 38 kHz carrier, unit timing | Turns the code into units | Tested |
| 4 | JTAG identity | Chip debug | TCK, TMS, TDI, TDO | Whole sequence | Names the chip | Tested |
| 5 | DHT22 | Sensor | DATA | Start pulse, reads 40 bits from the pulse widths | Checksum | Tested |
| 6 | DMX512 | Stage light | Line, marker | Break, slots, all 512 channels | Channel values | Tested |
| 7 | MDIO | Ethernet management | MDC, MDIO | Preamble, turnaround, read | Builds the header | Tested |
| 8 | DALI | Building light | Line, bit value | Manchester code, start and stop bits | Address and command | Tested |
| 9 | I2S | Audio | SCK, WS, SD | Continuous stereo stream | Samples | Tested |
| 10 | LIN | Car, low cost | Line, marker | Break, sync, bytes. A second thread listens | Identifier parity, checksum | Tested |

Reserve: DShot (motors), if one of these fails.

## Checks for each protocol

1. **Decode:** sigrok finds exactly the bytes that were sent.
2. **Timing:** every edge is on its exact clock.
3. **Overlay:** a tagged edge moves by exactly the chosen clocks and nothing else moves. One test for each way of making edges.
4. **Broken version:** a deliberately wrong program or frame fails check 1.
5. **Board:** runs at 27 MHz with the pins read back. Then a logic analyser capture goes through the same sigrok decoder.

A protocol counts as done after checks 1, 2 and 4, plus 3 for programs that carry tags. Say "simulated" until check 5 is done.

## Limits

- CAN: AURA sends one frame and returns what it saw on the bus. It does not stop when it loses arbitration, and it does not receive frames from others.
- DMX512 and LIN are the same program with different times.
- I2S: at 60 MHz the fastest is 40 clocks per bit, 46.9 kHz stereo at 16 bits. If the queue runs empty, the clock pauses.
- NEC, DMX512, LIN and DALI need one spare `uio` pad to read a value back.
- DHT22 waits for ever if no sensor answers. The computer needs a time limit and a core reset.
- DALI sends forward frames only. It does not read answers.

## Rules learned while preparing

- `PULL` starts T again in its own slot. For a stream without gaps, the bit time must be a multiple of 4 clocks and the last wait is shorter by 8.
- To branch on a data bit: `OUT` it to a spare pin, wait 16 clocks, `JPIN` on that pin. The pin needs a uio pad.
- sigrok 0.7.2 uses 12 clock edges for each PS/2 key, so back-to-back keys are given to it one at a time.
- The board's USB link runs at 115,200 baud and the queue holds 4 bytes. Gapless CAN at 250 kbit/s and I2S cannot be fed that fast on the FPGA board. Test them slower there. The chip's own SPI port is fast enough.
- The broken-version check removes a stuff bit, flips a checksum, takes a wrong path or turns edges round. sigrok must then disagree.
- A program has 128 words before it reaches the next thread's start address.

Run: `make protocols` (needs `sigrok-cli` 0.7 and Icarus Verilog 12).
