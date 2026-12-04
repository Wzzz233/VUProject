cd E:/VUProject/work/sim_i2c
create_project -force sim ./prj_sim -part xcvu065-ffvc1517-2-i
add_files -norecurse ./tb_i2c_page_reader.v
add_files -norecurse E:/VUProject/docs/board_monitor/rtl/i2c_page_reader.v
set_property top tb_i2c_page_reader [get_filesets sim_1]
update_compile_order -fileset sim_1
launch_simulation -mode behavioral
run 3 ms
