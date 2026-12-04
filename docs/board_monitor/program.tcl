open_hw_manager
connect_hw_server -url localhost:3121
current_hw_target [get_hw_targets]
open_hw_target
set dev [lindex [get_hw_devices] 0]
current_hw_device $dev
refresh_hw_device -update_hw_probes false $dev
set_property PROGRAM.FILE [lindex $argv 0] $dev
program_hw_devices $dev
puts "PROGRAMMED: [lindex $argv 0]"
close_hw_target
close_hw_manager
exit
