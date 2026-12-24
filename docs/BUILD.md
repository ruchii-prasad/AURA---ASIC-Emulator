# Build

    sudo apt install iverilog make g++ curl
    pip install -r requirements.txt
    make ihp        # pinned IHP files, checked by hash
    make test       # needs Verilator 5.036 or newer; set VERILATOR_BIN to its folder
    make prove equiv mutate synth gates fpga

`make layout` needs OpenROAD. The runs here used the litex-hub conda build of February 2024 (`micromamba create -n or -c litex-hub -c conda-forge openroad`).
Set OPENROAD to its path. It also needs the tech, cell and fast-corner files listed in `scripts/fetch_layout.sh`.
