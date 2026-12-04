create_project -force verify_base ./sim_base -part xcvu065-ffvc1517-2-i
add_files -norecurse [file normalize ../../docs/board_monitor/rtl/i2c_eeprom_reader.v]
add_files -fileset sim_1 -norecurse [file normalize tb_eeprom.v]
set_property verilog_define READER_BASE [get_filesets sim_1]
set_property top tb_eeprom [get_filesets sim_1]
launch_simulation -simset sim_1 -mode behavioral
run all
close_sim
exit
