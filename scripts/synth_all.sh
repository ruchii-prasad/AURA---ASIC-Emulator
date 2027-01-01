#!/bin/bash
B="baseline/pinsync.v baseline/imem.v baseline/aura_exec.v baseline/overlay_perpin.v baseline/overlay_slot.v baseline/aura_core.v"; N="rtl/pinsync.v rtl/imem.v rtl/aura_exec.v rtl/aura_overlay.v rtl/aura_xfer.v rtl/aura_core.v"
{ scripts/synth.sh core_original aura_core "$B" "-set OVERLAY 0 -set GAP 1"; scripts/synth.sh core_overlay1 aura_core "$B" "-set OVERLAY 1 -set GAP 1"
scripts/synth.sh core_ext0 aura_core "$N" "-set EXT 0"; scripts/synth.sh core_ext aura_core "$N" "-set EXT 1"
scripts/synth.sh chip_ext0 tt_um_aura "rtl/*.v" "-set EXT 0"; scripts/synth.sh chip_ext tt_um_aura "rtl/*.v" "-set EXT 1"
scripts/synth.sh chip_xe0 tt_um_aura "rtl/*.v" "-set XE 0"; scripts/synth.sh chip_xe1 tt_um_aura "rtl/*.v" "-set XE 1"; } | tee build/area_all.txt
