# Timing overlay

The overlay is AURA's main idea: the program says *which* edges are interesting, and a separate table says *how late* they land.

```mermaid
flowchart LR
  W["Pin write<br/>with tag 0-7"] --> T{"Profile<br/>for this tag?"}
  T -->|none| X["Exact slot<br/>original clock"]
  T -->|1, 2 or 3| S{"Single-edge mode:<br/>is this edge N?"}
  S -->|no| X
  S -->|"yes, or mode off"| D["Delayed slot<br/>+ base + random"]
  X --> P["Pin"]
  D --> P
```

Single-edge mode applies to profile 1 only. Writes with profiles 2 and 3 always go to the delayed slot.

## Settings

| Setting | Range |
|---|---|
| Tags | 1 to 7. Tag 0 is never delayed |
| Profiles | 3, each with a base delay and a random window |
| Base delay | 0 to 63 clocks |
| Random window | 0, 1, 3, 7, 15 or 31 clocks |
| Largest delay | 94 clocks, 1.57 µs at 60 MHz |
| Seeds | 4,096 |

## Contract

1. An untagged write lands on its original clock, whatever the overlay does.
2. A tagged write lands exactly base + random clocks later.
3. The program's own timing never changes, so later edges keep their clocks.
4. If a second write needs the delayed slot, or touches a pin that is still waiting, the waiting write lands at once and a conflict flag is set. No write is lost or reordered on its pin.
5. Reset cancels waiting writes and returns every pin to its reset level.

## Why two slots

Each thread has one exact slot and one delayed slot. An untagged clock edge can therefore pass while a tagged data edge is still waiting, which an ordinary delay line in front of the pin could not do. The price is rule 4: only one delayed write per thread can wait at a time.

## Experiment modes (`EXT=1`)

**Single-edge mode** delays only write number N among those that use profile 1. Stepping N across a byte gives the timing limit of each bit.

**Per-draw random** makes the *k*-th random delay depend only on the seed and *k*, not on when it was drawn. In simulation, a device that stretched the clock differently in 20 runs gave 18 different delay sequences without this mode, and one with it. The host's `random_delays` function predicts that sequence.

## What is proved

[`formal/props.vh`](../formal/props.vh) follows one arbitrary pin, for any program, table, seed and number of clocks. Rules 1, 2, 4 and 5 and single-edge mode are proved by induction. Rule 3 follows from the structure, since no core state reads an overlay signal.

The proof covers the overlay module, not the whole chip. It assumes that the thread number follows the clock count, and that one instruction never writes pin values and enables together. Both are true by construction in `aura_core.v`.

`make prove` also runs seven deliberately wrong versions. Each must be rejected, which shows that the properties can fail.

## Cost

| Configuration of the core | Standard cells | Flip-flops |
|---|---|---|
| No overlay | 57,088 µm² | 689 |
| First overlay | 78,201 µm² | 893 |
| Current overlay, `EXT=0` | 67,551 µm² | 776 |
| Current overlay, `EXT=1` | 68,935 µm² | 789 |

Synthesis results, IHP CMOS5L, typical corner. The redesign halved the overlay's area, from 21,113 to 10,463 µm².
