#!/bin/bash
# layout.sh <name> <top> <clock period ns> <density>
NAME=$1 TOP=$2 PERIOD=$3 DENS=$4 timeout ${LIMIT:-3000} ${OPENROAD:-/home/claude/tools/mamba/envs/or/bin/openroad} -exit scripts/layout.tcl > build/lay_$1_$3.log 2>&1; grep -E "^\[ERROR|^Error" build/lay_$1_$3.log
