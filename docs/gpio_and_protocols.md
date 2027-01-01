# GPIO and protocols

## Pin map

A program uses its thread's own pins 0 to 3. The pin map decides which pads those are, so one program works on any pads.

| Pads | Tiny Tapeout pins | Direction |
|---|---|---|
| 0 to 7 | `uio[0]` to `uio[7]` | Both |
| 8 to 14 | `uo[0]` to `uo[6]` | Output |
| 15 to 18 | `ui[0]` to `ui[3]` | Input |
| 19 | `ui[7]` | Input |

`ui[4]`, `ui[5]`, `ui[6]` and `uo[7]` are fixed for the host port: CSn, SCK, MOSI, MISO.

- A `uio` pad normally drives only when the program has set that pin's enable. That gives open drain, as I²C needs. The *always drive* bit makes it push-pull.
- One thread pin can appear on several pads.
- If several input pads feed one thread pin, it reads 0 when any of them is low.
- An unconnected thread pin reads 1. An unconnected output pad is 0 and is not driven.

## Protocol programs

Every protocol is a function in [`host/aura_asm.py`](../host/aura_asm.py) that returns a program. **All results below are simulations at 60 MHz with this project's own device models.** No real device has been connected.

### UART

| | |
|---|---|
| Programs | `uart_tx(b, B)`, `uart_rx(b, B)`. `B` = clocks per bit |
| Pin | 0 |
| Format | 8 data bits, no parity, 1 stop bit |
| Tested | 9,600, 19,200, 38,400, 57,600, 115,200, 230,400, 460,800, 921,600 and 3,000,000 baud |
| Rate error | 0 to 0.16%, from rounding to whole clocks |
| Limit | Bit periods of 8 to 11 clocks fail |

### SPI

| | |
|---|---|
| Controller | `spi_mode(b, H, mode, n)`: modes 0 to 3, `n` bytes per frame. `spi_frame` for tagged experiments in mode 0 |
| Peripheral | `spi_target(b)`: mode 0 |
| Pins | 0 SCK, 1 MOSI, 2 MISO, 3 CS |
| Controller speed | 28 clocks per bit, 2.14 MHz, in all four modes. Faster settings were not tested |
| Peripheral speed | Works at 60 and 80 clocks per bit, fails at 48 and faster |

### I²C

| | |
|---|---|
| Controller | `i2c_probe`, `i2c_read`, `i2c_write` |
| Peripheral | `i2c_target(b, addr)`: 7-bit address, stretches the clock while a read waits for the host |
| Pins | 0 SCL, 1 SDA, both open drain with external pull-ups |
| 100 kHz setting | 100.0 kHz, low 4,933 ns, high 5,067 ns |
| 400 kHz setting | 361.4 kHz, low 1,467 ns, high 1,300 ns |
| Clock stretching | Handled: each bit is timed from the real rising edge of SCL |

`i2c_read` and `i2c_write` send **one** memory-address byte. That suits small EEPROMs such as the 24C02. Larger parts such as the AT24C256 need two, and will not work with these programs.

### WS2812

| | |
|---|---|
| Program | `ws2812(b, clk)`, pin 0, most significant bit first |
| Tested | Three bytes decoded correctly |
| High time | 350 ns for a 0, 750 ns for a 1 |
| Low time | 983 ns after a 0, 583 ns after a 1, also between bytes |
| Use | Keep the queue filled: a long gap ends the frame |

The times meet the limits of the WS2812B data sheet and of its V5 edition (`tb/test_ws2812.py`). No LED was driven.

### 1-Wire

`onewire(b, us)` performs reset, presence detection and byte transfer on pin 0. The test covers reset, presence and one byte written. Reading data from a device has not been checked on its own.

### Not supported

| Protocol | Why |
|---|---|
| 10BASE-T Ethernet | A thread acts once every four clocks, which is too slow |
| Low-speed USB | Not demonstrated |
