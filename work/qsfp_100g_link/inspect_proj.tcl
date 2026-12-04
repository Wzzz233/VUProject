open_project prj/prj.xpr
puts "FILES:"
foreach f [get_files -all] { puts "  $f" }
puts "IPPROPS:"
puts [list_property [get_ips cmac_alt0]]
puts "GEN:"
foreach f [glob -nocomplain prj/prj.gen/sources_1/ip/cmac_alt0/*] { puts "  $f" }
exit
