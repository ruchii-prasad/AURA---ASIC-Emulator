# AURA

A programmable four-thread protocol emulator with an instruction-tagged timing overlay. The overlay delays chosen output edges without changing the protocol firmware, so users can measure the timing tolerance of real digital parts.

- [Datasheet page](docs/info.md)
- [Instruction set and host frames](docs/ISA.md)
- [Specification](docs/SPEC.md)
- [Verification](docs/VERIFICATION.md)

`host/` holds the assembler, ready-made programs and the characterization library.

## Status

See the table in `docs/SPEC.md`. Do not claim FPGA or silicon results until they are filled in there.

## AI use

RTL, tests, proofs, scripts and documents were written with Claude (Anthropic) under the author's direction. The author must review and complete this section before submission.
