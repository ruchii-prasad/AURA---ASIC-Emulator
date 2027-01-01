# AURA V2: resources

Synthesis with the project's own script and settings, IHP CMOS5L, typical corner. The 45,309 µm² SRAM is not included.

| Version | Standard cells, µm² | Change | Flip-flops | Logic cells | Tie cells |
|---|---|---|---|---|---|
| Frozen | 123,916 | | 1,345 | 4,393 | 1,409 |
| A (`XE=0`) | 125,534 | +1.3% | 1,381 | 4,375 | 1,445 |
| B (`XE=1`) | 133,583 | +7.8% | 1,465 | 4,673 | 1,529 |
| **C (`XE=4`, default)** | **150,932** | **+21.8%** | 1,679 | 5,239 | 1,743 |

| Part | µm² |
|---|---|
| Pipeline change | 1,618 |
| One shared engine with its instructions | 8,049 |
| Four engines with their instructions | 25,398 |
| CRC engine, one thread, not used | 5,719 |
| One queue of 4, 8, 16 bytes | 3,084, 5,997, 11,538 |

V2 costs area; it saves none. Earlier work found a saving of about 4.7% in the input history (R1 in `research_and_optimization.md`). It is still not in the design and would fit V2 as well.

FPGA: see the implementation report.
