create_project -force verify_reader ./sim_reader -part xcvu065-ffvc1517-2-i
add_files -norecurse [file normalize rtl/i2c_eeprom_reader.v]
add_files -fileset sim_1 -norecurse [list [file normalize tb_reader.v] [file normalize tb_eeprom.v]]
foreach tb {tb_reader tb_eeprom} {
    set_property top $tb [get_filesets sim_1]
    launch_simulation -simset sim_1 -mode behavioral
    run all
    close_sim
}
exit
