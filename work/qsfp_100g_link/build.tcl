# Build the QSFP A 100G link-test bitstream.
# Run: C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source build.tcl
set root [file normalize [file dirname [info script]]]
set part xcvu065-ffvc1517-2-i

create_project -force prj $root/prj -part $part
import_ip $root/ip/cmac_alt0.xci
generate_target all [get_ips cmac_alt0]

add_files -norecurse [glob $root/rtl/*.v]
add_files -fileset constrs_1 -norecurse $root/board.xdc
set_property top link_top [current_fileset]
update_compile_order -fileset sources_1

launch_runs synth_1 -jobs 8
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} {
    error "Synthesis incomplete: [get_property STATUS [get_runs synth_1]]"
}

launch_runs impl_1 -to_step route_design -jobs 8
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {
    error "Implementation incomplete: [get_property STATUS [get_runs impl_1]]"
}

open_run impl_1
report_timing_summary -file $root/timing_summary.rpt
report_drc -file $root/drc.rpt
write_bitstream -force $root/link_top.bit
puts "BIT: $root/link_top.bit"
