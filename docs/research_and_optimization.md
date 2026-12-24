# Research and optimization

## Overlay redesign

The first overlay kept separate state for every pin. The current one, called Version 7 in the source comments, keeps one exact and one delayed slot per thread.

| | Overlay area | Core setup slack at 9 ns |
|---|---|---|
| First overlay | 21,113 µm² | −1.36 ns |
| Version 7 | 10,463 µm² | −0.03 ns |

Area is what each overlay adds to the core after synthesis. Slack is from trial layout with estimated wires. Both are reproducible: see `evidence/area_all.txt` and `evidence/layout_all.txt`.

The extension (`EXT=1`) adds 1,462 µm² to the chip. With it off or idle, the overlay is proved equal to Version 7.

## Features left to the host

These were sized as separate probes and rejected, because the host can do the same job in software.

| Feature on the chip | Area |
|---|---|
| Automatic delay sweep | 4,429 µm² |
| Automatic limit search | 3,539 µm² |
| Capture of the edge number at the first failure | 1,363 µm² |

Source: [`study/onchip_search.v`](../study/onchip_search.v), `evidence/probes.txt`.

## RTL optimization study

> The numbers in this section come from the project's optimization report. The changed sources and logs are **not in this repository yet**, so they cannot be reproduced from this commit.

| Change | After synthesis | After trial layout | Decision |
|---|---|---|---|
| R1 Compute pin edges from stored samples | −4.7% | −4.6% | Worth adopting. Not in the chip |
| R2 R1, with the edge chosen one clock later | −4.0% | −3.8% | Rejected: slows the execute stage |
| R3 One long carry chain instead of two | +0.4% | +0.2% | Rejected: no gain |
| R4 Asynchronous reset | −3.9% | +0.3% | Rejected: the saving vanishes |
| R5 Clock gates on small registers | −5.1% | +4.8% | Rejected: larger after layout |
| R6 Queues built from latches | −8.9% | −4.0% | Rejected: this flow cannot check latch timing well |

**R1 in short.** The core stores the last four samples of all 16 pins, and also their last four edges. An edge follows from two neighbouring samples, so storing it is redundant. The report gives 1,345 → 1,233 flip-flops, 4.3% less area averaged over five placement densities, and about 0.4 ns less slack at a 9 ns clock. At the 16.7 ns target, that loss does not matter.

**The lesson.** Two changes that looked good after synthesis saved nothing after layout. Clock and hold buffers used up the gain. Judge RTL changes after placement.

All versions are in [`comparison.csv`](../experiments/rtl_optimization/comparison.csv).

## Limits of these numbers

- Wires are estimated, not extracted, and an older OpenROAD was used.
- The trial layouts leave hold slack slightly negative, between −0.01 and −0.13 ns. The later rehearsal reached +0.07 ns after adding hold buffers.
- None of this is sign-off.
