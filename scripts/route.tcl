# Detailed routing of a finished layout_tt.sh run
set n $::env(NAME)
read_db build/$n.tt.odb
read_guides build/$n.guide
set_thread_count 2
detailed_route -output_drc build/$n.drc -bottom_routing_layer Metal2 -verbose 1
write_def build/$n.routed.def; write_db build/$n.routed.odb
puts "== ROUTED"; check_antennas -report_file build/$n.ant
