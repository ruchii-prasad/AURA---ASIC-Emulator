# Architecture

One clock, one execute stage, four threads. Everything that touches a pin passes through the timing overlay.

## Modules

| Module | File | Role |
|---|---|---|
| `tt_um_aura` | [`tt_um_aura.v`](../rtl/tt_um_aura.v) | Pins, reset synchroniser, wiring |
| `aura_host` | [`aura_host.v`](../rtl/aura_host.v) | SPI port, run control, status |
| `aura_fifo` ×8 | [`aura_fifo.v`](../rtl/aura_fifo.v) | 4-byte queues |
| `aura_gpio` | [`aura_gpio.v`](../rtl/aura_gpio.v) | Pad map, first input flop, output flops |
| `aura_core` | [`aura_core.v`](../rtl/aura_core.v) | Thread ring, events, input history |
| `pinsync` | [`pinsync.v`](../rtl/pinsync.v) | Second input flop, edge detector |
| `imem` | [`imem.v`](../rtl/imem.v) | SRAM macro, or a model with the same timing |
| `aura_exec` | [`aura_exec.v`](../rtl/aura_exec.v) | Decode and execute, no storage |
| `aura_overlay` | [`aura_overlay.v`](../rtl/aura_overlay.v) | Tags, profiles, random generator, landing times |

## Pipeline

The thread states move around a ring of four registers. Each stage holds a different thread, so no thread ever has two instructions in flight and there are no hazards to resolve.

```mermaid
flowchart LR
  R0["R0<br/>PC to memory"] --> R1["R1<br/>instruction arrives,<br/>event age chosen"] --> R2["R2<br/>execute"] --> R3["R3<br/>new state stored"] --> R0
```

A thread's state is 51 bits: program counter (9), deadline T (16), counter X (8), output shifter OSR (8), input shifter ISR (8) and a two-bit phase. Its 12 event flags are kept beside the ring, because edges can arrive in any clock.

## Instruction memory

One 512 × 16 single-port IHP SRAM macro. The host writes it only while the threads are stopped, so a write simply takes the port. Attempts to write while running are ignored.

Thread *k* starts at address 128 × *k*. That is only a starting point: all threads can jump anywhere, and may share code.

## Decode and execute

`aura_exec` is purely combinational. The top four bits select one of 13 instructions; codes 13 to 15 do nothing. It produces the next thread state, plus a masked pin write that carries the tag.

An instruction that has to wait keeps its program counter and is tried again in the thread's next slot. That is how `WDL`, `WEV`, `PULL` and `PUSH` wait.

## Timing finer than a slot

A thread acts once every four clocks, yet its edges can land on any clock:

- **Outputs.** When a deadline falls inside a slot, the remainder (0 to 3 clocks) is stored as the phase, and the overlay releases the pin that much later.
- **Inputs.** The last four samples of each pin are kept, so a read sees the pin as it was at the exact clock.
- **Edges.** `WEV` works out how many clocks ago the edge arrived, and sets the deadline to the edge itself.

## Pins

Inputs pass two flip-flops before use. The first sits before the pad map, so changing the map cannot create a false edge. Outputs are registered after the map.

## Queues

Each thread has a 4-byte send queue and a 4-byte receive queue.

| Situation | Behaviour |
|---|---|
| Host sends to a full queue | Byte dropped, `dropped` flag set |
| Thread pulls from an empty queue | Thread waits |
| Thread pushes to a full queue | Thread waits, nothing is lost |
| Host aborts a read halfway through a byte | Byte stays in the queue |

## Host port

An SPI target, mode 0, most significant bit first. SCK is sampled by the chip clock and must not exceed clk/8. In simulation clk/8 works and clk/6 fails. The run bit takes effect at one fixed point of the thread rotation, so repeated runs start identically.

## Clock and reset

There is one clock and no generated clock. The external reset passes a two-flop synchroniser. The host can also reset the core alone.
