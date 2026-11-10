`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
/*
Company : Liyang Milian Electronic Technology Co., Ltd.
Brand: 米联客(msxbo)
Technical forum：uisrc.com
taobao: osrc.taobao.com
Create Date: 2020/05/22
Module Name: uart_rx_path
Description: 
The serial port receiving module has a baud rate of 9600. It does 8 samplings in
each sampling cycle and has good anti-interference ability.
Copyright: Copyright (c) msxbo
Revision: 1.0
Signal description：
1) _i input
2) _o output
3) _n activ low
4) _dg debug signal 
5) _r delay or register
6) _s state mechine
*/
//本工程使用的是米联客1.8V的FEP-Base卡的串口
//////////////////////////////////////////////////////////////////////////////////
module uart_top(
	input diff_clock_clk_p,
	input diff_clock_clk_n,
	input uart_rx_i,
	output uart_tx_o,
	output pen_o
	
    );

assign pen_o=1'b1;

wire clk_i;
//对差分时钟采用 IBUFGDS IP 核去转换
IBUFGDS CLK_U(
.I(diff_clock_clk_p),
.IB(diff_clock_clk_n),
.O(clk_i)
);

wire [7:0] uart_rx_data_o;
wire uart_rx_done;
    
uart_rx_path uart_rx_path_u (
    .clk_i(clk_i), 
    .uart_rx_i(uart_rx_i), 
    .uart_rx_data_o(uart_rx_data_o), 
    .uart_rx_done(uart_rx_done)
    );
    
uart_tx_path uart_tx_path_u (
    .clk_i(clk_i), 
    .uart_tx_data_i(uart_rx_data_o), 
    .uart_tx_en_i(uart_rx_done), 
    .uart_tx_o(uart_tx_o)
    );
    
endmodule