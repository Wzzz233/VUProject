`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
// Company: 
// Engineer: 
// 
// Create Date: 2020/05/22 10:24:48
// Design Name: 
// Module Name: uart_top_TB
// Project Name: 
// Target Devices: 
// Tool Versions: 
// Description: 
// 
// Dependencies: 
// 
// Revision:
// Revision 0.01 - File Created
// Additional Comments:
// 
//////////////////////////////////////////////////////////////////////////////////
module uart_top_TB;

reg clk_i_p;
reg clk_i_n;
reg uart_rx_i;
wire uart_tx_o;
wire pen_o;

uart_top u_uart_top
(
.diff_clock_clk_p(clk_i_p),
.diff_clock_clk_n(clk_i_n),
.uart_rx_i  (uart_rx_i),
.uart_tx_o  (uart_tx_o),
.pen_o (pen_o)
);
parameter CLK50M_BAUD_DIV  = 5208.3*20;
parameter CLK100M_BAUD_DIV = 10416.6*10;
initial
begin
        clk_i_p = 0;
        clk_i_n = 1;
		uart_rx_i = 1'b1;

		// Wait 100 ns for global reset to finish
		#96;
		#CLK50M_BAUD_DIV
		uart_rx_i = 1'b1;
		#CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;//start
        //1001_0101
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;        
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;//stop             
         #808320
        //00000101
        uart_rx_i = 1'b0;//start
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
         #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
          #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
          #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
          #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;        
           #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;//stop   
        
           #808320
      //10000100
        uart_rx_i = 1'b0;//start
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b0;
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;           
        #CLK50M_BAUD_DIV
        uart_rx_i = 1'b1;//stop                     
end

always #10  clk_i_p = ~clk_i_p;
always #10  clk_i_n = ~clk_i_n;
    
endmodule
