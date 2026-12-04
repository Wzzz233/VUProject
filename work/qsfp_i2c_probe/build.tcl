set dir [file normalize [file dirname [info script]]]
file delete -force $dir/prj
create_project -force mon $dir/prj -part xcvu065-ffvc1517-2-i
add_files -norecurse [glob $dir/rtl/*.v]
add_files -fileset constrs_1 -norecurse $dir/monitor.xdc
set_property top board_monitor [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 8
wait_on_run synth_1
puts "SYNTH: [get_property PROGRESS [get_runs synth_1]]"
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} {
    puts "SYNTH_FAILED"
    exit 1
}
launch_runs impl_1 -to_step write_bitstream -jobs 8
wait_on_run impl_1
puts "BIT: [glob -nocomplain $dir/prj/mon.runs/impl_1/*.bit]"
exit
