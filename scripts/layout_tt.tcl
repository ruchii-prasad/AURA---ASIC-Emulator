# Rehearsal of the Tiny Tapeout layout: SRAM position, power stripe pitch and signal layers of the submission folder, then detailed routing.
# NOT the official flow: older OpenROAD, no SRAM power hook-up step, no extraction, no KLayout DRC, no LVS.
set n $::env(NAME); set top $::env(TOP); set P $::env(PERIOD); set I ihp
define_corners slow typ fast
foreach {c s m} {slow slow_1p08V_125C slow_1p08V_125C typ typ_1p20V_25C typ_1p20V_25C fast fast_1p32V_m40C fast_1p32V_m55C} {
  read_liberty -corner $c $I/sg13cmos5l_stdcell_$s.lib; read_liberty -corner $c $I/RM_IHPSG13_1P_512x16_c2_bm_bist_$m.lib }
read_lef $I/sg13cmos5l_tech.lef; read_lef $I/sg13cmos5l_stdcell.lef; read_lef $I/RM_IHPSG13_1P_512x16_c2_bm_bist.lef
read_verilog build/$n.nl.v; link_design $top
create_clock -name clk -period $P [get_ports clk]
set_clock_uncertainty 0.25 [get_clocks clk]
set in {}; foreach p [all_inputs] { if {[get_property $p full_name] ne "clk"} { lappend in $p } }
set_input_delay  [expr $P*0.2] -clock clk $in; set_output_delay [expr $P*0.2] -clock clk [all_outputs]
set_load 0.03 [all_outputs]
if {$top eq "tt_um_aura"} { set_false_path -from [get_ports {ui_in* uio_in* rst_n ena}] }
initialize_floorplan -die_area "0 0 1724.16 710.64" -core_area "2.88 3.78 1721.28 706.86" -site CoreSite
make_tracks
place_pins -hor_layers Metal3 -ver_layers Metal4
foreach inst [[ord::get_db_block] getInsts] { if {[[$inst getMaster] isBlock]} { $inst setOrient MX; $inst setLocation [ord::microns_to_dbu 3.36] [ord::microns_to_dbu 3.78]; $inst setPlacementStatus FIRM } }
add_global_connection -net VPWR -pin_pattern {^VDD$} -power; add_global_connection -net VGND -pin_pattern {^VSS$} -ground
set_voltage_domain -name CORE -power VPWR -ground VGND
define_pdn_grid -name g -starts_with POWER -voltage_domain CORE
add_pdn_stripe -grid g -layer Metal4 -width 2.1 -pitch 44.96 -offset 6.15 -spacing 3.52 -starts_with POWER
add_pdn_stripe -grid g -layer Metal1 -width 0.44 -followpins
add_pdn_connect -grid g -layers "Metal1 Metal4"
if {[catch {pdngen} e]} { puts "PDN: $e" }
set_wire_rc -signal -layer Metal3; set_wire_rc -clock -layer Metal3; set_routing_layers -signal Metal2-Metal4 -clock Metal2-Metal4
set_dont_use {sg13cmos5l_lgcp_1 sg13cmos5l_slgcp_1 sg13cmos5l_dly* sg13cmos5l_sig*}
global_placement -density $::env(DENS) -timing_driven
estimate_parasitics -placement
repair_design -max_wire_length 600
repair_tie_fanout sg13cmos5l_tiehi/L_HI; repair_tie_fanout sg13cmos5l_tielo/L_LO
detailed_placement
clock_tree_synthesis -root_buf sg13cmos5l_buf_16 -buf_list "sg13cmos5l_buf_8 sg13cmos5l_buf_16" -sink_clustering_enable
set_propagated_clock [all_clocks]
estimate_parasitics -placement; repair_clock_nets; detailed_placement; estimate_parasitics -placement
puts "== before repair"; report_worst_slack -max; 
repair_timing -setup; repair_timing -hold -slack_margin 0.1 -allow_setup_violations
detailed_placement; check_placement -verbose
set_routing_layers -signal Metal2-Metal4 -clock Metal2-Metal4
global_route -allow_congestion -verbose -congestion_iterations 60
write_guides build/$n.guide
estimate_parasitics -global_routing
puts "== RESULT $n period $P"
puts "setup:"; report_worst_slack -max; report_tns; puts "hold:"; report_worst_slack -min
puts "WORST"; report_checks -path_delay max -fields {slew cap fanout} -digits 3
puts "SRAMPATH"; report_checks -path_delay max -from [get_pins *sram*/A_CLK] -digits 3
report_design_area; check_antennas -report_file build/$n.ant; write_db build/$n.tt.odb
report_check_types -max_slew -max_capacitance -violators
write_def build/$n.tt.def
exit
