#!/bin/bash
# Trial layouts in one identical 8x4 floorplan at the target clock (16.667 ns) and at a hard one (9 ns).
for p in 16.667 9; do for n in core_original core_overlay1 core_ext0 core_ext; do scripts/layout.sh $n aura_core $p 0.35; done; for n in chip_ext0 chip_ext; do scripts/layout.sh $n tt_um_aura $p 0.35; done; done
for f in build/lay_*_*.log; do echo "$(basename $f .log): $(sed -n '/== RESULT/,$p' $f | grep -E 'worst slack|utilization' | tr '\n' ' ')"; done | tee build/layout_all.txt
