`timescale 1ns / 1ps
/*******************************MILIANKE*******************************
*Company : MiLianKe Electronic Technology Co., Ltd.
*WebSite:https://www.milianke.com
*TechWeb:https://www.uisrc.com
*tmall-shop:https://milianke.tmall.com
*jd-shop:https://milianke.jd.com
*taobao-shop1: https://milianke.taobao.com
*Create Date: 2021/10/15
*Module Name:uicfg0135
*File Name:uicfg0135.v
*Description: 
*config sensor resgister
*The reference demo provided by Milianke is only used for learning. 
*We cannot ensure that the demo itself is free of bugs, so users 
*should be responsible for the technical problems and consequences
*caused by the use of their own products.
*Copyright: Copyright (c) MiLianKe
*All rights reserved.
*Revision: 1.0
*Signal description
*1) _i input
*2) _o output
*3) _n activ low
*4) _dg debug signal 
*5) _r delay or register
*6) _s state mechine
*********************************************************************/

module tb_run_led();
    reg diff_clock_clk_p;
    reg diff_clock_clk_n;
    reg RSTn_i;
    wire [7:0]  LED_o;

run_led#
(
.TSET(1000)
)
run_led_inst(
        .diff_clock_clk_p(diff_clock_clk_p), 
        .diff_clock_clk_n(diff_clock_clk_n),  
        .RSTn_i(RSTn_i),
        .LED_o(LED_o)
);

initial begin
		// Initialize Inputs
        diff_clock_clk_p = 0;
        diff_clock_clk_n = 1;
   
   
   RSTn_i <= 1'b0;
   #100;
   RSTn_i <= 1'b1;   
end

always #5 diff_clock_clk_n=~diff_clock_clk_n;
always #5 diff_clock_clk_p=~diff_clock_clk_p;	


endmodule
