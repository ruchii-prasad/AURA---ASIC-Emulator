SHELL=/bin/bash
.PHONY: marginmap xfer prove-ring protocols check-src later prove-chip setup ihp test prove equiv lint submission mutate synth layout gates fpga long all
setup:   ; pip install -r requirements.txt
ihp:     ; scripts/fetch_ihp.sh
test:              ## every simulation, Verilator, about 6 minutes
	scripts/run.py core test_core -t core
	scripts/run.py core test_overlay -t overlay
	scripts/run.py core test_contract -t contract
	scripts/run.py core test_char -t char
	scripts/run.py chip test_chip -t chip
	scripts/run.py chip test_demo -t demo
	scripts/run.py core test_programs -t programs
	scripts/run.py fpga test_fpga -t fpga -s icarus
long:              ## 16 million clocks against the golden model
	LONG=500000 LSEEDS=16 scripts/run.py core test_contract -t long_contract -k t8
	LONG=500000 LSEEDS=16 scripts/run.py core test_char -t long_char -k e1
prove:   ; formal/prove.sh
equiv:   ; scripts/equiv.sh off; scripts/equiv.sh idle; ! scripts/equiv.sh break
lint:    ; $${VERILATOR:-verilator} --lint-only -Wall -Wno-TIMESCALEMOD -Wno-UNUSEDSIGNAL --top-module tt_um_aura -Irtl rtl/*.v
mutate:  ; python3 scripts/mutate.py
synth:             ## identical settings for every version
	scripts/synth_all.sh
layout:            ## needs OpenROAD, see docs/BUILD.md
	scripts/layout_all.sh
gates: synth
	python3 scripts/cells_for_icarus.py
	scripts/run.py chip test_chip -s icarus --gates build/chip_ext.nl.v -t gates_chip -k "h1|h4|h6|h9"
	scripts/run.py chip test_xfer_chip -s icarus --gates build/chip_ext.nl.v -t gates_xfer -k "y1|y5"
	scripts/run.py chip test_demo -s icarus --gates build/chip_ext.nl.v -t gates_demo -k m1
fpga:    ; fpga/build.sh; fpga/build.sh slow
all: test prove equiv mutate synth gates fpga
TOP ?= tt_um_ruchii_prasad_aura
submission:        ## writes a fresh copy of the Tiny Tapeout project to build/submission
	rm -rf build/submission && mkdir -p build
	python3 scripts/make_submission.py build/submission $(TOP)
check-src: submission  ## src/ is generated from rtl/. Fails if the two differ
	diff -r src build/submission/src && diff info.yaml build/submission/info.yaml && echo "src/ and info.yaml match rtl/"
later:             ## the 35 later tests, about 20 minutes
	for t in test_adv test_threads test_ovl_pads test_proto test_bench; do scripts/run.py chip $$t -t $$t || exit 1; done
xfer:              ## V2 shift engines: lockstep with the golden model, signals read by sigrok, whole chip. About 2 minutes
	scripts/run.py core test_xfer -t xfer
	scripts/run.py chip test_xfer_chip -t xfer_chip
	scripts/run.py chip test_bench_xfer -t bench_xfer
	scripts/run.py chip test_analyser -t analyser
marginmap:         ## AURA Margin Map against device models with known limits, about 7 minutes
	scripts/run.py chip test_marginmap -t marginmap
prove-ring:        ## V2 pipeline without engines equals the frozen core in every clock
	formal/prove_ring.sh
prove-chip:        ## queues, thread isolation and overlay in the whole chip, about 20 minutes
	formal/prove_adv.sh
	formal/prove_iso.sh
protocols:         ## twenty added protocols, read by sigrok's decoders, about 7 minutes
	scripts/run.py core test_protocols -s icarus -t protocols
	scripts/run.py core test_protocols2 -s icarus -t protocols2
	scripts/run.py chip test_protocols_chip -s icarus -t protocols_chip
	scripts/run.py core test_protocols4 -s icarus -t protocols4
