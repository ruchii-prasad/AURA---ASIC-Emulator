
### Asynchronous serial

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | UART 8N1 (RS-232, TTL) | L | TX+RX | NRZ, start/stop | 333 ns (20) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | sigrok uart | Simulated, third-party decode (pilot) |
| 2 | LIN | L | TX+RX | NRZ with break, sync, protected ID | 50 us (3000) | WDL, OUT, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | sigrok lin | Simulated, third-party decode (repo) |
| 3 | DMX512-A | L | TX | NRZ 8N2 with break and mark | 4 us (240) | WDL, OUT, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | sigrok dmx512 | Simulated, third-party decode (repo) |
| 4 | RDM (E1.20) | N | TX+RX | DMX512 link, half duplex | 4 us (240) | WDL, OUT, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes, new program or macro | No | B | Medium | sigrok uart + written checker | Not started |
| 5 | MIDI 1.0 | N | TX+RX | UART 31250 | 32 us (1920) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | sigrok midi | Simulated, third-party decode (pilot) |
| 6 | Modbus RTU | N | TX+RX | UART, 3.5-character silence | 8.68 us (521) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | sigrok modbus | Simulated, third-party decode (pilot) |
| 7 | PROFIBUS DP | N | TX+RX | UART 8E1 | 667 ns (40) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | pyprofibus | Not started |
| 8 | BACnet MS/TP | N | TX+RX | UART 76.8k, token passing | 13 us (780) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | Wireshark mstp | Not started |
| 9 | HART | N | TX+RX | UART 1200 8O1 through FSK modem | 833 us (49980) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Low | hart-protocol (Python) | Not started |
| 10 | IO-Link | N | TX+RX | UART 8E1 230.4k with wake-up pulse | 4.34 us (260) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 11 | SDI-12 | N | TX+RX | inverted UART 1200 7E1, break wake | 833 us (49980) | WDL, OUT, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes, new program or macro | No | B | Low | sigrok uart + own checker | Not started |
| 12 | Futaba S.BUS | N | TX+RX | inverted UART 100k 8E2 | 10 us (600) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Low | sigrok uart + own checker | Not started |
| 13 | FlySky i-BUS | N | TX | UART 115200, 32-byte frame | 8.68 us (521) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | sigrok uart + own checker | Not started |
| 14 | TBS CRSF / ELRS | N | TX+RX | UART 420k, CRC-8 | 2.38 us (143) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | crsf-parser (Python) | Not started |
| 15 | Dynamixel 2.0 | N | TX+RX | half-duplex UART, CRC-16 | 1 us (60) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | dynamixel-sdk | Not started |
| 16 | NMEA 0183 | N | TX+RX | UART 4800 ASCII | 208 us (12480) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | pynmea2 | Not started |
| 17 | SAE J1708 / J1587 | N | TX+RX | UART 9600, idle-time arbitration | 104 us (6240) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 18 | ISO 9141-2 / KWP2000 | N | TX+RX | UART 10400 with 5-baud init | 96 us (5760) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 19 | ISO 7816 T=0 smart card | L | TX+RX | NRZ 8E, error signal in the guard time | 83 us (4980) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | pyscard vectors + own | Not started |
| 20 | AVR UPDI | N | TX+RX | half-duplex UART 8E2, 0x55 sync | 4.34 us (260) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | sigrok uart + own checker | Not started |
| 21 | AVR PDI | L | TX+RX | clocked UART 8E2 | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | sigrok avr_pdi | Not started |
| 22 | Silicon Labs C2 | L | TX+RX | strobe-clocked, LSB first | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 23 | ARM SWO, UART mode | N | TX | UART, ITM packets | 1 us (60) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes | No | A | Low | sigrok arm_tpiu, arm_itm | Not started |
| 24 | KNX TP1 | L | TX+RX | active-zero 35 us pulse, 9600, CSMA/CA | 35 us (2100) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 25 | IrDA SIR | L | TX+RX | RZI, 3/16-bit pulse | 1.63 us (98) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 26 | MDB/ICP vending | N | TX+RX | UART 9600 with 9th mode bit | 104 us (6240) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Low | sigrok uart 9-bit | Not started |
| 27 | RTTY (Baudot) | N | TX | 5-bit async 45.45 baud | 22 ms (1320000) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Low | sigrok uart 5-bit | Not started |
| 28 | DSI3 / PSI5 sensor bus | L | TX | Manchester 125/189 kbit/s | 2.65 us (159) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |

- **UART 8N1 (RS-232, TTL):** 3 Mbaud simulated. 11 clocks per bit is the measured receive floor with an unrolled program.
- **LIN:** Header/response schedule.
- **RDM (E1.20):** Turnaround on the DMX line.
- **Modbus RTU:** CRC on the host.
- **PROFIBUS DP:** 1.5 Mbit/s. 12 Mbit/s is out of reach.
- **BACnet MS/TP:** Token timing is host work.
- **HART:** External modem. AURA makes the digital side only.
- **IO-Link:** External 24 V PHY.
- **ISO 7816 T=0 smart card:** Receiver pulls the line low to ask for a repeat.
- **Silicon Labs C2:** Maximum 5 us low on C2CK.
- **KNX TP1:** External PHY.
- **RTTY (Baudot):** Keying line only.
- **DSI3 / PSI5 sensor bus:** Current-loop PHY outside.

### SPI-type clocked serial

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 29 | SPI controller | L | TX+RX | clock and data, modes 0 to 3 | 300 ns (18) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok spi | Simulated, third-party decode (pilot) |
| 30 | SPI peripheral | V | TX+RX | same link, other role | 1 us (60) | WEV, IN, OUT; 1 thread, 3 to 4 pins | Yes | Yes | No | A | Low | sigrok spi | Simulated, own model only |
| 31 | Dual / quad SPI | V | TX | 1, 2 or 4 data lines | 300 ns (18) | SETP/OUT, RAISE, WEV; 2 to 3 threads in step, 6 to 13 pins | No | No | Yes, large | D | Medium | sigrok-compatible, own | Not started |
| 32 | Microwire (93Cxx) | L | TX+RX | start bit, 2-bit opcode | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | sigrok microwire, eeprom93xx | Simulated, third-party decode (pilot) |
| 33 | SSI absolute encoder | L | RX | clock burst, monoflop time-out | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model, real encoder | Not started |
| 34 | BiSS-C | L | RX | clock burst, ACK, start, CDS, CRC-6 | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 35 | EnDat 2.2 | L | TX+RX | clocked, half duplex, CRC-5 | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 36 | Tamagawa / T-format | N | TX+RX | NRZ 2.5 Mbit/s async | 400 ns (24) | WDL, OUT, IN, DJNZ; 1 thread per direction, 1 pin | Yes | Yes, new program or macro | No | B | Medium | sigrok uart + own checker | Not started |
| 37 | HX711 load cell | L | RX | ready handshake, 25 to 27 pulses set the gain | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 38 | Sensirion SHT1x (Sensibus) | L | TX+RX | own start condition, no address | 1 us (60) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 39 | TM1637 | L | TX | I2C-like start/stop, LSB first, no address | 2 us (120) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 40 | APA102 / SK9822 LED | N | TX | SPI link, 32-bit start and end frames | 250 ns (15) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok rgb_led_spi, spi | Not started |
| 41 | 9-bit SPI (display data/command) | N | TX | SPI with a leading D/C bit | 250 ns (15) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | sigrok spi wordsize=9 | Not started |
| 42 | SD card, SPI mode | N | TX+RX | SPI link, CRC-7 | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok sdcard_spi | Not started |
| 43 | SD card, 1-bit native | L | TX+RX | clocked, start bit, CRC-7 | 833 ns (50) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Medium | sigrok sdcard_sd | Simulated, third-party decode (repo) |
| 44 | AVR ISP | N | TX+RX | SPI link, 4-byte commands | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok avr_isp | Not started |
| 45 | Maxim 3-wire (DS1302) | N | TX+RX | CE high, LSB first, shared data line | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 46 | MDIO clause 22 | L | TX+RX | clocked, preamble, turnaround | 400 ns (24) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok mdio | Simulated, third-party decode (repo) |
| 47 | MDIO clause 45 | V | TX+RX | same link, two-step address | 400 ns (24) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok mdio | Not started |
| 48 | MIPI RFFE | L | TX | SSC, clocked, parity per byte | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 49 | MIPI SPMI | L | TX | RFFE-like with bus arbitration | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | High | own checker | Not started |
| 50 | SGPIO (SFF-8485) | L | TX+RX | clock, load, data both ways, 100 kHz | 10 us (600) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 51 | AVSBus | L | TX+RX | clocked, CRC-3, 5 MHz and up | 200 ns (12) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Not on the frozen chip | No | Yes, small | C | Medium | own checker | Not started |
| 52 | NES controller | L | RX | latch and clock | 12 us (720) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok nes_gamepad | Simulated, third-party decode (repo) |
| 53 | SNES controller | V | RX | 16 bits in place of 8 | 12 us (720) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | own model | Not started |
| 54 | PlayStation pad | N | TX+RX | SPI mode 3 LSB first with ACK line | 4 us (240) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | sigrok spi + own | Not started |
| 55 | ABA clock-and-data (card reader) | L | TX | clock with data, 5-bit characters | 200 us (12000) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |

- **SPI controller:** 28 clocks per bit today; 18 per bit including queue work when unrolled.
- **SPI peripheral:** 60 clocks per bit.
- **Dual / quad SPI:** One OUT writes one pin, so four data lines cost four slots.
- **SSI absolute encoder:** Gray code on the host.
- **BiSS-C:** Line delay must be measured in the ACK phase. 10 MHz is out of reach.
- **Tamagawa / T-format:** 24 clocks per bit.
- **SD card, 1-bit native:** Command line only.
- **MIPI RFFE:** Above about 4 MHz needs V2.
- **AVSBus:** Needs 5 MHz both ways. V2 reaches it.

### I2C-type

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 56 | I2C controller | L | TX+RX | open drain, start/stop, ACK | 2.5 us (150) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok i2c | Simulated, third-party decode (pilot) |
| 57 | I2C peripheral | V | TX+RX | same link, other role | 2.5 us (150) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok i2c | Simulated, own model only |
| 58 | I2C Fast-mode Plus | V | TX+RX | same link at 1 MHz | 1 us (60) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | No | No | Yes, large | D | Medium | sigrok i2c | Not started |
| 59 | SMBus | N | TX+RX | I2C link, PEC CRC-8, time-outs | 10 us (600) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok i2c + PEC vectors | Not started |
| 60 | PMBus | N | TX+RX | SMBus with power commands | 10 us (600) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok i2c | Not started |
| 61 | SCCB (camera) | N | TX+RX | I2C-like, ninth bit ignored | 10 us (600) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok i2c | Not started |
| 62 | DDC / EDID | N | RX | I2C link, EDID block | 10 us (600) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok edid | Not started |
| 63 | HDCP 1.x messages | N | TX+RX | I2C link | 10 us (600) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes | No | A | Low | sigrok hdcp | Not started |
| 64 | I3C SDR | L | TX+RX | open drain then push-pull, 9th bit parity | 1 us (60) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes, new program or macro | No | B | High | own checker | Not started |

- **I2C controller:** 100 and 361 kHz measured at the 400 kHz setting.
- **I2C Fast-mode Plus:** Four timed slots plus the synchroniser already take 166 clocks.
- **I3C SDR:** Dynamic addressing. Slow clock only.

### One-wire buses and debug

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 65 | 1-Wire | L | TX+RX | time slots, reset and presence | 6 us (360) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes | No | A | Low | sigrok onewire_link, onewire_network | Simulated, third-party decode (pilot) |
| 66 | TI HDQ | L | TX+RX | pulse width, break | 32 us (1920) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 67 | Microchip UNI/O | L | TX+RX | Manchester with ACK bits, 10 to 100 kbit/s | 5 us (300) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 68 | DHT22 / AM2302 | L | RX | pulse width 26 or 70 us | 26 us (1560) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes | No | A | Low | sigrok am230x | Simulated, third-party decode (repo) |
| 69 | TSIC / ZACwire | L | RX | duty-coded bits, 125 us | 31 us (1860) | WEV with gap, PUSH; 1 thread, 1 to 2 input pads | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 70 | Apple Desktop Bus | L | TX+RX | 100 us cells, duty coded, attention | 35 us (2100) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 71 | N64 / GameCube Joybus | L | TX+RX | 4 us bits, 1 or 3 us low | 1 us (60) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 72 | ST SWIM | L | TX+RX | 10 or 22 clock bits, ACK | 1.25 us (75) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Medium | sigrok swim | Not started |
| 73 | Freescale BDM (HCS08) | L | TX+RX | 16 target clocks per bit | 250 ns (15) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 74 | ARM SWD | L | TX+RX | clocked half duplex, ACK, parity | 467 ns (28) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok swd | Simulated, own model only |
| 75 | JTAG | L | TX+RX | TAP state machine | 867 ns (52) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok jtag | Simulated, third-party decode (repo) |
| 76 | Compact JTAG (1149.7) | L | TX+RX | two-wire JTAG, escape sequences | 1 us (60) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | High | own model | Not started |
| 77 | TI Spy-Bi-Wire | L | TX+RX | JTAG in three time slots on two wires | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 78 | TI CC debug | L | TX+RX | two wires, byte commands | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 79 | Microchip ICSP | L | TX+RX | clocked LSB first, 6-bit commands | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 80 | PECI | L | TX+RX | self-clocked duty bits, negotiated rate | 1 us (60) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes, new program or macro | No | B | High | own model | Not started |

- **Freescale BDM (HCS08):** Target answers inside the bit.
- **ARM SWD:** Checked with own model only; the sigrok check is missing.
- **TI Spy-Bi-Wire:** Low phase must stay under 7 us.

### Automotive and avionics

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 81 | CAN 2.0A | L | TX+RX | NRZ, bit stuffing, arbitration, ACK | 1 us (60) | OUT, IN, WDL; 1 thread, 2 pins | Yes | Yes | No | A | Medium | sigrok can | Simulated, third-party decode (repo) |
| 82 | CAN 2.0B extended | V | TX+RX | 29-bit identifier | 1 us (60) | OUT, IN, WDL; 1 thread, 2 pins | Yes | Yes | No | A | Low | sigrok can | Not started |
| 83 | CAN FD | L | TX | two bit rates, CRC-17/21 | 200 ns (12) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | Medium | sigrok can (FD) | Not started |
| 84 | SAE J1939 | N | TX | CAN 2.0B with PGN | 4 us (240) | OUT, IN, WDL; 1 thread, 2 pins | Yes | Yes | No | A | Low | cantools / can-j1939 | Not started |
| 85 | SENT (SAE J2716) | L | TX | pulse distance, 3 us ticks | 3 us (180) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 86 | SENT receive | V | RX | same link, other role | 3 us (180) | WEV with gap, PUSH; 1 thread, 1 to 2 input pads | Yes | Yes, new program or macro | No | B | Medium | own model | Not started |
| 87 | FlexRay | L | TX | NRZ, byte start sequence, 2 CRCs | 200 ns (12) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | sigrok flexray | Simulated, third-party decode (pilot) |
| 88 | SAE J1850 VPW | L | TX | variable pulse width 64/128 us | 64 us (3840) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 89 | SAE J1850 PWM | L | TX | 24 us bits, 8 or 16 us | 8 us (480) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 90 | ARINC 429 | L | TX | bipolar RZ on two wires, 100 kbit/s | 5 us (300) | OUT, RAISE, WEV; 2 threads in step, 2 pins | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 91 | MIL-STD-1553B | L | TX | Manchester, 1 Mbit/s, 3-bit sync | 500 ns (30) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |

- **CAN 2.0A:** Sends; does not yet arbitrate or receive others' frames.
- **CAN FD:** 2 and 5 Mbit/s data phase by unrolled program.
- **SAE J1939:** Content only.
- **SENT receive:** Edge gap is at most 255 clocks, so slow the clock or use two events.
- **FlexRay:** 2.5 Mbit/s in the repo, 5 Mbit/s in the pilot. 10 Mbit/s with V2.
- **ARINC 429:** External line driver.
- **MIL-STD-1553B:** Transformer outside. Receiving needs clock recovery.

### Encoders, motors and lighting

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 92 | Servo PWM | L | TX | 1 to 2 ms pulse in 20 ms | 1 us (60) | SETP, WDL, LDX/DJNZ; 1 thread, 1 to 2 pins | Yes | Yes, new program or macro | No | B | Low | sigrok pwm | Simulated, third-party decode (pilot) |
| 93 | RC PPM-sum | L | TX | pulse position, 8 channels | 300 us (18000) | SETP, WDL, LDX/DJNZ; 1 thread, 1 to 2 pins | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 94 | OneShot / Multishot ESC | V | TX | shorter servo pulse | 5 us (300) | SETP, WDL, LDX/DJNZ; 1 thread, 1 to 2 pins | Yes | Yes, new program or macro | No | B | Low | sigrok pwm | Not started |
| 95 | DShot150 to DShot600 | L | TX | duty-coded bits, CRC-4 | 625 ns (38) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes, new program or macro | No | B | Low | own checker, real ESC | Not started |
| 96 | Step / direction | L | TX | step pulse with direction set-up time | 2 us (120) | SETP, WDL, LDX/DJNZ; 1 thread, 1 to 2 pins | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 97 | Quadrature (A/B) | L | TX+RX | two-phase Gray code | 1 us (60) | WEV with gap, PUSH; 1 thread, 1 to 2 input pads | Yes | Yes, new program or macro | No | B | Low | sigrok graycode | Not started |
| 98 | WS2812 LED | L | TX | duty-coded bits | 350 ns (21) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes | No | A | Low | sigrok rgb_led_ws281x | Simulated, third-party decode (pilot) |
| 99 | SK6812 / APA106 / WS2815 | V | TX | other times | 300 ns (18) | SETP, OUT, WDL; 1 thread, 1 pin | Yes | Yes | No | A | Low | sigrok rgb_led_ws281x | Not started |
| 100 | DALI | L | TX | Manchester 1200 bit/s | 416 us (24960) | SETP, JPIN, WDL; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | sigrok dali | Simulated, third-party decode (repo) |
| 101 | DSI lighting | L | TX | Manchester 1200 bit/s, 8 bits | 833 us (49980) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok dsi | Not started |
| 102 | DiSEqC 1.x | L | TX | 22 kHz tone bursts, 1.5 ms bits | 500 us (30000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes, new program or macro | No | B | Low | own checker | Not started |
| 103 | HUB75 LED panel | L | TX | parallel RGB, clock, latch, rows | 200 ns (12) | SETP/OUT, RAISE, WEV; 2 to 3 threads in step, 6 to 13 pins | No | No | Yes, large | D | High | own checker | Not started |

- **DShot150 to DShot600:** DShot rates count once.
- **WS2812 LED:** The repository program fails at byte boundaries; a wider high time passes.
- **DALI:** Forward frames.
- **DSI lighting:** Pilot decoded inverted data. Polarity unresolved, not counted as verified.
- **HUB75 LED panel:** 13 outputs in step.

### Infrared

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 104 | NEC | L | TX | pulse distance, 562.5 us | 562.5 us (33750) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | sigrok ir_nec | Simulated, third-party decode (repo) |
| 105 | RC-5 | L | TX | Manchester, 889 us half bit | 889 us (53340) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok ir_rc5 | Simulated, third-party decode (pilot) |
| 106 | RC-6 | L | TX | Manchester, double-width toggle | 444 us (26640) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok ir_rc6 | Simulated, third-party decode (pilot) |
| 107 | Sony SIRC | L | TX | pulse width, 600 us | 600 us (36000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Simulated, third-party decode (pilot) |
| 108 | Samsung | F | TX | pulse distance, 560 us, 4.5 ms leader | 560 us (33600) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Simulated, third-party decode (pilot) |
| 109 | JVC | F | TX | pulse distance, 525 us, 16 bits | 525 us (31500) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Simulated, third-party decode (pilot) |
| 110 | Panasonic / Kaseikyo | F | TX | pulse distance, 432 us, 48 bits | 432 us (25920) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Simulated, third-party decode (pilot) |
| 111 | LG | F | TX | pulse distance, 550 us, 28 bits | 550 us (33000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 112 | Sharp | F | TX | pulse distance, 260 us, inverted repeat | 260 us (15600) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 113 | Denon | F | TX | pulse distance, 263 us | 263 us (15780) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 114 | Mitsubishi | F | TX | pulse distance, 300 us, no leader | 300 us (18000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 115 | RCA / Nikai | F | TX | pulse distance, 500 us, 4 ms leader | 500 us (30000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 116 | Dish Network | F | TX | pulse distance, 400 us, 57.6 kHz | 400 us (24000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 117 | Whynter | F | TX | pulse distance, 750 us | 750 us (45000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 118 | Lego Power Functions | F | TX | pulse distance, 158 us = 6 carrier periods | 158 us (9480) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes, new program or macro | No | B | Low | IRremoteESP8266 | Not started |
| 119 | Pioneer | F | TX | pulse distance, 534 us, 64 bits | 534 us (32040) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 120 | Bose | F | TX | pulse distance, about 500 us | 500 us (30000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 121 | Coolix | F | TX | pulse distance, 552 us, complement bytes | 552 us (33120) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 122 | Symphony | F | TX | duty coded, 400/1250 us | 400 us (24000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |
| 123 | Truma | F | TX | mark-width coded, 600/1200 us | 600 us (36000) | SETP, LDX/DJNZ, JPIN; 1 thread, 1 pin + read-back pad | Yes | Yes | No | A | Low | IRremoteESP8266 | Not started |

- **Dish Network:** Needs the carrier as a parameter.
- **Lego Power Functions:** Count carrier periods, not units.

### Radio, RFID and time codes (digital envelope only)

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 124 | Nexus weather sensor | F | TX | OOK pulse distance | 500 us (30000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #19 | Simulated, third-party decode (pilot) |
| 125 | EV1527 / PT2262 remote | F | TX | OOK duty coded | 350 us (21000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #30 | Not started |
| 126 | Prologue sensor | F | TX | OOK pulse distance | 500 us (30000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #3 | Not started |
| 127 | Rubicson sensor | F | TX | OOK pulse distance, CRC-8 | 500 us (30000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #2 | Not started |
| 128 | Acurite 609TXC | F | TX | OOK pulse distance, checksum | 500 us (30000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #11 | Not started |
| 129 | LaCrosse TX141 | F | TX | OOK duty coded | 208 us (12480) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #73 | Not started |
| 130 | Oregon Scientific v2.1 | L | TX | OOK Manchester, doubled bits | 488 us (29280) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | rtl_433 #12 | Not started |
| 131 | HCS200 KeeLoq | L | TX | OOK duty coded, 66-bit hopping code | 400 us (24000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | rtl_433 #131 | Not started |
| 132 | Somfy RTS | L | TX | Manchester 604 us, rolling code | 604 us (36240) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | rtl_433 #167 | Not started |
| 133 | Nexa / KlikAanKlikUit | F | TX | OOK, each bit sent as a pair | 250 us (15000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #96 | Not started |
| 134 | X10 RF | F | TX | NEC-like OOK with complement | 560 us (33600) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #22 | Not started |
| 135 | Waveman switch | F | TX | OOK tri-state | 357 us (21420) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | rtl_433 #4 | Not started |
| 136 | Security+ 1.0 | L | TX | ternary pulse width, two packets | 500 us (30000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | rtl_433 #178 | Not started |
| 137 | Honeywell door sensor | F | TX | Manchester OOK 345 MHz | 139 us (8340) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | rtl_433 #70 | Not started |
| 138 | Wireless M-Bus mode S | L | TX | Manchester 32.768k, CRC per block | 15.2 us (912) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | High | rtl_433 #105 | Not started |
| 139 | EM4100 tag | L | TX | Manchester, RF/64 | 256 us (15360) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok em4100 | Simulated, third-party decode (repo) |
| 140 | T55xx downlink | L | TX | gap-coded field | 80 us (4800) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok t55xx | Not started |
| 141 | EM4305 downlink | L | TX | gap-coded field, other opcodes | 80 us (4800) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok em4305 | Not started |
| 142 | HID Prox | L | TX | FSK2a over Manchester | 64 us (3840) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | Medium | own checker | Not started |
| 143 | ISO 14443A reader | L | TX | modified Miller, 106 kbit/s | 2.36 us (142) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok miller | Simulated, third-party decode (repo) |
| 144 | ISO 14443B reader | L | TX | NRZ-L with EGT, SOF, CRC-B | 9.44 us (566) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 145 | ISO 15693 reader | L | TX | 1-of-4 pulse position | 9.44 us (566) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 146 | FeliCa reader | L | TX | Manchester 212 kbit/s | 2.36 us (142) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 147 | Qi power receiver | L | TX | biphase, 2 kbit/s | 250 us (15000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok qi | Simulated, third-party decode (repo) |
| 148 | Magnetic stripe (F2F) | L | TX | biphase, tracks 1 and 2 | 100 us (6000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 149 | DCF77 | L | TX | 100 or 200 ms carrier drop | 100 ms (6000000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok dcf77 | Not started |
| 150 | MSF60 | L | TX | two bits per second | 100 ms (6000000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 151 | WWVB | L | TX | 0.2, 0.5, 0.8 s drops | 200 ms (12000000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 152 | JJY | L | TX | 0.2, 0.5, 0.8 s marks | 200 ms (12000000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 153 | IRIG-B (DC shift) | L | TX | 2, 5, 8 ms pulses, 100 per second | 1 ms (60000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | own checker | Not started |
| 154 | SMPTE LTC | L | TX | biphase mark, 80-bit frame | 208 us (12480) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | libltc | Not started |
| 155 | POCSAG | L | TX | NRZ, BCH(31,21), batch sync | 416 us (24960) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | multimon-ng | Not started |
| 156 | Mode S / ADS-B | L | TX | pulse position 1 Mbit/s, CRC-24 | 500 ns (30) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Medium | pyModeS | Not started |
| 157 | AX.25 over Bell 202 | L | TX | HDLC, NRZI, AFSK 1200/2200 Hz | 208 us (12480) | SETP, WDL, LDX/DJNZ; 1 thread, 1 to 2 pins | Yes | Yes, new program or macro | No | B | High | multimon-ng or direwolf | Not started |
| 158 | Morse code | N | TX | on-off keying | 60 ms (3600000) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok morse | Not started |

- **Wireless M-Bus mode S:** FSK input file needed.
- **DCF77:** Scaled clock in simulation.
- **Mode S / ADS-B:** Baseband only. Never transmit it.

### Audio

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 159 | I2S | L | TX | clock, word select one bit early | 667 ns (40) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Medium | sigrok i2s | Simulated, third-party decode (repo) |
| 160 | TDM / DSP mode | L | TX | frame sync pulse, n slots | 500 ns (30) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | sigrok tdm_audio | Simulated, third-party decode (pilot) |
| 161 | S/PDIF (AES3 coding) | L | TX | biphase mark, violation preambles | 163 ns (9.8) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes, new program or macro | No | B | Low | sigrok spdif | Simulated, third-party decode (pilot) |
| 162 | PDM microphone | L | RX | one-bit density stream, clock out | 326 ns (20) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes, new program or macro | No | B | Low | own model | Not started |
| 163 | AC'97 | L | TX+RX | 12.288 MHz from the codec, 20-bit slots | 81 ns (4.9) | WEV, IN, OUT; 1 thread, 3 to 4 pins | No | No | Yes, large | D | High | sigrok ac97 | Not started |
| 164 | ADAT Lightpipe | L | TX | NRZI, 12.288 Mbit/s | 81 ns (4.9) | XFER, LDO (V2); 1 thread + shift engine, 2 pins | No | No | Yes, large | D | Medium | own checker | Not started |
| 165 | Intel HD Audio | L | TX | 24 MHz, double data rate | 20 ns (1.2) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |

- **I2S:** 40 clocks per bit, 46.9 kHz at 16 bits.
- **S/PDIF (AES3 coding):** 48 kHz on the frozen core at a 49.152 MHz clock.
- **PDM microphone:** 3.07 Mbit/s fits the host port.
- **AC'97:** 4.9 clocks per bit with an external clock.
- **ADAT Lightpipe:** 5 clocks per bit suits V2, but the host port is too slow for a stream.

### USB, Ethernet and computer buses

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 166 | USB low speed, sending | L | TX | NRZI, stuffing, differential | 667 ns (40) | OUT, RAISE, WEV; 2 threads in step, 2 pins | Yes | Yes | No | A | Medium | sigrok usb_signalling, usb_packet | Simulated, third-party decode (repo) |
| 167 | USB low speed, device | V | TX+RX | same link, with an answer in 6.5 bit times | 667 ns (40) | OUT, RAISE, WEV; 2 threads in step, 2 pins | Not on the frozen chip | No | Yes, small | C | High | sigrok usb_packet, TinyUSB host | Not started |
| 168 | USB full speed, sending | V | TX | 12 Mbit/s | 83 ns (5.0) | XFER, LDO (V2); 1 thread + shift engine, 2 pins | Not on the frozen chip | No | Yes, small | C | Medium | sigrok usb_signalling | Simulated on V2 only |
| 169 | USB Power Delivery | L | TX | biphase mark, 4b5b, CRC-32 | 1.667 us (100) | OUT, WDL or free slots; 1 thread, 1 pin, host makes the symbols | Yes | Yes | No | A | Low | sigrok usb_power_delivery | Simulated, third-party decode (repo) |
| 170 | 10BASE-T, sending | L | TX | Manchester, preamble, CRC-32 | 50 ns (3.0) | XFER, LDO (V2); 1 thread + shift engine, 2 pins | Not on the frozen chip | No | Yes, small | C | Medium | own receiver + zlib | Simulated on V2 only |
| 171 | 10BASE-T link pulses / FLP | L | TX | 100 ns pulses, 16 ms or 125 us | 100 ns (6.0) | XFER, LDO (V2); 1 thread + shift engine, 2 pins | Not on the frozen chip | No | Yes, small | C | Low | own checker | Not started |
| 172 | PS/2 | L | TX+RX | device clock, odd parity | 40 us (2400) | OUT, IN, SETP, WDL; 1 thread, 2 to 4 pins | Yes | Yes | No | A | Low | sigrok ps2 | Simulated, third-party decode (repo) |
| 173 | HDMI-CEC | L | TX+RX | duty bits on a shared wire, ACK | 600 us (36000) | SETP open drain, WEV, IN, JPIN; 1 thread, 1 open-drain pad | Yes | Yes | No | A | Low | sigrok cec | Simulated, third-party decode (repo) |
| 174 | Commodore IEC | L | TX | clock/data handshake, EOI | 20 us (1200) | SETP/OUT open drain, WEV, IN; 1 thread, 2 open-drain pads | Yes | Yes, new program or macro | No | B | Medium | sigrok iec | Not started |
| 175 | Dreamcast Maple | L | TX | two wires swap clock and data | 480 ns (29) | OUT, RAISE, WEV; 2 threads in step, 2 pins | Yes | Yes, new program or macro | No | B | Medium | sigrok maple_bus | Not started |
| 176 | Wiegand | L | TX | pulse on one of two wires | 50 us (3000) | JPIN, SETP, WDL; 1 thread, 2 pins + read-back pad | Yes | Yes | No | A | Low | sigrok wiegand | Simulated, third-party decode (repo) |
| 177 | LPC bus | L | TX | 4-bit multiplexed, frame signal | 500 ns (30) | SETP/OUT, RAISE, WEV; 2 to 3 threads in step, 6 to 13 pins | Not on the frozen chip | No | Yes, small | C | High | sigrok lpc | Not started |
| 178 | HD44780, 4-bit | L | TX | parallel nibbles with strobe | 1 us (60) | SETP/OUT, RAISE, WEV; 2 to 3 threads in step, 6 to 13 pins | Yes | Yes, new program or macro | No | B | Medium | own model, real LCD | Not started |
| 179 | Centronics / IEEE 1284 | L | TX | 8 data lines, strobe, busy | 500 ns (30) | SETP/OUT, RAISE, WEV; 2 to 3 threads in step, 6 to 13 pins | Not on the frozen chip | No | Yes, small | C | Medium | sigrok parallel | Not started |
| 180 | GPIB (IEEE-488) | L | TX+RX | 8 data, 3-wire handshake, 5 control | 500 ns (30) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | sigrok gpib | Not started |

- **USB low speed, sending:** No receive path, so not a working device.
- **USB low speed, device:** Needs fast turnaround and CRC on the chip, or canned answers.
- **USB full speed, sending:** 5 clocks per bit, V2.
- **10BASE-T, sending:** V2. 20 of 64 bytes live from the host.
- **10BASE-T link pulses / FLP:** Needs a 6-clock pulse; the frozen core makes 4 or at least 8.
- **LPC bus:** Six pins in step over two threads; needs a parallel OUT.
- **HD44780, 4-bit:** Two threads in step.
- **Centronics / IEEE 1284:** Three threads in step, or a parallel OUT.
- **GPIB (IEEE-488):** 16 lines; only 8 pads are bidirectional.

### Out of reach of this chip

| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 181 | 10BASE-T, receiving | V | RX | Manchester 10 Mbit/s | 50 ns (3.0) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 182 | USB full-speed device | V | TX+RX | 12 Mbit/s | 83 ns (5.0) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 183 | 100BASE-TX | L | TX+RX | MLT-3, 125 MBd | 8 ns (0.5) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 184 | RMII / MII | L | TX+RX | 50 or 25 MHz parallel | 20 ns (1.2) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 185 | EtherCAT | N | TX+RX | 100BASE-TX link | 8 ns (0.5) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 186 | 10BASE-T1S | L | TX+RX | differential Manchester 12.5 Mbit/s | 40 ns (2.4) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 187 | SpaceWire | L | TX+RX | data-strobe, starts at 10 Mbit/s | 100 ns (6.0) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 188 | MOST25 | L | TX+RX | biphase 25 Mbit/s optical | 20 ns (1.2) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 189 | Hiperface DSL | L | TX+RX | 8b10b, 9.375 MBd | 107 ns (6.4) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 190 | SD high speed / eMMC | V | TX+RX | 4 or 8 lines, 50 MHz | 20 ns (1.2) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 191 | HyperBus / Octal SPI | L | TX+RX | 8 lines, double rate | 10 ns (0.6) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 192 | eSPI | L | TX+RX | 20 to 66 MHz, 4 lines | 50 ns (3.0) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 193 | MIPI D-PHY (CSI, DSI) | L | TX | differential above 80 Mbit/s | 12 ns (0.7) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 194 | TMDS / DVI | L | TX | 8b10b-like, 250 Mbit/s and up | 4 ns (0.2) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |
| 195 | SoundWire | L | TX+RX | double rate, 12 MHz | 40 ns (2.4) | not expressible; beyond pins or clock | No | No | Yes, large | D | High | not planned | Not started |

- **10BASE-T, receiving:** Clock recovery and a packet buffer.
- **USB full-speed device:** Clock recovery, turnaround, endpoint buffers.
- **100BASE-TX:** Twice the clock rate.
- **SpaceWire:** Receiver must follow two wires.