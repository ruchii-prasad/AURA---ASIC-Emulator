# Twenty added protocols

The RTL has not changed since 25 December 2026. These twenty were written on 1 January 2027 and are programs only. The frozen design held no circuit, program or test for any of them.

**All results are simulations.** [`tb/test_protocols.py`](../tb/test_protocols.py) and [`tb/test_protocols2.py`](../tb/test_protocols2.py) run each on the core. [`tb/test_protocols_chip.py`](../tb/test_protocols_chip.py) runs the first ten, and USB, SD card and the game pad, on the whole chip through its pins, up to four at a time. The signals are read by sigrok's decoders, which this project did not write. The device models (JTAG port, Ethernet PHY, DHT22, second CAN and LIN node, SD card, CEC player, game pad) are this project's own. None has met a real device yet.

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

## Third set: chosen for what the program has to do

These are established protocols, not new ones. The point is that five different mechanisms, none of which has its own hardware, all fit into the same 13 instructions.

| # | Protocol | Mechanism | What AURA does | What the computer does |
|---|---|---|---|---|
| 11 | Low-speed USB, sending | **Two threads act as one differential pair** | D+ and D- change in the same clock. The overlay can then delay D- alone | Stuffing, NRZI, CRC |
| 12 | SD card command line | Decides on the answer | Clocks until the card's start bit appears, after 2 to 64 clocks, then reads 6 bytes | CRC |
| 13 | HDMI-CEC, initiator | Handshake inside a bit | Shared wire, reads the other side's acknowledge | Splits blocks |
| 14 | Wiegand | The data picks the wire | Pulses D0 or D1 | Parity |
| 15 | NES game pad | Polls a peripheral | Latch, clock, read | Names the buttons |
| 16 | USB Power Delivery, sending | Line-code engine | 600 k half bits per second | 4b5b, CRC, biphase code |
| 17 | Qi wireless charging packet | Line-code engine | 4 k half bits per second | Biphase code, checksum |
| 18 | NFC type A, reader to card | Line-code engine | Pauses in the field | Miller code, parity |
| 19 | FlexRay, sending | Line-code engine | 2.5 Mbit/s, 24 clocks per bit | Two CRCs |
| 20 | EM4100 RFID tag | Line-code engine | 125 kHz / 64 | Manchester code, parity |

Numbers 16 to 20 are **one program** (`line`, 9 words at its shortest) fed with ready-made symbols. They show the timing, not five separate programs. Digital levels only: no radio, no USB transceiver, no charger coil.

## Fourth set: seven more, firmware only

Written on 1 January 2027 in [`host/protocols4.py`](../host/protocols4.py), tested in [`tb/test_protocols4.py`](../tb/test_protocols4.py). They pass on the frozen RTL and on V2. Checks 1, 2 and 4 below; not yet run through the whole chip or on a board.

| # | Protocol | Mechanism | Checked by |
|---|---|---|---|
| 21 | RC5 infrared | Carrier bursts in units, Manchester code from the computer | sigrok |
| 22 | RC6 infrared | Same program, other unit | sigrok |
| 23 | Microwire EEPROM 93C46, reading | 9-bit command, then the wire direction of interest changes | sigrok, own EEPROM model |
| 24 | Modbus RTU on RS-485 | **Switches the line driver** around the request; a second thread receives the answer | sigrok, own device model |
| 25 | Maple Bus (Dreamcast), sending, 1.9 Mbit/s | **The two wires take turns as clock and data** | sigrok |
| 26 | PT2262 remote control | Three-valued bits on the line program | sigrok |
| 27 | DShot600 motor control | Pulse width, 16 bits across two bytes without a step | Own receiver only |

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
- USB: sends only, at low speed, up to 13 bytes on each wire per packet. It does not receive, so it is not a working USB host. A pin change at the end of a packet affects one wire only, as USB requires.
- USB PD, FlexRay and NFC send only, and use the computer for coding.
- SD card: command line only, no data lines. Without a card the clock runs for ever.
- DALI sends forward frames only. It does not read answers.

## Rules learned while preparing

- `PULL` starts T again in its own slot. For a stream without gaps, the bit time must be a multiple of 4 clocks and the last wait is shorter by 8.
- To branch on a data bit: `OUT` it to a spare pin, wait 16 clocks, `JPIN` on that pin. The pin needs a uio pad.
- sigrok 0.7.2 uses 12 clock edges for each PS/2 key, so back-to-back keys are given to it one at a time.
- The board's USB link runs at 115,200 baud and the queue holds 4 bytes. Gapless CAN at 250 kbit/s and I2S cannot be fed that fast on the FPGA board. Test them slower there. The chip's own SPI port is fast enough.
- The broken-version check removes a stuff bit, flips a checksum, takes a wrong path or turns edges round. sigrok must then disagree.
- A program has 128 words before it reaches the next thread's start address.

Rough speed limit of the line engine: 24 clocks per symbol, 2.5 M symbols per second at 60 MHz.

Run: `make protocols` (needs `sigrok-cli` 0.7 and Icarus Verilog 12).
