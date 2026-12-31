# Verification plan and results

Four levels of evidence are kept apart: **S** simulated, **P** formally proved, **F** measured on FPGA, **A** measured on the ASIC. F results exist for the tests that need no wires, at 27 MHz ([results](../evidence/fpga_board_2026-12-31/README.md)). There is no A result.

## Requirement by requirement

| Requirement | Test or proof | Level |
|---|---|---|
| All seven tags, all three profiles | `t1`: 7 tags x 4 choices x 4 threads for SETP, 7 for OUT, 119 cases | S |
| Zero delay | `t1`, `t2` with base 0 | S |
| Minimum and maximum delay | `t2`: every base 0-63 with all six windows at two phases, 768 cases; largest contract delay 94 | S, P |
| Seed repeats | `t3` 16 seeds twice each; `h5` 7 whole-chip runs started at different clocks | S |
| Random sequences against a model | `e1`, `t8`, `o1` | S |
| Reset during a pending delay | `t4`: reset at 48 consecutive clocks; proof allows reset at any clock | S, P |
| Table changes while running | `t5` 120 random moments; `e1` random table writes; `h4` through the host port | S |
| All threads writing at once | `t6`: 2,056 edges counted and timed | S |
| Several tagged writes, conflicts, flag | `t7` 204 cases, `o7`, `o8` | S, P |
| Same pin from different threads | Cannot happen: each thread owns its four pins, and a pad follows one thread pin | By structure |
| Thread isolation | `isolation`, `e2`, `test_threads`; proof for any programs (`prove_iso.sh`) | S, P |
| No lost or repeated edges | `t6`, `o7`; proof: every write reaches its pin | S, P |
| Untagged edges keep their clocks | `o2`, `h4`; contract proof | S, P |
| No edge early | Contract proof: lands exactly at base + random, unless the flag is raised | P |
| Counter limits and wraparound | Proof uses full-width reference counters and any clock count; `t8` wraps the 16-bit count | S, P |
| Clash flag raised for every shortened delay | `t7`; contract proof | S, P |
| Exactly one edge in single-edge mode | `e2`, `t9`; proof | S, P |
| Pin map, queues, host port | `h1`-`h10` | S |
| Standard UART rates, SPI modes 0-3, I2C both roles, 1-Wire, WS2812 | `p1`-`p6` | S |
| Freeze edits keep behaviour | `scripts/equiv_module.sh` on overlay and GPIO; equality to Version 7 repeated | P |

## Proof assumptions

- The thread number follows the two low bits of the clock count, and both reset together.
- One instruction never writes values and enables at once.

Both are now proved in the whole chip by `formal/prove_adv.sh`. See [VERIFICATION_REPORT.md](VERIFICATION_REPORT.md).

## What each proof run must also show

Seven deliberately wrong versions are checked in the same run, and each must fail. They are listed in `formal/prove.sh`.

A planted bug that no longer matches the source stops the run with an error, so an unchanged circuit cannot pass as a broken one.

## Last rerun

24 December 2026, on the RTL of `rtl-freeze-candidate`, in a fresh environment. Logs are in `evidence/rerun_2026-12-24/`.

| Command | Result |
|---|---|
| `make test` | 53 of 53 pass |
| `make prove` | Contract proved, 7 of 7 wrong versions rejected |
| `make equiv` | Equal to Version 7 with the extension off and idle; the planted bug is found |
| `make mutate` | 18 of 18 bugs caught |
| `make synth` | Same areas as the saved reports |
| `make gates` | 6 of 6 pass |
| `make fpga` | On 24 December the rebuilt bitstream was identical to the saved one. Since 31 December a rebuild matches the saved one only when the sources are read from the same folder path |
| `make lint` | Three unused-signal warnings, exit code 1 |

Not repeated: the slow bitstream, the trial layouts and `make long` (16 million clocks). Their saved logs stand as recorded.
