open_hw_manager
connect_hw_server -url localhost:3121
set targets [get_hw_targets -quiet]
puts "JTAG_TARGETS $targets"
if {[llength $targets] == 1 && [string match -nocase *DebugChannelA* $targets]} {
    current_hw_target [lindex $targets 0]
    open_hw_target
    foreach dev [get_hw_devices -quiet] {
        puts "JTAG_DEVICE $dev PART=[get_property PART $dev]"
    }
    close_hw_target
}
disconnect_hw_server
close_hw_manager
exit
