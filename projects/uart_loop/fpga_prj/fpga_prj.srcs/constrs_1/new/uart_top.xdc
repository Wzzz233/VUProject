create_clock -period 10.000 -name sysclk [get_ports diff_clock_clk_p]
set_property PACKAGE_PIN D25 [get_ports uart_tx_o]
set_property PACKAGE_PIN D26 [get_ports uart_rx_i]

set_property IOSTANDARD DIFF_SSTL12 [get_ports diff_clock_clk_p]
set_property PACKAGE_PIN J11 [get_ports diff_clock_clk_p]

set_property IOSTANDARD LVCMOS12 [get_ports uart_tx_o]
set_property IOSTANDARD LVCMOS12 [get_ports uart_rx_i]


