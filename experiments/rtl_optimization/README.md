# RTL optimization study

Six changes to the RTL were compared with the freeze candidate. Only R1, which computes pin edges from stored samples instead of storing them again, was a clear gain after layout. It is **not** in the chip.

> **The R1 to R6 sources and logs are not in this repository yet.** Their numbers in [comparison.csv](comparison.csv) are copied from the project's optimization report and cannot be reproduced from this commit. Only the `baseline` row can: its logs are in [`evidence/`](../../evidence/README.md).

| Column | Meaning |
|---|---|
| `logic_area_um2` | Standard cells after synthesis, without the SRAM |
| `area_after_layout_um2` | All cells and buffers after trial layout, with the 45,309 µm² SRAM |
| `slack_*` | Worst setup slack in ns, slow corner, estimated wires. `n/a` for R6, because latches hide the slack |

When the sources are added, each version belongs in its own folder here (for example `R1_edges_from_samples/`), with its logs beside it. The `rtl/` files stay unchanged.

The reasoning is in [docs/research_and_optimization.md](../../docs/research_and_optimization.md).
