# QSFP A 100G link test, xcvu065-ffvc1517-2-i.
# Measured board facts: docs/板卡实测记录.md and docs/FMC_NPO_DR1下单前接口核对.md

# H26: 100 MHz TCXO, bank 45 (1.2 V).
set_property PACKAGE_PIN H26 [get_ports clk_h26]
set_property IOSTANDARD LVCMOS12 [get_ports clk_h26]
create_clock -period 10.000 -name init_clk [get_ports clk_h26]

# QSFP A management. ResetL must be driven high.
set_property PACKAGE_PIN D29  [get_ports qsfp_a_prsn]
set_property PACKAGE_PIN AF26 [get_ports qsfp_a_rst]
set_property PACKAGE_PIN AJ29 [get_ports qsfp_a_lpmode]
set_property PACKAGE_PIN F33  [get_ports qsfp_a_modsel]
set_property IOSTANDARD LVCMOS12 [get_ports {qsfp_a_prsn qsfp_a_rst qsfp_a_lpmode qsfp_a_modsel}]
set_property PULLTYPE PULLUP [get_ports qsfp_a_prsn]

# UART TX D25 (FPGA UART = COM12 / COM21, FT4232H channel B).
set_property PACKAGE_PIN D25 [get_ports uart_tx]
set_property IOSTANDARD LVCMOS12 [get_ports uart_tx]

# LEDs, bank 47.
set_property PACKAGE_PIN M10 [get_ports {led[0]}]
set_property PACKAGE_PIN M9  [get_ports {led[1]}]
set_property PACKAGE_PIN L9  [get_ports {led[2]}]
set_property PACKAGE_PIN L12 [get_ports {led[3]}]
set_property PACKAGE_PIN M12 [get_ports {led[4]}]
set_property PACKAGE_PIN M11 [get_ports {led[5]}]
set_property PACKAGE_PIN L10 [get_ports {led[6]}]
set_property PACKAGE_PIN N9  [get_ports {led[7]}]
set_property IOSTANDARD LVCMOS12 [get_ports {led[*]}]

# QSFP A high-speed lanes: bank 128, GTY X0Y16..X0Y19.
# Refclk is the fitted 156.25 MHz on MGTREFCLK1_128 (L33/L34).
set_property PACKAGE_PIN L33 [get_ports gt_ref_clk_p]
set_property PACKAGE_PIN L34 [get_ports gt_ref_clk_n]

set_property PACKAGE_PIN F35 [get_ports {gt_txp_out[0]}]
set_property PACKAGE_PIN F36 [get_ports {gt_txn_out[0]}]
set_property PACKAGE_PIN D35 [get_ports {gt_txp_out[1]}]
set_property PACKAGE_PIN D36 [get_ports {gt_txn_out[1]}]
set_property PACKAGE_PIN C33 [get_ports {gt_txp_out[2]}]
set_property PACKAGE_PIN C34 [get_ports {gt_txn_out[2]}]
set_property PACKAGE_PIN A33 [get_ports {gt_txp_out[3]}]
set_property PACKAGE_PIN A34 [get_ports {gt_txn_out[3]}]

set_property PACKAGE_PIN G38 [get_ports {gt_rxp_in[0]}]
set_property PACKAGE_PIN G39 [get_ports {gt_rxn_in[0]}]
set_property PACKAGE_PIN E38 [get_ports {gt_rxp_in[1]}]
set_property PACKAGE_PIN E39 [get_ports {gt_rxn_in[1]}]
set_property PACKAGE_PIN C38 [get_ports {gt_rxp_in[2]}]
set_property PACKAGE_PIN C39 [get_ports {gt_rxn_in[2]}]
set_property PACKAGE_PIN B36 [get_ports {gt_rxp_in[3]}]
set_property PACKAGE_PIN B37 [get_ports {gt_rxn_in[3]}]

# Status bits cross from the GT user clock into the 100 MHz status UART.
set_false_path -to [get_pins -hier -filter {NAME =~ *u_status/meta_reg*/D}]
