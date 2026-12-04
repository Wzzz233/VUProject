set root [file dirname [file normalize [info script]]]
set bit [file join $root link_top.bit]
if {![file isfile $bit] || [file size $bit] < 10000000} {
    error "Link bitstream is missing or incomplete: $bit"
}

open_hw_manager
connect_hw_server -url localhost:3121
set targets [get_hw_targets -quiet]
puts "JTAG_TARGETS $targets"
foreach name {DebugChannelA DebugBoard2A} {
    set target localhost:3121/xilinx_tcf/Xilinx/$name
    if {[lsearch -exact $targets $target] < 0} {
        error "JTAG target $name not found"
    }
    current_hw_target $target
    open_hw_target
    set devices [get_hw_devices -quiet]
    if {[llength $devices] != 1 || [get_property PART [lindex $devices 0]] ne "xcvu065"} {
        error "Unexpected FPGA devices on $name: $devices"
    }
    set dev [lindex $devices 0]
    current_hw_device $dev
    refresh_hw_device -update_hw_probes false $dev
    set_property PROGRAM.FILE $bit $dev
    program_hw_devices $dev
    puts "LINK_PROGRAMMED $name $dev $bit"
    close_hw_target
}
disconnect_hw_server
close_hw_manager
exit
