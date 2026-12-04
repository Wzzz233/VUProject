create_project -force reproduce_r2 ./sim_r2 -part xcvu065-ffvc1517-2-i
add_files -norecurse [file normalize ../qsfp_i2c_diag_r2/rtl/i2c_eeprom_reader.v]
add_files -fileset sim_1 -norecurse [file normalize tb_eeprom.v]
set_property verilog_define READER_R2 [get_filesets sim_1]
set_property top tb_eeprom [get_filesets sim_1]
launch_simulation -simset sim_1 -mode behavioral
run all
close_sim
exit
