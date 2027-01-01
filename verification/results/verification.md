| Protocol | Result | sigrok | Waveform | Second decoder | Timing limits | Reply | Broken variant rejected by |
|---|---|---|---|---|---|---|---|
| UART 8N1 at 115200 | PASS | yes | yes | yes | - | - | sigrok, waveform, second_decoder |
| SPI mode 0 | PASS | yes | - | yes | yes | yes | sigrok, second_decoder |
| SPI mode 1 | PASS | yes | - | yes | yes | yes | sigrok, second_decoder |
| SPI mode 2 | PASS | yes | - | yes | yes | yes | sigrok, second_decoder |
| SPI mode 3 | PASS | yes | - | yes | yes | yes | sigrok, second_decoder |
| I2C controller, 100 kHz | PASS | yes | - | - | yes | - | sigrok |
| 1-Wire | PASS | yes | - | - | - | - | sigrok |
| WS2812 | KNOWN FAIL | **no** | - | yes | **no** | - | sigrok, second_decoder |
| S/PDIF 48 kHz | PASS | yes | yes | - | - | - | sigrok, waveform |
| RC-5 infrared, envelope | PASS | yes | yes | - | - | - | sigrok, waveform |
| RC-6 infrared, envelope | PASS | yes | yes | - | - | - | sigrok, waveform |
| MIDI | PASS | yes | yes | yes | - | - | sigrok, waveform, second_decoder |
| Modbus RTU request | PASS | yes | yes | yes | - | - | sigrok, waveform, second_decoder |
| Microwire EEPROM read | PASS | yes | - | - | yes | yes | sigrok |
| TDM audio, 4 x 16 bit | PASS | yes | - | - | yes | - | sigrok |
| Servo PWM | PASS | yes | yes | - | - | - | sigrok, waveform |
| FlexRay 5 Mbit/s | PASS | yes | yes | - | - | - | sigrok, waveform |
| DSI lighting | KNOWN FAIL | **no** | - | - | - | - | sigrok |

- **WS2812:** low time at byte ends is over 1000 ns and sigrok misreads a bit; fix proposed, not applied limit pulses: low 1167 ns
- **DSI lighting:** sigrok reads the bits inverted; the line polarity is not settled from a specification

16 pass, 2 known failures, 0 unexpected.
