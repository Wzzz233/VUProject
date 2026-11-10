create_clock -period 10.000 -name sysclk [get_ports diff_clock_clk_p]
set_property PACKAGE_PIN C8 [get_ports uart_tx_o]
set_property PACKAGE_PIN C9 [get_ports uart_rx_i]
set_property PACKAGE_PIN J10 [get_ports pen_o]

set_property IOSTANDARD LVCMOS18 [get_ports uart_tx_o]
set_property IOSTANDARD LVCMOS18 [get_ports uart_rx_i]
set_property IOSTANDARD LVCMOS18 [get_ports pen_o]
set_property IOSTANDARD DIFF_SSTL12 [get_ports diff_clock_clk_p]
set_property PACKAGE_PIN AH22 [get_ports diff_clock_clk_p]


