# System overview

AURA sits between a host computer and a digital device. The host loads a program that speaks the device's protocol, then sends and receives bytes. While that runs, the host can shift chosen edges and watch when the device starts to fail.

```mermaid
sequenceDiagram
  participant H as Host
  participant A as AURA
  participant D as Device
  H->>A: Program, pin map, delay table
  H->>A: Run
  loop For each delay
    H->>A: New delay for one edge
    H->>A: Bytes to send
    A->>D: Protocol signals, one edge late
    D-->>A: Answer
    A-->>H: Received bytes
  end
  Note over H: Largest delay that still works
```

## The three things you load

| Item | Where it goes | Can change while running |
|---|---|---|
| Program | 512-word instruction memory | No |
| Pin map | 20 pad entries | Yes |
| Delay table | Timing overlay | Yes |

On Tiny Tapeout, all three are lost when the design is deselected, so the host loads them again. The chip's reset pin clears the pin map and the delay table. A *core* reset from the host clears the delay table and the queues, but keeps the program and the pin map.

## Start order

1. Core reset on, then off.
2. Load the program and the pin map.
3. Write the delay table and, if needed, the seed.
4. Set the run bit.

`Board.load` in [`host/board.py`](../host/board.py) does this in one call.

## Host software

| File | Purpose |
|---|---|
| [`aura_asm.py`](../host/aura_asm.py) | Assembler helpers and ready-made protocol programs |
| [`aura_frames.py`](../host/aura_frames.py) | Builds and reads host frames |
| [`characterize.py`](../host/characterize.py) | Finds limits, maps edges, runs seeded random trials |
| [`board.py`](../host/board.py) | Command-line tool for the FPGA board |

`characterize.py` never talks to hardware itself. It yields frames and receives replies, so the same code drives the simulation and a board.

## Main figures

| Item | Value |
|---|---|
| Target clock | 60 MHz, 16.7 ns per clock |
| Threads | 4, one instruction each every 4 clocks |
| Program memory | 512 words of 16 bits, shared |
| Queues | 4 bytes each way per thread |
| Mapped pads | 8 bidirectional, 7 output, 5 input |
| Host port | SPI mode 0, at most 6 MHz with real pads (a design limit, not measured) |
| Area target | 8 × 4 Tiny Tapeout tiles |
