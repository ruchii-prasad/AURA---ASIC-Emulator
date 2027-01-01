# AURA Margin Map

How late may each signal edge be before a real device fails? AURA talks to the device with an unchanged program, delays one chosen edge, and looks for the delay at which the answer goes wrong.

> **Status, 1 January 2027:** one real EEPROM module measured on the FPGA, with five pull-up circuits. Data in `evidence/margin_map`. Everything else here is simulation.

## One command

    cd host
    python3 marginmap.py map PORT --target i2c-eeprom --device "AT24C256 no. 1" --bitstream aura_v2.fs --notes "3.3 V, 4.7 kOhm"

`--bitstream` is the file you loaded into the FPGA. Its hash is stored, but the chip cannot confirm which file it runs, so name the right one.

1. Baseline without delay. Any failure stops the run.
2. Finds edges that cannot be judged and leaves them out.
3. Limit of every remaining edge, three rounds.
4. Seeded random delays on all edges.
5. Replays recorded failures.
6. Baseline again, then `report.html`.

`--analyser` adds a check of the injected delays with sigrok. `replay` repeats one failure file, `verify` adds the analyser check later, `report` builds the page again. Nothing is written to the device.

## Files of a run

| File | Content |
|---|---|
| `trials.jsonl` | Every group of transactions, written as it finishes |
| `results.json` | Results and everything needed to repeat them |
| `failures/*.json` | One failure each: device, protocol, options, pads, program hash, bitstream hash, software, seed, edge, exact delays, what was seen |
| `recordings/*.sr` | Logic analyser recordings |
| `report.html` | The report, one file |

## What is kept apart

| | Field | Source |
|---|---|---|
| Injected delay | `injected_clocks`, `injected_sequence_clocks` | What the overlay was told |
| Calculated time left | shown in the report only | Program and injected delay |
| Measured delay | `physical[].measured_shift_ns` | Recordings, never used for the map |
| Evidence | `evidence`: `simulation` or `hardware` | Decided from the port, not by the user |

## Structure

| File | Role |
|---|---|
| `mm_engine.py` | Baseline, limits, stress, recovery. Contains no protocol |
| `mm_targets.py` | One class for each protocol and kind of device |
| `mm_physical.py` | Edge positions from recordings |
| `mm_report.py` | `results.json` to HTML |
| `marginmap.py` | Command line, run folders, failure files |

**A new device** is a new class in `mm_targets.py`: stimulus, judgement, edges, recovery. I2C EEPROM and SPI flash run through the same engine today.

## Recovery

After a wrong answer: undelayed transactions until one is right. After a hang, or if that does not help: AURA core reset, nine I2C clocks and a stop, program loaded again, check. Three rounds, then the run ends and keeps its data. There is also a limit for the whole run (`--max-minutes`).

## Limits of the method

1. **Delay only.** The overlay cannot make an edge earlier. Hold times need a program that delays the clock instead.
2. **One clock is the smallest step:** 37.0 ns on the FPGA at 27 MHz. The AT24C256C asks for 100 ns of data setup, under three steps.
3. **The link is measured, not the chip alone.** Pull-ups, wires and the device's switching level are all in the result.
4. **Unnoticed failures.** If a wrong address bit returns the same value, the edge looks perfect. Step 2 finds such edges. On a blank EEPROM nearly all address edges are affected: write one distinct byte first, with `experiment.py PORT prepare`. `experiment.py run` itself does not make this check.
5. **Replay repeats the timing, not the outcome.** Close to a limit a device may pass once and fail the next time.
6. **Shift engine edges** do not pass the overlay and cannot be mapped.
7. **SPI flash:** a late command bit is a different command. None of the single-bit neighbours of 0x9F is preceded by a write-enable here, but check the part's command table before use.
8. **A limit is not always a setup time.** On I2C, SDA changing while SCL is high means start or stop. "No acknowledge" on a memory address bit points to this.
9. **Passing at a long delay proves nothing about shorter ones.** The search goes up from zero in steps of 4 clocks. Failures narrower than that can be missed. An earlier version started at the longest delay and reported one edge of a real EEPROM as perfect by mistake.
10. **No compliance statement.** Datasheet values are shown for orientation only.

## What pull-ups do, in simulation

| Pull-up | Rising data edges | Falling data edges |
|---|---|---|
| Both lines weak, rise time r | limit unchanged | limit grows by r |
| Only SDA weak | **limit shrinks by r** | limit unchanged |

With both lines weak the clock is late as well, so the two effects cancel for rising data.

### The same on hardware

Extra 10 kOhm resistors on the AT24C256 module, 27 MHz. One AURA clock is 37 ns.

| Extra resistors | Rising data passes up to | Falling data passes up to |
|---|---|---|
| none | 12 clocks | 17 clocks |
| one on SCL | 12 | 16 |
| two on SCL | **11** | 15 to 16 |
| three on SCL | 11 | 15 |
| two on SCL, one on SDA | **12** | 16 |

A faster clock line takes margin away, a faster data line gives the margin of rising data back. The analyser saw SCL rise 30, 46 and 52 ns earlier with one, two and three resistors. Three runs carried a wrong note about the circuit, and the measurements showed it each time. Data, wrong predictions and corrections: `evidence/margin_map`.

## Acceptance

| Criterion | Simulation | Hardware, one AT24C256 module, 10 kOhm |
|---|---|---|
| Baseline works reliably | Passed | 1,000 of 1,000 before and after |
| Injected delay confirmed by the analyser | Method gives the injected value back | 8 of 8 within one sample (41.7 ns), largest difference 5.2 ns. No other edge moved by more than 15 ns |
| Limits repeat | 0 clocks between rounds | 0 clocks between three rounds, 17 edges |
| Replay gives the same timing | 19 edges compared at the pads, all equal | Two seeds, each recorded twice, 17 edges each: all within one sample of the injected delay, the two recordings within 5.7 ns of each other |
| Evidence is labelled | Tested | Tested |

The limits (rising 12 clocks, falling 17) also predict which of the 50 random seeds fail: 50 of 50 right.

## Tests

`make marginmap`, ten tests: known limits found; blank device noticed; a device that passes again at long delays; pull-ups; SPI through the same engine; replay compared at the pads; two hangs survived; a dead device ends the run; recordings give back the delay; whole campaign with report.
