# Verification write-up

This is the summary. [VERIFICATION.md](VERIFICATION.md) lists the evidence requirement by requirement.

This describes the submitted RTL in `src/`. Four levels are kept apart: **S** simulated, **P** formally proved, **F** measured on an FPGA, **A** measured on the chip. **F results exist for the tests that need no wires, at 27 MHz ([results](../evidence/fpga_board_2026-12-31/README.md)). There is no A result yet.**

## Approach

Tests alone cannot show that a timing-critical chip never fails, so AURA uses five methods that fail in different ways.

| Method | What it adds |
|---|---|
| Directed tests with device models | Shows that whole protocols work through the pads |
| Random programs in lockstep with a Python model | Finds combinations nobody thought of |
| Formal proofs | Cover every program, table, seed and pin pattern |
| Assertions and functional coverage | Show what the tests really reached |
| Planted bugs | Show that the tests and proofs can fail |

## Results

| Property | Evidence | Level |
|---|---|---|
| An untagged edge keeps its exact clock. A tagged edge lands exactly at base + random, or the conflict flag is set | Overlay contract, whole chip, any program (`prove_adv.sh`) | P |
| Exactly one edge moves in single-edge mode | Contract; all 12 edges of a train at the pads | P, S |
| One thread cannot change another thread's state, pins or queues | `prove_iso.sh`: two copies of the core, any programs in the other three threads | P |
| No byte is taken from an empty queue or put into a full one by a thread | `prove_adv.sh` | P |
| Program memory is never written while running | `prove_adv.sh` | P |
| Same seed gives the same delays, equal to the PC's prediction | 24 seeds at the pads | S |
| UART, SPI modes 0-3, I2C, WS2812, 1-Wire, SWD identity read | `test_proto`, `test_programs`, own device models | S |
| Four different protocols at once, also with one of them stuck | `test_threads` t2 | S |
| Reset at random moments of random traffic | `test_adv` a3 | S |

**Tests:** 53 in the main regression and 35 later ones. Four of the later ones state documented behaviour that the chip does not meet (see below). They are marked as expected failures. All others pass.

**Coverage** (measured on a variant proved equal to this RTL): 208 of 209 functional bins, 100% of lines, 97.7% of branches.

**Planted bugs:** 18 of 18 in the first set. In a second set of 28, one is still not caught: a byte is accepted if chip select rises exactly during its last clock edge, which breaks normal SPI timing. One other has no effect.

## What the proofs assume

- Isolation: flags raised by threads are shared by design, the single-edge and per-draw random modes are off, the host has loaded a seed, and the first reset lasts 8 clocks.
- No proof covers the SRAM macro, the SPI decoding or analogue effects.

## Known defects of the submitted RTL

1. **The "byte dropped" flag can be set although the byte was accepted.** It needs a byte sent to a full queue in the one clock in which a thread empties a place. The supplied host software never sends to a full queue.
2. `WDL` may wait up to 0.55 ms too long after a stall of more than 32,767 clocks.
3. An edge gap over 65,535 clocks reads short.
4. Connecting a pad that is low creates a falling-edge event.

Work-arounds are in [ISA.md](ISA.md#known-corner-cases-added-after-verification-25-december-2026). Points 2 to 4 are tested with their work-arounds or avoided by the supplied programs.

## What went wrong on the way

- The Python model used the same 16-bit arithmetic as the RTL, so lockstep could not see defects 2 and 3. Tests written from the document found them.
- Two of seven planted bugs in the overlay proof silently stopped being planted after a rename. The script now stops if a bug is not planted.
- The older overlay proof assumed two facts about the core. Both are now proved in the whole chip.

## Reproduce

    pip install -r requirements.txt        # plus Verilator and Icarus Verilog 12, see BUILD.md
    make test                              # 53 tests
    make later                             # 35 tests
    make prove prove-chip                  # all proofs and their planted bugs
    make ihp check-src                     # src/ still matches rtl/

`src/` is what Tiny Tapeout builds. `make submission` generates it from `rtl/`: `project.v` differs only in the module name, `imem.v` selects the SRAM macro, and `aura_overlay.v` leaves out the line that includes the proof.
