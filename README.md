# AURA

**A four-thread programmable protocol emulator that can move one chosen output edge without touching the firmware.**

AURA is an open-source digital chip design in Verilog, aimed at the IHP 130 nm CMOS process through [Tiny Tapeout](https://tinytapeout.com). Serial protocols such as UART, SPI and I²C are short programs that run on it, not fixed hardware blocks. A timing overlay between the programs and the pins can delay selected edges by an exact number of clocks, so that you can measure how much timing error a real device tolerates.

> **Status, 31 December 2026: freeze candidate. The official Tiny Tapeout flow passes, and the timing overlay is measured on an FPGA board at 27 MHz.** Simulated, with formal proofs of the timing overlay, the queues and thread isolation. The FPGA numbers are timed by AURA itself; a logic analyser has not confirmed them yet, and there is no silicon. See [implementation status](docs/implementation_status.md).

## Why build this

Fixed peripherals speak one protocol each, and their edges fall where the hardware puts them. A programmable engine solves the first problem: a new protocol is a new program, which still works after the chip is made.

The second problem is timing margin. A datasheet says how early data must be ready, but not how close *your* device on *your* board is to failing. To find out by changing firmware, you must edit delays, and each edit can shift every later edge. AURA keeps the two apart:

- The **program** defines the protocol and marks pin writes with a tag from 1 to 7.
- A **table**, written by the host while the program runs, says how late each tag lands.
- Every untagged edge stays on its original clock. This is proved for the overlay, not only tested.

## What makes it distinctive

| Feature | What it gives you | Evidence today |
|---|---|---|
| Instruction-tagged timing overlay | Delay of 0 to 94 clocks on tagged edges, set live by the host | Proved, simulated, delays 0 to 63 measured on FPGA |
| Single-edge mode | Exactly one chosen edge moves; all others stay | Proved, simulated, measured on FPGA |
| Repeatable random delays | A failing seed can be replayed, and the host can compute the delays that were used | Simulated |
| Constant reaction time | 14 clocks from input pad to output pad when a thread is already waiting | Simulated, gate level |
| Four isolated threads | Several protocols at once from one 512-word memory. No program can disturb another thread, with the two experiment modes off | Proved, simulated |

The individual ideas (programmable I/O engines, hardware threads, programmable delays) have prior art. No claim of being first is made here.

## Architecture

```mermaid
flowchart LR
  HOST["Host<br/>SPI controller"]
  subgraph CHIP["tt_um_aura"]
    direction LR
    HP["aura_host<br/>SPI port, control, status"]
    subgraph Q["aura_fifo x8"]
      TX["4 send queues<br/>4 bytes each"]
      RX["4 receive queues<br/>4 bytes each"]
    end
    subgraph CORE["aura_core"]
      IM["imem<br/>512 x 16, one port"]
      RING["Thread ring<br/>4 thread states"]
      EX["aura_exec<br/>decode and execute"]
      OV["aura_overlay<br/>exact and delayed slots"]
      SY["pinsync<br/>synchroniser, edges"]
    end
    GP["aura_gpio<br/>20-pad map"]
  end
  PADS["Pads<br/>8 bidirectional<br/>7 out, 5 in"]
  HOST <--> HP
  HP -->|program| IM
  HP -->|delay table| OV
  HP -->|pin map| GP
  HP --> TX --> EX
  EX --> RX --> HP
  IM -->|instruction| EX
  RING <-->|state| EX
  EX -->|tagged pin writes| OV
  OV --> GP
  GP <--> PADS
  GP --> SY
  SY -->|levels, edge events| EX
```

| Block | What it does | Read more |
|---|---|---|
| Four-thread shared execution engine | One pipeline runs four threads in strict turn. Each thread executes one instruction every four clocks | [Multithreading](docs/multithreading.md) |
| Instruction memory | One 512 × 16 single-port SRAM shared by all threads. Written only while the threads are stopped | [Architecture](docs/architecture.md#instruction-memory) |
| Instruction set | 13 instructions, 16 bits each, built around waiting for a deadline or an edge | [Programming guide](docs/instruction_set.md), [reference](docs/ISA.md) |
| Programmable GPIO | Any of 16 thread pins can go to any of 20 pads, push-pull or open drain | [GPIO and protocols](docs/gpio_and_protocols.md) |
| SPI host interface | Loads programs, moves data, sets delays and reads status | [Host frames](docs/ISA.md#host-frames-spi-mode-0-msb-first-sck-at-most-clk8) |
| Timing overlay | Holds tagged pin writes back by a programmed number of clocks | [Timing overlay](docs/timing_overlay.md) |
| Queues | Eight 4-byte queues, one each way per thread, with overflow flag ([known defect](docs/implementation_status.md#known-issues)) | [Architecture](docs/architecture.md#queues) |

## Supported protocols

All of these are programs in [`host/aura_asm.py`](host/aura_asm.py). Results are from simulation at a 60 MHz clock, against device models written for this project. **None has been checked against a real device yet.**

| Protocol | Roles | Simulated result | Limits |
|---|---|---|---|
| UART | Transmit, receive | 9,600 to 921,600 baud and 3 Mbaud, rate error at most 0.16% | Bit periods of 8 to 11 clocks fail |
| SPI | Controller, modes 0 to 3 | 28 clocks per bit, 2.14 MHz | Slower settings also work |
| SPI | Peripheral, mode 0 | 60 clocks per bit, 1 MHz | 48 clocks per bit and faster fail |
| I²C | Controller | 100.0 kHz, and 361 kHz at the 400 kHz setting, with clock stretching | A bus that stays stuck stops this thread until a core reset. No arbitration |
| I²C | Peripheral | Writes, repeated-start reads, wrong address refused | Tested against AURA's own controller |
| WS2812 | Transmit | Read by sigrok; high times 350 ns and 750 ns, within the WS2812B data sheet limits | Not tested on LEDs |
| 1-Wire | Controller | Reset, presence and byte write | |
| SWD | Controller | Reads the identity register of an ARM debug port model. Added as a program, with no RTL change | Identity read only |

10BASE-T Ethernet is out of reach for the frozen design, since a thread acts only once every four clocks. Branch `aura-v2` adds a shift engine that sends it in simulation, see [the V2 report](docs/AURA_V2_IMPLEMENTATION_REPORT.md). Low-speed USB has not been demonstrated.

## The timing overlay in one picture

![Simulated I2C capture in which one data edge moves by 24 clocks and every other edge stays](docs/expected_edge_move.png)

Simulation of an I²C address byte. The host asked for edge 3 to land 24 clocks later. The program did not change, and the clock line is identical in both runs.

## Results

Each result is labelled with its kind of evidence. Logs are in [`evidence/`](evidence/README.md).

| Evidence | Result |
|---|---|
| Simulated | 53 of 53 tests in the main regression, including random programs compared clock by clock with a [reference model](tb/model.py). 35 later tests give the expected result; four of them demonstrate known defects |
| Test quality | 18 of 18 bugs planted in the RTL are caught by the tests |
| Proved | For every program: the overlay's timing contract, thread isolation, and that no thread underflows or overfills a queue. All planted bugs are rejected ([write-up](docs/VERIFICATION_REPORT.md)) |
| Synthesised | 123,916 µm² of standard cells and 1,345 flip-flops, plus the SRAM macro (IHP CMOS5L, typical corner) |
| Gate level | 6 tests pass on the synthesised netlist, without wire delays |
| Trial layout | +7.29 ns setup slack at 16.6 ns, slow corner, estimated wires. 24% of the core area used. **Not sign-off** |
| FPGA build | Tang Nano 9K at 27 MHz, 55.2 MHz limit reported by the tools |
| FPGA measured | At 27 MHz, timed by AURA itself: all 2,560 readings exact over delay steps 0 to 63 on both edges; only the chosen edge moves; 1,600 bytes from four threads at once without an error; 20 of 20 resets recovered. **54 MHz builds give wrong delays on this board**, although the tools pass them ([details](evidence/fpga_board_2026-12-31/README.md)) |
| Official chip flow | `gds`, `precheck`, `gl_test` and `viewer` pass (run #2, commit `ba27265`). The IR-drop report is switched off, see the [build log](docs/implementation_status.md#official-build-log) |

## Quick start

```sh
git clone https://github.com/ruchii-prasad/AURA---ASIC-Emulator.git
cd AURA---ASIC-Emulator
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
make test
```

You need Verilator 5.036 or newer and Icarus Verilog 12. [BUILD.md](docs/BUILD.md) lists tested versions and known tool problems.

| Command | What it does |
|---|---|
| `make test` | All simulations |
| `make later` | 35 later tests: random host traffic, four threads, overlay at the pads, protocols, bench scripts |
| `make prove` | Overlay proof, plus seven wrong versions that must fail |
| `make prove-chip` | Queues, thread isolation and overlay in the whole chip, for any program |
| `make ihp check-src` | Checks that `src/` still matches `rtl/` |
| `make equiv` | Proof that the overlay equals its baseline when the extension is off or idle |
| `make mutate` | Plants 18 bugs and checks that the tests catch them |
| `make ihp synth gates` | Downloads the IHP files, synthesises, runs gate-level tests |
| `make fpga` | Two Tang Nano 9K bitstreams, 27 MHz and 3.375 MHz |
| `make layout` | Trial placement and routing, needs OpenROAD |

A UART transmitter at 115,200 baud, as the assembler helpers express it:

```python
from aura_asm import *
B = round(60e6 / 115200)          # clocks per bit
program = prog(0, ['s', pull(),   # wait for a byte from the host
    setp(1, 0), ldx(8),           # start bit
    'l', wait(B), out(0), djnz('l'),
    wait(B), setp(1, 1), wait(B), # stop bit
    jmp('s')])
```

## Repository map

| Folder | Contents |
|---|---|
| [`src/`](src), [`test/`](test), `info.yaml` | The Tiny Tapeout project. `src/` is generated from `rtl/`, do not edit it by hand |
| [`rtl/`](rtl) | The chip, nine modules |
| [`tb/`](tb), [`formal/`](formal) | cocotb tests, reference model, proofs |
| [`host/`](host) | Assembler and programs, host frames, characterization library, PC tools: `board.py`, `bench.py`, `compare_clocks.py`, `experiment.py`, `demo.py` |
| [`fpga/`](fpga) | Tang Nano 9K wrapper, pin constraints, build script |
| [`tinytapeout/`](tinytapeout) | Tiny Tapeout project data and upstream files |
| [`scripts/`](scripts) | Test runner, synthesis, equivalence, trial layout, submission builder |
| [`experiments/`](experiments/rtl_optimization/README.md) | RTL optimization study |
| [`baseline/`](baseline), [`study/`](study) | Earlier overlay versions and size probes, kept for comparison. Not part of the chip |
| [`evidence/`](evidence/README.md) | Saved logs, reports and bitstreams |
| [`docs/`](docs/README.md) | Documentation |

The source folders stay flat because every build script refers to them by path.

## Next steps

1. Capture one moved edge with a logic analyser.
2. Run the FPGA tests that need jumper wires.
3. Measure the timing limits of real EEPROMs.

The full list is in [implementation status](docs/implementation_status.md#open-work).

## AI use

AI tools (Claude) were used as development assistants for research, code review, debugging, and documentation. The architecture, design direction, engineering decisions, and evaluation of trade-offs were led by me. I independently studied the underlying concepts, reviewed and refined generated RTL, designed validation requirements, and evaluated results through simulation, formal verification, and physical-design experiments.

AI was used to accelerate development, not replace engineering understanding or verification.

## Licence

[Apache License 2.0](LICENSE). Files in `tinytapeout/upstream/` come from Tiny Tapeout and the IHP Open PDK, also under Apache-2.0. To contribute, see [CONTRIBUTING.md](CONTRIBUTING.md). To cite AURA, use [CITATION.cff](CITATION.cff).
