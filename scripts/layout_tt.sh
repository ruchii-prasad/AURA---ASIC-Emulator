#!/bin/bash
# layout_tt.sh <name> <density>   rehearsal of the Tiny Tapeout layout at 16.6 ns. ROUTE=1 adds detailed routing.
NAME=$1 TOP=tt_um_aura PERIOD=16.6 DENS=$2 timeout ${LIMIT:-6000} ${OPENROAD:-/home/claude/tools/mamba/envs/or/bin/openroad} -exit scripts/layout_tt.tcl > build/tt_$1_$2.log 2>&1; grep -E "^\[ERROR|^Error|^PDN:" build/tt_$1_$2.log; sed -n '/== RESULT/,$p' build/tt_$1_$2.log | grep -E "worst slack|utilization|violat|antenna|ROUTED"
[ -n "$ROUTE" ] && { NAME=$1 timeout 20000 ${OPENROAD:-/home/claude/tools/mamba/envs/or/bin/openroad} -exit scripts/route.tcl > build/route_$1.log 2>&1; grep -aE 'Completing 100%' build/route_$1.log | tail -1; grep -a 'ANT-000' build/route_$1.log; }
true
