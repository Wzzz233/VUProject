# J11/H11: verified 100 MHz LVDS (Y2), same bank 47 as F10/E10.
set_property PACKAGE_PIN J11 [get_ports clk_y2_p]
set_property PACKAGE_PIN H11 [get_ports clk_y2_n]
set_property IOSTANDARD DIFF_SSTL12 [get_ports {clk_y2_p clk_y2_n}]
create_clock -period 10.000 -name sysclk [get_ports clk_y2_p]

# H26: TCXO candidate, bank 45 (same 1.2 V bank as verified D25/D26).
set_property PACKAGE_PIN H26 [get_ports clk_h26]
set_property IOSTANDARD LVCMOS12 [get_ports clk_h26]
create_clock -period 10.000 -name clk_h26 [get_ports clk_h26]

# F10/E10: Y8 candidate, bank 47.
set_property PACKAGE_PIN F10 [get_ports clk_y8_p]
set_property PACKAGE_PIN E10 [get_ports clk_y8_n]
set_property IOSTANDARD DIFF_SSTL12 [get_ports {clk_y8_p clk_y8_n}]
create_clock -period 10.000 -name clk_y8 [get_ports clk_y8_p]

# AN9/AN10: Y5, bank 68. AN9 is IO_L11N, AN10 is IO_L11P -> P must be AN10.
set_property PACKAGE_PIN AN10 [get_ports clk_y5_p]
set_property PACKAGE_PIN AN9  [get_ports clk_y5_n]
set_property IOSTANDARD DIFF_SSTL12 [get_ports {clk_y5_p clk_y5_n}]
create_clock -period 10.000 -name clk_y5 [get_ports clk_y5_p]

# Button H24, bank 45.
set_property PACKAGE_PIN H24 [get_ports btn]
set_property IOSTANDARD LVCMOS12 [get_ports btn]
set_property PULLTYPE PULLUP [get_ports btn]

# UART TX D25 (RX D26 unused), bank 45.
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

# QSFP A: SCL=AL27 SDA=AH25 PRSN=D29 RST=AF26 LPMode=AJ29 ModSel=F33
set_property PACKAGE_PIN AL27 [get_ports qsfp_a_scl]
set_property PACKAGE_PIN AH25 [get_ports qsfp_a_sda]
set_property PACKAGE_PIN D29  [get_ports qsfp_a_prsn]
set_property PACKAGE_PIN AF26 [get_ports qsfp_a_rst]
set_property PACKAGE_PIN AJ29 [get_ports qsfp_a_lpmode]
set_property PACKAGE_PIN F33  [get_ports qsfp_a_modsel]
set_property IOSTANDARD LVCMOS12 [get_ports {qsfp_a_scl qsfp_a_sda qsfp_a_prsn qsfp_a_rst qsfp_a_lpmode qsfp_a_modsel}]
set_property PULLTYPE PULLUP [get_ports {qsfp_a_scl qsfp_a_sda qsfp_a_prsn}]

# QSFP B: SCL=AM24 SDA=AM23 PRSN=AG23 RST=AG22 LPMode=AH24 ModSel=AJ23
set_property PACKAGE_PIN AM24 [get_ports qsfp_b_scl]
set_property PACKAGE_PIN AM23 [get_ports qsfp_b_sda]
set_property PACKAGE_PIN AG23 [get_ports qsfp_b_prsn]
set_property PACKAGE_PIN AG22 [get_ports qsfp_b_rst]
set_property PACKAGE_PIN AH24 [get_ports qsfp_b_lpmode]
set_property PACKAGE_PIN AJ23 [get_ports qsfp_b_modsel]
set_property IOSTANDARD LVCMOS12 [get_ports {qsfp_b_scl qsfp_b_sda qsfp_b_prsn qsfp_b_rst qsfp_b_lpmode qsfp_b_modsel}]
set_property PULLTYPE PULLUP [get_ports {qsfp_b_scl qsfp_b_sda qsfp_b_prsn}]

# Asynchronous probe inputs and clocks
set_clock_groups -asynchronous -group {sysclk} -group {clk_h26} -group {clk_y8} -group {clk_y5}
set_false_path -from [get_ports {btn qsfp_a_prsn qsfp_b_prsn qsfp_a_sda qsfp_b_sda qsfp_a_scl qsfp_b_scl}]
