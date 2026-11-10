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

module run_led#
(
parameter TSET = 32'd99_999_999
)
(
 input diff_clock_clk_p,
 input diff_clock_clk_n,
 input RSTn_i,
 output reg [7:0]LED_o
);
wire CLK_i;
reg [31:0]tcnt;

//对差分时钟采用 IBUFGDS IP 核去转换
IBUFGDS CLK_U(
.I(diff_clock_clk_p),
.IB(diff_clock_clk_n),
.O(CLK_i)
);

always @(posedge CLK_i)begin
    if(!RSTn_i)
        tcnt <= 32'd0;
    else if(tcnt < TSET) 
        tcnt <= tcnt + 1'b1;
    else 
        tcnt <= 32'd0;
end

wire led_en = (tcnt == TSET); 

always @(posedge CLK_i)
 if(!RSTn_i)begin
     LED_o <= 8'b1;
 end
 else if(led_en)begin
        if(LED_o == 8'b10000000)
          LED_o <= 8'b1;
        else LED_o <= LED_o << 1;
 end
 
endmodule	
