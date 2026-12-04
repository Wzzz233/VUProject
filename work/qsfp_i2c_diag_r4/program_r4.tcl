set root [file dirname [file normalize [info script]]]
set bit [file join $root prj mon.runs impl_1 board_monitor.bit]
if {![file isfile $bit] || [file size $bit] < 20000000} {
    error "R4 bitstream is missing or incomplete"
}

open_hw_manager
connect_hw_server -url localhost:3121
set targets [get_hw_targets -quiet]
set expected_target localhost:3121/xilinx_tcf/Xilinx/DebugChannelA
if {[llength $targets] != 1 || [lindex $targets 0] ne $expected_target} {
    error "Unexpected JTAG targets: $targets"
}
current_hw_target [lindex $targets 0]
open_hw_target
set devices [get_hw_devices -quiet]
if {[llength $devices] != 1 || [get_property PART [lindex $devices 0]] ne "xcvu065"} {
    error "Unexpected FPGA devices: $devices"
}
set dev [lindex $devices 0]
current_hw_device $dev
refresh_hw_device -update_hw_probes false $dev
set_property PROGRAM.FILE $bit $dev
program_hw_devices $dev
puts "R4_PROGRAMMED $dev $bit"
close_hw_target
disconnect_hw_server
close_hw_manager
exit
