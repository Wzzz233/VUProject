open_hw_manager
connect_hw_server -url localhost:3121
set targets [get_hw_targets -quiet]
puts "JTAG_TARGETS $targets"
foreach target $targets {
    current_hw_target $target
    if {[catch {open_hw_target} reason]} {
        puts "JTAG_OPEN_FAILED $target $reason"
        continue
    }
    foreach dev [get_hw_devices -quiet] {
        puts "JTAG_DEVICE $target $dev PART=[get_property PART $dev]"
    }
    close_hw_target
}
disconnect_hw_server
close_hw_manager
exit
