# AURA V2: pipeline

**Decision: keep the four-stage ring, move work between its stages.**

| Stage | Frozen design | V2 |
|---|---|---|
| R3 | Nothing, closes the loop | Program counter to SRAM |
| R0 | Program counter to SRAM | SRAM output into a register, nothing else |
| R1 | SRAM output, event selection | Event selection; deadline sum and "clocks still to go" for `WDL` |
| R2 | Two 16-bit sums in a row, decode, execute | Decode, execute |

A thread still has one instruction in flight and one slot every four clocks. No program, clock count or pin edge changes.

**Proved, not only tested.** `make prove-ring` runs both cores side by side on an arbitrary program in an arbitrary memory. All registers that exist in both and all outputs agree in every clock. Two planted faults are rejected. Limits of the proof: program addresses are cut to 4 bits, the overlay's inputs are compared instead of the overlay, and the program is not written while it runs, which `aura_host` guarantees.

An early version of this proof accepted the planted faults too, because the tool had turned the free memory into a constant. The planted faults are the reason it was noticed.

## Alternatives

| Option | Instructions per clock | Shortest period (layout, estimated wires) | Flip-flops | Verdict |
|---|---|---|---|---|
| Frozen | 1.00 | 8.45 to 8.71 ns | 1,345 | |
| **Rebalanced ring** | 1.00 | **7.22 to 7.29 ns** | 1,381 | Adopted |
| Fifth and sixth stage | 1.00, but 0.17 per thread with six threads, or idle stages with four | Not built | More | Rejected: each thread gets slower in clocks |
| Overlay sum split as well | 1.00 | Not built. The SRAM path is at most 0.5 ns behind, so the gain could not be larger | More | Rejected: little to gain, and the overlay's proofs would have to be redone |
| Prefetch, branch handling, scheduling | 1.00 | No effect | More | Not needed: the ring has no hazards and no stalls to remove |

The decoder and its multiplexers are not on the critical path after the change.
