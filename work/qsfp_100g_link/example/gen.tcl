create_project -in_memory -part xcvu065-ffvc1517-2-i
read_ip E:/VUProject/work/audit_v07/cmac_alt0/cmac_alt0.xci
generate_target all [get_ips cmac_alt0]
open_example_project -force -dir E:/VUProject/work/qsfp_100g_link/example/cmac_ex [get_ips cmac_alt0]
