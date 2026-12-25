#!/bin/bash
# rehearse_bench.sh   runs every command of docs/FINAL_HARDWARE_TEST_CHECKLIST.md against the simulated chip. A rehearsal, NOT hardware evidence.
cd "$(dirname "$0")/.."; T=${T:-build/rehearsal}; rm -rf $T; mkdir -p $T; T=$(realpath $T); export VB_LINK=$T/port VB_STOP=$T/stop; BITS=${BITS:-fpga/build}; bad=0
up() { rm -f $VB_STOP $VB_LINK; VB_WIRES=$1 VB_EEPROM=$2 scripts/run.py chip virtual_board -t vb_$3 $SWAP > $T/sim_$3.log 2>&1 & for i in $(seq 200); do [ -e $VB_LINK ] && return; sleep .5; done; echo "simulator did not start"; exit 1; }
down() { touch $VB_STOP; wait; }
r() { echo "\$ python $*"; (cd host; timeout ${LIM:-280} python3 "$@" 2>&1) | tail -${N:-4}; s=${PIPESTATUS[0]}; [ "$s" = "${WANT:-0}" ] || { echo "   EXIT $s"; bad=1; }; }
P=$VB_LINK
if [ -z "$PART" ] || [ "$PART" = 1 ]; then up uo4-ui0,uo5-ui2,uo2-ui1 0 bench; r board.py $P id; N=10 r bench.py $P run --name frozen --bitstream $BITS/frozen.fs --out $T/a.json --repeat 2; N=10 r bench.py $P run --name r1 --bitstream $BITS/r1.fs --out $T/b.json --repeat 2; N=10 r bench.py compare $T/a.json $T/b.json; WANT=1 r bench.py compare $T/a.json $T/a.json; r board.py $P uart; down; fi
if [ -z "$PART" ] || [ "$PART" = 2 ]; then up uo0-ui0,uo2-ui1 1 i2c; r experiment.py $P prepare --mem 0x1234 --value 0x5A; r board.py $P eeprom --addr 0x1234; r board.py $P --slow eeprom --addr 0x1234
  LIM=12 WANT=124 r board.py $P --slow edges --delay 24 --edge 3 --addr 0x1234; N=3 r experiment.py $P run --device rehearsal --out $T/a.jsonl --edges 0-3 --step 8 --tries 2 --baseline 5 --seeds 4 --base 8; r plot_experiment.py $T/a.jsonl -o $T/a.png; for i in 1 2 3 4; do N=4 r demo.py $P $i; done; down; fi
exit $bad
