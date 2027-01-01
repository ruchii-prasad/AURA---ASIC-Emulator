# Protocol verification harness

Checks AURA's protocol programs with decoders and reference waveforms that do not come from AURA. This folder is self-contained: it reads `rtl/`, `host/` and `tb/`, and changes nothing in them. Deleting it leaves the project as it was.

**All results are simulations at the core's pins.** They mostly prove what AURA sends. Receiving is covered only where the table shows a reply.

## Run

From the repository root:

    sudo apt install iverilog sigrok-cli          # Icarus 12, sigrok-cli 0.7.2. Icarus 13 refuses rtl/aura_host.v
    pip install cocotb==2.1.0
    python3 verification/run.py                   # reference checks and all protocols, about 2 minutes
    python3 verification/run.py pipeline -k SPI   # only entries whose name contains "SPI"

| Command | What it does |
|---|---|
| `run.py reference` | Tests the reference side alone, against published CRC check values and hand-written frames |
| `run.py pipeline` | The protocol table. Written to `build/verification.md` and `build/verification.json` |
| `run.py external` | Infrared and a radio sensor, read by IRremoteESP8266 and rtl_433. Run `verification/external/setup.sh` once first |
| `run.py floors` | Measures speed limits. It records numbers and has no pass limits: read `build/result_v_floors*.json` |
| `run.py all` | Everything |

Exit code 0 means every result is as expected, known failures included.

## What one entry goes through

1. **Assemble** the program and **simulate** it on the RTL.
2. **Record** the pins once per clock.
3. **Decode** with sigrok and compare with text written by hand from the intended message.
4. **Compare the waveform**, edge by edge, with one built from the specification in `tests/reference.py`.
5. **Second decoder**, also in `reference.py`.
6. **Timing limits**: pulse widths, set-up and hold times.
7. **Broken variant**: one bit, one time or the partner is wrong. Every judge able to see the fault must reject it.

Steps 4 to 6 exist where the table shows them. `-` means not checked, not passed.

`reference.py` imports nothing from `host/` or `tb/`. Keep it that way.

## Results

| Word | Meaning |
|---|---|
| PASS | Every check the entry has |
| FAIL | At least one check failed |
| KNOWN FAIL | Fails for the reason written in the entry's `known` field. Do not count it as supported |
| UNEXPECTED PASS | A known failure now passes. Counts as an error until `known` is removed |

Last saved run: [`results/verification.md`](results/verification.md).

## Limits worth knowing

- SPI has no common timing limits. The entries use 100 ns, which suits parts rated 5 MHz.
- At the fastest tested setting, SPI modes 1 and 3 have an uneven clock: one phase lasts 167 to 200 ns, the other at least 267 ns.
- The S/PDIF recording is trimmed before sigrok reads it, because its decoder learns the rate from the first pulses. The waveform check uses the full recording.
- RC-5 and RC-6 are the receiver's output, without the 38 kHz carrier. `external` checks formats with a carrier.

## Add a protocol

Add one `add(...)` to `tests/manifest.py`. Write `want` from the specification, never from the encoder's output. Give it a broken variant, and a waveform if the signal has one fixed shape. New programs go into `tests/programs.py`.

`catalogue/protocols.txt` lists 195 candidates. `build.py` there rebuilds the tables and refuses timing below the measured limits.
