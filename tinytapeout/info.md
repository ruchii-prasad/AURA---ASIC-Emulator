## How it works

AURA is a programmable protocol emulator. Four hardware threads share one pipeline and a 512-word program memory. UART, SPI, I2C and other protocols are small programs, loaded after power-up.

Any pin write in a program can carry a tag. A separate table, loaded by the host, delays the writes with chosen tags by a fixed or random number of clocks. The program does not change, and every untagged edge keeps its exact clock. This lets a user measure how much timing error a real part accepts.

- Clock: 60 MHz. One step of delay is one clock, 16.7 ns.
- Any thread pin can be connected to any of 20 pads.
- The program is lost when the design is deselected, so load it again after each selection.

Instruction set and host frames: [ISA.md](ISA.md). Evidence: [VERIFICATION.md](VERIFICATION.md).

## How to test

1. Set the clock to 60 MHz and pulse `rst_n`.
2. Connect an SPI controller, mode 0, at 6 MHz or less: CSn to `ui[4]`, SCK to `ui[5]`, MOSI to `ui[6]`, MISO from `uo[7]`.
3. Send `60 00 00 00 00`. The last byte that comes back must be `A1`.
4. Use the functions in `host/aura_frames.py` and `host/aura_asm.py` to load a program, connect pads and start it.

## External hardware

None for the identity test. For I2C, use 4.7 kOhm pull-ups to 3.3 V on the two pads that carry SCL and SDA.
