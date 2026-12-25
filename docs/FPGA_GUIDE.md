# Tang Nano 9K guide

Nothing below has been run on hardware yet. The bitstreams were built with open tools and the wrapper was simulated.

**FPGA results are not ASIC results.** The FPGA proves behaviour in whole clocks. Its clock limit, pin delays and pin drive say nothing about the chip.

## Two bitstreams

| File | AURA clock | One clock | Serial port | Use |
|---|---|---|---|---|
| `aura_slow.fs` | 3.375 MHz | 296 ns | 62,500 baud | Check with a logic analyser that edges move by exact clocks |
| `aura.fs` | 54 MHz | 18.5 ns | 1,000,000 baud | Measure real parts |

Tool report for `aura.fs`: 61.5 MHz limit against 54 MHz needed; 3,266 LUTs, 1,289 flip-flops, 3 memory blocks.

Build: `fpga/build.sh` and `fpga/build.sh slow`. Load: `openFPGALoader -b tangnano9k fpga/build/aura.fs`.

## Wiring (3.3 V only)

| Signal | FPGA pin | Connect to |
|---|---|---|
| uio0 / uio1 | 25 / 26 | EEPROM SCL / SDA, each with 4.7 kOhm to 3.3 V |
| uo1 / uo2 / uo3 | 51 / 53 / 54 | SPI SCK / MOSI / CS |
| ui1 | 34 | SPI MISO |
| uo0 | 42 | UART output, to CP2102 RXD |
| pin 48 / 49 | 48 / 49 | Optional second host port: CP2102 TXD / RXD |
| GND | GND | All boards and the analyser |

- Power the EEPROM from 3.3 V. Many modules carry pull-ups to VCC, so never give them 5 V here.
- **Tie the EEPROM's WP pin to 3.3 V, except for the one `experiment.py prepare` step (WP to GND).** A disturbed read can look like a write to the part.
- The AT24C256 takes two memory-address bytes. That is the default of `board.py` and `experiment.py`. Use `--abytes 1` only for 24C02 to 24C16 parts.
- Do not use FPGA pins 79-86. They are 1.8 V.

## Steps and expected results

| # | Command | Expect |
|---|---|---|
| 1 | `python host/board.py PORT id` | `id: 161` |
| 2 | `board.py PORT uart` with CP2102 on uo0, terminal at 115200 | `AURA` |
| 3 | WP to GND, `experiment.py PORT prepare`, WP to 3.3 V, then `board.py PORT eeprom --addr 0x1234` | `data 0x5a`, acknowledge bits 0, 20 equal reads |
| 4 | `board.py PORT flash` | Three identity bytes that match the part's datasheet |
| 5 | Slow build: `board.py PORT --slow edges --delay 24 --edge 3` | One SDA edge 24 clocks (7.11 us) late, SCL unchanged. See `expected_edge_move.png` |
| 6 | `experiment.py PORT run --device at24c256-A --out a.jsonl`, then `plot_experiment.py a.jsonl -o a.png` | Clean baseline, a limit for each edge, mostly equal failing seeds in both random passes |
| 7 | `board.py PORT spi-map --out spi.csv` | A limit for each command bit |

## Logic analyser

1. Channels: D0 SCL, D1 SDA, D2 uo0. Ground first.
2. Use the slow build and at least 24 MHz sampling. One AURA clock is then about 7 samples.
3. Trigger on SDA falling while SCL is high.
4. Capture with `--delay 0`, then with `--delay 24 --edge 3`. Line up both captures on the START.
5. Pass: SCL edges agree within one sample, and only the fourth data edge moves, by 7.11 us plus or minus one sample (42 ns at 24 MHz).
6. Repeat for edges 0, 1 and 2, and delays 1, 2, 12 and 30. The other bits of 0xA0 do not change the line, so they have no edge to see.

At 54 MHz one clock is 18.5 ns. A 24 MHz analyser samples every 42 ns and cannot confirm single clocks, so use the fast build for part limits only.
