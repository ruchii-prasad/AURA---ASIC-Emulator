# AURA

A programmable, four-thread protocol emulator with an instruction-tagged timing overlay.

    make test       simulations
    make prove      formal proofs, with seven versions that must fail
    make equiv      proof that the overlay equals Version 7 when the extension is off or idle
    make mutate     18 planted bugs
    make synth      IHP synthesis of every version, same settings
    make layout     trial placement and routing (not sign-off)
    make fpga       two Tang Nano 9K bitstreams

| Folder | Contents |
|---|---|
| `rtl/` | The chip |
| `baseline/` | Untouched copy of the overlay study: original overlay is `OVERLAY=1`, Version 7 is `OVERLAY=7` |
| `tb/`, `formal/` | Tests, golden model, proofs |
| `host/` | Assembler, host frames, characterization library, PC tool |
| `fpga/` | Tang Nano 9K wrapper |
| `study/` | Size probes for features that were rejected |
| `docs/` | Specification, ISA, verification, FPGA guide, rollback, sources |

Git tags: `baseline-v7` (before integration), `v7-integrated` (Version 7 chip), `characterization` (with the extension).
Nothing here has run on an FPGA or as silicon.
