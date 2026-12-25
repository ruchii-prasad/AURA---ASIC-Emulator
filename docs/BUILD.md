# Build

## Simulation, proofs and synthesis

    sudo apt install iverilog make g++ curl
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    make ihp        # IHP files from one pinned commit, checked by hash
    make test       # needs Verilator 5.036 or newer on PATH
    make prove equiv mutate synth gates fpga

| Tool | Version used for the last rerun | Note |
|---|---|---|
| Verilator | 5.054 | 5.036 or newer is needed. Ubuntu 24.04 ships an older one; conda-forge has a current one |
| Icarus Verilog | 12.0 | Used by the FPGA wrapper test and the gate-level tests. **Icarus 13 rejects `rtl/aura_host.v`**, because `ld2` is used above its declaration |
| Yosys | 0.72 (`yowasp-yosys`) | Proofs, equivalence, synthesis |
| nextpnr, Apicula | see `requirements.txt` | The nextpnr package needs exactly Apicula 0.32 |

If Verilator is not on PATH, set `VERILATOR_BIN` to its **folder** for `make test` only. Do not export it: Verilator reads the same variable as the path of a program and then fails.

`make lint` prints three unused-signal warnings and exits with an error on this commit. No other warning is reported.

## Trial layout

`make layout` needs OpenROAD on PATH, or its path in `OPENROAD`. The saved runs used the litex-hub conda build of March 2022 (`openroad-2.0_3175_gf12e2f474`) (`micromamba create -n or -c litex-hub -c conda-forge openroad`). It also needs the files that `scripts/fetch_layout.sh` downloads.

## Tiny Tapeout folder

    make submission

This writes a fresh copy to `build/submission`. The committed project is at the top level (`info.yaml`, `src/`, `test/`). `make check-src` compares the two.
